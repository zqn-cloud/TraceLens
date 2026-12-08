"""Build the project website (docs/index.html) from the recorded results.

    python scripts/build_site.py [--team "A, B"] [--repo URL]

All numbers, tables and charts on the page are read from results/ and results_symptom_only/,
and the embedded demo is a real recorded run, so the page can be rebuilt after any re-run.
"""
from __future__ import annotations

import argparse
import json
import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "scripts" / "site_template.html"
OUT = ROOT / "docs" / "index.html"
CONDITIONS = {"full": "results", "symptom_only": "results_symptom_only"}
LABELS = {"full": "Full report (with stack trace)", "symptom_only": "Symptom-only report (no stack trace)"}
WF = ["one_shot", "one_shot_retrieved", "tracelens"]
DEMO_CASE = "youtube-dl-1"
FAILURE_CASE = "youtube-dl-2"


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def clip(text: str, n: int) -> str:
    text = text or ""
    return text if len(text) <= n else text[:n] + f"\n… ({len(text) - n} more characters)"


def condition(results_dir: Path) -> dict:
    st = load(results_dir / "stats.json")
    cases = sorted({p.stem for p in (results_dir / "scores" / "tracelens").glob("*.json")})
    totals = {w: {p.stem: load(p)["total"] for p in (results_dir / "scores" / w).glob("*.json")} for w in WF}
    return {"label": LABELS[results_dir.name.replace("results_", "") if results_dir.name != "results" else "full"],
            "n_cases": len(cases), "cases": cases, "per_workflow": st["per_workflow"], "paired": st["paired"],
            "cost": st["cost"], "totals": totals}


def demo_trace(run: dict) -> dict:
    ev_ids = {e["id"] for e in run["evidence"]}
    return {
        "case_id": run["case_id"], "stop_reason": run["stop_reason"], "duration_s": run["duration_s"],
        "usage": {k: run["usage"][k] for k in ("llm_calls", "total_tokens")},
        "steps": run["steps"], "hypothesis_log": run["hypothesis_log"],
        "tool_calls": [{**{k: c.get(k) for k in ("tool", "args", "ok", "duration_s", "rationale", "prediction", "hypothesis_id", "round")},
                        "args": clip(c.get("args") if isinstance(c.get("args"), str) else json.dumps(c.get("args")), 240),
                        "output": clip(c.get("output", ""), 1400)} for c in run["tool_calls"] if c.get("tool") != "budget"],
        "evidence": [{**e, "content": clip(e["content"], 1600)} for e in run["evidence"]],
        "diagnosis": run["diagnosis"], "audit": run["audit"], "evidence_ids": sorted(ev_ids),
    }


def compare_entry(results_dir: Path, case_id: str) -> dict | None:
    run_p, score_p = results_dir / "runs" / "tracelens" / f"{case_id}.json", None
    out = {}
    for w in WF:
        run_p = results_dir / "runs" / w / f"{case_id}.json"
        score_p = results_dir / "scores" / w / f"{case_id}.json"
        if not run_p.exists() or not score_p.exists():
            return None
        run, sc = load(run_p), load(score_p)
        loc = run["diagnosis"]["fault_location"]
        out[w] = {"location": f"{loc.get('file')} :: {loc.get('function') or '?'}", "location_score": sc["location"]["score"],
                  "mechanism": run["diagnosis"]["failure_mechanism"][:420], "mechanism_score": sc["mechanism"],
                  "evidence_score": sc["evidence_relevance"], "total": sc["total"]}
    return out


