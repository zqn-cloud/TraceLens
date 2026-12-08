"""Statistics for comparing workflows on the same set of cases.

All workflows are run on the same cases, so the comparisons are *paired*:
for every case we look at the difference between two workflows and summarise the
distribution of those differences.

Reported numbers
----------------
* mean and 95% bootstrap confidence interval per dimension and workflow
* paired difference TraceLens - baseline: mean difference, bootstrap CI, win/loss counts
  and a two-sided exact sign-test p-value
* ``core`` subtotal (location + mechanism + uncertainty, max 8): the dimensions a
  workflow can satisfy without an evidence store. Evidence relevance (max 3) is
  reported separately because the plain one-shot baseline has nothing to cite by
  construction.
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

DIMS = [("location", "Fault location", 3), ("mechanism", "Failure mechanism", 3), ("evidence", "Evidence relevance", 3), ("uncertainty", "Uncertainty", 2)]
ORDER = ["one_shot", "one_shot_retrieved", "tracelens"]
LABELS = {"one_shot": "One-shot (report)", "one_shot_retrieved": "One-shot (report + retrieval)", "tracelens": "TraceLens"}


def _rows(scores: list[dict]) -> dict[tuple[str, str], dict]:
    table = {}
    for s in scores:
        loc = s.get("location", {})
        table[(s["workflow"], s["case_id"])] = {
            "location": loc.get("score", 0) if isinstance(loc, dict) else 0,
            "mechanism": s.get("mechanism", 0), "evidence": s.get("evidence_relevance", 0),
            "uncertainty": s.get("uncertainty", 0), "total": s.get("total", 0),
        }
    return table


def _core(r: dict) -> int:
    return r["location"] + r["mechanism"] + r["uncertainty"]


def bootstrap_ci(values: list[float], n: int = 10000, seed: int = 0) -> tuple[float, float, float]:
    if not values:
        return 0.0, 0.0, 0.0
    rng = random.Random(seed)
    k = len(values)
    means = sorted(sum(rng.choices(values, k=k)) / k for _ in range(n))
    return sum(values) / k, means[int(0.025 * n)], means[int(0.975 * n) - 1]


def sign_test(wins: int, losses: int) -> float:
    """Two-sided exact sign test on the number of wins among decisive pairs."""
    n = wins + losses
    if n == 0:
        return 1.0
    k = min(wins, losses)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def paired(a: list[float], b: list[float]) -> dict:
    """Statistics of the per-case difference a - b."""
    diffs = [x - y for x, y in zip(a, b)]
    mean, lo, hi = bootstrap_ci(diffs)
    return {
        "n": len(diffs), "mean_diff": round(mean, 3), "ci95": [round(lo, 3), round(hi, 3)],
        "wins": sum(d > 0 for d in diffs), "losses": sum(d < 0 for d in diffs), "ties": sum(d == 0 for d in diffs),
        "sign_test_p": round(sign_test(sum(d > 0 for d in diffs), sum(d < 0 for d in diffs)), 4),
    }


def analyse(results_dir: Path) -> dict:
    scores = []
    for wf_dir in sorted((results_dir / "scores").glob("*")):
        for p in sorted(wf_dir.glob("*.json")):
            scores.append(json.loads(p.read_text(encoding="utf-8")))
    table = _rows(scores)
    cases = sorted({c for _, c in table})
    wfs = [w for w in ORDER if any((w, c) in table for c in cases)]
    out: dict = {"results_dir": str(results_dir), "n_cases": len(cases), "per_workflow": {}, "paired": {}, "losses": []}

    for w in wfs:
        rows = [table[(w, c)] for c in cases if (w, c) in table]
        entry: dict = {"n": len(rows)}
        for key, _, hi in DIMS + [("total", "Total", 11)]:
            vals = [float(r[key]) for r in rows]
            m, lo, hi_ = bootstrap_ci(vals)
            entry[key] = {"mean": round(m, 3), "ci95": [round(lo, 3), round(hi_, 3)], "max": hi}
        vals = [float(_core(r)) for r in rows]
        m, lo, hi_ = bootstrap_ci(vals)
        entry["core"] = {"mean": round(m, 3), "ci95": [round(lo, 3), round(hi_, 3)], "max": 8}
        out["per_workflow"][w] = entry

    if "tracelens" in wfs:
        for w in wfs:
            if w == "tracelens":
                continue
            for key, fn in [("total", lambda r: r["total"]), ("core", _core), ("location", lambda r: r["location"]), ("mechanism", lambda r: r["mechanism"]), ("evidence", lambda r: r["evidence"])]:
                common = [c for c in cases if ("tracelens", c) in table and (w, c) in table]
                out["paired"][f"tracelens_vs_{w}:{key}"] = paired([float(fn(table[("tracelens", c)])) for c in common], [float(fn(table[(w, c)])) for c in common])

    for s in scores:
        lost = []
        loc = s.get("location", {})
        if isinstance(loc, dict) and loc.get("score", 0) < 3:
            lost.append(f"location {loc['score']}/3: predicted {loc.get('candidate_file')}::{loc.get('candidate_function') or '?'}, reference {', '.join(loc.get('gold_files', []))}::{', '.join(loc.get('gold_functions', []) or '?')}")
        if s.get("mechanism", 3) < 3:
            lost.append(f"mechanism {s['mechanism']}/3: {s.get('mechanism_reason', '')}")
        if s.get("evidence_relevance", 3) < 3:
            lost.append(f"evidence {s['evidence_relevance']}/3: {s.get('evidence_reason', '')}")
        if s.get("uncertainty", 2) < 2:
            lost.append(f"uncertainty {s['uncertainty']}/2: {s.get('uncertainty_reason', '')}")
        if lost:
            out["losses"].append({"workflow": s["workflow"], "case_id": s["case_id"], "total": s.get("total"), "points_lost": lost})

    cost: dict = {}
    for wf_dir in sorted((results_dir / "runs").glob("*")):
        runs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(wf_dir.glob("*.json"))]
        runs = [r for r in runs if "error" not in r]
        if not runs:
            continue
        k = len(runs)
        cost[wf_dir.name] = {
            "n": k,
            "llm_calls": round(sum(r["usage"]["llm_calls"] for r in runs) / k, 2),
            "prompt_tokens": round(sum(r["usage"]["prompt_tokens"] for r in runs) / k),
            "completion_tokens": round(sum(r["usage"]["completion_tokens"] for r in runs) / k),
            "total_tokens": round(sum(r["usage"]["total_tokens"] for r in runs) / k),
            "tool_calls": round(sum(1 for r in runs for c in r.get("tool_calls", []) if c.get("tool") != "budget") / k, 2),
            "test_runs": round(sum(1 for r in runs for c in r.get("tool_calls", []) if c.get("tool") == "run_tests") / k, 2),
            "duration_s": round(sum(r.get("duration_s", 0) for r in runs) / k, 1),
            "citations": sum(r.get("audit", {}).get("total_citations", 0) for r in runs),
            "invalid_citations": len([x for r in runs for x in r.get("audit", {}).get("invalid_citations", [])]),
        }
    out["cost"] = cost
    (results_dir / "stats.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    return out


def to_markdown(st: dict) -> str:
    L = [f"### Per-workflow means (95% bootstrap CI), n = {st['n_cases']} cases", "",
         "| Workflow | Location /3 | Mechanism /3 | Evidence /3 | Uncertainty /2 | Core /8 | Total /11 |", "|---|---|---|---|---|---|---|"]

    def cell(e, k):
        c = e[k]
        return f"{c['mean']:.2f} [{c['ci95'][0]:.2f}, {c['ci95'][1]:.2f}]"
    for w, e in st["per_workflow"].items():
        L.append(f"| {LABELS.get(w, w)} | {cell(e, 'location')} | {cell(e, 'mechanism')} | {cell(e, 'evidence')} | {cell(e, 'uncertainty')} | {cell(e, 'core')} | {cell(e, 'total')} |")
    L += ["", "### Paired differences (TraceLens − baseline)", "",
          "| Comparison | Mean diff | 95% CI | Wins / losses / ties | Sign-test p |", "|---|---|---|---|---|"]
    for k, p in st["paired"].items():
        cmp_, dim = k.split(":")
        name = "TraceLens − " + LABELS.get(cmp_.split("vs_")[1], cmp_)
        L.append(f"| {name} · {dim} | {p['mean_diff']:+.2f} | [{p['ci95'][0]:+.2f}, {p['ci95'][1]:+.2f}] | {p['wins']} / {p['losses']} / {p['ties']} | {p['sign_test_p']:.4f} |")
    c = st["cost"]
    L += ["", "### Cost per case (mean)", "", "| Workflow | LLM calls | Tokens (in / out) | Tool calls | Test runs | Runtime s | Citations (invalid) |", "|---|---|---|---|---|---|---|"]
    for w, e in c.items():
        L.append(f"| {LABELS.get(w, w)} | {e['llm_calls']} | {e['total_tokens']:,} ({e['prompt_tokens']:,} / {e['completion_tokens']:,}) | {e['tool_calls']} | {e['test_runs']} | {e['duration_s']} | {e['citations']} ({e['invalid_citations']}) |")
    if st["losses"]:
        L += ["", "### Points lost", ""]
        for l in st["losses"]:
            for p in l["points_lost"]:
                L.append(f"- **{LABELS.get(l['workflow'], l['workflow'])} · {l['case_id']}** — {p}")
    return "\n".join(L) + "\n"
