# Handover

Written on 19 December 2026 at the end of the second run (tasks F1 to F8 of your instruction that morning), on top of the overnight run of 18 to 19 December. Everything is on the branch `claude/overnight-build`, in pull request [EmilDavidzzon/favar-text-factor#2](https://github.com/EmilDavidzzon/favar-text-factor/pull/2), which is not merged. The first run's handover is in the git history of this file.

## Your remaining steps, in order

1. **Rewrite the draft paragraphs.** Every interpretation paragraph in the report was drafted by Claude and is marked in the LaTeX source with `% DRAFT by Claude, Emil to rewrite`: two in each of the Swedish and speech-factor results subsections, one in each other results subsection, the three discussion subsections, the conclusion and the second half of the abstract (`grep -rn "DRAFT by Claude" report/sections`). Then run `make -C report` and copy `report/main.pdf` to `report/report.pdf` and `site/report.pdf`.
2. **Fill the labelling CSV and run the agreement script.** Put hawkish, neutral or dovish in the `label` column of `data/scores/human_labels_template.csv` (100 speeches; definitions in `docs/labelling_instructions.md`; read each speech from its BIS link), then run `.venv/bin/python -m src.text.agreement`. It prints and saves Cohen's kappa against both Claude passes and the score statistics against your labels.
3. **Merge PR #2 and close PR #1.** PR #2 contains all of PR #1's commits.
4. **Set `main` as the default branch** (Settings, General).
5. **Actions read and write permission** (Settings, Actions, General, Workflow permissions: "Read and write permissions"), so the daily workflow can commit. The workflow also needs the repository secret `FRED_API_KEY` (Settings, Secrets and variables, Actions); add it if it is not there yet.
6. **Pages source: GitHub Actions** (Settings, Pages, Build and deployment). The `pages` workflow publishes `site/` on the next push to `main`.
7. **Run "daily-update" once by hand** from the Actions tab and check that it finishes.
8. **Merge the portfolio PR**, [EmilDavidzzon/EmilDavidzzon.github.io#1](https://github.com/EmilDavidzzon/EmilDavidzzon.github.io/pull/1). Its Dashboard link works after step 6 and its report link after step 3.

## What changed in this run

- **F1, Swedish FAVAR.** A stability rule was added to the decisions log after the first run: a structural VAR is a main result only if its largest root is below 1. The candidates ran in the fixed order; the proxy FAVAR failed, the policy rate passed and is the main result, and the last two candidates were not run. Local projections (Jordà 2005, checked on Crossref) were added as a check that needs no stable VAR. The first explosive run stays in the report as a diagnosis. The Swedish speech-factor FAVAR, the Gibbs run and the dashboard were rerun on the new main; the daily job now re-applies the rule and runs the local projections. The preregistered forecasts are unchanged.
- **F2, text factor.** Three tests, written into the decisions log before they ran:
  - Policy: monthly hawkishness predicts the direction of the next policy rate change, with an AUC for hikes against cuts of 0.73 (Riksbank), 0.86 (ECB) and 0.62 (Fed). It adds to the current decision in an ordered logit for the Riksbank (p = 0.02) and the ECB (p = 0.002), not for the Fed (p = 0.18). FinBERT tone has lower AUCs for hikes against cuts and weaker logit coefficients everywhere, though not for cuts against the rest.
  - Market: only the ECB's monthly score correlates with the change in the 2-year yield (Spearman 0.21); around single speeches all correlations are close to zero.
  - Labels: 150 new Claude labels, 300 in all. Spearman correlation with hawkishness 0.35 (0.32 on the first 150), with tone 0.12 (0.03 on the first 150). A second Claude pass on 100 speeches agrees on 99 (kappa 0.98), which measures consistency, not correctness; the report says so in the limitations.
  - Labels, speech IDs and instructions are committed, the excerpts are not.
- **F3, citations.** The 21 claims checked only against search snippets were retried. One (Bernanke, Boivin and Eliasz 2005) is now checked against the FEDS abstract on Crossref; the other 20 were cut back to what their titles support, and Sims (1992) is no longer cited. Stock and Watson (2016) and Araci (2019) remain unverified and are not cited. 67 of 69 references are verified. `report/citation_audit.md` ends with a list of what you still have to check by hand.
- **F4, report.**
  - Author and an AI-assistance statement in the acknowledgements.
  - Drafted interpretation, discussion and conclusion; the speech-factor null result is written as a finding.
  - Body text cut to about 5,400 words outside results, tables and appendices; the technical detail moved to a new appendix.
  - Wide tables now fit the page, and the model-confidence-set table marks excluded models as "out".
  - 57 pages, compiled and committed.
- **F5.** README rewritten; MIT licence for the code, with data under their sources' terms.
- **F6.** The dashboard was served locally and checked in a headless browser: every section loads real data with a date, and the PDF link works. Fixed: the Swedish variable labels, event labels that overlapped or were cut off, blank score cells, and a missing status file.
- **F7.** The portfolio card in `docs/portfolio_card.html` has the final results, and the same entry is in the portfolio pull request.
- **F8.** Independent check by a fresh subagent; see below.
- Tests: 111 pass.

## New decisions in this run, with the rule used

Rule numbers refer to `docs/RUNBOOK.md` section 4 (1: runbook or decisions log, 2: the paper, 3: literature, 4: data properties, 5: the more conservative option). Full text in the decisions log of `docs/SPEC.md`.

| decision | rule |
|---|---|
| Stability rule for structural main results, added after the first run | your instruction (1) |
| Candidate order (a) proxy FAVAR, (b) policy rate, (c) 2-year yield to 2014-12, (d) 2-year yield with 4 lags; (b) selected | your instruction (1) |
| Instrument: monthly sum of the Riksbank's 2-year swap surprises, all event types | 3 (Gertler and Karadi 2015; WP 445) |
| Local projections: recursive timing as the FAVAR, 6 lags, Newey-West bands; IV version for the 2-year yield | 3 (Jordà 2005) |
| Daily job re-applies the stability rule and logs a change of the selected run | 1 |
| Policy test: next decision = change in the policy rate from the end of the speech month to the end of the next month, 5 basis point threshold, months without a meeting count as holds | 4 (meeting calendars for the ECB and the Fed not reachable) |
| Riksbank policy test on meeting dates from its event database, as robustness | 4 |
| Market test: 2-year yields, monthly and from the trading day before to the day after a speech | your instruction (1) |
| Second label sample drawn by the first sample's rule; excerpt procedure rewritten from the logged description because the first run's script was not kept | 1 |
| Second labelling pass split over four fresh subagents instead of one | 5 |
| Snippet-only claims cut back to their titles; Sims (1992) dropped | your instruction (1) |
| Design and data details moved to an appendix to keep the body near 5,000 words | your instruction (1) |
| MIT licence for the code; data under their sources' terms | 5 |

Bug fixes, not model changes: the model-confidence-set table printed "nan" for both excluded and not-run models; dashboard labels and missing-data cells; table widths.

## The final Swedish main specification, and why

Policy rate as indicator, ordered last; three Swedish factors from 99 series; two euro area factors and 12-month Euribor in a block-exogenous foreign block ordered first; six lags; 2001-02 to 2026-09; recursive identification; 25 basis point shock; 500 bootstrap draws with the factors re-estimated. Largest root 0.981.

Why: it is the first candidate, in the order you fixed before any new response was computed, whose VAR is stable. The proxy FAVAR came first but has the same reduced form as the explosive 2-year yield run (root 1.016), so it could not pass; its instrument is also weak (first-stage F 5.3).

The selection was not blind, and the first version of the decisions log said less than it should have; the final check caught this. Before the rule was written, the roots of all four candidates could be known: (a) from the first run, (b) from the policy-rate robustness run (0.981), (c) from the pre-2015 sub-sample run, which has the same specification and is stable (0.969), and (d) from the first round's 4-lag run (1.006). The order is yours and (b) comes before (c), so the rule was applied as written. The decisions log and the report now say this.

What it shows: small, slow and imprecise responses. No key response of a stable run has a 90 per cent band that excludes zero, signs change across specifications, and local projections disagree with the main run on CPIF and the krona.

## The independent check

A fresh subagent that had not seen the work checked the report against the result files, the citations against the audit, the stability rule, the tracked files and the FRED key. It regenerated every table and macro from a copy of the repository: all came out identical. The FRED key is in no commit, and no forbidden file is tracked. It found four wrong claims and nine smaller issues, all in prose, all now fixed and logged (decisions log, "corrections after the final check"):

- The design section said four candidates "were run"; only two were.
- The WP 445 comparison said the main run agrees on prices and unemployment. That came from criteria looser than their own descriptions (any positive unemployment response within two years counted as "rises in the first months"). The criteria now match the descriptions, the table was recomputed from the saved responses, and CPIF and unemployment no longer agree.
- "FinBERT tone does less well in every case" was too broad; it now says where it does worse.
- The Swedish responses with and without the speech factor were called "close"; at long horizons they differ, inside the bands.
- The disclosure gap described above.
- Smaller fixes: wording on the pre-2015 VAR, a K+M sentence in the replication, the Kilian sentence, an uncited sentence on the price puzzle, the conclusion's claim for the Fed, a caption that did not flag the unstable T-bill run, and a stale decisions appendix in the PDF.

It could not check the Riksbank study's amounts and dates, the BBE paper's own numbers, or whether the two labelling passes were independent; three of 100 second-pass reasons are word for word the same as the first pass's. On the last point: the second-pass labellers' tool logs in the build session show that each opened only the instructions and its own batch file, never a label file or a score, but those logs are not in the repository.

## Not verified or still open

- The QJE version of BBE; every comparison is with FEDS 2004-03.
- The claims cut back to their titles, and the claims checked only against a working-paper version (list at the end of `report/citation_audit.md`).
- Every label is a Claude label; there are no human labels until step 2.
- The terms of use of data sources other than the BIS.
- The Riksbank study's amounts and dates in the background section were checked against the study in the first run and not again.
- The GitHub Actions workflows have not run yet.
