"""Experiment runner: run every workflow on every case, score, summarise.

    results/runs/<workflow>/<case_id>.json     full trace of one investigation
    results/scores/<workflow>/<case_id>.json   rubric scores for that run
    results/summary.csv / summary.md / figures/
"""
from __future__ import annotations

import json
import os
import subprocess
import time
from datetime import datetime
from pathlib import Path

from ..agent.graph import Limits, run_tracelens
from ..baselines import run_one_shot, run_one_shot_retrieved
from ..benchmark import REPOS_DIR, Case, load_cases
from ..llm import LLM, Usage, describe_model, setting
from ..reports import prepare
from ..tools.workspace import Workspace
from .rubric import gold_targets, judge_run, parse_gold_patch, score_location

ROOT = Path(__file__).resolve().parents[3]
RESULTS = ROOT / "results"
REPORT_MODES = {"full": "Failure report with stack trace", "symptom_only": "Symptom-only report (no stack trace)"}


def set_results_dir(path: Path | str) -> None:
    """Direct runs/scores/figures of the current experiment elsewhere (used for other report conditions)."""
    global RESULTS
    RESULTS = Path(path)
WORKFLOWS = {
    "one_shot": run_one_shot,
    "one_shot_retrieved": run_one_shot_retrieved,
    "tracelens": run_tracelens,
}
LABELS = {
    "one_shot": "One-shot LLM (report)",
    "one_shot_retrieved": "One-shot LLM (report + retrieval)",
    "tracelens": "TraceLens (agentic)",
}


def commit_message(case: Case) -> str:
    repo = REPOS_DIR / case.project
    try:
        out = subprocess.run(["git", "-C", str(repo), "log", "-1", "--format=%B", case.fixed_commit],
                             capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
        return out.stdout.strip()
    except Exception:
        return ""


def load_report(case: Case, mode: str = "full") -> str:
    return prepare((case.dir / "bug_report.md").read_text(encoding="utf-8"), mode)


def run_case(case: Case, workflow: str, out_dir: Path | None = None, llm: LLM | None = None, limits: Limits | None = None, retries: int = 1,
              report_mode: str = "full") -> dict:
    out_dir = out_dir or RESULTS / "runs" / workflow
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{case.case_id}.json"
    ws = Workspace(case)
    report = load_report(case, report_mode)
    last: Exception | None = None
    for attempt in range(retries + 1):
        usage = Usage()
        llm_i = llm or LLM(usage=usage)
        try:
            if workflow == "tracelens":
                res = run_tracelens(ws, report, llm=llm_i, limits=limits)
            else:
                res = WORKFLOWS[workflow](ws, report, llm=llm_i)
            data = res.to_dict()
            data.update({
                "model": llm_i.model_name, "judge_model": setting("JUDGE_MODEL"), "timestamp": datetime.now().isoformat(timespec="seconds"),
                "bug_report": report, "attempts": attempt + 1, "report_mode": report_mode,
            })
            out.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
            return data
        except Exception as e:  # noqa: BLE001 - record and retry once
            last = e
            time.sleep(3)
    data = {"case_id": case.case_id, "workflow": workflow, "error": f"{type(last).__name__}: {last}", "timestamp": datetime.now().isoformat(timespec="seconds")}
    out.write_text(json.dumps(data, indent=1), encoding="utf-8")
    return data


def score_case(case: Case, workflow: str, judge: LLM | None = None) -> dict | None:
    run_path = RESULTS / "runs" / workflow / f"{case.case_id}.json"
    if not run_path.exists():
        return None
    run = json.loads(run_path.read_text(encoding="utf-8"))
    if "error" in run or not run.get("diagnosis"):
        return {"case_id": case.case_id, "workflow": workflow, "error": run.get("error", "no diagnosis"), "location": {"score": 0}, "mechanism": 0, "evidence_relevance": 0, "uncertainty": 0, "total": 0, "max_total": 11, "groundedness": 0.0, "total_citations": 0}
    judge = judge or LLM(model=setting("JUDGE_MODEL"))
    gold = gold_targets(parse_gold_patch((case.dir / "gold_patch.diff").read_text(encoding="utf-8")))
    loc = score_location(run["diagnosis"], gold)
    # The judge sees exactly the report the workflow saw (stored with the run).
    judged = judge_run(run, run.get("bug_report") or load_report(case), (case.dir / "gold_patch.diff").read_text(encoding="utf-8"), commit_message(case), judge)
    audit = run.get("audit") or {}
    total = loc["score"] + judged["mechanism"] + judged["evidence_relevance"] + judged["uncertainty"]
    score = {
        "case_id": case.case_id, "workflow": workflow, "report_mode": run.get("report_mode", "full"), "location": loc, **judged,
        "groundedness": audit.get("groundedness", 0.0), "total_citations": audit.get("total_citations", 0),
        "invalid_citations": audit.get("invalid_citations", []), "total": total, "max_total": 11,
        "stop_reason": run.get("stop_reason"), "rounds": len(run.get("hypothesis_log", [])),
        "llm_calls": run["usage"]["llm_calls"], "total_tokens": run["usage"]["total_tokens"],
        "prompt_tokens": run["usage"]["prompt_tokens"], "completion_tokens": run["usage"]["completion_tokens"],
        "tool_calls": len([c for c in run.get("tool_calls", []) if c.get("tool") != "budget"]),
        "test_runs": len([c for c in run.get("tool_calls", []) if c.get("tool") == "run_tests"]),
        "duration_s": run.get("duration_s"),
    }
    out_dir = RESULTS / "scores" / workflow
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"{case.case_id}.json").write_text(json.dumps(score, indent=1, ensure_ascii=False), encoding="utf-8")
    return score


