### Per-workflow means (95% bootstrap CI), n = 14 cases

| Workflow | Location /3 | Mechanism /3 | Evidence /3 | Uncertainty /2 | Core /8 | Total /11 |
|---|---|---|---|---|---|---|
| One-shot (report) | 2.36 [1.71, 2.86] | 2.50 [1.93, 3.00] | 1.71 [1.07, 2.36] | 2.00 [2.00, 2.00] | 6.86 [6.07, 7.57] | 8.57 [7.43, 9.64] |
| One-shot (report + retrieval) | 2.64 [2.14, 3.00] | 2.79 [2.43, 3.00] | 2.00 [1.79, 2.21] | 2.00 [2.00, 2.00] | 7.43 [6.93, 7.86] | 9.43 [8.93, 9.93] |
| TraceLens | 3.00 [3.00, 3.00] | 3.00 [3.00, 3.00] | 2.86 [2.64, 3.00] | 2.00 [2.00, 2.00] | 8.00 [8.00, 8.00] | 10.86 [10.64, 11.00] |

### Paired differences (TraceLens − baseline)

| Comparison | Mean diff | 95% CI | Wins / losses / ties | Sign-test p |
|---|---|---|---|---|
| TraceLens − One-shot (report) · total | +2.29 | [+1.14, +3.43] | 10 / 1 / 3 | 0.0117 |
| TraceLens − One-shot (report) · core | +1.14 | [+0.43, +1.93] | 6 / 0 / 8 | 0.0312 |
| TraceLens − One-shot (report) · location | +0.64 | [+0.14, +1.29] | 4 / 0 / 10 | 0.1250 |
| TraceLens − One-shot (report) · mechanism | +0.50 | [+0.00, +1.07] | 3 / 0 / 11 | 0.2500 |
| TraceLens − One-shot (report) · evidence | +1.14 | [+0.50, +1.79] | 8 / 1 / 5 | 0.0391 |
| TraceLens − One-shot (report + retrieval) · total | +1.43 | [+0.93, +2.00] | 12 / 0 / 2 | 0.0005 |
| TraceLens − One-shot (report + retrieval) · core | +0.57 | [+0.14, +1.07] | 5 / 0 / 9 | 0.0625 |
| TraceLens − One-shot (report + retrieval) · location | +0.36 | [+0.00, +0.86] | 3 / 0 / 11 | 0.2500 |
| TraceLens − One-shot (report + retrieval) · mechanism | +0.21 | [+0.00, +0.57] | 2 / 0 / 12 | 0.5000 |
| TraceLens − One-shot (report + retrieval) · evidence | +0.86 | [+0.57, +1.14] | 11 / 0 / 3 | 0.0010 |

### Cost per case (mean)

| Workflow | LLM calls | Tokens (in / out) | Tool calls | Test runs | Runtime s | Citations (invalid) |
|---|---|---|---|---|---|---|
| One-shot (report) | 1.0 | 2,287 (1,531 / 757) | 0.0 | 0.0 | 4.0 | 47 (0) |
| One-shot (report + retrieval) | 1.0 | 3,899 (3,469 / 429) | 0.0 | 0.0 | 2.5 | 24 (0) |
| TraceLens | 6.43 | 35,532 (31,847 / 3,684) | 4.29 | 0.64 | 22.4 | 70 (0) |

### Points lost

