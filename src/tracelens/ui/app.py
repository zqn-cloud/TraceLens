"""Streamlit viewer for TraceLens investigations.

    tracelens ui        (or: streamlit run src/tracelens/ui/app.py)

Shows the complete investigation trace of a run: timeline, hypothesis evolution,
evidence items, tool calls, the final diagnostic report, and a side-by-side comparison
of the three workflows. A case can also be investigated live from the browser.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import streamlit as st

from tracelens.agent.graph import Limits
from tracelens.benchmark import ROOT, load_cases
from tracelens.eval import runner
from tracelens.llm import describe_model

st.set_page_config(page_title="TraceLens", page_icon="🔍", layout="wide")
CONDITIONS = {"full": ROOT / "results", "symptom_only": ROOT / "results_symptom_only"}
CONDITION_LABEL = {"full": "Report with stack trace", "symptom_only": "Symptom-only report (no stack trace)"}
WORKFLOWS = ["tracelens", "one_shot_retrieved", "one_shot"]
LABEL = {"tracelens": "TraceLens (agentic)", "one_shot_retrieved": "One-shot + retrieval", "one_shot": "One-shot (report)"}
STATUS_COLOR = {"supported": "#1a7f37", "contradicted": "#b42318", "revised": "#b54708", "untested": "#57606a"}


@st.cache_data
def load_runs(results_dir: str) -> dict:
    runs = {}
    for wf in WORKFLOWS:
        for p in (Path(results_dir) / "runs" / wf).glob("*.json"):
            runs[(wf, p.stem)] = json.loads(p.read_text(encoding="utf-8"))
    return runs


@st.cache_data
def load_scores(results_dir: str) -> dict:
    scores = {}
    for wf in WORKFLOWS:
        for p in (Path(results_dir) / "scores" / wf).glob("*.json"):
            scores[(wf, p.stem)] = json.loads(p.read_text(encoding="utf-8"))
    return scores


def sidebar() -> tuple[str, str, str]:
    st.sidebar.title("🔍 TraceLens")
    st.sidebar.caption("Evidence-grounded root cause analysis")
    cases = {c.case_id: c for c in load_cases()}
    cond = st.sidebar.radio("Report condition", list(CONDITIONS), format_func=lambda c: CONDITION_LABEL[c])
    results_dir = str(CONDITIONS[cond])
    case_id = st.sidebar.selectbox("Case", sorted(cases))
    runs = load_runs(results_dir)
    available = [wf for wf in WORKFLOWS if (wf, case_id) in runs]
    default = "tracelens" if "tracelens" in available else (available[0] if available else "tracelens")
    wf = st.sidebar.radio("Workflow", WORKFLOWS, index=WORKFLOWS.index(default), format_func=lambda w: f"{LABEL[w]} {'✓' if (w, case_id) in runs else ''}")
    st.sidebar.markdown("---")
    st.sidebar.markdown("**Investigate live**")
    max_rounds = st.sidebar.slider("Max rounds", 1, 8, 6)
    if st.sidebar.button("Run TraceLens on this case", type="primary", disabled=wf != "tracelens"):
        with st.spinner("Investigating…"):
            data = runner.run_case(cases[case_id], "tracelens", limits=Limits(max_rounds=max_rounds), report_mode=cond, out_dir=CONDITIONS[cond] / "runs" / "tracelens")
            load_runs.clear()
            runner.score_case(cases[case_id], "tracelens") if cond == "full" else _score_in(CONDITIONS[cond], cases[case_id])
            load_scores.clear()
        if "error" in data:
            st.sidebar.error(data["error"])
        else:
            st.rerun()
    st.sidebar.markdown("---")
    st.sidebar.json(describe_model())
    return wf, case_id, cond


def _score_in(results_dir: Path, case) -> None:
    """Score the latest TraceLens run of ``case`` inside another report condition."""
    previous = runner.RESULTS
    try:
        runner.set_results_dir(results_dir)
        runner.score_case(case, "tracelens")
    finally:
        runner.set_results_dir(previous)


def render_steps(run: dict) -> None:
    steps = run.get("steps", [])
    if not steps:
        st.info("No trace recorded.")
        return
    for s in steps:
        with st.container(border=True):
            st.markdown(f"**{s['node']}**  \n{s['summary']}")
    st.caption(f"{len(steps)} steps · {run.get('duration_s', 0)} s · stop: {run.get('stop_reason', '')}")


def render_hypotheses(run: dict) -> None:
    log = run.get("hypothesis_log", [])
    if not log:
        st.info("This workflow does not maintain hypotheses (single model call).")
        return
    for snap in log:
        st.subheader(f"Round {snap['round']}")
        for h in snap["hypotheses"]:
            loc = h.get("fault_location") or {}
            status = h.get("status", "untested")
            color = STATUS_COLOR.get(status, "#57606a")
            st.markdown(
                f"<div style='border-left:5px solid {color};padding:6px 12px;margin-bottom:6px'>"
                f"<b>{h['id']}</b> <span style='color:{color}'>{status}</span> — "
                f"<code>{loc.get('file', '?')}:{loc.get('function', '?')}</code><br>"
                f"{h.get('revised_statement') or h.get('statement', '')}<br>"
                f"<small>for: {', '.join(h.get('evidence_for', [])) or '—'} · against: {', '.join(h.get('evidence_against', [])) or '—'}"
                f"{' · ' + h['reasoning'] if h.get('reasoning') else ''}</small></div>",
                unsafe_allow_html=True,
            )
        if snap.get("next_step"):
            st.caption(f"next: {snap['next_step']}")


def render_evidence(run: dict) -> None:
    items = run.get("evidence", [])
    if not items:
        st.info("No evidence items.")
        return
    df = pd.DataFrame([{"id": e["id"], "kind": e["kind"], "description": e["description"], "ref": e.get("ref", ""), "chars": len(e["content"])} for e in items])
    st.dataframe(df, width="stretch", hide_index=True)
    for e in items:
        with st.expander(f"[{e['id']}] {e['kind']} — {e['description']}"):
            st.code(e["content"][:4000], language="text")


def render_tools(run: dict) -> None:
    calls = run.get("tool_calls", [])
    if not calls:
        st.info("No tool calls.")
        return
    df = pd.DataFrame([{
        "round": c.get("round"), "tool": c.get("tool"), "args": json.dumps(c.get("args")), "ok": c.get("ok"),
        "s": c.get("duration_s"), "hypothesis": c.get("hypothesis_id"), "prediction": c.get("prediction"),
    } for c in calls])
    st.dataframe(df, width="stretch", hide_index=True)
    for c in calls:
        with st.expander(f"R{c.get('round')} {c['tool']}({json.dumps(c.get('args'))[:80]}) → {'ok' if c.get('ok') else 'failed'}"):
            st.write(f"**Why:** {c.get('rationale') or '—'}  \n**Prediction:** {c.get('prediction') or '—'}")
            st.code(c.get("output", "")[:4000], language="text")


def render_report(run: dict, score: dict | None) -> None:
    if "error" in run:
        st.error(f"Run failed: {run['error']}")
        return
    d = run["diagnosis"]
    loc = d["fault_location"]
    c1, c2, c3 = st.columns(3)
    c1.metric("Fault file", loc.get("file") or "?")
    c2.metric("Function", loc.get("function") or "?")
    c3.metric("Lines / confidence", f"{loc.get('line_range', '?')} / {d.get('confidence', 0):.2f}")
    st.markdown("**Failure mechanism**")
    st.write(d["failure_mechanism"])
    st.markdown("**Cited evidence**")
    items = {e["id"]: e for e in run.get("evidence", [])}
    for c in d.get("evidence", []):
        eid = c["evidence_id"]
        if eid in items:
            st.markdown(f"- `{eid}` {items[eid]['description']}  \n  ↳ {c['claim']}")
        else:
            st.markdown(f"- `{eid}` (cited from the report)  \n  ↳ {c['claim']}")
    audit = run.get("audit", {})
    if audit:
        st.caption(f"groundedness {audit.get('groundedness', 0):.0%} · {audit.get('valid_citations', 0)}/{audit.get('total_citations', 0)} citations resolve to collected evidence · {audit.get('attempts', 1)} report attempt(s)")
    st.markdown("**Uncertainty**")
    u = d.get("uncertainty", {})
    st.write(u.get("summary", ""))
    if u.get("alternatives"):
        st.markdown("Alternatives still plausible: " + "; ".join(u["alternatives"]))
    if u.get("unverified"):
        st.markdown("Not verified: " + "; ".join(u["unverified"]))
    if score:
        st.markdown("---")
        st.markdown(f"**Rubric** — location {score['location']['score']}/3 · mechanism {score['mechanism']}/3 · evidence {score['evidence_relevance']}/3 · uncertainty {score['uncertainty']}/2 · total {score['total']}/11")


def render_compare(case_id: str, results_dir: str) -> None:
    runs, scores = load_runs(results_dir), load_scores(results_dir)
    cols = st.columns(len(WORKFLOWS))
    for col, wf in zip(cols, WORKFLOWS):
        run, sc = runs.get((wf, case_id)), scores.get((wf, case_id))
        col.subheader(LABEL[wf])
        if not run:
            col.info("not run")
            continue
        if "error" in run:
            col.error(run["error"])
            continue
        d = run["diagnosis"]
        col.write(f"**{d['fault_location'].get('file')}** :: `{d['fault_location'].get('function') or '?'}`")
        col.caption(d["failure_mechanism"][:300] + ("…" if len(d["failure_mechanism"]) > 300 else ""))
        u = run.get("usage", {})
        col.write(f"LLM calls: {u.get('llm_calls')} · tokens: {u.get('total_tokens'):,} · tools: {len(run.get('tool_calls', []))}")
        if sc:
            col.success(f"total {sc['total']}/11 (loc {sc['location']['score']}, mech {sc['mechanism']}, ev {sc['evidence_relevance']}, unc {sc['uncertainty']})")
    st.markdown("---")
    st.markdown("**Bug report (failure report)**")
    any_run = next((runs[(w, case_id)] for w in WORKFLOWS if (w, case_id) in runs), {})
    st.code(any_run.get("bug_report") or (Path(ROOT / "benchmark" / "cases" / case_id) / "bug_report.md").read_text(encoding="utf-8"), language="markdown")


def main() -> None:
    wf, case_id, cond = sidebar()
    st.title(f"{LABEL[wf]} — {case_id}")
    st.caption(CONDITION_LABEL[cond])
    results_dir = str(CONDITIONS[cond])
    runs, scores = load_runs(results_dir), load_scores(results_dir)
    run = runs.get((wf, case_id))
    tabs = st.tabs(["Timeline", "Hypotheses", "Evidence", "Tool calls", "Report", "Compare workflows"])
    with tabs[5]:
        render_compare(case_id, results_dir)
    if not run:
        for t in tabs[:5]:
            with t:
                st.info("No recorded run for this case/workflow. Use 'Run TraceLens on this case' in the sidebar or `tracelens eval`.")
        return
    with tabs[0]:
        render_steps(run)
    with tabs[1]:
        render_hypotheses(run)
    with tabs[2]:
        render_evidence(run)
    with tabs[3]:
        render_tools(run)
    with tabs[4]:
        render_report(run, scores.get((wf, case_id)))


if __name__ == "__main__":
    main()
