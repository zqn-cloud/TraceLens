"""Decide which benchmark cases can run in the hosted demo, and write ``online_demo/live_cases.json``.

BugsInPy defines a bug as: the registered test fails on the buggy snapshot and passes on the
fixed one. The benchmark pins Python 3.8 per case; the hosted demo only has a modern
interpreter, where some old projects no longer even import. This script re-checks the
definition under that modern interpreter (same environment construction as the demo
server) and records, for each case that still qualifies, the signature of its failure:
exception type and the start of the message.

The hosted server accepts a case as live only if (a) it is in this file, and (b) the test
fails there with the same signature, so a case can never be presented as "reproduced"
when it fails for some unrelated reason.

    .venv/Scripts/python.exe scripts/check_live_cases.py
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "online_demo" / "live_cases.json"
sys.path.insert(0, str(ROOT / "src"))
from tracelens.benchmark import load_cases  # noqa: E402

_ERROR_LINE = re.compile(r"^(?:E\s+)?([\w.]*(?:Error|Exception))\b:?\s*(.*)$")


def failure_signature(text: str) -> tuple[str, str]:
    """(exception type, start of message) taken from the last error line of a test output."""
    for line in reversed(text.splitlines()):
        m = _ERROR_LINE.match(line.strip())
        if m:
            return m.group(1).split(".")[-1], m.group(2).strip()[:60]
    return "", ""


def build_env() -> Path:
    venv = ROOT / ".tmp" / "live_check_venv"
    py = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not py.exists():
        shutil.rmtree(venv, ignore_errors=True)
        subprocess.run([sys.executable, "-m", "venv", "--system-site-packages", "--without-pip", str(venv)], check=True)
        site = venv / "Lib" / "site-packages" if os.name == "nt" else next(venv.glob("lib/python*/site-packages"))
        site.mkdir(parents=True, exist_ok=True)
        (site / "_tracelens_demo.pth").write_text("\n".join(p for p in sys.path if p.endswith(("site-packages", "dist-packages")) and Path(p).is_dir()) + "\n")
        shutil.copy(ROOT / "online_demo" / "compat" / "pipes.py", site / "pipes.py")
    return py


def main() -> None:
    py = build_env()
    env = {"PATH": os.environ["PATH"], "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1",
           "SYSTEMROOT": os.environ.get("SYSTEMROOT", "")}
    live, report = {}, {}
    for case in load_cases():
        outcome = {}
        for label, ws in (("buggy", case.workspace), ("fixed", case.fixed_workspace)):
            words = case.test_cmds[0].split()
            argv = [str(py), *words[1:]] if words[0].startswith("python") else [str(py), "-m", "pytest", *words[1:]]
            try:
                p = subprocess.run(argv, cwd=str(ws), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180, env=env)
                outcome[label] = {"exit": p.returncode, **dict(zip(("type", "message"), failure_signature(p.stdout + p.stderr)))}
            except subprocess.TimeoutExpired:
                outcome[label] = {"exit": -1, "type": "", "message": "timeout"}
        ok = outcome["buggy"]["exit"] != 0 and outcome["fixed"]["exit"] == 0 and bool(outcome["buggy"]["type"])
        report[case.case_id] = {**outcome, "qualifies": ok}
        if ok:
            live[case.case_id] = {"type": outcome["buggy"]["type"], "message": outcome["buggy"]["message"]}
        print(f"{case.case_id:13s} buggy exit={outcome['buggy']['exit']} fixed exit={outcome['fixed']['exit']} -> {'live' if ok else 'not available'}  {outcome['buggy']['type']}: {outcome['buggy']['message'][:60]}")
    OUT.write_text(json.dumps(live, indent=1) + "\n", encoding="utf-8")
    (ROOT / ".tmp" / "live_check_report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    print(f"\n{len(live)} of {len(report)} cases qualify for the hosted demo -> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
