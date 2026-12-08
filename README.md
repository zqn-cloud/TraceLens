# TraceLens

An evidence-grounded agent for software root cause analysis, built with LangGraph.

TraceLens takes a failing-test report and a buggy repository snapshot and investigates the failure
the way an engineer does: it forms competing hypotheses, inspects code and runs small probes with a
fixed set of sandboxed tools, records every observation as a numbered evidence item, marks each
hypothesis supported or contradicted by that evidence, and only then writes a diagnosis. The
diagnosis names the fault location and the failure mechanism, cites evidence by ID for every
factual claim, and states what was not verified.

## What is compared

The same model (DeepSeek V4.1-Flash (`deepseek-flash`), temperature 0) in three workflows:

| Workflow | Sees | Interactive |
|---|---|---|
| One-shot | the failure report | no |
| One-shot + retrieval | the report plus the initial evidence set TraceLens starts from | no |
| TraceLens | the report, and whatever it gathers with its tools | yes |

Both report conditions are evaluated: the full failure report (it contains the test output with
stack frames) and a symptom-only report from which every stack frame was removed.

## Headline results (14 bugs from BugsInPy)

Mean rubric total out of 11 (fault location 3, failure mechanism 3, evidence relevance 3, uncertainty 2),
judged by DeepSeek V4-Pro (`deepseek-v4-pro`) against the reference fix:

| Workflow | Full report | Symptom-only report |
|---|---|---|
| One-shot | 8.57 | 8.14 |
| One-shot + retrieval | 9.43 | 8.57 |
| **TraceLens** | **10.86** | **10.57** |

Evidence relevance cannot be compared like for like (the one-shot baseline can only cite the report), so
the "core" score of location + mechanism + uncertainty (max 8) is the fair comparison:
6.86 / 7.43 / 8.00 with the full report and 6.86 / 6.64 / 7.79 with the symptom-only report.
On the total, TraceLens is ahead of one-shot in 10 of 14 cases (sign-test p = 0.012) and of one-shot +
retrieval in 12 of 14 (p = 0.0005) with the full report, and in 11 of 14 (p = 0.006) and 12 of 14
(p = 0.003) without the stack trace.
TraceLens made 134 citations across both conditions; all of them resolve to stored evidence.
It costs about 35k tokens and 6 model calls per case, against about 2.3k tokens and 1 call for one-shot.

Full numbers, confidence intervals, paired tests, per-case results and a failure case are on the
project website (`docs/index.html`, open it in a browser) and in `results/stats.md` and
`results_symptom_only/stats.md`.

## Layout

```
src/tracelens/agent/       LangGraph workflow: state, nodes, prompts, retrieval
src/tracelens/baselines/   One-shot workflows
src/tracelens/eval/        Runner, rubric scoring, bootstrap and paired statistics
src/tracelens/tools/       Sandboxed code inspection and test execution
src/tracelens/reports.py   Report conditions (full / symptom-only)
src/tracelens/ui/          Streamlit trace viewer
benchmark/cases/           The 14 BugsInPy cases (buggy/fixed commits, tests, failure report, reference patch)
scripts/                   Benchmark export, website build, blind human-rating packet
results/                   Traces, scores, tables and figures, full report
results_symptom_only/      The same for the symptom-only report
results/human_eval/        Blind rating sheet for human evaluation
docs/                      Project website (open docs/index.html)
online_demo/               Web service that runs the agent live for a visitor (see Live demo)
slides/                    Presentation slides and speaker script
```

## Quick start

```bash
uv sync                                   # or: pip install -e .
cp .env.example .env                      # fill in OPENAI_API_KEY
tracelens benchmark setup                 # clones repos, builds buggy/fixed worktrees and one venv per bug, verifies every bug
tracelens run youtube-dl-1                # investigate one case and print the diagnosis
tracelens eval                            # all workflows x all cases, scoring, tables, figures, statistics
tracelens eval --report-mode symptom_only # the harder report condition
tracelens ui                              # Streamlit trace viewer on http://localhost:8501
python scripts/build_site.py              # rebuild docs/index.html from the recorded results
```

`tracelens run CASE --workflow one_shot` runs a baseline. `tracelens score` and `tracelens stats`
re-score and re-summarise existing runs without calling the model under test again.
`tracelens eval --resume` keeps existing successful runs and only runs what is missing.

## Live demo

`online_demo/` is a small web service that runs the agent for a visitor. A visitor picks a case,
a report condition and a workflow; the service restores the buggy snapshot in its sandbox, runs the
same code as the evaluation (same graph, prompts, tools and limits) and streams each model call,
tool call and graph node to the page. Recorded runs from the evaluation can be replayed next to a
live run, with their rubric scores. Live runs are not scored by the judge.

```bash
python scripts/check_live_cases.py      # which cases still fail for the right reason on a modern Python
python scripts/export_online_demo.py    # build the self-contained bundle in .deploy/ (not kept in git)
python .deploy/server.py                # serve the demo on http://localhost:8787 (PORT to change)
```

* The bundle holds the model key in `.deploy/model-settings.env`, which the server reads and never
  sends to the browser. Do not commit or share the bundle.
* The reference patches are not shipped, so the hosted agent cannot read the answer from disk.
* The benchmark pins Python 3.8 per case. The hosted service has one modern interpreter, so a case
  is offered live only if its test fails there with the same exception as in the benchmark
  (`online_demo/live_cases.json`, six cases); the other cases have recorded runs only.
* Live runs are limited to one at a time, six per visitor per ten minutes and 60 per day
  (`DEMO_DAILY_CAP`, `DEMO_IP_RUNS`), because each one calls the model on the owner's account.

## Reproduction notes

* Each bug gets its own virtual environment with the Python version the project used (3.8), built
  with `uv`. On Windows, set `UV_CACHE_DIR` and `TEMP` to a drive with a few GB free.
* The judge model is set with `JUDGE_MODEL` in `.env`; keep it different from `MODEL`.
* `tests/test_offline.py` exercises every workflow with a scripted model and needs no API key.
