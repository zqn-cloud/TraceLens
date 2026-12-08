"""Create a blind human-rating packet from recorded runs.

    python scripts/make_blind_packet.py [--report-mode full|symptom_only] [--seed 7]

Writes
    results/human_eval/packet.csv   one row per diagnosis, workflow name removed, order shuffled
    results/human_eval/key.csv     the mapping from item_id to case and workflow (do not look before rating)

Raters fill the empty score columns in packet.csv; `python scripts/make_blind_packet.py --summarise`
then aggregates the finished sheets (one per rater) into results/human_eval/summary.csv.
"""
from __future__ import annotations

import argparse
import csv
import random
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "human_eval"
WF = ["one_shot", "one_shot_retrieved", "tracelens"]
SCORE_COLS = ["location_correct_0_3", "mechanism_correct_0_3", "claims_supported_0_3", "overall_useful_1_5", "would_trust_1_5", "comment"]


def build(mode: str, seed: int) -> None:
    results = ROOT / ("results" if mode == "full" else f"results_{mode}")
    rows = []
    for wf in WF:
        for p in sorted((results / "runs" / wf).glob("*.json")):
            run = __import__("json").loads(p.read_text(encoding="utf-8"))
            if "error" in run:
                continue
            d = run["diagnosis"]
            loc = d["fault_location"]
            u = d.get("uncertainty", {})
            rows.append({
                "case_id": run["case_id"], "workflow": wf,
                "bug_report": run.get("bug_report") or (ROOT / "benchmark" / "cases" / run["case_id"] / "bug_report.md").read_text(encoding="utf-8"),
                "diagnosis_location": f"{loc.get('file', '?')} :: {loc.get('function') or '?'} (lines {loc.get('line_range', '?')})",
                "diagnosis_mechanism": d["failure_mechanism"],
                "diagnosis_confidence": d.get("confidence", ""),
                "diagnosis_uncertainty": f"{u.get('summary', '')} Not verified: {'; '.join(u.get('unverified', []) or ['—'])}. Alternatives: {'; '.join(u.get('alternatives', []) or ['—'])}.",
                "diagnosis_evidence": "\n".join(f"[{c.get('evidence_id')}] {c.get('claim', '')}" for c in d.get("evidence", [])) or "(no citations)",
            })
    random.Random(seed).shuffle(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "packet.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["item_id", "case_id", "bug_report", "diagnosis_location", "diagnosis_mechanism", "diagnosis_confidence",
                    "diagnosis_evidence", "diagnosis_uncertainty", *SCORE_COLS])
        for i, r in enumerate(rows, 1):
            w.writerow([f"item_{i:02d}", r["case_id"], r["bug_report"], r["diagnosis_location"], r["diagnosis_mechanism"],
                        r["diagnosis_confidence"], r["diagnosis_evidence"], r["diagnosis_uncertainty"], *[""] * len(SCORE_COLS)])
    with open(OUT / "key.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["item_id", "case_id", "workflow"])
        for i, r in enumerate(rows, 1):
            w.writerow([f"item_{i:02d}", r["case_id"], r["workflow"]])
    (OUT / "README.txt").write_text(
        "Blind human rating\n==================\n\n"
        f"packet.csv holds {len(rows)} diagnoses of {len({r['case_id'] for r in rows})} bugs in random order. Each rater works on their own copy\n"
        "(for example packet_rater1.csv and packet_rater2.csv): read the bug report and the diagnosis, then fill the score columns.\n"
        "  location_correct_0_3  3 = the named file and function are where the fix goes; 2 = right file, wrong function; 1 = wrong file, related function; 0 = wrong\n"
        "  mechanism_correct_0_3  3 = the faulty operation and the chain to the symptom are right; 2 = operation right, chain missing; 1 = vague; 0 = wrong\n"
        "  claims_supported_0_3  3 = every cited item exists and supports the diagnosis; 2 = all exist, some only indirect; 1 = mostly unrelated or missing; 0 = no citation\n"
        "  overall_useful_1_5  would this diagnosis help an engineer fix the bug?\n"
        "  would_trust_1_5  does the diagnosis make clear what was verified and what was not?\n"
        "To check a diagnosis, open the buggy snapshot under benchmark/workspaces/<case_id> ; the fix is in benchmark/cases/<case_id>/gold_patch.diff\n"
        "(look at it only after scoring that case). Do not open key.csv before you finish.\n"
        "When both sheets are complete:  python scripts/make_blind_packet.py --summarise\n", encoding="utf-8")
    print(f"wrote {OUT / 'packet.csv'} ({len(rows)} items) and key.csv")


def summarise() -> None:
    key = {r["item_id"]: r for r in csv.DictReader(open(OUT / "key.csv", encoding="utf-8-sig"))}
    per: dict = defaultdict(lambda: defaultdict(list))
    raters = 0
    for sheet in sorted(OUT.glob("packet_rater*.csv")):
        raters += 1
        for r in csv.DictReader(open(sheet, encoding="utf-8-sig")):
            wf = key[r["item_id"]]["workflow"]
            for col in SCORE_COLS[:-1]:
                v = (r.get(col) or "").strip().replace(",", ".")
                if v:
                    try:
                        per[wf][col].append(float(v))
                    except ValueError:
                        pass
    with open(OUT / "summary.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["workflow", "n_ratings", *SCORE_COLS[:-1]])
        for wf in WF:
            row = [wf, max((len(v) for v in per[wf].values()), default=0)]
            row += [round(sum(per[wf][c]) / len(per[wf][c]), 2) if per[wf][c] else "" for c in SCORE_COLS[:-1]]
            w.writerow(row)
    print(f"{raters} rater sheet(s) summarised into {OUT / 'summary.csv'}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--report-mode", default="symptom_only")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--summarise", action="store_true")
    a = ap.parse_args()
    summarise() if a.summarise else build(a.report_mode, a.seed)
