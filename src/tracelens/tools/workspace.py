"""Read-only code inspection and sandboxed execution tools.

Every tool takes a :class:`Workspace` that pins a directory and a virtualenv. Paths are
resolved *inside* the workspace only, the ``.git`` directory is never readable, output is
capped, and every execution has a hard timeout. The agent cannot reach the gold patch or
the fixed version through these tools: both live outside the workspace directory.
"""
from __future__ import annotations

import os
import re
import subprocess
import time
from dataclasses import asdict, dataclass
from pathlib import Path

from ..benchmark import Case, TestResult, run_tests

MAX_FILE_LINES = 220
MAX_SEARCH_HITS = 60
MAX_OUTPUT_CHARS = 6000
PYTHON_TIMEOUT = 30


class ToolError(Exception):
    pass


@dataclass
class ToolResult:
    tool: str
    args: dict
    ok: bool
    output: str
    duration_s: float
    ref: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


class Workspace:
    def __init__(self, case: Case):
        self.case = case
        self.root = case.workspace.resolve()

    # ------------------------------------------------------------------ helpers
    def _resolve(self, rel: str) -> Path:
        p = (self.root / rel).resolve()
        if self.root != p and self.root not in p.parents:
            raise ToolError(f"path escapes workspace: {rel}")
        if ".git" in p.parts:
            raise ToolError(".git is not part of the snapshot")
        return p

    def _read(self, rel: str) -> list[str]:
        p = self._resolve(rel)
        if not p.exists():
            raise ToolError(f"no such file: {rel}")
        if p.is_dir():
            raise ToolError(f"{rel} is a directory")
        try:
            return p.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError as e:
            raise ToolError(str(e)) from e

    def _iter_files(self, subdir: str = "") -> list[Path]:
        base = self._resolve(subdir) if subdir else self.root
        if not base.exists():
            raise ToolError(f"no such directory: {subdir}")
        out = []
        for p in base.rglob("*"):
            if p.is_dir() or ".git" in p.parts or "__pycache__" in p.parts or ".egg-info" in str(p):
                continue
            if p.suffix in {".pyc", ".pyo", ".so", ".dll", ".pyd", ".png", ".jpg", ".gif", ".zip", ".exe"}:
                continue
            out.append(p)
        return sorted(out)

    # ------------------------------------------------------------------ tools
    def list_files(self, subdir: str = "", max_entries: int = 400) -> ToolResult:
        t0 = time.time()
        files = self._iter_files(subdir)
        shown = files[:max_entries]
        lines = [str(p.relative_to(self.root)).replace(os.sep, "/") for p in shown]
        if len(files) > max_entries:
            lines.append(f"... {len(files) - max_entries} more files")
        return ToolResult("list_files", {"subdir": subdir}, True, "\n".join(lines), round(time.time() - t0, 3))

    def inspect_file(self, path: str, start_line: int = 1, end_line: int | None = None) -> ToolResult:
        t0 = time.time()
        lines = self._read(path)
        start = max(1, start_line)
        end = min(len(lines), end_line or len(lines))
        if end < start:
            raise ToolError(f"line range {start}-{end} is empty (file has {len(lines)} lines)")
        if end - start + 1 > MAX_FILE_LINES:
            end = start + MAX_FILE_LINES - 1
        body = "\n".join(f"{i:>5}  {lines[i - 1]}" for i in range(start, end + 1))
        note = f"\n... ({len(lines)} lines total, showing {start}-{end})" if (start > 1 or end < len(lines)) else ""
        return ToolResult("inspect_file", {"path": path, "start_line": start, "end_line": end}, True, body + note, round(time.time() - t0, 3), ref=f"{path}:{start}-{end}")

    def search_code(self, pattern: str, glob: str = "*.py", max_hits: int = MAX_SEARCH_HITS) -> ToolResult:
        t0 = time.time()
        try:
            rx = re.compile(pattern)
        except re.error as e:
            raise ToolError(f"invalid regex: {e}") from e
        hits = []
        for p in self._iter_files():
            if not p.match(glob) and not p.match(f"**/{glob}"):
                continue
            try:
                for n, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                    if rx.search(line):
                        hits.append(f"{p.relative_to(self.root).as_posix()}:{n}: {line.strip()[:200]}")
                        if len(hits) >= max_hits:
                            raise StopIteration
            except (OSError, UnicodeDecodeError):
                continue
            except StopIteration:
                break
        out = "\n".join(hits) if hits else "no matches"
        return ToolResult("search_code", {"pattern": pattern, "glob": glob}, True, out, round(time.time() - t0, 3))

    def find_symbol(self, name: str) -> ToolResult:
        """Locate definitions (class/def/assignment) of ``name`` across the snapshot."""
        t0 = time.time()
        rx = re.compile(rf"^\s*(?:def|class)\s+{re.escape(name)}\b|^\s*{re.escape(name)}\s*=")
        hits = []
        for p in self._iter_files():
            if p.suffix != ".py":
                continue
            for n, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                if rx.search(line):
                    hits.append(f"{p.relative_to(self.root).as_posix()}:{n}: {line.strip()[:200]}")
        return ToolResult("find_symbol", {"name": name}, True, "\n".join(hits) if hits else "no definitions found", round(time.time() - t0, 3))

    def run_tests(self) -> ToolResult:
        t0 = time.time()
        results: list[TestResult] = run_tests(self.case)
        parts = []
        for r in results:
            parts.append(f"$ {r.cmd}\nexit_code={r.returncode} duration={r.duration_s}s\n{r.output[-MAX_OUTPUT_CHARS:]}")
        passed = all(r.passed for r in results)
        return ToolResult("run_tests", {}, passed, "\n\n".join(parts), round(time.time() - t0, 3), ref="; ".join(r.cmd for r in results))

    def run_python(self, code: str) -> ToolResult:
        """Execute a short read-only probe inside the case environment."""
        t0 = time.time()
        if len(code) > 4000:
            raise ToolError("probe too long (4000 chars max)")
        env = {
            "PATH": str(self.case.venv / ("Scripts" if os.name == "nt" else "bin")) + os.pathsep + os.environ.get("PATH", ""),
            "SYSTEMROOT": os.environ.get("SYSTEMROOT", ""),
            "TEMP": os.environ.get("TEMP", ""), "TMP": os.environ.get("TMP", ""),
            "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1", "PYTHONHASHSEED": "0",
        }
        flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        try:
            p = subprocess.run([str(self.case.python), "-c", code], cwd=str(self.root), capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=PYTHON_TIMEOUT, env=env, creationflags=flags)
            out = (p.stdout + ("\n" + p.stderr if p.stderr.strip() else "")).strip()[-MAX_OUTPUT_CHARS:]
            return ToolResult("run_python", {"code": code}, p.returncode == 0, out or "<no output>", round(time.time() - t0, 3))
        except subprocess.TimeoutExpired:
            return ToolResult("run_python", {"code": code}, False, f"<probe timed out after {PYTHON_TIMEOUT}s>", round(time.time() - t0, 3))

    def call(self, tool: str, args: dict) -> ToolResult:
        handlers = {
            "list_files": self.list_files,
            "inspect_file": self.inspect_file,
            "search_code": self.search_code,
            "find_symbol": self.find_symbol,
            "run_tests": self.run_tests,
            "run_python": self.run_python,
        }
        if tool not in handlers:
            raise ToolError(f"unknown tool: {tool}")
        return handlers[tool](**args)


TOOL_SPECS = [
    {"name": "list_files", "args": {"subdir": "optional directory, default '.'"}, "what": "List source files under a directory."},
    {"name": "inspect_file", "args": {"path": "repo-relative path", "start_line": "int", "end_line": "int (optional)"}, "what": "Show numbered lines of a file (max 220 lines per call)."},
    {"name": "search_code", "args": {"pattern": "regular expression", "glob": "e.g. '*.py'"}, "what": "Regex search over files; returns file:line matches."},
    {"name": "find_symbol", "args": {"name": "identifier"}, "what": "Find where a function/class/constant is defined."},
    {"name": "run_tests", "args": {}, "what": "Run the registered failing test(s); shows pass/fail, exception and traceback."},
    {"name": "run_python", "args": {"code": "short Python snippet"}, "what": "Execute a probe in the project's environment to check actual behaviour (30s timeout)."},
]