def load_scores() -> list[dict]:
    scores = []
    for wf_dir in sorted((RESULTS / "scores").glob("*")) if (RESULTS / "scores").exists() else []:
        for p in sorted(wf_dir.glob("*.json")):
            scores.append(json.loads(p.read_text(encoding="utf-8")))
    return scores


def summarise(scores: list[dict], out_md: Path | None = None) -> "tuple[list[dict], str]":
    import pandas as pd

    rows = []
    for s in scores:
        rows.append({
            "case_id": s["case_id"], "workflow": s["workflow"],
            "location": s.get("location", {}).get("score", 0) if isinstance(s.get("location"), dict) else 0,
            "mechanism": s.get("mechanism", 0), "evidence": s.get("evidence_relevance", 0), "uncertainty": s.get("uncertainty", 0),
            "total": s.get("total", 0), "groundedness": s.get("groundedness", 0.0),
            "llm_calls": s.get("llm_calls", 0), "total_tokens": s.get("total_tokens", 0), "tool_calls": s.get("tool_calls", 0),
            "test_runs": s.get("test_runs", 0), "duration_s": s.get("duration_s", 0.0), "rounds": s.get("rounds", 0),
        })
    df = pd.DataFrame(rows)
    agg = df.groupby("workflow").agg(
        n=("case_id", "count"), location=("location", "mean"), mechanism=("mechanism", "mean"),
        evidence=("evidence", "mean"), uncertainty=("uncertainty", "mean"), total=("total", "mean"),
        groundedness=("groundedness", "mean"), llm_calls=("llm_calls", "mean"), total_tokens=("total_tokens", "mean"),
        tool_calls=("tool_calls", "mean"), test_runs=("test_runs", "mean"), duration_s=("duration_s", "mean"), rounds=("rounds", "mean"),
    ).reset_index()
    order = ["one_shot", "one_shot_retrieved", "tracelens"]
    agg["__o"] = agg["workflow"].map({w: i for i, w in enumerate(order)})
    agg = agg.sort_values("__o").drop(columns="__o")
    agg.to_csv(RESULTS / "summary.csv", index=False)
    df.to_csv(RESULTS / "per_case.csv", index=False)

    def f(x, d=2):
        return f"{x:.{d}f}" if isinstance(x, float) else str(x)

    lines = ["| Workflow | n | Location /3 | Mechanism /3 | Evidence /3 | Uncertainty /2 | Total /11 | Grounded | LLM calls | Tokens | Tool calls | Runtime s |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for _, r in agg.iterrows():
        lines.append(f"| {LABELS.get(r.workflow, r.workflow)} | {int(r.n)} | {f(r.location)} | {f(r.mechanism)} | {f(r.evidence)} | {f(r.uncertainty)} | {f(r.total)} | {f(r.groundedness)} | {f(r.llm_calls, 1)} | {int(r.total_tokens):,} | {f(r.tool_calls, 1)} | {f(r.duration_s, 0)} |")
    md = "\n".join(lines)
    if out_md:
        out_md.write_text(md, encoding="utf-8")
    return agg.to_dict("records"), md


def make_figures(agg: list[dict]) -> list[Path]:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    fig_dir = RESULTS / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)
    labels = [LABELS[a["workflow"]] for a in agg]
    colors = ["#9aa5b1", "#5b8def", "#e8552d"]
    dims = [("location", "Fault location", 3), ("mechanism", "Failure mechanism", 3), ("evidence", "Evidence relevance", 3), ("uncertainty", "Uncertainty communication", 2)]
    fig, axes = plt.subplots(1, 4, figsize=(13, 3.2))
    for ax, (k, title, hi) in zip(axes, dims):
        vals = [a[k] for a in agg]
        ax.bar(range(len(agg)), vals, color=colors)
        ax.set_xticks(range(len(agg)))
        ax.set_xticklabels(["One-shot\n(report)", "One-shot\n(+ retrieval)", "TraceLens"], fontsize=8)
        ax.set_ylim(0, hi + 0.3)
        ax.set_title(title, fontsize=10)
        for i, v in enumerate(vals):
            ax.text(i, v + 0.05, f"{v:.2f}", ha="center", fontsize=8)
        ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    p1 = fig_dir / "rubric_dimensions.png"
    fig.savefig(p1, dpi=160)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(6, 3.6))
    for a, lab, c in zip(agg, labels, colors):
        ax.scatter(a["total_tokens"], a["total"], s=120, color=c, label=lab)
        ax.annotate(lab.split(" (")[0], (a["total_tokens"], a["total"]), textcoords="offset points", xytext=(8, 4), fontsize=8)
    ax.set_xlabel("Mean tokens per case")
    ax.set_ylabel("Mean rubric total (/11)")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    p2 = fig_dir / "quality_vs_cost.png"
    fig.savefig(p2, dpi=160)
    plt.close(fig)
    return [p1, p2]
