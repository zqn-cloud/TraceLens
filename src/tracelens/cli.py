"""Command line interface.

    tracelens benchmark setup [CASE ...]   rebuild workspaces + environments, verify bugs
    tracelens run CASE [--workflow tracelens|one_shot|one_shot_retrieved]
    tracelens eval [--workflows ...] [--cases ...]   run + score + summarise
    tracelens score                            (re-)score existing runs
    tracelens ui                               Streamlit trace viewer
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import typer

from .agent.graph import Limits
from .benchmark import load_cases, setup_case, verify_case, build_venv, build_workspaces
from .eval import runner
from .llm import describe_model

app = typer.Typer(help="TraceLens: evidence-grounded root cause analysis agent")
benchmark_app = typer.Typer(help="Benchmark preparation")
app.add_typer(benchmark_app, name="benchmark")


@benchmark_app.command("setup")
def benchmark_setup(cases: list[str] = typer.Argument(None), rebuild_env: bool = typer.Option(False, help="Recreate virtualenvs")):
    """Clone upstream repos, build buggy/fixed workspaces and virtualenvs, verify every bug."""
    selected = load_cases(cases or None)
    if not selected:
        typer.echo("no matching cases")
        raise typer.Exit(1)
    failed = 0
    for c in selected:
        try:
            build_workspaces(c)
            build_venv(c, rebuild=rebuild_env)
            s = verify_case(c)
            ok = s["reproduced"]
        except Exception as e:  # noqa: BLE001
            ok = False
            typer.echo(f"{c.case_id}: ERROR {str(e)[-500:]}")
        failed += 0 if ok else 1
        typer.echo(f"{c.case_id}: {'reproduced' if ok else 'NOT reproduced'}")
    raise typer.Exit(1 if failed else 0)


@app.command()
def run(case_id: str, workflow: str = typer.Option("tracelens", help="tracelens | one_shot | one_shot_retrieved"),
        max_rounds: int = 6, max_tool_calls: int = 20):
    """Investigate one case and print the diagnosis."""
    cases = {c.case_id: c for c in load_cases()}
    if case_id not in cases:
        typer.echo(f"unknown case {case_id}; available: {', '.join(sorted(cases))}")
        raise typer.Exit(1)
    typer.echo(json.dumps(describe_model()))
    res = runner.run_case(cases[case_id], workflow, limits=Limits(max_rounds=max_rounds, max_tool_calls=max_tool_calls))
    if "error" in res:
        typer.echo(f"FAILED: {res['error']}")
        raise typer.Exit(1)
    d = res["diagnosis"]
    typer.echo(f"\nFault location: {d['fault_location']['file']}::{d['fault_location']['function']} ({d['fault_location']['line_range']})")
    typer.echo(f"Mechanism: {d['failure_mechanism']}")
    typer.echo(f"Confidence: {d['confidence']}  | rounds: {len(res['hypothesis_log'])} tool calls: {len(res['tool_calls'])} tokens: {res['usage']['total_tokens']}")


@app.command()
def eval(workflows: list[str] = typer.Option(["one_shot", "one_shot_retrieved", "tracelens"], help="Workflows to run"),
         cases: list[str] = typer.Option([], help="Case ids (default: all)"), max_rounds: int = 6, max_tool_calls: int = 20,
         score_only: bool = typer.Option(False, help="Skip running; score existing runs"),
         report_mode: str = typer.Option("full", help="full: report with stack trace | symptom_only: stack frames removed"),
         resume: bool = typer.Option(False, help="Skip (workflow, case) pairs that already have a successful run")):
    """Run every workflow on every case, score with the rubric, and summarise."""
    selected = load_cases(cases or None)
    if report_mode != "full":
        runner.set_results_dir(runner.ROOT / f"results_{report_mode}")
    typer.echo(json.dumps({**describe_model(), "report_mode": report_mode, "results_dir": str(runner.RESULTS)}))
    if not score_only:
        for wf in workflows:
            for c in selected:
                out = runner.RESULTS / "runs" / wf / f"{c.case_id}.json"
                if resume and out.exists() and "error" not in json.loads(out.read_text(encoding="utf-8")):
                    typer.echo(f"= {wf} / {c.case_id} (kept)")
                    continue
                typer.echo(f"-> {wf} / {c.case_id}")
                res = runner.run_case(c, wf, limits=Limits(max_rounds=max_rounds, max_tool_calls=max_tool_calls), report_mode=report_mode)
                if "error" in res:
                    typer.echo(f"   FAILED: {res['error']}")
                else:
                    d = res["diagnosis"]
                    typer.echo(f"   {d['fault_location']['file']}::{d['fault_location']['function']} tokens={res['usage']['total_tokens']} tools={len(res['tool_calls'])}")
    for wf in workflows:
        for c in selected:
            s = runner.score_case(c, wf)
            typer.echo(f"score {wf} / {c.case_id}: total={s.get('total')} loc={s.get('location', {}).get('score')}")
    agg, md = runner.summarise(runner.load_scores(), Path(runner.RESULTS / "summary.md"))
    figs = runner.make_figures(agg)
    typer.echo(md)
    typer.echo(f"figures: {', '.join(str(p) for p in figs)}")
    write_stats(Path(runner.RESULTS))


def write_stats(results_dir: Path) -> None:
    from .eval.stats import analyse, to_markdown
    st = analyse(results_dir)
    (results_dir / "stats.md").write_text(to_markdown(st), encoding="utf-8")
    typer.echo(str(results_dir / "stats.md"))


@app.command()
def stats(report_mode: str = typer.Option("full", help="full | symptom_only")):
    """Bootstrap intervals and paired tests for an existing experiment."""
    results_dir = runner.ROOT / ("results" if report_mode == "full" else f"results_{report_mode}")
    write_stats(results_dir)


@app.command()
def score():
    """Re-score all existing runs."""
    for wf_dir in sorted((runner.RESULTS / "runs").glob("*")):
        wf = wf_dir.name
        for c in load_cases():
            if (wf_dir / f"{c.case_id}.json").exists():
                s = runner.score_case(c, wf)
                typer.echo(f"{wf} / {c.case_id}: total={s.get('total')}")
    agg, md = runner.summarise(runner.load_scores(), Path(runner.RESULTS / "summary.md"))
    runner.make_figures(agg)
    typer.echo(md)


@app.command()
def ui(port: int = 8501):
    """Launch the Streamlit investigation-trace viewer."""
    app_path = Path(__file__).parent / "ui" / "app.py"
    raise typer.Exit(subprocess.call([sys.executable, "-m", "streamlit", "run", str(app_path), f"--server.port={port}", "--server.headless=true"]))


if __name__ == "__main__":
    app()
