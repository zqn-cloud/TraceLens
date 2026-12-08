# TraceLens — speaker script for the 25-minute recording

Total: about 20 minutes of narration plus a 5-minute live demo. Split the pages between the two of you
as you like; the suggested split is pages 1–7 (speaker A), 8–16 (speaker B). Times are targets.

Recording setup: 1280×720 or 1920×1080, share the screen, keep the terminal font at 18pt or larger.

Before recording, in `D:\CUHK\Term3\IERG\Project\tracelens`:

```powershell
.\.venv\Scripts\python.exe -m tracelens.ui --help   # not needed; the viewer is started in the demo section
```

---

## Pages 1–2 — Opening and motivation (2:30)

**[Page 1: cover]**

Hello, we are ZHAO Yuqi and ZHANG Qinan, and this is TraceLens, our project for IERG 5050. TraceLens is an agent for
software root cause analysis: you give it a failing test and a buggy repository, and it investigates the failure and
tells you where the fault is, why it happens, and how sure it is.

**[Page 2: why one-shot is not enough]**

We started from a simple observation. If you ask a language model to explain a test failure, you get a fluent answer
whether or not it is right. Nothing in the text tells you which statements were checked against the code and which were
guessed.

Here is a real example from our experiments. The failing test says: filtering on `is_live` with the value False should
return False, and the test fails because the function returned True. A one-shot diagnosis claimed that the function uses
truthiness and wrongly returns False. That is the opposite of what the output says. It also cited three pieces of
evidence with identifiers like `report:traceback`. Those identifiers do not exist anywhere: the model invented them for
parts of its own prompt. The judge gave the mechanism zero out of three.

Engineers do not work this way. They read the trace, open the code, form a hypothesis, run a quick experiment, and change
their mind when the result disagrees. Those steps are what make the final explanation trustworthy, and that is what we
tried to keep. Our research question is on the left: does an agent that must collect evidence before it may claim anything
produce better diagnoses than the same model answering in one shot, and at what cost.

---

## Pages 3–5 — Problem and approach (4:30)

**[Page 3: problem definition]**

The problem has a precise shape. The input is a failure report, meaning the source of the failing test and the captured
output, and a snapshot of the repository at the commit where the test fails. The reference fix is never shown to any
workflow. The output is a diagnosis in four parts: the fault location, the failure mechanism, citations to the evidence
that supports each claim, and an uncertainty statement with a confidence score, the things that were not verified, and
the alternatives that are still plausible.

We care about three properties. The diagnosis should be correct with respect to the reference fix. It should be grounded,
which means that statements about the code refer to something observed in the snapshot, not to code the model imagined.
And it should be calibrated, so that a reader can tell how much was verified and how much is still a guess. A one-shot
model can produce the first two parts from the text of the report. TraceLens is built so that the last two exist, because
the diagnosis is the end product of a recorded investigation.

**[Page 4: the investigation loop]**

This is the loop. It is a state machine built with LangGraph. The blue nodes are model calls; the orange node is the only
place where code runs, and it only runs a fixed set of tools.

Five ideas make it work. First, every observation is stored once and given an ID, so a file listing, a source excerpt, a
test run and a probe result all become entries E1, E2, E3 and so on. Second, after the first retrieval the agent writes up
to four competing hypotheses, each with a location, a mechanism, and the check that would test it. Third, each round it
requests up to three tool calls, and before each one it states which hypothesis the call serves and what output it expects
if that hypothesis is true. Fourth, when the results arrive, every hypothesis is marked supported, contradicted or untested,
with evidence IDs on both sides, and a contradicted hypothesis can be replaced. The loop stops when one hypothesis is
supported and the others are not, or when a budget is used up. Fifth, the report has to cite evidence by ID.

**[Page 5: evidence IDs and the citation audit]**

Why insist on IDs? Because a check outside the model can then verify them. The report asks for a citation for every
factual claim. A deterministic step looks each ID up in the store. Unknown IDs are reported back to the model and the
report is requested again; anything still unknown is removed before the diagnosis is returned. We call the ratio of
resolving citations to all citations the groundedness. Across both of our experiments TraceLens made 134 citations, and
all 134 resolved.

On the right is the evidence collected on the bug from page 2. The report says: the unary operator table defines an empty
operator as "value is not None", and cites E10, which is the source excerpt that shows exactly that. The audit confirms five
of five citations. This does not make the conclusion correct, but it guarantees that every claim points at something real.

---

## Pages 6–7 — Architecture and implementation (2:30)

**[Page 6: system architecture]**

The system has four parts. The agent core is a LangGraph graph with seven nodes and one typed state. The tool layer is a
workspace object bound to one case: file tools resolve every path inside the case snapshot and refuse anything outside
it, and execution tools start a subprocess in the case's own Python environment with a timeout and an output cap. The
model layer is a thin OpenAI-compatible client that records tokens for each node; all three workflows use the same model
at temperature zero, so the workflow is the only difference. The harness builds one environment per bug, runs every
workflow on every case into a JSON trace, scores the traces, and a Streamlit viewer replays them.

