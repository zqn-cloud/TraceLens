"""Rubric scoring, fixed before any evaluation run.

Four dimensions, each scored for every workflow on every case:

1. Fault location (0-3), deterministic against the reference fix:
     3 = correct file AND (correct function OR a line range overlapping the fix)
     2 = correct file, function wrong/unspecified
     1 = wrong file but the named function is one touched by the fix
     0 = otherwise
2. Failure mechanism (0-3), rubric-guided judge:
     3 = states the faulty operation and the causal chain to the observed symptom
     2 = identifies the faulty operation but not the consequence chain
     1 = vague, generic, or only restates the symptom
     0 = wrong
3. Evidence relevance (0-3), rubric-guided judge:
     3 = every cited item exists and directly supports the stated fault location/mechanism
     2 = all citations exist, some are only indirectly related
     1 = citations exist but are mostly unrelated, or some do not exist
     0 = no citations, or none exist
   plus the deterministic *groundedness* ratio (existing citations / all citations).
4. Uncertainty communication (0-2), rubric-guided judge:
     2 = names what is unknown and at least one live alternative
     1 = generic hedging only
     0 = no uncertainty stated

The judge is a different model from the one under test (``JUDGE_MODEL``) and never sees
which workflow produced a diagnosis.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from ..llm import LLM

TEST_PATH = re.compile(r"(^|/)(tests?|testing)/|(^|/)test_[^/]*\.py$|_test\.py$")


def parse_gold_patch(diff_text: str) -> dict:
    files: dict[str, dict] = {}
    current = None
    for line in diff_text.splitlines():
        if line.startswith("diff --git"):
            m = re.match(r"diff --git a/(.*?) b/(.*)", line)
            current = m.group(2) if m else None
            if current and current not in files:
                files[current] = {"hunks": [], "functions": [], "is_test": bool(TEST_PATH.search(current))}
        elif line.startswith("+++ b/") and current is None:
            current = line[6:]
            files.setdefault(current, {"hunks": [], "functions": [], "is_test": bool(TEST_PATH.search(current))})
        elif line.startswith("@@") and current:
            m = re.match(r"@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@(.*)", line)
            if m:
                start = int(m.group(1))
                length = int(m.group(2)) if m.group(2) is not None else 1
                files[current]["hunks"].append((start, start + max(length, 1) - 1))
                fm = re.search(r"\bdef (\w+)", m.group(3))
                if fm:
                    files[current]["functions"].append(fm.group(1))
        elif current and line.startswith("+") and not line.startswith("+++"):
            fm = re.match(r"\+\s*(?:async\s+)?def (\w+)", line)
            if fm:
                files[current]["functions"].append(fm.group(1))
    return files


def gold_targets(files: dict) -> dict:
    src = {f: v for f, v in files.items() if not v["is_test"]}
    if not src:  # a fix that only touches tests: fall back to all files
        src = files
    return {
        "files": sorted(src),
        "functions": sorted({fn for v in src.values() for fn in v["functions"]}),
        "hunks": {f: v["hunks"] for f, v in src.items()},
    }


def _norm(p: str) -> str:
    return p.replace("\\", "/").lstrip("./")


def _parse_range(s: str) -> tuple[int, int] | None:
    m = re.findall(r"\d+", s or "")
    if len(m) >= 2:
        return int(m[0]), int(m[1])
    if len(m) == 1:
        return int(m[0]), int(m[0])
    return None


def score_location(diagnosis: dict, gold: dict) -> dict:
    loc = diagnosis.get("fault_location") or {}
    cand_file = _norm(str(loc.get("file", "")))
    cand_func = str(loc.get("function", "")).strip()
    cand_range = _parse_range(str(loc.get("line_range", "")))

    file_match = [f for f in gold["files"] if cand_file and (cand_file == f or cand_file.endswith("/" + f) or f.endswith("/" + cand_file) or cand_file.endswith(f))]
    func_match = bool(cand_func) and cand_func.split(".")[-1].lower() in {fn.lower() for fn in gold["functions"]}
    line_match = False
    if file_match and cand_range:
        lo, hi = cand_range
        for f in file_match:
            for h0, h1 in gold["hunks"].get(f, []):
                if not (hi < h0 - 10 or lo > h1 + 10):
                    line_match = True
    if file_match and (func_match or line_match or not gold["functions"]):
        score = 3
    elif file_match:
        score = 2
    elif func_match:
        score = 1
    else:
        score = 0
    return {
        "score": score, "file_match": bool(file_match), "function_match": func_match, "line_match": line_match,
        "candidate_file": cand_file, "candidate_function": cand_func, "candidate_range": cand_range,
        "gold_files": gold["files"], "gold_functions": gold["functions"],
    }


JUDGE_SYSTEM = """You are a strict grader of root-cause diagnoses. You see the reference fix, the failing test report, and one anonymous diagnosis. Score only what the rubric asks for and justify briefly. Reply with a JSON object only."""

JUDGE_USER = """# Reference fix (ground truth)
Commit message: {commit_message}
```diff
{gold_patch}
```

