"""Generate pages 08-16 of the TraceLens deck from gen_helpers."""
from pathlib import Path
from gen_helpers import bar, body, bullets, card, chart, col, data_row, frame, hl_row, header_cells, row, st, table, text

OUT = Path(__file__).resolve().parent / "slides"
DIMS = ["Fault location", "Failure mechanism", "Evidence relevance", "Uncertainty", "Core score"]
FULL = [["Dimension", "One-shot", "One-shot + retrieval", "TraceLens"], ["Fault location", 2.36, 2.64, 3.00], ["Failure mechanism", 2.50, 2.79, 3.00],
        ["Evidence relevance", 1.71, 2.00, 2.86], ["Uncertainty", 2.00, 2.00, 2.00], ["Core score", 6.86, 7.43, 8.00]]
SYM = [["Dimension", "One-shot", "One-shot + retrieval", "TraceLens"], ["Fault location", 2.50, 2.64, 3.00], ["Failure mechanism", 2.36, 2.14, 2.64],
       ["Evidence relevance", 1.29, 1.93, 2.79], ["Uncertainty", 2.00, 2.00, 2.00], ["Core score", 6.86, 6.64, 7.79]]


def score_table(d):
    cells = [header_cells(["Mean score (n = 14)", "One-shot", "One-shot + retrieval", "TraceLens"])]
    for r in d[1:]:
        cells.append(data_row([r[0], f"{r[1]:.2f}", f"{r[2]:.2f}", f"{r[3]:.2f}"], aligns=["left", "center", "center", "center"]))
    return table(cells, 17, height="100%")


def results_page(n, title, data, insight, kpi):
    ch = chart(data, height=330)
    kpis = row([card(k[0], k[1], "#1E4FA8", "#F7F9FC", 24, 16) for k in kpi], height=150, gap=16)
    tb = "        <Box " + st({"height": "290px", "width": 700, "padding": "12px 16px", "background": "#F7F9FC", "border": "1px solid #D6DCE5", "borderRadius": 8}) + ">\n            " + score_table(data).replace("\n", "\n            ") + "\n        </Box>\n"
    right = col([text(insight, 19, "#1A2230", lh=1.5), bar("Whiskers omitted: see the next page for paired differences and confidence intervals.", "#E8EFF8", "#0E3F8C", 17)], gap=18)
    b = body(row([kpis]) + row([tb, right], height=330, gap=40), pad_top=16, gap=20)
    return frame(title, n, b)


# ---------------- 08 evaluation setup
cards8 = [
    ("Benchmark", "14 real bugs from BugsInPy: youtube-dl (6), thefuck (4), tqdm (2), PySnooper (2). Each has the buggy and fixed commits and the test that separates them. All were re-verified locally. The judge is deepseek-v4-pro, a different model."),
    ("Three workflows, one model", "One-shot: the failure report only. One-shot + retrieval: the report plus the initial evidence set TraceLens starts from. TraceLens: the agentic loop. All use deepseek-flash at temperature 0, so only the workflow differs."),
    ("Two report conditions", "Full report: the captured test output, which usually contains a stack trace naming the failing function. Symptom-only: the same report with every stack frame removed, leaving the test source and the failure message."),
]
rub = [header_cells(["Dimension", "Max", "How it is scored"])]
for d, m, h in [("Fault location", "3", "Deterministic against the reference fix: file and function (3), file only (2), related function in another file (1)"),
                ("Failure mechanism", "3", "Judge: faulty operation and causal chain (3), operation only (2), vague (1), wrong (0)"),
                ("Evidence relevance", "3", "Judge on the citations made: all exist and directly support (3), some indirect (2), unrelated or missing (1), none (0)"),
                ("Uncertainty", "2", "Judge: names what is unknown and a live alternative (2), generic hedging (1), none (0)")]:
    rub.append(data_row([d, m, h], aligns=["left", "center", "left"]))
b8 = body(row([card(*c) for c in cards8], height=258) + row([table(rub, 16, height="100%")], height=262), gap=20)
(OUT / "08.slide").write_text(frame(8, "Evaluation setup", "Evaluation setup", b8) if False else frame("Evaluation setup", 8, b8), encoding="utf-8", newline="\n")

# ---------------- 09 / 10 results
(OUT / "09.slide").write_text(results_page(9, "Results with the full report", FULL,
    "TraceLens scores 10.86 of 11. It locates every fault and explains every mechanism correctly; it loses points only on two indirect citations. Evidence relevance is not a like-for-like comparison, because one-shot can only cite the report. The fair comparison is the core score, location plus mechanism plus uncertainty: 6.86, 7.43 and 8.00.",
    [("10.86", "TraceLens, total out of 11"), ("8.00", "TraceLens, core score out of 8"), ("10 / 1", "cases won against one-shot, lost")]), encoding="utf-8", newline="\n")