**[Page 7: tools, budgets and retrieval]**

The agent has six tools. Four are read-only: listing files, reading a numbered excerpt, a regular-expression search, and a
symbol search that uses Python's AST rather than text matching. Two run code: re-running the failing test, and a short
probe in the case's environment. Budgets cap the investigation at six rounds and twenty tool calls, and a call repeated
with the same arguments is not executed.

One design choice matters for the comparison. Before the first hypothesis, a deterministic retrieval step gathers the
repository map, code around the stack frames, the definitions of functions named on the stack, and the body of the
failing test. The same function feeds our second baseline, so the only difference between that baseline and TraceLens is
the iterative loop.

---

## Pages 8–11 — Evaluation (5:30)

**[Page 8: evaluation setup]**

We evaluate on 14 real bugs from BugsInPy across four projects: youtube-dl, thefuck, tqdm and PySnooper. Each case comes
with the buggy commit, the fixed commit and the test that separates them, and we re-verified every bug on our machine:
the test fails before the fix and passes after it.

We compare three workflows with the same model. One-shot sees only the failure report. One-shot plus retrieval also sees
the initial evidence set. TraceLens is the agent. We ran every workflow under two report conditions. The full report
contains the captured test output, which usually includes a stack trace that names the failing function. That makes
locating the fault easy, so we also built a symptom-only report by removing every stack frame, which leaves the test
source and the failure message.

The rubric has four dimensions, fixed before the first scored run. Fault location is scored deterministically against the
reference fix. Failure mechanism, evidence relevance and uncertainty are scored by a judge model that is different from
the model under test, sees the reference fix, and grades one anonymous diagnosis at a time.

**[Page 9: results with the full report]**

With the full report, TraceLens scores 10.86 out of 11, against 9.43 for one-shot with retrieval and 8.57 for one-shot.
It locates every fault and explains every mechanism correctly. It has the higher total in 10 of the 14 cases against
one-shot and loses one.

We have to be careful with one dimension. Evidence relevance cannot be compared like for like, because the one-shot
baseline never collects evidence, so its citations can only point back at the report. That is why we also report a core
score made of location, mechanism and uncertainty, the three dimensions every workflow can satisfy. There the numbers
are 6.86, 7.43 and 8.00 out of 8.

**[Page 10: results without the stack trace]**

With the stack frames removed, the task gets harder for everyone, and the ceiling breaks. TraceLens drops to 10.57,
because on one bug its mechanism is wrong; that is the case on the next pages. The retrieval baseline drops further, to
8.57 from 9.43, because the stack frames it used to rely on are gone. TraceLens still locates every fault correctly and
keeps a clear lead.

**[Page 11: paired comparison and cost]**

Because every workflow runs on every case, we can compare per case. The table shows the mean difference between TraceLens
and each baseline, with a bootstrap confidence interval, the number of wins and losses, and a sign test. On the total, the
intervals exclude zero in both conditions. On the core score, the advantage is significant against one-shot with the full
report, and against one-shot with retrieval without the stack trace; in the other two comparisons it points the same way,
but the interval is wider. With 14 cases, the sign test cannot produce a p-value below 0.0625 until at least six cases
differ, so we put more weight on the intervals.

The cost is in the lower table. TraceLens uses about 6 model calls and 35,000 tokens per case, which is roughly 15 times
the tokens of a one-shot answer, and takes about 22 seconds instead of 4.

---

## Page 12 — Walkthrough (1:30)

**[Page 12: youtube-dl bug 1]**

This is the bug from the beginning. The agent starts with four hypotheses: a presence check in the calling function, a
boolean special case, a parsing problem, and the possibility that the test itself is wrong. Running the test refutes the
last one. In round two it reads the calling function and finds that it only delegates, and a probe shows that False and
zero match while None does not. It first reads that as support for a boolean special case. In round three it searches for
boolean handling and finds none, so that hypothesis is contradicted. In round four it reads the inner function and its
operator table, and a second probe confirms the presence semantics. The first hypothesis is now supported, and the report
names the inner function with a confidence of 0.9.

Two things are worth noticing. The agent first blamed the function named on the stack, which is what a one-shot model
does. And its judgement wobbled between rounds two and four. The trace records every change, so a reader can see when and
why.

---

## Live demo in the Streamlit viewer (5:00)

Start the viewer a few minutes before you start recording, so that it is already open in the browser:

```powershell
cd D:\CUHK\Term3\IERG\Project\tracelens
.\.venv\Scripts\python.exe -m streamlit run src/tracelens/ui/app.py --server.port 8501 --server.headless=true
```

