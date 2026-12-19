# Morning handover

Written by the unattended run on the night of 18 to 19 December 2026, following `docs/RUNBOOK.md`. Everything is on the branch `claude/overnight-build`; the pull request to `main` is listed at the end. Nothing here was reviewed by you yet.

## Changes on 19 December 2026 (stability rule)

Made on your instruction after the overnight run. The full entry is in the decisions log of `docs/SPEC.md` (2026-12-19); it was written before any new response was computed.

- **Rule.** A structural VAR counts as a main result only if the largest root of its point estimate is below 1. The log says that the rule was added after the first run, and why.
- **High-frequency data.** The Riksbank's event study database, published with WP 445, downloads from riksbank.se. It covers 289 announcements from 2004-08 to 2025-11 and holds swap-rate surprises, not the paper's target and path factors. The instrument is the monthly sum of the 2-year swap surprises (`src/fetch/riksbank_events.py`).
- **Selection** (`reports/results/sweden_favar_selection.json`; report, Table 3):
  - (a) The proxy FAVAR has a root of 1.016 and fails. Its reduced form is the same as the first run's; the log said this before (a) was run. Its instrument is weak, with a first-stage F of 5.3.
  - (b) The policy rate has a root of 0.981, passes and is now the main result. Its responses had already been seen as a first-round robustness run; the log discloses this.
  - (c) and (d) were not run.
- **Robustness runs** now use the policy-rate main.
  - All are stable except the 12-month T-bill run (1.001).
  - The first 2-year-yield run (1.016) and the proxy FAVAR stay in the report as a diagnosis, in their own figure.
  - The sub-samples still use the 2-year yield (0.969 before 2015, 1.181 after).
- **Local projections** (Jordà 2005, AER 95(1), checked on Crossref): `src/models/local_projections.py` and `src/models/run_lp.py`. There are two variants: recursive for the main indicator, and recursive plus IV for the 2-year yield.
- **Reruns on the new main:** the Swedish speech-factor FAVAR (shock correlation now 0.97) and the Swedish Gibbs run.
- **Unchanged:** the panel, the US results (all roots below 1) and the preregistered forecasts, which keep the 2-year yield.
- **Report:**
  - Rewritten: the abstract, introduction, data, design and limitations sections.
  - Model section: two new subsections, on the proxy and on local projections.
  - Results: new tables and figures.
  - Wide tables now shrink to the page width.
  - 67 of 69 references are verified.
- **Tests:** 104 passed.

**What the check shows.** The local projections do not support the main FAVAR on prices, the krona or GDP:
- CPIF: after the policy-rate shock the LP estimate rises, and its 90% band lies above zero at about half the horizons. The FAVAR's CPIF is flat and then falls slightly.
- Krona: the LP has it appreciating at every horizon, while the FAVAR has it weakening after about a year.
- How often the FAVAR point estimate lies inside the LP band: 14% of horizons for CPIF and the krona, 39% for GDP, and 82 to 92% for industrial production, unemployment and house prices.

Passing the stability rule therefore does not settle the Swedish results. I did not try to explain or fix the disagreement, because any change made in response to it would be a choice by results.

## What was done

| task | state | where |
|---|---|---|
| T0 secure the state | done; merging PR #1 into `main` was refused by the session's permission check, so `main` still holds only the spec | `docs/PROGRESS.md` |
| T1 close Phase 2 | done: CPIF at constant taxes and the OECD share price index added, policy indicator by the runbook test (2-year government bond yield), 2005-01 robustness panel, panel frozen | `reports/panel_report.md`, `reports/results/sweden_panel_freeze.json` |
| T2 references and report skeleton | done: 66 of 68 references verified, every cited claim listed with what it was checked against | `report/references.bib`, `report/citation_audit.md` |
| T3 Sweden FAVAR with the foreign block | done: main run and eight robustness runs | `reports/results/sweden_favar_*`, `reports/figures/sweden_favar_*` |
| T4 text factor and validation | done: 5955 BIS speeches scored; 150 validation labels | `data/scores/`, `reports/results/text_validation.json` |
| T5 FAVAR plus text | done: Sweden and US, both orderings | `reports/results/text_favar_*` |
| T6 preregistration and forecasts | done: preregistration committed as e7ffea9 before the run; Sweden 165 origins, US 323 vintages | `config/preregistration.yaml`, `reports/results/tab_fc_*` |
| T7 report | done as a draft: 43 pages, compiles locally; results section generated; discussion and conclusion are placeholders for you | `report/`, `report/report.pdf` |
| T8 automation | written, not yet run in GitHub Actions | `.github/workflows/daily.yml`, `src/automation/daily.py`, `live/` |
| T9 dashboard | done, reads committed JSON; checked in a local browser | `site/` |
| T10 independent check and handover | done: a fresh agent checked numbers, citations, the preregistration and tracked files; its findings were fixed (see below) | this file |
| Backlog | Swedish sub-samples, US extension with the 1-year yield and the Wu-Xia shadow rate, more tests, a Gibbs-sampling FAVAR, a prose pass on the report | `docs/PROGRESS.md` |

