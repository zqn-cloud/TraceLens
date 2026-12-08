"""Report conditions.

Two ways of presenting a failure to the workflows:

* ``full``         - the failure report as captured (commands, failing test source, complete
                     test output including stack frames).
* ``symptom_only`` - the same report with every stack frame removed: no ``File "...", line N``
                     entries, no source context lines and no ``file.py:12: Error`` summaries.
                     What remains is the failing test's source and the failure message.

The second condition is closer to a bug report written by a user, who rarely pastes a
traceback that names the faulty function. It is generated from the first by a deterministic
text filter, so nothing else differs between the two conditions.
"""
from __future__ import annotations

import re

_TRACEBACK_HEAD = re.compile(r"^\s*Traceback \(most recent call last\)")
_FRAME = re.compile(r'^\s*File "[^"]+", line \d+')
_PYTEST_SECTION = re.compile(r"^=+ [^=].*? =+$")
_PYTEST_TEST_HEADER = re.compile(r"^_+ .+ _+$")
_CARETS = re.compile(r"^\s*\^+\s*$")
_FILE_LINE_SUMMARY = re.compile(r"^\S+\.(py|pyx):\d+: \w")


def symptom_only(report: str) -> str:
    out: list[str] = []
    in_traceback = False
    in_failures = False
    for line in report.splitlines():
        s = line.strip()
        # unittest style: drop the frame list and the quoted source lines
        if _TRACEBACK_HEAD.match(line):
            in_traceback = True
            continue
        if in_traceback:
            if not s or _FRAME.match(line) or line.startswith(" "):
                continue
            in_traceback = False  # the exception line itself is the failure message: keep it
        # pytest style: drop the FAILURES section but keep its "E   ..." message lines
        if re.match(r"^=+ FAILURES =+$", s):
            in_failures = True
            continue
        if in_failures:
            if _PYTEST_SECTION.match(s):
                in_failures = False
            elif s.startswith("E "):
                out.append("    " + s)
            continue
        if _PYTEST_TEST_HEADER.match(s) or _CARETS.match(line) or _FRAME.match(line) or _FILE_LINE_SUMMARY.match(line):
            continue
        out.append(line)
    text = "\n".join(out)
    note = ("The information below is everything that is known about the failure: the commands that\n"
            "were run and the source of the failing test. Stack frames were not captured, so the\n"
            "output contains only the failure message.")
    text = text.replace(
        "The information below is everything that is known about the failure: the commands that\n"
        "were run, the source of the failing test, and the captured output.", note)
    return text


def prepare(report: str, mode: str) -> str:
    if mode == "full":
        return report
    if mode == "symptom_only":
        return symptom_only(report)
    raise ValueError(f"unknown report mode: {mode}")
