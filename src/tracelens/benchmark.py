"""Benchmark case preparation: workspaces, virtual environments, failure reports.

BugsInPy defines a bug as (buggy commit, fixed commit, test files taken from the fixed
commit). We rebuild that definition without Docker:

* one partial clone per upstream project (``benchmark/repos/<project>``);
* one git worktree per case at the buggy commit, with the fixed-commit test files copied
  on top (``benchmark/workspaces/<case_id>``) and one at the fixed commit for verification;
* one virtualenv per case with the pinned interpreter and dependencies
  (``benchmark/venvs/<case_id>``).

BugsInPy ships no natural-language issue reports, so the *bug report* used by every
method is a **failure report** produced by actually running the failing test against the
buggy snapshot: the command that was run, the source of the failing test, and the captured
output. This is the same information a developer sees from a red CI run, and it is
identical for all three workflows under comparison.
"""
from __future__ import annotations

import ast
import json
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CASES_DIR = ROOT / "benchmark" / "cases"
REPOS_DIR = ROOT / "benchmark" / "repos"
WORKSPACES_DIR = ROOT / "benchmark" / "workspaces"
VENVS_DIR = ROOT / "benchmark" / "venvs"
TEST_TIMEOUT = 180
MAX_OUTPUT_CHARS = 12_000

_NO_WINDOW = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0


def _run(cmd: list[str], cwd: Path | None = None, timeout: int = 900, env: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        cmd, cwd=str(cwd) if cwd else None, capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=timeout, creationflags=_NO_WINDOW, env=env,
    )


@dataclass
class Case:
    case_id: str
    project: str
    bug_id: int
    repo_url: str
    buggy_commit: str
    fixed_commit: str
    test_files: list[str]
    test_cmds: list[str]
    python_version: str

    @property
    def dir(self) -> Path:
        return CASES_DIR / self.case_id

    @property
    def workspace(self) -> Path:
        return WORKSPACES_DIR / self.case_id

    @property
    def fixed_workspace(self) -> Path:
        return WORKSPACES_DIR / f"{self.case_id}-fixed"

    @property
    def venv(self) -> Path:
        return VENVS_DIR / self.case_id

    @property
    def python(self) -> Path:
        return self.venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")

    @property
    def package_dir(self) -> Path:
        """Directory the agent is allowed to read (the workspace itself)."""
        return self.workspace


def load_cases(ids: list[str] | None = None) -> list[Case]:
    cases = []
    for d in sorted(CASES_DIR.iterdir()):
        if not (d / "case.json").exists():
            continue
        data = json.loads((d / "case.json").read_text(encoding="utf-8"))
        case = Case(
            case_id=data["case_id"], project=data["project"], bug_id=data["bug_id"],
            repo_url=data["repo_url"], buggy_commit=data["buggy_commit"],
            fixed_commit=data["fixed_commit"], test_files=data["test_files"],
            test_cmds=data["test_cmds"], python_version=data["python_version"],
        )
        if ids and case.case_id not in ids and "all" not in ids:
            continue
        cases.append(case)
    return cases


# --------------------------------------------------------------------------- git


def ensure_repo(case: Case) -> Path:
    repo = REPOS_DIR / case.project
    if (repo / ".git").exists():
        return repo
    REPOS_DIR.mkdir(parents=True, exist_ok=True)
    r = _run(["git", "clone", "--filter=blob:none", "--no-checkout", case.repo_url, str(repo)], timeout=1800)
    if r.returncode != 0:
        raise RuntimeError(f"clone failed for {case.project}: {r.stderr[-2000:]}")
    return repo


def _checkout(repo: Path, commit: str, target: Path, overwrite_from: str | None = None, files: list[str] | None = None) -> None:
    if target.exists():
        subprocess.run(["git", "-C", str(repo), "worktree", "remove", "--force", str(target)], capture_output=True)
    if target.exists():
        # Not a registered worktree (leftover of an interrupted run): keep it aside.
        os.replace(target, target.with_name(f"{target.name}.stale-{int(time.time())}"))
    _run(["git", "-C", str(repo), "worktree", "prune"])
    r = _run(["git", "-C", str(repo), "worktree", "add", "--detach", str(target), commit], timeout=1800)
    if r.returncode != 0:
        raise RuntimeError(f"worktree add failed for {target.name}: {r.stderr[-2000:]}")
    if overwrite_from:
        for f in files or []:
            shown = _run(["git", "-C", str(repo), "show", f"{overwrite_from}:{f}"])
            if shown.returncode != 0:
                raise RuntimeError(f"cannot read {f} from {overwrite_from}: {shown.stderr[-500:]}")
            dest = target / f
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(shown.stdout, encoding="utf-8", newline="\n")