(OUT / "10.slide").write_text(results_page(10, "Results without the stack trace", SYM,
    "Removing the stack frames makes the task harder for everyone and breaks the ceiling. TraceLens drops to 10.57: on one bug its mechanism is wrong, which is the case on the next pages. The retrieval baseline falls further (8.57 against 9.43), because the stack frames it used to see are gone. TraceLens still locates every fault correctly and keeps a clear lead on the total.",
    [("10.57", "TraceLens, total out of 11"), ("7.79", "TraceLens, core score out of 8"), ("12 / 1", "cases won and lost against one-shot + retrieval")]), encoding="utf-8", newline="\n")

# ---------------- 11 paired comparison and cost
pairs = [header_cells(["Comparison", "Mean difference", "95% CI", "Wins", "Losses", "Sign-test p"])]
for label, d, ci, w, l, p in [
    ("Full report · TraceLens − one-shot · total", "+2.29", "[+1.14, +3.43]", "10", "1", "0.012"),
    ("Full report · TraceLens − one-shot · core", "+1.14", "[+0.43, +1.93]", "6", "0", "0.031"),
    ("Full report · TraceLens − one-shot + retrieval · total", "+1.43", "[+0.93, +2.00]", "12", "0", "0.0005"),
    ("Full report · TraceLens − one-shot + retrieval · core", "+0.57", "[+0.14, +1.07]", "5", "0", "0.063"),
    ("Symptom-only · TraceLens − one-shot · total", "+2.43", "[+1.00, +3.71]", "11", "1", "0.006"),
    ("Symptom-only · TraceLens − one-shot · core", "+0.93", "[+0.00, +2.00]", "7", "1", "0.070"),
    ("Symptom-only · TraceLens − one-shot + retrieval · total", "+2.00", "[+0.86, +3.07]", "12", "1", "0.003"),
    ("Symptom-only · TraceLens − one-shot + retrieval · core", "+1.14", "[+0.21, +2.07]", "8", "1", "0.039"),
]:
    pairs.append(data_row([label, d, ci, w, l, p], aligns=["left", "center", "center", "center", "center", "center"]))
cost = [header_cells(["Per case, full report", "Model calls", "Tokens", "Tool calls", "Seconds", "Citations"]),
        data_row(["One-shot", "1.0", "2,287", "0", "4", "report only"]),
        data_row(["One-shot + retrieval", "1.0", "3,899", "0", "3", "24"], True),
        hl_row(["TraceLens", "6.4", "35,532", "4.3", "22", "70, all valid"], ["left", "center", "center", "center", "center", "center"])]
b11 = body(row([table(pairs, 15, height="100%")], height=318, gap=16) + row([table(cost, 16, height="100%")], height=140, gap=16) +
          row([text("TraceLens has the higher total in 10 of 14 cases against one-shot and 12 of 14 against one-shot + retrieval, and loses one case to each. The core-score difference is significant against one-shot with the full report and against one-shot + retrieval without it. The price is about 15 times the tokens and 18 extra seconds per case.", 16, "#1A2230", lh=1.4)], height=66, gap=16), gap=16)
(OUT / "11.slide").write_text(frame("Paired comparison and cost", 11, b11), encoding="utf-8", newline="\n")

# ---------------- 12 walkthrough
wt = [header_cells(["Round", "Tool calls and what they returned", "Hypotheses after the round"])]
for r, calls, hyp in [
    ("Start", "Initial retrieval: repository map, the failing test source and the code around the stack frame", "Four hypotheses: presence check in match_str (H1), boolean special-casing (H2), operator mis-parsing (H3), the test is wrong (H4)"),
    ("1", "find_symbol locates match_str; run_tests reproduces the assertion", "H4 contradicted: the test fails exactly as reported"),
    ("2", "inspect_file reads match_str, which only delegates; a probe shows False and 0 match but None does not", "H2 supported after the first reading of the probe, H1 contradicted"),
    ("3", "find_symbol and search_code look for boolean handling and find none", "H2 contradicted: there is no special-casing in the code"),
    ("4", "inspect_file reads _match_one and its unary-operator table; a second probe confirms presence semantics", "H1 supported, all others contradicted; the loop stops"),
    ("Report", "Location utils.py::_match_one, confidence 0.9, five citations", "Judge: location 3/3, mechanism 3/3, evidence 3/3"),
]:
    wt.append(data_row([r, calls, hyp], aligns=["center", "left", "left"]) if r != "Report" else hl_row([r, calls, hyp], ["center", "left", "left"]))
b12 = body(row([table(wt, 15, height="100%")], height=328) + row([col([text("What to look at", 21, "#0E3F8C", "bold"), text("The agent first blamed the calling function named on the stack. The probe in round 2 contradicted that, and the source read in round 4 moved the fault one level deeper, to the table that maps a bare field name to a presence check. Its judgement of H1 wobbled between rounds 2 and 4; the trace records each change.", 17, "#1A2230", lh=1.4)], flex=True),
    col([text("Cost of this investigation", 21, "#0E3F8C", "bold"), text("Four rounds, eight tool calls (one test run, two probes), six model calls, about 33,000 tokens and 23 seconds.", 17, "#1A2230", lh=1.4)], flex=True)], height=200))
(OUT / "12.slide").write_text(frame("Walkthrough: youtube-dl bug 1", 12, b12), encoding="utf-8", newline="\n")