# Failing test report
{bug_report}

# Anonymous diagnosis
Fault location: {file} :: {function} (lines {line_range}), confidence {confidence}
Failure mechanism: {mechanism}
Cited evidence:
{evidence}
Uncertainty: {uncertainty}

# Rubric
"mechanism" (0-3): 3 = states the faulty operation AND the causal chain from it to the observed symptom; 2 = identifies the faulty operation but not the chain; 1 = vague/generic or restates the symptom; 0 = wrong.
"evidence_relevance" (0-3): judge the cited items (shown above with their content where available): 3 = every cited item directly supports the stated fault location or mechanism; 2 = all cited items exist but some are only indirectly related; 1 = items mostly unrelated or some do not exist; 0 = no citations or none exist. A diagnosis that cites nothing that bears on the fault cannot score above 1.
"uncertainty" (0-2): 2 = names what remains unknown AND at least one plausible alternative; 1 = generic hedging only; 0 = no uncertainty stated.

JSON keys: {{"mechanism": int, "mechanism_reason": str, "evidence_relevance": int, "evidence_reason": str, "uncertainty": int, "uncertainty_reason": str}}"""


def render_evidence(run: dict) -> str:
    diag = run.get("diagnosis") or {}
    items = {e["id"]: e for e in run.get("evidence", [])}
    out = []
    for c in diag.get("evidence", []):
        eid = str(c.get("evidence_id", ""))
        if eid in items:
            e = items[eid]
            out.append(f"- {eid} [{e['kind']}] {e['description']}\n  claim: {c.get('claim', '')}\n  content: {e['content'][:700]}")
        else:
            out.append(f"- {eid} (no such evidence item exists)\n  claim: {c.get('claim', '')}")
    return "\n".join(out) if out else "(none)"


def judge_run(run: dict, bug_report: str, gold_patch: str, commit_message: str, judge: LLM) -> dict:
    d = run["diagnosis"]
    loc = d["fault_location"]
    user = JUDGE_USER.format(
        commit_message=commit_message or "(none)", gold_patch=gold_patch, bug_report=bug_report,
        file=loc.get("file"), function=loc.get("function") or "?", line_range=loc.get("line_range") or "?",
        confidence=d.get("confidence"), mechanism=d.get("failure_mechanism"), evidence=render_evidence(run),
        uncertainty=json.dumps(d.get("uncertainty"), ensure_ascii=False),
    )
    data = judge.json("judge", JUDGE_SYSTEM, user)
    def clip(k, hi):
        try:
            return max(0, min(hi, int(data.get(k, 0))))
        except (TypeError, ValueError):
            return 0
    return {
        "mechanism": clip("mechanism", 3), "mechanism_reason": str(data.get("mechanism_reason", "")),
        "evidence_relevance": clip("evidence_relevance", 3), "evidence_reason": str(data.get("evidence_reason", "")),
        "uncertainty": clip("uncertainty", 2), "uncertainty_reason": str(data.get("uncertainty_reason", "")),
    }


def score_run(run: dict, gold: dict, bug_report: str, gold_patch: str, commit_message: str, judge: LLM) -> dict:
    loc = score_location(run["diagnosis"], gold)
    judged = judge_run(run, bug_report, gold_patch, commit_message, judge)
    audit = run.get("audit") or {}
    total = loc["score"] + judged["mechanism"] + judged["evidence_relevance"] + judged["uncertainty"]
    return {
        "case_id": run["case_id"], "workflow": run["workflow"], "location": loc, **judged,
        "groundedness": audit.get("groundedness", 0.0), "total_citations": audit.get("total_citations", 0),
        "invalid_citations": audit.get("invalid_citations", []),
        "total": total, "max_total": 11,
    }
