Blind human rating
==================

packet.csv holds 42 diagnoses of 14 bugs in random order. Each rater works on their own copy
(for example packet_rater1.csv and packet_rater2.csv): read the bug report and the diagnosis, then fill the score columns.
  location_correct_0_3  3 = the named file and function are where the fix goes; 2 = right file, wrong function; 1 = wrong file, related function; 0 = wrong
  mechanism_correct_0_3  3 = the faulty operation and the chain to the symptom are right; 2 = operation right, chain missing; 1 = vague; 0 = wrong
  claims_supported_0_3  3 = every cited item exists and supports the diagnosis; 2 = all exist, some only indirect; 1 = mostly unrelated or missing; 0 = no citation
  overall_useful_1_5  would this diagnosis help an engineer fix the bug?
  would_trust_1_5  does the diagnosis make clear what was verified and what was not?
To check a diagnosis, open the buggy snapshot under benchmark/workspaces/<case_id> ; the fix is in benchmark/cases/<case_id>/gold_patch.diff
(look at it only after scoring that case). Do not open key.csv before you finish.
When both sheets are complete:  python scripts/make_blind_packet.py --summarise