Open `http://localhost:8501`. Then, while recording:

1. **Compare workflows (1:00).** In the sidebar choose the case `youtube-dl-1`. Open the "Compare workflows" tab. Show the
   three diagnoses side by side and the rubric score under each. Switch the report condition at the top of the sidebar to
   "Symptom-only report" and show how the scores change.
2. **Timeline (0:30).** Select the TraceLens workflow and open the "Timeline" tab. Scroll through the steps; point out that
   the test run and the probes are listed with their results.
3. **Hypotheses (1:00).** Open the "Hypotheses" tab and move the "Show hypotheses as of round" selector from round 0 to
   round 4. Show the coloured status of each hypothesis changing. Click an evidence ID such as E7; the page jumps to the
   stored probe output.
4. **Tool calls (1:00).** Open the "Tool calls" tab. Expand a `run_python` call. Read out loud the "Prediction before
   running" line and then the output, and show that the prediction was testable.
5. **Report (0:30).** Open the "Report" tab. Show the groundedness line, the citations, and the uncertainty section.
6. **Live run (1:00, optional).** Choose the case `thefuck-6` and press "Run TraceLens on this case" in the sidebar. It
   takes about 20 to 40 seconds and costs a few cents of API credit. While it runs, say: "The model is proposing tool calls
   and the tools are running them; nothing the model writes is executed outside the sandbox." When it finishes, the page
   reloads with the new trace.

If the live run fails because of a network problem, say so and continue; the recorded traces are the evidence.

---

## Pages 13–16 — Failure, limitations, conclusion (3:00)

**[Page 13: when TraceLens is wrong]**

TraceLens is not always right, and we want to show a failure rather than hide it. This is the run without the stack trace.
On this bug, one audio format is missing from the output. TraceLens located the fault correctly, and its probes even showed the same format ID on a video and on
an audio representation. But it explained the symptom with the wrong mechanism: it assumed the audio format was dropped by
a guard or a swallowed exception, while the reference fix shows that it was overwritten, because the old code merges
formats that share an ID. The judge gave the mechanism zero.

What matters for our purpose is what the report did next. It gave the diagnosis a confidence of 0.55, stated that the code
path that discards the format was never observed, and listed alternatives that include the right family of causes.
Grounded citations guarantee that a claim refers to something real. They do not guarantee that the conclusion drawn from
it is correct, and that is why the report carries a confidence score and a list of what was not verified.

**[Page 14: limitations]**

The main limitations are on the left and right. The benchmark is small and well known: 14 bugs from popular repositories
whose fixes are public and may be in the training data of the model, which could help every workflow. Three of the four
dimensions are scored by a model; the judge is a different model that works from the reference fix, but it can be lenient,
and it gave partial credit to one-shot citations that only restate the report. Fault location and citation grounding do
not depend on the judge. We ran each workflow once per case. The rubric also rewards
what the agent is built to do: the one-shot baseline cannot collect evidence, and every workflow was asked for an uncertainty
statement, which is why that dimension does not separate them. Finally, the tools are read-only inspection plus small probes, and
the projects are small and pure Python.

**[Page 15: conclusion]**

To conclude: with the same model, an investigation before the diagnosis improved every dimension we can compare, and the
gain was largest where the report gave the least away. Grounding turned out to be cheap to enforce: a numbered evidence
store and a deterministic citation check made every citation resolve to stored evidence. And the agent is not always right,
but its recorded investigation shows a reader when it is not.

**[Page 16: thank you]**

Thank you. Questions are welcome, and every number in this presentation can be regenerated from the recorded runs in the
repository.

---

## Questions you should expect in the live Q&A

- **Why is the judge trustworthy?** It is a different model, it sees the reference fix, and it grades one diagnosis at a
  time without being told which workflow produced it. We also report the deterministic location score on its own, and we
  prepared a blind human-rating sheet for the two of us to check the judge.
- **Could the model have memorised these bugs?** Possibly, for every workflow alike. The symptom-only condition makes the
  report less revealing, and the baselines still fail on mechanism and evidence, so memorisation does not explain the
  gap. We cannot rule it out completely.
- **Is the evidence dimension fair?** Not against the one-shot baseline, which is why we report the core score. The
  comparison with one-shot plus retrieval on evidence is fair, because that baseline has an evidence store to cite.
- **Why LangGraph?** The investigation is a stateful loop with a conditional exit, which is exactly a state graph. Each
  node has one job and writes to a typed state, so the trace is a by-product of the design.
- **What happens if the agent runs out of budget?** It writes the report from the hypotheses it has, with the
  unverified ones listed under uncertainty. In our runs all 28 TraceLens investigations converged before the budget.
- **How would you scale this?** Larger repositories need a better repository map and a cheaper retrieval step, and
  compiled or multi-process code needs different tools.