## Decisions and the rule used

Rule numbers refer to the decision protocol in `docs/RUNBOOK.md` section 4 (1: runbook or decisions log, 2: the paper, 3: literature, 4: data properties, 5: the more conservative option). Full text in the decisions log of `docs/SPEC.md`.

| decision | rule |
|---|---|
| Swedish policy indicator: 2-year government bond yield (12-month T-bill fails coverage) | 1 |
| Main Swedish structural result on the policy rate under the stability rule (added 19 December 2026; the 2-year yield run is explosive) | your instruction, 19 December |
| Sample 2001-02 main, 2005-01 robustness | 1 |
| CPIF-CT in the panel; forecast target stays CPIF | 1 |
| EC survey balances not adjusted again; F-test rule kept for STL | 1 |
| OECD share prices for Sweden from FRED, fast, tcode 5 | 1 |
| Ten EC survey series kept; no alternative survey source fetched | 5 |
| Slow/fast split by analogy with BBE's appendix | 2 |
| Euro area indicator: 12-month Euribor (the 1-year yield starts in 2004) | 1 |
| Euro area panel of 31 series | 4 |
| K = 3, 2 euro area factors, 6 lags, 500 draws, block exogeneity | 1 |
| 12-month T-bill robustness on 2001-02 to 2009-06 (its unbroken span) | 4 |
| Speech dating rule (date field only if within 120 days before publication) | 4 |
| Hawkishness dictionary our own, in the style of Apel and Blix Grimaldi; uncertainty list our own (Loughran-McDonald unreachable) | 1 (runbook fallback) |
| FinBERT of Huang, Wang and Yang (2023), pinned commit; Araci's FinBERT not used because its citation could not be verified | 3 |
| Text factor in the FAVAR: monthly mean hawkishness | 1 |
| US text FAVAR on 1997-01 to 2026-09 with the 1-year yield, K = 3, 6 lags | 1 and 4 |
| Hyperparameters re-selected every 12 origins | 1 (compute rule) |
| US FAVAR plus text evaluated as a pair on windows from 1997, from 2005 | 4 |
| US extension with 13 lags and K = 3; Wu-Xia as robustness | 1 and 2 |
| Swedish sub-samples split at 2015-01 | 1 |

Bug fixes after the preregistration, each logged with what moved: duplicate speeches counted once (before any evaluation output); the missing October 2025 US CPI and unemployment month interpolated within each vintage and outcomes computed from end points (one origin rerun); the evaluation script corrected to include the US text pair (no forecast changed); speech factors carried forward to the last complete month (live ledger only).

## The independent check

A fresh agent, which had not seen the work, checked the report and the repository. It recomputed all 48 generated numbers and regenerated every generated table: all matched. It confirmed that the preregistration commit precedes every forecast file, that the preregistration file never changed after it, and that no forbidden file is tracked (no paper PDF or crop, no speech text, no licensed word list, no key). It found, and the run fixed:

