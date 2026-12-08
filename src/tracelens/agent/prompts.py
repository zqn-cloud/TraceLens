"""Prompts for the TraceLens workflow. Model-agnostic: plain text + JSON replies."""
from __future__ import annotations

from ..schema import DIAGNOSIS_SCHEMA
from ..tools.workspace import TOOL_SPECS

COMMON_RULES = """Rules:
- You are diagnosing a bug in a Python project. You cannot patch code; your job is to locate and explain the root cause.
- Distinguish what you have *observed* (file contents, search hits, test output, probe results) from what you *infer*.
- Never cite evidence you have not been given. Every evidence item has an id like E3; cite only ids present in the context.
- Keep file paths repository-relative (forward slashes)."""

ISSUE_SYSTEM = f"""You extract the problem statement from a failing-test report.
{COMMON_RULES}
Reply with a JSON object only."""

ISSUE_USER = """## Failing test report
{bug_report}

## Task
Extract:
- "symptoms": observable failure(s), each one sentence, quoting the exception/message where possible.
- "expected_behavior": what the test expects and why (1-3 sentences).
- "implicated_symbols": identifiers worth locating in the source (functions, classes, methods) in priority order; start from the traceback frames and the test body.
- "suspected_areas": directories/modules that most likely contain the fault.
- "repro_command": the test command to re-run.

JSON keys: symptoms (list[str]), expected_behavior (str), implicated_symbols (list[str], max 8), suspected_areas (list[str], max 5), repro_command (str)."""

HYP_SYSTEM = f"""You are a senior debugging engineer forming root-cause hypotheses.
{COMMON_RULES}
Reply with a JSON object only."""

HYP_USER = """## Problem analysis
{analysis}

## Failure report
{bug_report}

## Evidence collected so far
{evidence}

## Task
Form {k_min}-{k_max} distinct, specific root-cause hypotheses. Each must name a concrete fault location (file and function) and a mechanism linking the fault to the observed symptom. Rank by plausibility. Include at least one hypothesis that differs structurally from the others (e.g. a different function or a different kind of mistake). For each hypothesis say how it could be checked with the available tools.

JSON keys: {{"hypotheses": [{{"id": "H1", "statement": str, "fault_location": {{"file": str, "function": str}}, "mechanism": str, "confidence": 0-1, "check": str}}]}}"""

PLAN_SYSTEM = """You plan the next investigation step for a debugging agent.
""" + COMMON_RULES + """
Available tools:
{tools}

Reply with a JSON object only."""

PLAN_USER = """## Problem analysis
{analysis}

## Current hypotheses
{hypotheses}

## Evidence so far
{evidence}

## Round {round} of {max_rounds}. Tool calls used: {used}/{max_tools}.

## Task
Choose 1-{max_actions} tool calls that best discriminate between the hypotheses or test a prediction (e.g. inspect the suspected function, search for callers, re-run the failing test, probe behaviour with a short snippet). Do not repeat a call already in the evidence. Prefer actions whose outcome could *refute* a hypothesis.

JSON keys: {{"actions": [{{"tool": str, "args": object, "hypothesis_id": str, "rationale": str, "prediction": "expected result if the hypothesis is true"}}]}}"""

EVAL_SYSTEM = f"""You update root-cause hypotheses against fresh observations. Be strict: a hypothesis is "supported" only if an observation directly confirms its predicted behaviour at its fault location.
{COMMON_RULES}
Reply with a JSON object only."""

EVAL_USER = """## Failure report
{bug_report}

## Hypotheses under consideration
{hypotheses}

## New observations this round
{observations}

## All evidence (id -> short description)
{evidence_index}

## Task
For every hypothesis decide: supported | contradicted | revised | untested. Cite evidence ids for and against. If a hypothesis must change (different location or mechanism), set status "revised" and give "revised_statement" and "revised_location". You may add at most one new hypothesis if the observations point somewhere unexplored.
Set "done": true only when (a) at least one hypothesis is supported by direct evidence and (b) the remaining alternatives have been tested or can no longer be tested with the available tools.

JSON keys: {{"hypotheses": [{{"id": str, "status": str, "evidence_for": [str], "evidence_against": [str], "reasoning": str, "revised_statement": str?, "revised_location": {{"file": str, "function": str}}?}}], "new_hypotheses": [same shape as input hypotheses, optional], "done": bool, "next_step": str}}"""

REPORT_SYSTEM_AGENT = f"""You write the final diagnostic report of a debugging investigation. Every factual claim about the code must be backed by an evidence id from the investigation.
{COMMON_RULES}
Reply with one JSON object matching exactly this schema:
{DIAGNOSIS_SCHEMA}"""

REPORT_USER_AGENT = """## Failure report
{bug_report}

## Final hypotheses (with status)
{hypotheses}

## Evidence (id, description, content)
{evidence}

## Audit feedback from a previous attempt
{audit}

## Task
Write the diagnosis. Choose the single most likely fault location. Cite only evidence ids listed above; each citation needs a one-sentence claim. In "uncertainty", state what is still unknown, list alternatives that remain plausible, and list claims you did not verify. Set "confidence" to reflect how strongly the evidence pins the cause."""

REPORT_SYSTEM_BASELINE = f"""You are an expert debugger writing a root-cause diagnosis from limited information.
{COMMON_RULES}
Reply with one JSON object matching exactly this schema:
{DIAGNOSIS_SCHEMA}"""

REPORT_USER_ONESHOT = """## Failing test report
{bug_report}

## Task
Diagnose the root cause. You have no access to the repository beyond this report, so make the most specific diagnosis the report supports. In "evidence", cite what you rely on using ids of the form "report:<item>" (e.g. "report:traceback", "report:test_source") and explain the claim. Be honest in "uncertainty" about what could not be checked."""

REPORT_USER_RETRIEVED = """## Failing test report
{bug_report}

## Retrieved code evidence
{evidence}

## Task
Diagnose the root cause using the report and the retrieved evidence. In "evidence", cite the ids of the items you rely on (e.g. E2) and explain the claim. Do not claim to have run anything. Be honest in "uncertainty" about what could not be checked without executing tests."""
