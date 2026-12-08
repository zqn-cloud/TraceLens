"""Offline smoke test: drive every workflow with a scripted model (no API key needed).

    .venv/Scripts/python -m tests.test_offline
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from tracelens.agent.graph import run_tracelens  # noqa: E402
from tracelens.baselines import run_one_shot, run_one_shot_retrieved  # noqa: E402
from tracelens.benchmark import load_cases, run_tests  # noqa: E402
from tracelens.eval.rubric import gold_targets, parse_gold_patch, score_location  # noqa: E402
from tracelens.llm import LLM, Usage  # noqa: E402
from tracelens.tools.workspace import Workspace  # noqa: E402


class ScriptedLLM(LLM):
    """Returns a canned reply per node; the investigation loop inspects files, runs the tests, then stops."""

    def __init__(self):
        self.usage = Usage()
        self.model_name = "scripted"
        self.round = 0

    def json(self, node, system, user, retries=2):
        self.usage.records.append(__import__("tracelens.llm", fromlist=["UsageRecord"]).UsageRecord(node, "scripted", 100, 50, 0.0))
        if node == "analyze_issue":
            return {"symptoms": ["TypeError in tqdm.std"], "expected_behavior": "test passes", "implicated_symbols": ["std", "tqdm"], "suspected_areas": ["tqdm"], "repro_command": "pytest"}
        if node == "generate_hypotheses":
            return {"hypotheses": [
                {"id": "H1", "statement": "h1", "fault_location": {"file": "tqdm/std.py", "function": "format_meter"}, "mechanism": "m", "confidence": 0.6, "check": "inspect"},
                {"id": "H2", "statement": "h2", "fault_location": {"file": "tqdm/__init__.py", "function": "tqdm"}, "mechanism": "m", "confidence": 0.3, "check": "inspect"},
            ]}
        if node == "plan_investigation":
            if self.round == 0:
                return {"actions": [{"tool": "run_tests", "args": {}, "hypothesis_id": "H1", "rationale": "reproduce", "prediction": "fails"}]}
            if self.round == 1:
                return {"actions": [{"tool": "inspect_file", "args": {"path": "tqdm/std.py", "start_line": 400, "end_line": 440}, "hypothesis_id": "H1", "rationale": "look", "prediction": "int used as str"},
                                    {"tool": "run_python", "args": {"code": "print(1+1)"}, "hypothesis_id": "H2", "rationale": "probe", "prediction": "2"}]}
            return {"actions": []}
        if node == "evaluate_hypotheses":
            self.round += 1
            done = self.round >= 2
            return {"hypotheses": [{"id": "H1", "status": "supported", "evidence_for": ["E1", "E99"], "evidence_against": [], "reasoning": "r"},
                                   {"id": "H2", "status": "contradicted", "evidence_for": [], "evidence_against": ["E2"], "reasoning": "r"}],
                    "new_hypotheses": [], "done": done, "next_step": ""}
        if node == "write_report":
            return {"fault_location": {"file": "tqdm/std.py", "function": "format_meter", "line_range": "420-425"},
                    "failure_mechanism": "mech", "evidence": [{"evidence_id": "E1", "claim": "c"}, {"evidence_id": "E42", "claim": "bogus"}],
                    "uncertainty": {"summary": "s", "alternatives": ["a"], "unverified": ["u"]}, "confidence": 0.7}
        return {}


def main():
    case = load_cases(["tqdm-1"])[0]
    ws = Workspace(case)
    report = (case.dir / "bug_report.md").read_text(encoding="utf-8")
    print("tests:", [r.passed for r in run_tests(case)])
    print("list_files:", len(ws.list_files().output.splitlines()), "files")
    r = ws.search_code(r"def format_meter", "*.py")
    print("search:", r.output.splitlines()[0][:80])
    r = ws.find_symbol("format_meter")
    print("symbol:", r.output.splitlines()[0][:80])

    res = run_tracelens(ws, report, llm=ScriptedLLM())
    print("tracelens: stop=", res.stop_reason, "| tool_calls=", len(res.tool_calls), "| evidence=", len(res.evidence))
    print("  audit=", res.audit)
    print("  hypotheses=", [(h["id"], h["status"], h["evidence_for"], h["evidence_against"]) for h in res.hypotheses])
    assert res.audit["invalid_citations"] == [] or res.audit["dropped"], res.audit
    assert res.evidence, "no evidence collected"
    assert res.tool_calls[0]["tool"] == "run_tests"

    b1 = run_one_shot(ws, report, llm=ScriptedLLM())
    b2 = run_one_shot_retrieved(ws, report, llm=ScriptedLLM())
    print("baselines:", b1.diagnosis["fault_location"], b2.audit["groundedness"], len(b2.evidence))

    gold = gold_targets(parse_gold_patch((case.dir / "gold_patch.diff").read_text(encoding="utf-8")))
    loc = score_location(res.diagnosis, gold)
    print("gold:", gold["files"], gold["functions"], "| location score:", loc["score"])
    from tracelens.reports import prepare, symptom_only
    s = symptom_only(report)
    assert "File \"" not in s and "Traceback (most" not in s, "stack frames left in symptom-only report"
    assert prepare(report, "full") == report and s != report
    print("symptom-only report:", len(report.splitlines()), "->", len(s.splitlines()), "lines")

    import random
    from tracelens.eval.stats import bootstrap_ci, paired, sign_test
    lo, hi = bootstrap_ci([1.0] * 14)[1:]
    assert lo == hi == 1.0
    pr = paired([3, 2, 1], [1, 2, 3])
    assert pr["wins"] == pr["losses"] == pr["ties"] == 1 and sign_test(5, 0) == 0.0625 and sign_test(14, 0) < 0.004
    print("statistics helpers: ok")
    print("OK")


if __name__ == "__main__":
    main()