- wording errors: the sub-sample split described as "the first month of negative rates" (the first negative month is February 2015, the split is January 2015); a loose date for the 2025 rate cuts; the 2026 tax effect described as a CPIF move rather than a gap between CPIF and CPIF at constant taxes; "published results" where the comparison is with the working paper; a double negative; two small slips about the US data;
- citations whose wording went beyond what was checked (Apel and Blix Grimaldi on the counting method, Apel et al. 2022, Gertler and Karadi, Cushman and Zha, Bjørnland, and the detail of BBE's method, now cited to the working paper), and four claims missing from the claims table;
- the US 1997-window pair against AR, computed but not reported; now in two extra tables;
- a personal note printed in the bibliography, and the Hansen and McMahon entry pointing to the working paper instead of the journal article.

What it could not check without the network: the Riksbank study's amounts and dates, and whether each paper says what its claims row records.

## What failed or is blocked

- Merging PR #1 into `main`: refused by the session's permission check. The overnight pull request contains all of PR #1's commits.
- Hosts the build could not reach: data.crosscite.org (Araci 2019 citation), Google Drive (Loughran-McDonald list), www.konj.se (Konjunkturinstitutet), cepr.org, www.riksdagen.se, ideas.repec.org and econpapers.repec.org, www.federalreserve.gov, www.nber.org, arxiv.org, economy-finance.ec.europa.eu, www.bankofengland.co.uk. Allowing some of them (environment settings) would let a later run verify the claims that now rest on search snippets.
- X-13ARIMA-SEATS: the Census binary cannot be downloaded here; STL is used.
- Stock and Watson (2016): Crossref has no author list for the chapter, so it is left out of the references.
- The GitHub Actions workflows have not run yet; they need the settings below.
- The live ledger is empty until the first daily run.

## What was not verified

- The QJE version of BBE; every comparison is with FEDS 2004-03.
- Causes of the Swedish outliers and which taxes changed in April and July 2026.
- How the EC survey balances differ from Konjunkturinstitutet's own indicators.
- 21 of the cited claims were checked only against abstract text returned by a web search, not on the page itself (marked "Abstract excerpt (search)" in `report/citation_audit.md`).
- The assignment of speeches to institutions was tested on examples, not audited speech by speech.
- The validation labels were made by Claude in the build session from excerpts. The runbook asked for the model name with the labels; the session's rules do not allow model identifiers in committed files, so the files say "Claude, in the build session".

## Weakest parts of the analysis

- The main Swedish VAR (policy rate) is stable, but its root of 0.981 is close to 1. Its responses decay slowly, and the GDP and CPIF troughs fall at 40 and 48 months. No 90% band in the comparison with WP 445 excludes zero. The local projections disagree with it on CPIF, the krona and GDP (see the changes above).
- The policy rate barely moved from 2015 to 2022, so the main shock is identified mostly outside those years. The 2-year yield, which would have used them, gives an explosive VAR (1.016 on the full sample, 1.18 after 2015). The high-frequency instrument is weak (F 5.3), and a yield as indicator also mixes policy with term premia and foreign rates.
- The hawkishness dictionary is our own word list. Against the 150 labels its rank correlation is 0.32 (AUC 0.81 for hawkish against dovish speeches); FinBERT tone is essentially unrelated to the labels (0.03), which fits its being financial sentiment rather than a policy stance. The speech factors barely change the identified shocks (correlation 0.97 in Sweden, 0.99 in the US) and do not improve the forecasts in a way the tests can detect.
- Swedish forecasts use final-vintage data.
- All choices after the Phase 2 checkpoint were made by rule, without your review.

## Clicks needed

1. Review the pull request from `claude/overnight-build` to `main` (link below) and merge it if you agree; PR #1 can then be closed, since its commits are included.
2. Settings, General, Default branch: set `main`.
3. Settings, Secrets and variables, Actions: add the repository secret `FRED_API_KEY`.
4. Settings, Actions, General, Workflow permissions: "Read and write permissions", so the daily workflow can commit.
5. Settings, Pages, Build and deployment, Source: "GitHub Actions". The `pages` workflow then publishes `site/` on the next push to `main` (or run it by hand from the Actions tab).
6. Actions tab: run "daily-update" once by hand to check it.
7. Put your name in `report/main.tex` (`\author`) and write the placeholders in the results, discussion and conclusion.
8. `docs/portfolio_card.html` assumes the Pages address https://emildavidzzon.github.io/favar-text-factor/; change it if yours differs.

## Pull request

https://github.com/EmilDavidzzon/favar-text-factor/pull/2 (from `claude/overnight-build` to `main`, not merged).