def gold_summary(results_dir: Path, case_id: str) -> dict:
    run = load(results_dir / "runs" / "tracelens" / f"{case_id}.json")
    sc = load(results_dir / "scores" / "tracelens" / f"{case_id}.json")
    d = run["diagnosis"]
    patch = (ROOT / "benchmark" / "cases" / case_id / "gold_patch.diff").read_text(encoding="utf-8")
    removed = [re.sub(r"^-\s?", "", l).strip() for l in patch.splitlines() if l.startswith("-") and not l.startswith("---")]
    return {
        "case_id": case_id, "confidence": d["confidence"], "mechanism": d["failure_mechanism"],
        "judge": sc["mechanism_reason"], "mechanism_score": sc["mechanism"], "evidence_score": sc["evidence_relevance"],
        "removed": [l for l in removed if l][:12],
        "unverified": "; ".join(d["uncertainty"].get("unverified", [])),
        "alternatives": d["uncertainty"].get("alternatives", []),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--team", default="Team members: to be filled in")
    ap.add_argument("--repo", default="Repository link: to be filled in")
    ap.add_argument("--live", default="", help="URL of the hosted live demo, shown from live.html")
    args = ap.parse_args()

    data = {"conditions": {k: condition(ROOT / d) for k, d in CONDITIONS.items()}}
    full, symptom = ROOT / "results", ROOT / "results_symptom_only"
    data["demo"] = demo_trace(load(full / "runs" / "tracelens" / f"{DEMO_CASE}.json"))
    data["demo_compare"] = {k: compare_entry(ROOT / d, DEMO_CASE) for k, d in CONDITIONS.items()}
    f = gold_summary(symptom, FAILURE_CASE)
    patch = (ROOT / "benchmark" / "cases" / FAILURE_CASE / "gold_patch.diff").read_text(encoding="utf-8")
    f["truth"] = (
        "The buggy code looks up an already-emitted format with the same format_id and overwrites it with the new one, "
        "so the audio Representation (id 318597) is merged into the later video format of the same id and disappears from "
        "the output. The fix removes that lookup and appends every Representation as its own format.")
    f["lesson"] = (
        "TraceLens localised the fault correctly and gathered observations that pointed at the real cause (the same "
        "format_id appearing on both a video and an audio Representation), but explained them with the wrong mechanism: "
        "it assumed the audio format was dropped by a guard or an exception instead of overwritten. Its own probe output "
        "contradicted that reading. The diagnosis was still reported, but with a low confidence score and an explicit "
        "statement that the discarding code path had not been observed, which is the behaviour we want when the agent "
        "cannot close the loop: a wrong answer that announces itself as unverified is safer than a confident one.")
    data["failure"] = f

    st_a, st_b = data["conditions"]["full"]["cost"]["tracelens"], data["conditions"]["symptom_only"]["cost"]["tracelens"]
    invalid = st_a["invalid_citations"] + st_b["invalid_citations"]
    grounded = f"{st_a['citations'] + st_b['citations'] - invalid} of {st_a['citations'] + st_b['citations']}"
    model = load(full / "runs" / "tracelens" / f"{DEMO_CASE}.json")
    html = TEMPLATE.read_text(encoding="utf-8")
    for key, val in {
        "__DATA__": json.dumps(data, ensure_ascii=False).replace("</", "<\\/"),
        "__TEAM__": args.team, "__DATE__": date.today().isoformat(), "__MODEL__": model["model"],
        "__JUDGE__": model.get("judge_model", "deepseek-v4-pro"), "__GROUNDED__": grounded, "__REPO__": args.repo,
    }.items():
        html = html.replace(key, val)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(html, encoding="utf-8")
    live_html = ""
    if not args.live and (OUT.parent / "live.html").exists():
        (OUT.parent / "live.html").unlink()  # the live page is published only when a hosted demo is given
    if args.live:
        page = ROOT / "scripts" / "live_template.html"
        live_html = page.read_text(encoding="utf-8").replace("__LIVE_URL__", args.live)
        (OUT.parent / "live.html").write_text(live_html, encoding="utf-8")
    print(f"wrote {OUT} ({OUT.stat().st_size // 1024} KB); citations {grounded}; invalid {invalid}"
          + (f"; live page {OUT.parent / 'live.html'}" if live_html else ""))


if __name__ == "__main__":
    main()
