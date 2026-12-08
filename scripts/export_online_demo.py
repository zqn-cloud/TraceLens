"""Build the bundle for the hosted live demo in ``.deploy/`` (not kept in git).

The bundle mirrors the repository layout the agent code expects, so nothing in
``src/tracelens`` needs to know it is running on a server:

    .deploy/server.py, web/, compat/        the demo service and its page
    .deploy/src/tracelens/                  the unchanged agent code
    .deploy/model-settings.env              model settings and key, copied from the repository .env
    .deploy/benchmark/cases/<id>/case.json  case definitions
    .deploy/snapshots/<id>.tar.gz           pristine buggy snapshots (no .git, no caches)
    .deploy/recorded/<mode>/<workflow>/<case>.json   runs and scores from the evaluation

Reference patches are left out on purpose: the hosted agent must not be able to read the
answer. Run ``online_demo/server.py`` from the bundle to serve the demo on one port.

    .venv/Scripts/python.exe scripts/export_online_demo.py
"""
from __future__ import annotations

import json
import shutil
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / ".deploy"
SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", ".mypy_cache", ".tox", ".idea"}
REQUIREMENTS = ["langgraph>=1.2,<2", "langchain-core>=1.9,<2", "langchain-openai>=1.8,<2",
                "python-dotenv>=1.0", "pydantic>=2.6"]
WORKFLOWS = ("one_shot", "one_shot_retrieved", "tracelens")


def _ignore(_dir: Path, names: list[str]) -> set[str]:
    return {n for n in names if n in SKIP_DIRS or n.endswith(".egg-info") or n.endswith((".pyc", ".pyo"))}


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def _snapshot(workspace: Path, target: Path) -> int:
    """Tar the workspace contents at the top level, without version control or caches."""
    target.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with tarfile.open(target, "w:gz") as tf:
        for p in sorted(workspace.rglob("*")):
            rel = p.relative_to(workspace)
            if any(part in SKIP_DIRS or part.endswith(".egg-info") for part in rel.parts):
                continue
            if p.is_symlink() or not p.is_file() or p.suffix in {".pyc", ".pyo"}:
                continue
            tf.add(p, arcname=rel.as_posix(), recursive=False)
            n += 1
    return n


def main() -> None:
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    shutil.copytree(ROOT / "src" / "tracelens", OUT / "src" / "tracelens", ignore=_ignore)
    shutil.copy2(ROOT / ".env", OUT / "model-settings.env")
    demo = ROOT / "online_demo"
    shutil.copy2(demo / "server.py", OUT / "server.py")
    for name in ("web", "compat"):
        shutil.copytree(demo / name, OUT / name)
    if (demo / "live_cases.json").exists():
        shutil.copy2(demo / "live_cases.json", OUT / "live_cases.json")
    _write(OUT / "requirements.txt", "\n".join(REQUIREMENTS) + "\n")

    cases = sorted(d for d in (ROOT / "benchmark" / "cases").iterdir() if (d / "case.json").exists())
    files = snapshots = 0
    for d in cases:
        cid = d.name
        dest = OUT / "benchmark" / "cases" / cid / "case.json"
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(d / "case.json", dest)
        snapshots += 1
        files += _snapshot(ROOT / "benchmark" / "workspaces" / cid, OUT / "snapshots" / f"{cid}.tar.gz")

    runs = 0
    for mode, results in (("full", "results"), ("symptom_only", "results_symptom_only")):
        base = ROOT / results
        for wf in WORKFLOWS:
            for p in sorted((base / "runs" / wf).glob("*.json")):
                run = json.loads(p.read_text(encoding="utf-8"))
                if "error" in run or not run.get("diagnosis"):
                    continue
                score_p = base / "scores" / wf / p.name
                score = json.loads(score_p.read_text(encoding="utf-8")) if score_p.exists() else None
                _write(OUT / "recorded" / mode / wf / p.name, json.dumps({"run": run, "score": score}, ensure_ascii=False))
                runs += 1

    size = sum(f.stat().st_size for f in OUT.rglob("*") if f.is_file())
    print(f"bundle: {OUT} | {len(cases)} cases, {snapshots} snapshots ({files} files), {runs} recorded runs, {size / 1e6:.1f} MB")
    leaked = [p.name for p in (OUT / "benchmark" / "cases").rglob("*") if "gold" in p.name or "patch" in p.name]
    if leaked:
        raise SystemExit(f"reference material found in the bundle: {leaked}")
    # Case environments and unpacked repositories are created where the service runs; one built
    # here would be uploaded and would not work on a server of another platform.
    stale = [d.name for d in (OUT / "benchmark").iterdir() if d.name != "cases"]
    if stale:
        raise SystemExit(f"run-time directories found in the bundle: {stale}")


if __name__ == "__main__":
    main()