def build_workspaces(case: Case) -> None:
    repo = ensure_repo(case)
    WORKSPACES_DIR.mkdir(parents=True, exist_ok=True)
    _checkout(repo, case.buggy_commit, case.workspace, overwrite_from=case.fixed_commit, files=case.test_files)
    _checkout(repo, case.fixed_commit, case.fixed_workspace)


# --------------------------------------------------------------------------- venv


def _uv() -> list[str]:
    """Locate uv: prefer the executable, fall back to the module of the running interpreter."""
    exe = shutil.which("uv")
    if exe:
        return [exe]
    sibling = Path(sys.executable).parent / ("Scripts/uv.exe" if os.name == "nt" else "bin/uv")
    if sibling.exists():
        return [str(sibling)]
    return [sys.executable, "-m", "uv"]


def _index_args() -> list[str]:
    idx = os.environ.get("UV_DEFAULT_INDEX") or os.environ.get("PIP_INDEX_URL")
    return ["--default-index", idx] if idx else []


def build_venv(case: Case, rebuild: bool = False) -> None:
    """Create the case virtualenv if missing and (re-)install the pinned requirements.

    Installation is idempotent, so an existing environment is updated in place instead of
    being deleted and recreated.
    """
    VENVS_DIR.mkdir(parents=True, exist_ok=True)
    uv = _uv()
    if not case.python.exists():
        if case.venv.exists() and not (case.venv / "pyvenv.cfg").exists():
            os.replace(case.venv, case.venv.with_name(f"{case.venv.name}.stale-{int(time.time())}"))
        r = _run([*uv, "venv", str(case.venv), "--python", case.python_version], timeout=600)
        if r.returncode != 0:
            raise RuntimeError(f"uv venv failed for {case.case_id}: {r.stderr[-2000:]}")
    reqs = case.dir / "requirements.txt"
    if reqs.exists() and reqs.read_text().strip():
        r = _run([*uv, "pip", "install", "--python", str(case.python), *_index_args(), "-r", str(reqs)], timeout=1800)
        if r.returncode != 0:
            raise RuntimeError(f"dependency install failed for {case.case_id}: {r.stderr[-3000:]}")
    # Editable install so the package imports from the workspace regardless of cwd handling.
    if (case.workspace / "setup.py").exists():
        _run([*uv, "pip", "install", "--python", str(case.python), *_index_args(), "-e", str(case.workspace)], timeout=1800)


# --------------------------------------------------------------------------- tests


@dataclass
class TestResult:
    cmd: str
    returncode: int
    stdout: str
    stderr: str
    duration_s: float
    timed_out: bool = False

    @property
    def passed(self) -> bool:
        return self.returncode == 0 and not self.timed_out

    @property
    def output(self) -> str:
        return (self.stdout + ("\n" + self.stderr if self.stderr.strip() else "")).strip()

    def to_dict(self) -> dict:
        d = asdict(self)
        d["passed"] = self.passed
        return d


def run_tests(case: Case, cwd: Path | None = None, env_extra: dict | None = None, timeout: int = TEST_TIMEOUT) -> list[TestResult]:
    """Run every registered test command inside the case environment.

    The agent only ever reaches the target repository through this function: it runs in
    the case's virtualenv, in the workspace, with a hard timeout and a captured-output cap.
    """
    import time

    cwd = cwd or case.workspace
    env = {
        "PATH": str(case.venv / ("Scripts" if os.name == "nt" else "bin")) + os.pathsep + os.environ.get("PATH", ""),
        "SYSTEMROOT": os.environ.get("SYSTEMROOT", ""),
        "TEMP": os.environ.get("TEMP", ""),
        "TMP": os.environ.get("TMP", ""),
        "PYTHONIOENCODING": "utf-8",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONHASHSEED": "0",
        "NO_COLOR": "1",
    }
    if env_extra:
        env.update(env_extra)
    results = []
    for cmd in case.test_cmds:
        words = cmd.split()
        if words[0].startswith("python"):
            argv = [str(case.python), *words[1:]]
        elif words[0] == "pytest":
            argv = [str(case.python), "-m", "pytest", *words[1:]]
        else:
            argv = words
        t0 = time.time()
        try:
            p = _run(argv, cwd=cwd, timeout=timeout, env=env)
            res = TestResult(cmd=cmd, returncode=p.returncode, stdout=p.stdout[-MAX_OUTPUT_CHARS:], stderr=p.stderr[-MAX_OUTPUT_CHARS:], duration_s=round(time.time() - t0, 2))
        except subprocess.TimeoutExpired as e:
            res = TestResult(cmd=cmd, returncode=-1, stdout=(e.stdout or b"").decode("utf-8", "replace")[-MAX_OUTPUT_CHARS:] if isinstance(e.stdout, bytes) else str(e.stdout or "")[-MAX_OUTPUT_CHARS:], stderr=f"<timed out after {timeout}s>", duration_s=round(time.time() - t0, 2), timed_out=True)
        results.append(res)
    return results