- **One-shot (report) · pysnooper-1** — location 0/3: predicted pysnooper/pysnooper.py::snoop, reference pysnooper/pycompat.py, pysnooper/tracer.py::get_source_from_frame
- **One-shot (report) · pysnooper-1** — evidence 0/3: All three cited evidence items are marked 'no such evidence item exists'; none are actual report items, so no cited evidence exists to support the diagnosis.
- **One-shot (report) · pysnooper-3** — evidence 1/3: The cited items are all marked as non-existent (`report:traceback` / `report:test_source`), so as formal citations they are invalid; although the underlying traceback and test source are present in the report and relevant, the cited evidence items themselves do not exist.
- **One-shot (report) · thefuck-1** — evidence 1/3: The diagnosis's claims are relevant to the provided report content, but all cited evidence items are marked as non-existent, so there are no valid cited items that directly support the fault.
- **One-shot (report) · tqdm-1** — location 0/3: predicted tqdm/std.py::format_meter, reference tqdm/contrib/__init__.py::tenumerate
- **One-shot (report) · tqdm-1** — evidence 0/3: All cited evidence items are marked as non-existent (report:traceback, report:test_source, report:output), so none of the cited items provide valid support.
- **One-shot (report) · tqdm-3** — location 1/3: predicted tqdm/std.py::__bool__, reference tqdm/_tqdm.py::__bool__, __nonzero__
- **One-shot (report) · youtube-dl-1** — location 2/3: predicted youtube_dl/utils.py::match_str, reference youtube_dl/utils.py::_match_one
- **One-shot (report) · youtube-dl-1** — mechanism 0/3: The diagnosis gets the root cause backwards: the original unary operator was `lambda v: v is not None`, so `match_str('is_live', {'is_live': False})` returned True. The reference fix special-cases booleans, making `False` not match a bare key. The diagnosis instead claims truthiness makes it return False and that the test expects key-presence, which is opposite the observed failure.
- **One-shot (report) · youtube-dl-1** — evidence 2/3: The cited traceback, test source, and command run exist and are relevant to the match_str test failure, but the diagnosis misreads the expected semantics and they do not support its stated truthiness/presence mechanism; the command-run item is only indirectly relevant.
- **One-shot (report) · youtube-dl-2** — evidence 1/3: The cited report:traceback and report:test_source items are explicitly marked as not existing, so the cited items themselves do not exist even though the content quoted from the report is relevant.
- **One-shot (report) · youtube-dl-3** — mechanism 1/3: The diagnosis restates the symptom and offers generic possible causes (missing entity, start anchor) rather than identifying the actual faulty operation and causal chain: the regex allowed '&' inside the captured entity, so '&a&quot;' was treated as one invalid entity and left unchanged.
- **One-shot (report) · youtube-dl-5** — evidence 0/3: All cited evidence items are marked as 'no such evidence item exists', so none of the cited items actually exist to support the fault location or mechanism.
- **One-shot (report) · youtube-dl-7** — mechanism 1/3: It identifies the high-level symptom (backslash-escaped single quotes survive) but misattributes the faulty operation to single-quoted string handling. The failing input is double-quoted, and the reference fix changes the double-quote branch, so the stated causal chain is not accurate.
- **One-shot (report) · youtube-dl-7** — evidence 1/3: 
- **One-shot (report + retrieval) · pysnooper-1** — location 2/3: predicted pysnooper/tracer.py::?, reference pysnooper/pycompat.py, pysnooper/tracer.py::get_source_from_frame
- **One-shot (report + retrieval) · pysnooper-1** — evidence 2/3: The cited repo map confirms that pysnooper/tracer.py and tests/test_chinese.py exist, which indirectly supports the fault location, but it does not show the relevant open() call or encoded bytes, so it only indirectly relates to the mechanism.
- **One-shot (report + retrieval) · pysnooper-3** — evidence 2/3: The single cited item is a repo map listing pysnooper/pysnooper.py and pysnooper/tracer.py. It exists and confirms the implicated files are present, but it is only indirectly related to the specific fault or mechanism.
- **One-shot (report + retrieval) · thefuck-1** — evidence 1/3: The cited repo_map only confirms that the rule and test files exist in the repository; it does not directly show the regex, the failing match, or the causal mechanism, so it is mostly unrelated to the stated fault.
- **One-shot (report + retrieval) · thefuck-10** — evidence 2/3: The only cited item is a repository file listing showing man.py and test_man.py exist. It gives indirect support for the fault location but does not show the actual code or mechanism.
- **One-shot (report + retrieval) · thefuck-2** — evidence 2/3: The only formally cited evidence, E1, exists and is a repository file listing. It is only indirectly related to the fault: it does not show the actual get_all_executables source or the separator expression.
- **One-shot (report + retrieval) · thefuck-6** — evidence 2/3: 
- **One-shot (report + retrieval) · tqdm-1** — location 0/3: predicted tqdm/std.py::format_meter, reference tqdm/contrib/__init__.py::tenumerate
- **One-shot (report + retrieval) · tqdm-1** — evidence 2/3: E2 is directly relevant: it shows the failing call tenumerate(a, 42, file=our_file) and the expected enumerate(a, 42) behavior, which supports the stated forwarding fault. E1 only lists repository files and merely confirms contrib/__init__.py and std.py exist; it is only indirectly related to the actual faulty operation.
- **One-shot (report + retrieval) · youtube-dl-1** — location 2/3: predicted youtube_dl/utils.py::match_str, reference youtube_dl/utils.py::_match_one
- **One-shot (report + retrieval) · youtube-dl-1** — evidence 2/3: The test/traceback evidence directly supports the failing assertion and expected behavior, but the repo-map citation is indirect, and the cited source snippets do not show the faulty utils.py branch.
- **One-shot (report + retrieval) · youtube-dl-2** — evidence 2/3: Cited E2/E3 support only that the failure appears after _parse_mpd_formats and that expect_value checks list length. They do not directly show the duplicate-id deduplication/overwrite in the parser code, so they are indirect evidence for the stated fault.
- **One-shot (report + retrieval) · youtube-dl-3** — mechanism 1/3: The diagnosis restates the symptom (embedded &quot; is not decoded) and gives vague/incorrect possible causes, but does not identify the actual faulty operation: the regex greedily matches from the first '&' to the last ';' and passes 'a&quot;' to the entity transform.
- **One-shot (report + retrieval) · youtube-dl-3** — evidence 2/3: E2 directly shows the failing assertion, but E1 only lists repository files and indirectly supports the location; it does not show the unescapeHTML implementation or support the mechanism.
- **One-shot (report + retrieval) · youtube-dl-4** — mechanism 2/3: The diagnosis correctly points to the function-call branch not matching x() and traces the fall-through to the unsupported-expression error. However, it does not identify the actual faulty operation: the call regex uses a `+` argument pattern that requires at least one argument, so zero-argument calls like x() fail. Instead it frames the issue partly as a whole-expression/subexpression limitation.
- **One-shot (report + retrieval) · youtube-dl-4** — evidence 2/3: E3 directly shows the call dispatch and unsupported-expression raise, supporting the fault location. E2 and E4 are cited with content that does not match the claimed traceback frames or directly show the failing test/resf splitting, so they are only indirectly relevant.
- **One-shot (report + retrieval) · youtube-dl-5** — evidence 2/3: The cited items exist but do not directly show the failing line. E3 shows the parsedate_tz fallback and tuple handling, but its content does not include the actual '.timetuple()' call at line 1118. E2 is truncated and does not show the failing assertion. They are therefore only indirectly related.
- **One-shot (report + retrieval) · youtube-dl-7** — evidence 2/3: The traceback evidence directly supports the observed symptom and the stated mechanism, but the repo_map evidence only shows that utils.py exists and does not directly support the specific fault location.
- **TraceLens · youtube-dl-4** — evidence 2/3: Most cited items (E5, E7, E3, E6) directly support the regex/empty-args issue and the failure path, but E2's shown content is from test_comments (lines 73-94) rather than the failing test_call at line 113, so it is only indirectly related.
- **TraceLens · youtube-dl-5** — evidence 2/3: Several cited probes directly support the mechanism (E8 shows parsedate_tz returns a tuple with no timetuple, E9 shows no date_format matches, E10 shows the PM adjustment is lost). However, E3's shown content does not display the cited line 1118 fallback and appears unrelated, and E4 is truncated before the fallback, so not every cited item directly supports the stated fault location.
