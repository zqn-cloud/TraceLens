"""Export selected BugsInPy bugs into self-contained case folders.

Reads the official BugsInPy metadata checkout and writes, for every selected bug:

    benchmark/cases/<case_id>/case.json        structured manifest (commits, test cmd, env)
    benchmark/cases/<case_id>/requirements.txt pinned dependencies (from BugsInPy)
    benchmark/cases/<case_id>/gold_patch.diff  reference fix, used only for scoring

The buggy source itself is *not* vendored; `tracelens benchmark setup` rebuilds it from
the upstream git history so every case is byte-identical to the BugsInPy definition
(buggy commit + test files taken from the fixed commit).
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

# BugsInPy bug ids chosen for TraceLens. Selection criteria: pure-Python project,
# runs on Windows without Docker, lightweight dependency set, single failing test.
SELECTED: dict[str, list[int]] = {
    "youtube-dl": [1, 2, 3, 4, 5, 7],
    "thefuck": [1, 2, 6, 10],
    "tqdm": [1, 3],
    "PySnooper": [1, 3],
}

# BugsInPy pins interpreter versions (3.6/3.7) that are not available for Windows through
# uv's standalone builds. All selected cases are pure Python and verified on 3.8.
PYTHON_VERSION = "3.8"

REPO_URLS = {
    "youtube-dl": "https://github.com/ytdl-org/youtube-dl",
    "thefuck": "https://github.com/nvbn/thefuck",
    "tqdm": "https://github.com/tqdm/tqdm",
    "PySnooper": "https://github.com/cool-RR/PySnooper",
}

# Development-only packages in the upstream freeze that the tests never import.
DEV_ONLY: dict[str, set[str]] = {
    "thefuck": {
        "py-cpuinfo", "pypandoc", "twine", "readme-renderer", "bleach", "keyring", "pkginfo",
        "requests-toolbelt", "requests", "urllib3", "certifi", "chardet", "idna", "webencodings",
        "docutils", "pygments", "flake8", "mccabe", "pycodestyle", "pyflakes", "pytest-benchmark",
        "pytest-docker-pexpect", "tqdm", "py", "py-cpuinfo",
    },
    "tqdm": {"flake8", "coverage", "mccabe", "pycodestyle", "pyflakes", "pkg-resources"},
}

# Test-only dependencies that upstream lists in setup.sh rather than requirements.txt.
EXTRA_REQS: dict[str, list[str]] = {
    "PySnooper": ["python-toolbox==1.3.2", "decorator==4.4.2"],
    # Newer setuptools vendors a typeguard that breaks on Python 3.8; pkg_resources is
    # needed by the pinned wcwidth used by tqdm's test runner.
    "thefuck": ["setuptools==65.5.0"],
    "tqdm": ["setuptools==65.5.0"],
}


def parse_bug_info(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in text.splitlines():
        m = re.match(r'(\w+)\s*=\s*"([^"]*)"', line.strip())
        if m:
            out[m.group(1)] = m.group(2)
    return out


def main(bugsinpy_projects: Path, out_root: Path) -> None:
    for project, ids in SELECTED.items():
        for bug_id in ids:
            src = bugsinpy_projects / project / "bugs" / str(bug_id)
            info = parse_bug_info((src / "bug.info").read_text(encoding="utf-8"))
            case_id = f"{project.lower()}-{bug_id}"
            case_dir = out_root / case_id
            case_dir.mkdir(parents=True, exist_ok=True)

            test_cmds = [c.strip() for c in (src / "run_test.sh").read_text().splitlines() if c.strip()]
            # BugsInPy scripts are written for Linux; normalise interpreter names for Windows.
            test_cmds = [re.sub(r"^python3?", "python", c) for c in test_cmds]
            setup_cmds = [c.strip() for c in (src / "setup.sh").read_text().splitlines() if c.strip()] if (src / "setup.sh").exists() else []
            setup_cmds = [c for c in setup_cmds if not c.startswith("pip3? install") and "setup.py" not in c]
            reqs = (src / "requirements.txt").read_text(encoding="utf-8").lstrip("\ufeff")
            pkg = project.lower()
            # Drop the project's own published wheel: the workspace must import the buggy snapshot.
            reqs = "\n".join(
                l for l in reqs.splitlines()
                if l.strip() and not l.lower().startswith(pkg) and not l.startswith("-e git+")
            )
            # BugsInPy requirements freeze a full dev environment (docs, linters, release tools).
            # Keep only what the test suites import so the case environment stays small and
            # every dependency has a prebuilt Windows wheel.
            lines = [l for l in reqs.splitlines() if l.split("==")[0].lower().replace("_", "-") not in DEV_ONLY.get(project, set())]
            if any(c.startswith("pytest") for c in test_cmds) and not any(l.lower().startswith("pytest==") for l in lines):
                lines.append("pytest==5.4.3")
            lines += EXTRA_REQS.get(project, [])
            reqs = "\n".join(lines)

            case = {
                "case_id": case_id,
                "project": project,
                "bug_id": bug_id,
                "repo_url": REPO_URLS[project],
                "buggy_commit": info["buggy_commit_id"],
                "fixed_commit": info["fixed_commit_id"],
                "test_files": info["test_file"].split(";"),
                "test_cmds": test_cmds,
                "python_version": PYTHON_VERSION,
                "source_python_version": info.get("python_version", ""),
                "benchmark": "BugsInPy",
            }
            (case_dir / "case.json").write_text(json.dumps(case, indent=2) + "\n", encoding="utf-8")
            (case_dir / "requirements.txt").write_text(reqs + "\n", encoding="utf-8")
            (case_dir / "gold_patch.diff").write_text((src / "bug_patch.txt").read_text(encoding="utf-8"), encoding="utf-8")
            print("wrote", case_dir)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
