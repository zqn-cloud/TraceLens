### Per-workflow means (95% bootstrap CI), n = 14 cases

| Workflow | Location /3 | Mechanism /3 | Evidence /3 | Uncertainty /2 | Core /8 | Total /11 |
|---|---|---|---|---|---|---|
| One-shot (report) | 2.50 [2.00, 2.86] | 2.36 [1.79, 2.86] | 1.29 [0.79, 1.86] | 2.00 [2.00, 2.00] | 6.86 [5.93, 7.57] | 8.14 [7.07, 9.21] |
| One-shot (report + retrieval) | 2.64 [2.36, 2.86] | 2.00 [1.43, 2.57] | 1.93 [1.71, 2.14] | 2.00 [2.00, 2.00] | 6.64 [5.86, 7.36] | 8.57 [7.79, 9.36] |
| TraceLens | 3.00 [3.00, 3.00] | 2.79 [2.36, 3.00] | 2.79 [2.57, 3.00] | 2.00 [2.00, 2.00] | 7.79 [7.36, 8.00] | 10.57 [9.93, 11.00] |

### Paired differences (TraceLens − baseline)

| Comparison | Mean diff | 95% CI | Wins / losses / ties | Sign-test p |
|---|---|---|---|---|
| TraceLens − One-shot (report) · total | +2.43 | [+1.00, +3.71] | 11 / 1 / 2 | 0.0063 |
| TraceLens − One-shot (report) · core | +0.93 | [+0.00, +2.00] | 7 / 1 / 6 | 0.0703 |
| TraceLens − One-shot (report) · location | +0.50 | [+0.14, +1.00] | 5 / 0 / 9 | 0.0625 |
| TraceLens − One-shot (report) · mechanism | +0.43 | [-0.29, +1.14] | 4 / 1 / 9 | 0.3750 |
| TraceLens − One-shot (report) · evidence | +1.50 | [+0.86, +2.07] | 11 / 1 / 2 | 0.0063 |
| TraceLens − One-shot (report + retrieval) · total | +2.00 | [+0.86, +3.07] | 12 / 1 / 1 | 0.0034 |
| TraceLens − One-shot (report + retrieval) · core | +1.14 | [+0.21, +2.07] | 8 / 1 / 5 | 0.0391 |
| TraceLens − One-shot (report + retrieval) · location | +0.36 | [+0.14, +0.64] | 5 / 0 / 9 | 0.0625 |
| TraceLens − One-shot (report + retrieval) · mechanism | +0.79 | [+0.00, +1.50] | 7 / 1 / 6 | 0.0703 |
| TraceLens − One-shot (report + retrieval) · evidence | +0.86 | [+0.57, +1.14] | 11 / 0 / 3 | 0.0010 |

### Cost per case (mean)

| Workflow | LLM calls | Tokens (in / out) | Tool calls | Test runs | Runtime s | Citations (invalid) |
|---|---|---|---|---|---|---|
| One-shot (report) | 1.0 | 1,581 (1,042 / 539) | 0.0 | 0.0 | 2.9 | 43 (0) |
| One-shot (report + retrieval) | 1.0 | 2,806 (2,378 / 428) | 0.0 | 0.0 | 2.6 | 17 (0) |
| TraceLens | 6.07 | 28,498 (25,162 / 3,336) | 4.07 | 0.79 | 19.5 | 64 (0) |

### Points lost

