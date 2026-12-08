"""Baseline workflows.

Both baselines make exactly one model call after any deterministic pre-processing, use
the same model, the same failure report, and emit the same :class:`Diagnosis` schema as
TraceLens.

* ``one_shot``: the model sees the failure report only.
* ``one_shot_retrieved``: the model sees the failure report plus the identical initial
  evidence set that TraceLens retrieves before its first reasoning step.
"""
from __future__ import annotations

import time

from ..agent.graph import RunResult
from ..agent.retrieval import EvidenceStore, initial_retrieval
from ..llm import LLM
from ..schema import Diagnosis
from ..tools.workspace import Workspace
from ..agent import prompts as P


def _finish(case_id: str, workflow: str, raw: dict, store: EvidenceStore | None, llm: LLM, t0: float, steps: list[dict]) -> RunResult:
    diag = Diagnosis.from_llm(raw)
    ids = {e.id for e in store.items} if store else set()
    cited = [str(c.evidence_id) for c in diag.evidence]
    # Grounding: for the retrieval baseline an id must exist in the evidence set; for the
    # report-only baseline a citation must point at a part of the report ("report:*").
    if store is not None:
        valid = [c for c in cited if c in ids]
    else:
        valid = [c for c in cited if c.startswith("report:")]
    audit = {
        "total_citations": len(cited), "valid_citations": len(valid),
        "invalid_citations": [c for c in cited if c not in valid],
        "groundedness": round(len(valid) / len(cited), 3) if cited else 0.0,
        "attempts": 1,
    }
    return RunResult(
        case_id=case_id, workflow=workflow, diagnosis=diag.model_dump(),
        evidence=store.to_dict() if store else [], hypotheses=[], hypothesis_log=[],
        tool_calls=[], audit=audit, usage=llm.usage.to_dict(), limits={"max_rounds": 1, "max_tool_calls": 0},
        stop_reason="single model call", duration_s=round(time.time() - t0, 1), steps=steps,
    )


def run_one_shot(workspace: Workspace, bug_report: str, llm: LLM | None = None) -> RunResult:
    llm = llm or LLM()
    t0 = time.time()
    raw = llm.json("write_report", P.REPORT_SYSTEM_BASELINE, P.REPORT_USER_ONESHOT.format(bug_report=bug_report))
    return _finish(workspace.case.case_id, "one_shot", raw, None, llm, t0, [{"node": "write_report", "t": 0.0, "summary": "one model call on the failure report"}])


def run_one_shot_retrieved(workspace: Workspace, bug_report: str, llm: LLM | None = None) -> RunResult:
    llm = llm or LLM()
    t0 = time.time()
    store = initial_retrieval(workspace, bug_report, implicated_symbols=None)
    raw = llm.json("write_report", P.REPORT_SYSTEM_BASELINE, P.REPORT_USER_RETRIEVED.format(bug_report=bug_report, evidence=store.render()))
    steps = [{"node": "retrieve_evidence", "t": 0.0, "summary": f"{len(store.items)} evidence items retrieved"},
             {"node": "write_report", "t": round(time.time() - t0, 2), "summary": "one model call on report + evidence"}]
    return _finish(workspace.case.case_id, "one_shot_retrieved", raw, store, llm, t0, steps)