# --------------------------------------------------------------------------- failure report


def _extract_test_source(case: Case, cmd: str) -> str:
    """Return the source of the test function(s) addressed by ``cmd``."""
    out: list[str] = []
    files = [case.workspace / f for f in case.test_files]
    # unittest: module.Class.method ; pytest: path::Class::method or path::func
    ids = re.findall(r"(\w+(?:\.\w+)*)\s*$", cmd.split("::")[-1] if "::" in cmd else cmd.split()[-1])
    target = ids[0] if ids else ""
    parts = target.split(".")
    for path in files:
        try:
            tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
        except SyntaxError:
            continue
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name == parts[-1]:
                seg = "\n".join(lines[node.lineno - 1: node.end_lineno])
                out.append(f"# {path.relative_to(case.workspace)}:{node.lineno}\n{seg}")
    return "\n\n".join(out)


def write_failure_report(case: Case, results: list[TestResult]) -> Path:
    failed = [r for r in results if not r.passed]
    chunks = [
        f"# Failing test report: {case.project} bug #{case.bug_id}",
        "",
        "A regression test that passes on the reference fixed version fails on the current snapshot.",
        "The information below is everything that is known about the failure: the commands that",
        "were run, the source of the failing test, and the captured output.",
        "",
        "## Commands run",
        "",
    ]
    for r in results:
        chunks.append(f"- `{r.cmd}` -> {'PASSED' if r.passed else 'FAILED'} (exit code {r.returncode}, {r.duration_s}s)")
    chunks += ["", "## Failing test source", ""]
    for r in failed:
        src = _extract_test_source(case, r.cmd)
        if src:
            chunks += ["```python", src, "```", ""]
    for i, r in enumerate(failed, 1):
        chunks += [f"## Output of `{r.cmd}`", "", "```", r.output or "<no output>", "```", ""]
    report = "\n".join(chunks)
    path = case.dir / "bug_report.md"
    path.write_text(report, encoding="utf-8")
    return path


def verify_case(case: Case) -> dict:
    """Reproduce BugsInPy's pass/fail definition: buggy snapshot fails, fixed snapshot passes."""
    buggy = run_tests(case, cwd=case.workspace)
    fixed = run_tests(case, cwd=case.fixed_workspace)
    ok = any(not r.passed for r in buggy) and all(r.passed for r in fixed)
    summary = {
        "case_id": case.case_id,
        "buggy_results": [r.to_dict() for r in buggy],
        "fixed_results": [r.to_dict() for r in fixed],
        "reproduced": ok,
    }
    (case.dir / "repro.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    if ok:
        write_failure_report(case, buggy)
    return summary


def setup_case(case: Case, rebuild_env: bool = False) -> dict:
    build_workspaces(case)
    build_venv(case, rebuild=rebuild_env)
    return verify_case(case)


if __name__ == "__main__":
    args = sys.argv[1:]
    rebuild_env = "--rebuild-env" in args
    ids = [a for a in args if not a.startswith("--")] or None
    failures = 0
    for c in load_cases(ids):
        try:
            build_workspaces(c)
            build_venv(c, rebuild=rebuild_env)
            s = verify_case(c)
            print(c.case_id, "reproduced" if s["reproduced"] else "NOT REPRODUCED", flush=True)
        except Exception as e:  # keep going: one broken case must not block the others
            failures += 1
            print(c.case_id, "ERROR", str(e)[-800:], flush=True)
    sys.exit(1 if failures else 0)