- **One-shot (report) · pysnooper-1** — location 2/3: predicted pysnooper/tracer.py::?, reference pysnooper/pycompat.py, pysnooper/tracer.py::get_source_from_frame
- **One-shot (report) · pysnooper-1** — evidence 1/3: At least one cited item, report:traceback, is explicitly marked as not existing; the diagnosis does not cite the actual output field. Although report:test_source and report:commands exist and are related, some cited evidence does not exist, lowering the score.
- **One-shot (report) · pysnooper-3** — location 2/3: predicted pysnooper/pysnooper.py::snoop, reference pysnooper/pysnooper.py::get_write_function
- **One-shot (report) · pysnooper-3** — evidence 1/3: The diagnosis cites report:traceback, report:test_source, and report:commands, but the cited items are marked as nonexistent or not available, so the citations do not validly support the diagnosis even though some claims happen to match the report.
- **One-shot (report) · thefuck-1** — location 2/3: predicted thefuck/rules/pip_unknown_command.py::get_new_command, reference thefuck/rules/pip_unknown_command.py::match
- **One-shot (report) · thefuck-1** — evidence 0/3: All cited evidence items are marked as 'no such evidence item exists', so none of the cited items are available or valid to support the diagnosis.
- **One-shot (report) · thefuck-10** — evidence 1/3: All cited evidence IDs are explicitly marked as non-existent, even though their claimed contents mirror the failing report. Since no cited evidence item exists, the rubric limits the score.
- **One-shot (report) · thefuck-6** — mechanism 1/3: The diagnosis attributes the crash to an unchecked list index into an empty parsed list, which largely restates the IndexError symptom. It does not identify the actual faulty operation: the branch-name regex fails to match names containing single quotes, causing re.findall to return an empty list.
- **One-shot (report) · thefuck-6** — evidence 1/3: The cited evidence items are mostly not real report items ('report:traceback', 'report:test_source', 'report:commands' are claimed not to exist). Only the general test outcome is referenced indirectly, so the citations do not directly support the stated mechanism.
- **One-shot (report) · tqdm-1** — evidence 0/3: All three cited evidence items are explicitly marked as non-existent ('no such evidence item exists'), so there are no valid cited evidence items to support the diagnosis; the associated claims are relevant in substance, but the citations themselves do not exist.
- **One-shot (report) · tqdm-3** — location 0/3: predicted tqdm/std.py::__init__, reference tqdm/_tqdm.py::__bool__, __nonzero__
- **One-shot (report) · tqdm-3** — mechanism 0/3: The diagnosis identifies the wrong faulty operation: it blames missing argument validation in tqdm.__init__, but the reference fix adds __bool__/__nonzero__ to tqdm itself. The observed TypeError arises because bool(t) falls back to __len__, which returns None when total/iterable are both None, not because __init__ fails to validate the arguments.
- **One-shot (report) · tqdm-3** — evidence 2/3: The cited report items (test source, output, commands) all exist and contain relevant information about the failing test and TypeError, but they support the observable symptom and expected behavior rather than the claimed __init__ fault location, so they are only indirectly related to the stated mechanism.
- **One-shot (report) · youtube-dl-1** — location 2/3: predicted youtube_dl/utils.py::match_str, reference youtube_dl/utils.py::_match_one
- **One-shot (report) · youtube-dl-1** — mechanism 1/3: The diagnosis vaguely names match_str and mentions boolean truthiness handling or optional comparison operators, but it does not identify the actual faulty operation: the unary ''/'!' operators use `v is not None`/`v is None`, so Boolean False is incorrectly treated as truthy for `is_live`, producing True where False is expected.
- **One-shot (report) · youtube-dl-1** — evidence 0/3: All cited evidence items are explicitly marked as 'no such evidence item exists', so none of the cited items can validly support the diagnosis; the claims may be relevant in substance, but the citations themselves are invalid.
- **One-shot (report) · youtube-dl-3** — mechanism 1/3: The diagnosis restates the symptom and offers generic possible causes (regex/replacement logic, anchored or greedy matching) without identifying the actual faulty operation: the regex was too permissive and matched across the internal '&'.
- **One-shot (report) · youtube-dl-3** — evidence 1/3: The cited evidence items are marked as non-existent, and their quoted claims only support the observed input/output mismatch rather than the faulty operation.
- **One-shot (report) · youtube-dl-4** — evidence 1/3: The cited report items are each marked as nonexistent, so the formal evidence citations are invalid, even though the diagnosis's claims happen to match the provided test report.
- **One-shot (report) · youtube-dl-5** — evidence 1/3: The cited report sections actually exist, but the diagnosis labels each as 'no such evidence item exists', making the citations invalid/contradictory. The output claim is relevant, but the citation handling is flawed.
- **One-shot (report + retrieval) · pysnooper-1** — location 2/3: predicted pysnooper/tracer.py::?, reference pysnooper/pycompat.py, pysnooper/tracer.py::get_source_from_frame
- **One-shot (report + retrieval) · pysnooper-1** — evidence 2/3: The cited repo_map evidence confirms that pysnooper/tracer.py and tests/test_chinese.py exist in the repository, which supports the likely location and test context. However, it only provides file listings and does not show the actual faulty open() call or encoding behavior, so the support is indirect.
- **One-shot (report + retrieval) · pysnooper-3** — location 2/3: predicted pysnooper/pysnooper.py::snoop, reference pysnooper/pysnooper.py::get_write_function
- **One-shot (report + retrieval) · pysnooper-3** — mechanism 2/3: Identifies the undefined name output_path as the faulty operation, but the causal chain is partly inaccurate: it says the decorator raises NameError at decoration time, whereas the bug is in the write helper and triggers when the file write is attempted.
- **One-shot (report + retrieval) · pysnooper-3** — evidence 2/3: The only cited evidence is a repository file listing. It confirms pysnooper/pysnooper.py exists, but it does not show the faulty line or directly support the stated mechanism.
- **One-shot (report + retrieval) · thefuck-1** — location 2/3: predicted thefuck/rules/pip_unknown_command.py::get_new_command, reference thefuck/rules/pip_unknown_command.py::match
- **One-shot (report + retrieval) · thefuck-1** — mechanism 1/3: The diagnosis correctly identifies the symptom as an IndexError during parsing/extraction, but it does not identify the actual faulty operation: the regex [a-z]+ failing to match 'un+install'. It speculates about whitespace/delimiter splitting and unchecked indexing, which is not the reference root cause and is too vague.
- **One-shot (report + retrieval) · thefuck-1** — evidence 2/3: The single cited repo map item exists and supports that the rule and test files are present, but it contains no source content or failure line, so it is only indirectly related to the claimed mechanism.
- **One-shot (report + retrieval) · thefuck-10** — mechanism 1/3: The diagnosis mainly restates the assertion symptom (extra suggestions and wrong ordering) and does not identify the actual faulty condition: the rule does not check for 'No manual entry' and always places '--help' first. It also incorrectly claims the expected section-3 output is a single-element ['man 3 read'].
- **One-shot (report + retrieval) · thefuck-10** — evidence 2/3: The sole cited evidence is a repo file listing that confirms man.py and test_man.py exist, which is only indirectly relevant to the actual faulty logic; it does not show the code or test expectations.
- **One-shot (report + retrieval) · thefuck-2** — evidence 2/3: The cited repo_map exists and confirms the relevant source/test files are present, but it only indirectly supports the diagnosis; it does not show the actual split implementation or the failing assertion.
- **One-shot (report + retrieval) · thefuck-6** — evidence 2/3: 
- **One-shot (report + retrieval) · tqdm-1** — mechanism 2/3: The diagnosis identifies the general fault area (mishandling of the second positional start argument in tenumerate) and links it to the leaked tqdm instance/OSError, but it does not state the precise faulty operation: start is passed to tqdm_class as its second positional argument instead of being passed to enumerate.
- **One-shot (report + retrieval) · tqdm-3** — location 2/3: predicted tqdm/_tqdm.py::__init__, reference tqdm/_tqdm.py::__bool__, __nonzero__
- **One-shot (report + retrieval) · tqdm-3** — mechanism 0/3: The diagnosis incorrectly places the fault in __init__ and claims total=None is used as an integer during construction. The actual failure is from bool(t) falling back to __len__, which returns total (None), causing the TypeError. The reference fix adds __bool__, not a constructor guard.
- **One-shot (report + retrieval) · tqdm-3** — evidence 2/3: The cited test source exists and is relevant to the failing test and expected behavior, but it does not support the claimed __init__ fault location or constructor mechanism. The repo map is only indirect evidence of where the code lives.
- **One-shot (report + retrieval) · youtube-dl-1** — location 2/3: predicted youtube_dl/utils.py::match_str, reference youtube_dl/utils.py::_match_one
- **One-shot (report + retrieval) · youtube-dl-1** — mechanism 0/3: The diagnosis misidentifies the faulty operation: it claims bare keys with None/missing values are treated as truthy, but the actual regression is that boolean False is treated as truthy by the unary lambda `lambda v: v is not None`; missing/None already evaluated correctly before the fix. The causal chain to the `True is not false` failure is therefore wrong.
- **One-shot (report + retrieval) · youtube-dl-1** — evidence 2/3: The single cited item exists and may indirectly support the stated fault location, but it is only a general repo file listing and provides no direct evidence about match_str or the unary operator behavior.
- **One-shot (report + retrieval) · youtube-dl-2** — evidence 2/3: The cited repo_map item exists and confirms the relevant source and test data files are present in the snapshot, but it is only indirectly related because it does not show the actual code path or the duplicate-id content in float_duration.mpd.
- **One-shot (report + retrieval) · youtube-dl-3** — evidence 2/3: The cited repo_map exists and is only indirectly related: it supports the existence of the source/test files but does not show the unescapeHTML implementation or support the specific mechanism.
- **One-shot (report + retrieval) · youtube-dl-4** — evidence 1/3: The only cited evidence is a repository file-list/repo_map. It does not show the relevant jsinterp.py source or test content and does not directly support the fault location or mechanism, so it is at best indirectly related and mostly unrelated to the defect.
- **One-shot (report + retrieval) · youtube-dl-5** — mechanism 1/3: The diagnosis is vague and mostly restates the symptom: it says a tuple is being called with .timetuple() because a helper returns the wrong type. It does not identify the actual faulty operation in unified_timestamp (calling calendar.timegm(timetuple.timetuple()) on a tuple returned by email.utils.parsedate_tz), nor the related pm_delta flaw.
- **One-shot (report + retrieval) · youtube-dl-5** — evidence 1/3: The only cited item is a repository file listing. It exists but does not show the function body or directly support the stated fault location/mechanism.
- **One-shot (report + retrieval) · youtube-dl-7** — evidence 2/3: The only cited evidence is a repository file listing that confirms youtube_dl/utils.py and test/test_utils.py exist, which supports the fault location indirectly but does not directly support the stated unescaping mechanism.
- **TraceLens · thefuck-6** — evidence 2/3: E8, E6, and E7 directly support the fault location and mechanism by showing the failing output, the current regex, and the apostrophe-containing test case. E3 about Command.script_parts is not directly related to the regex failure, so not every cited item directly supports the diagnosis.
- **TraceLens · youtube-dl-2** — mechanism 0/3: The diagnosis explicitly rejects the true cause: the old code looks up an existing format by representation_id and calls existing_format.update(f), so the second representation with id 318597 overwrites the first audio one. The audio representation is not skipped or dropped before append; it is merged/overwritten due to duplicate format_id handling.
- **TraceLens · youtube-dl-2** — evidence 2/3: Cited evidence exists and shows the fixture has 7 representations, parser output has 6, and no audio, which supports the symptom and broad location inside _parse_mpd_formats. However, it does not inspect the actual faulty update-by-format_id block and is used to support a wrong mechanism, so it is only indirectly related to the real fault.
- **TraceLens · youtube-dl-4** — evidence 2/3: The cited test run directly shows the failure, and the file inspection targets the relevant jsinterp.py range. However, the call_function definition is only background/indirect support, and the displayed snippets do not clearly show the exact failing regex pattern, so not every cited item directly supports the mechanism.
