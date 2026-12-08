# DESIGN.md — TraceLens project presentation

## Global conventions

- Canvas 1280×720. Palette: academic blue. Main `#1E4FA8`, dark `#0E3F8C`, mid `#3D7BD9`, light `#E8EFF8` / `#F0F5FC`, warn `#D9534F`, data yellow `#FFC107`, text `#1A2230` / `#4A5568` / `#8B97A8`, lines `#D6DCE5`, background `#FFFFFF`.
- Font: Segoe UI (English deck). Sizes: cover title 52, page title 34, card title 24, body 20–22, table 17–19, notes 15.
- Master (content pages): 8px main-colour top bar; title at y 32–76; content y 92–664; footer y 672–704 with "TraceLens · IERG 5050" left and page number right.
- Visual motif: main-colour top bar + thin divider under the title on every content page.
- Visual language: diagrams as inline SVG, results as tables and bar charts. No photographs.
- Language: English. Audience: course instructor and classmates. Duration: 25 minutes.

## Pages

| # | title | type / role | layout | visual | description |
|---|---|---|---|---|---|
| 1 | TraceLens cover | cover / hero | centred title block | none | title, subtitle, team, course, date |
| 2 | Why one-shot diagnosis is not enough | content / supporting | two columns | text + example box | one-shot reads fluently whether right or wrong; nothing shows what was checked |
| 3 | Problem definition | content / supporting | three cards + conclusion bar | text | input report + snapshot, output diagnosis with four parts, three properties |
| 4 | The investigation loop | content / hero | diagram left, steps right | L1 SVG flow | analyse, retrieve, hypothesise, plan, run tools, evaluate, report |
| 5 | Evidence IDs and the citation audit | content / supporting | left explanation, right example | code-like evidence cards | store with stable IDs; report must cite; unknown IDs dropped |
| 6 | System architecture | content / supporting | 2×2 cards + conclusion bar | text | agent core, tool layer, model layer, harness |
| 7 | Tools, budgets and retrieval | content / supporting | table + cards | table | six tools, budgets, deterministic retrieval shared with the baseline |
| 8 | Evaluation setup | content / supporting | three cards + rubric table | table | 14 bugs, three workflows, two conditions, rubric, judge |
| 9 | Results with the full report | content / hero | KPI cards + chart + table | L1 bar chart | 6.93 / 9.14 / 10.86; core 6.71 / 7.36 / 8.00 |
| 10 | Results without the stack trace | content / hero | KPI cards + chart + table | L1 bar chart | 7.07 / 8.43 / 10.14; mechanism and evidence drop |
| 11 | Paired comparison and cost | content / supporting | two tables + note | table | differences with CI and sign test; tokens and time |
| 12 | Walkthrough: youtube-dl bug 1 | content / supporting | round table + two notes | table | four rounds, eight tool calls, H1 contradicted then supported |
| 13 | When TraceLens is wrong | content / supporting | two cards + bar | text | youtube-dl-2: right location, wrong mechanism, low confidence |
| 14 | Limitations | content / supporting | two bullet columns + bar | text | benchmark, judge, single runs, rubric design, scope |
| 15 | Conclusion | content / hero | KPI cards + bullets + bar | numbers | answer to the research question |
| 16 | Thank you | ending / hero | centred | none | questions |