# ---------------- 13 failure case
left13 = card("What happened on youtube-dl-2", "Symptom: one audio format is missing from the seven formats the test expects. TraceLens located the fault correctly in _parse_mpd_formats and its probes even showed the same format_id on a video and on an audio representation. But it explained the symptom with the wrong mechanism: it assumed the audio format was dropped by a guard or a swallowed exception, while the reference fix shows it was overwritten, because the old code merges formats that share an id. Judge score: mechanism 0 of 3, total 7 of 11.", "#D9534F", "#FFFFFF")
right13 = card("Why we still count this as the desired behaviour", "The diagnosis was wrong, and the agent's own evidence contradicted it. What matters for our purpose is what the report did next: it gave the diagnosis a confidence of 0.55, stated that the code path that discards the format was never observed, and listed alternatives that include the right family of causes. A wrong answer that announces itself as unverified is safer than a confident one. It also shows the limits: the agent does not always reason correctly about the evidence it has collected.", "#0E3F8C", "#F7F9FC")
b13 = body(row([left13, right13], height=400) + bar("Grounded citations guarantee that a claim refers to something real. They do not guarantee that the claim drawn from it is correct; that is why the report carries a confidence score and an explicit list of what was not verified.", "#E8EFF8", "#0E3F8C", 19))
(OUT / "13.slide").write_text(frame("When TraceLens is wrong", 13, b13), encoding="utf-8", newline="\n")

# ---------------- 14 limitations
lim_l = ("Limitations of the study", ["Small, well-known benchmark: 14 bugs from four popular repositories whose fixes are public and may be in the model's training data. That could help every workflow equally, but we cannot measure it.",
           "Model-based judging: three of four dimensions are scored by a language model. It works from the reference fix, but it can be lenient: it gave partial credit to one-shot citations that only restate the report. Fault location and citation grounding are checked by code, not by the judge.",
           "Single runs: each workflow was run once per case at temperature 0, so run-to-run variance is not measured."])
lim_r = ("Limitations of the method", ["The rubric rewards what the agent is built to do. Evidence relevance cannot be won by a baseline, and all workflows were asked for an uncertainty statement, which is why that dimension does not separate them.",
           "Fault location is scored at file and function level with a ten-line tolerance for line ranges.",
           "The tools are read-only inspection plus small probes. TraceLens does not edit code, attach a debugger or bisect commits, and the benchmark projects are small and pure Python."])
b14 = body(row([col([text(lim_l[0], 24, "#0E3F8C", "bold")] + bullets(lim_l[1], 19), gap=14), col([text(lim_r[0], 24, "#0E3F8C", "bold")] + bullets(lim_r[1], 19), gap=14)], height=470) + bar("Next steps: more and newer bugs, repeated runs, a larger and open model, and tools that can bisect a failing change.", "#E8EFF8", "#0E3F8C", 19))
(OUT / "14.slide").write_text(frame("Limitations", 14, b14), encoding="utf-8", newline="\n")

# ---------------- 15 conclusion
kpis = [("10.86 / 11", "with the full report, against 8.57 for one-shot"), ("10.57 / 11", "without the stack trace, against 8.14"), ("134 / 134", "citations resolve to stored evidence"), ("15 ×", "the tokens of a one-shot answer, 22 seconds per case")]
b15 = body(row([card(k[0], k[1], "#1E4FA8", "#F7F9FC", 30, 16) for k in kpis], height=150, gap=16) + row([col([text("What we conclude", 23, "#0E3F8C", "bold")] + bullets([
    "With the same model, an investigation before the diagnosis improves every dimension we can compare.",
    "Grounding is cheap to enforce: numbered evidence and a citation check remove every invented reference.",
    "The agent is not always right; its recorded investigation shows a reader when it is not."], 18)), col([text("What TraceLens is", 23, "#0E3F8C", "bold")] + bullets([
    "A LangGraph state machine with seven nodes, six sandboxed tools and fixed budgets.",
    "A reproducible harness for 14 BugsInPy bugs, with one environment per bug.",
    "A Streamlit viewer that replays every investigation and can start a new one."], 18))], height=276) + bar("Project page, source code, all traces and the blind human-rating sheet are in the repository.", "#0E3F8C", "#FFFFFF", 18))
(OUT / "15.slide").write_text(frame("Conclusion", 15, b15), encoding="utf-8", newline="\n")

# ---------------- 16 thank you
b16 = ("    <Box " + st({"height": "600px", "justifyContent": "center", "alignItems": "center", "gap": 22}) + ">\n"
       "        " + text("Thank you", 60, "#0E3F8C", "bold", 1.15) + "\n"
       "        " + text("Questions are welcome. Every number in this talk can be regenerated from the recorded runs in the repository.", 24, "#1A2230") + "\n"
       "        " + text("ZHAO Yuqi · ZHANG Qinan · IERG 5050 · The Chinese University of Hong Kong · December 2026", 20, "#4A5568") + "\n    </Box>\n")
(OUT / "16.slide").write_text(frame("TraceLens", 16, b16), encoding="utf-8", newline="\n")
print("generated 08-16")
