# Handover

Written on 19 December 2026 at the end of the third run (tasks G1 to G6 of your instruction), on top of the overnight run and the second run (F1 to F8) of the same day. Everything is on the branch `claude/overnight-build`, in pull request [EmilDavidzzon/favar-text-factor#2](https://github.com/EmilDavidzzon/favar-text-factor/pull/2), not merged. The earlier handovers are in the git history of this file.

## Your remaining steps, in order

1. **Rewrite the 13 draft paragraphs** with `docs/REWRITE_GUIDE.md` open beside you: it gives each paragraph's file and line, the claim it must make, the macros and tables it rests on, and what it must not claim. Delete each `% DRAFT by Claude, Emil to rewrite` marker as you go, then run `make -C report` and copy `report/report.pdf` to `site/report.pdf`.
2. **Check the citations by hand** (list at the end of `report/citation_audit.md`). 17 claims are still cut back to their titles (14 of them cited in the report), because their full texts could not be opened from the build; the open working papers are named there. Bai and Ng (2002) and Giacomini and White (2006) sit on a server that resets the build's connection.
3. **Fill the labelling CSV and run the agreement script**: the `label` column of `data/scores/human_labels_template.csv` (100 speeches; definitions in `docs/labelling_instructions.md`), then `.venv/bin/python -m src.text.agreement`.
4. **Merge PR #2 and close PR #1.** PR #2 contains all of PR #1's commits.
5. **Set `main` as the default branch** (Settings, General).
6. **Actions read and write permission** (Settings, Actions, General, Workflow permissions), and the repository secret `FRED_API_KEY` (Settings, Secrets and variables, Actions).
7. **Pages source: GitHub Actions** (Settings, Pages, Build and deployment).
8. **Run "daily-update" once by hand** from the Actions tab. When it succeeds, the `pages` workflow now deploys the site by itself.
9. **Run `scripts/verify_deploy.sh`** and fix whatever it reports as a problem. It checks the settings above, the latest daily run and whether it committed (or why not), the latest Pages run, and that the dashboard, the report PDF and `data/updated.json` answer with HTTP 200.
10. **Merge the portfolio PR**, [EmilDavidzzon/EmilDavidzzon.github.io#1](https://github.com/EmilDavidzzon/EmilDavidzzon.github.io/pull/1), once step 9 passes (its links point to the dashboard and to the report on `main`).

## What changed in this run

- **G1, citations.** At first only arXiv and RePEc pages were reachable; Goulet Coulombe et al. (2021) is restored from the arXiv full text (abstract and Section 1, p. 1). After the main work was pushed, you allowed four more hosts. With them:
  - Sims (1992) is restored from the Cowles Foundation discussion paper, a scan read from the page image.
  - Bjørnland (2009) is restored from the Norges Bank working paper.
  - Ravn and Wilkins (2026) is read on riksdagen.se and cited in the Swedish discussion: Table 3, p. 49, on the drawbacks of VARs with timing restrictions, and the executive summary, p. 9, on mixed evidence about QE.
  - All restored claims cite the published versions; the audit notes which were checked against working papers.
  - The Boston College server still resets the connection. 17 cut-back claims remain, 14 of them cited, all on the hand-check list.
- **G2, the Swedish result, reframed without changing any number.** The abstract, introduction, Swedish results, discussion and conclusion now say plainly that no stable specification identifies a policy shock whose effects on output, prices or the krona are significant or robust in sign, in a small open economy with a short sample and years at the lower bound. They connect this to WP 445's high-frequency identification and to the weak first stage of the proxy (F 5.3). The headline results are the speech score predicting rate decisions, the US replication and the preregistered forecast null. The disclosure that the selection was not blind and all draft markers are kept (one new draft paragraph in the introduction, 13 in all). "Does not improve any forecast" now reads "does not significantly improve any forecast": in the US the ratios go down to 0.83, but no test is significant.
- **G3, portfolio card.** `docs/portfolio_card.html` and the article on the portfolio PR branch lead with the speech result (AUC for hikes against cuts 0.86 ECB, 0.73 Riksbank, 0.62 Fed) and the replication (13 of 14 series within 0.1), state the forecast null, and give Sweden one clause. Pushed to the open PR, not merged.
- **G4, reader pass.** Every page of the report was rendered and read. Fixed:
  - Figures were redrawn from the saved results (`python -m src.report.rerender`, no re-estimation) with larger fonts, the unit in each panel title, readable run names and wrapped footnotes. The legend on the local-projection figure no longer hits the title. The explosive post-2015 run no longer flattens the sub-sample figure; it is marked as leaving the plotted range.
  - The forecast test tables (about ten pages) moved to a new appendix, "Full forecast tests". The results show one Diebold-Mariano and one Clark-West table per country.
  - Code names (cand_b_policy_rate, ext_gs1, se_text_before) became readable names in the tables.
  - Abbreviations are defined at first use: VAR, BBE, ECB, BIS, CPIF, KIX, OLS, AUC, LP and the forecast model codes.
  - The references are cleaned: names in capitals, stray footnote stars, a "Chapter 2" prefix. The fix is also in `verify.py`, for future runs.
  - An orphaned appendix heading, a stray semicolon, and the reproducibility steps (local projections and figure redraw added).
  - Abstract 188 words. The body is about 5,550 words outside results, tables and appendices (after the restored citations). I stopped there rather than cut content the report needs. Two citations used only as illustrations were dropped in the trim (Blinder et al. 2008, Hansen, McMahon and Prat 2018). 62 pages.
- **G5.** `docs/REWRITE_GUIDE.md`, ordered abstract, conclusion, discussion, introduction, results.
- **G6, deployment.**
  - The daily workflow commits with the built-in Actions token, and such pushes do not start other workflows, so the site would never have been redeployed after a daily update. `pages.yml` now also runs when a daily-update run succeeds.
  - `scripts/verify_deploy.sh` is new. Run from the build against today's state, it correctly reports the settings that are not done yet. The build cannot reach github.io itself.
- Tests: 111 pass.

## New decisions in this run, with the rule used

Rule numbers refer to `docs/RUNBOOK.md` section 4. Full text in the decisions log of `docs/SPEC.md` (entries dated 2026-12-19, "third run").

| decision | rule |
|---|---|
| One request per open full-text version found on RePEc; restore a claim only with a full-text check and a page or section reference | your instruction (1) |
| Goulet Coulombe et al. (2021), Sims (1992) and Bjørnland (2009) restored from working-paper full texts; the other cut-back claims left as they were | your instruction (1) |
| Ravn and Wilkins (2026) cited only after it was read on riksdagen.se, once the host was allowed | runbook rule 5 (cite only what was checked) |
| Swedish result reframed in the text only, scoped to output, prices and the krona after the check; no number changed | your instruction (1) |
| "Does not improve" changed to "does not significantly improve" | 1 (runbook rule 5: say what the numbers show) |
| Figures redrawn from saved results with a larger style; runs far outside the main band no longer set the y-axis | 5 |
| Forecast test tables moved to an appendix, summaries in the results | 5 |
| Body trimmed to about 5,440 words; two illustrative citations dropped | your instruction (1) |
| `pages.yml` also runs after a successful daily-update run | 5 (bug fix in the automation) |

## The independent check

A fresh subagent with only the repository checked every number, citation and claim changed in this run. It regenerated all tables and macros on a copy: identical, apart from the decisions appendix, which was stale and is now rebuilt. All 45 cited keys are verified, every macro and table the rewrite guide names exists, and the FRED key is in no commit. It found one error and some smaller issues, all fixed and logged (decisions log, "corrections after the check of the third run"):

- **Error: the Swedish null was stated too broadly.** "No stable specification identifies a shock whose responses are significant or robust in sign" is false as written. In all seven stable runs the unemployment rate's response on impact has a 90% band that excludes zero; it falls in six runs and rises in one. Interest rates move significantly with the policy rate, and share prices respond significantly in four runs. What holds is that no stable run has a significant response of GDP, industrial production, CPIF or the krona at any horizon, and that their signs change across runs. Every statement (report, README, card, portfolio entry, rewrite guide) now says "effects on output, prices or the krona", and the results paragraph names the responses that are significant.
- **The audit was out of step with the report.** The count of remaining cut-back claims was wrong: it is 18, with 15 of them cited. Some uncited papers were still listed as live claims. Goulet Coulombe was missing from the working-paper list, and Ravn and Wilkins was missing from the hand-check list.
- **Wording.** "Adds to what the current stance says" overstated the control: the logit controls for this month's decision only. The replication claim on the card left out that 13 of 14 comes from the reading chosen to match the paper. An untested explanation in the introduction read as a finding. The conclusion said the rule "replaced" the specification. The background attached the rate path to the Riksbank study when it comes from the rate series. CPIF and SCB were not defined at first use, and the shock-correlation table mixed decimals.

It could not check the Riksbank study itself, the published version of Goulet Coulombe et al., or the live site.

## Not verified or still open

- The 17 cut-back claims and the claims checked only against working-paper versions: see step 2.
- Every label is a Claude label until step 3.
- The QJE version of BBE was never read; every comparison is with FEDS 2004-03.
- The GitHub Actions workflows have still not run; step 9 is the first real check of the automation and of the site.
