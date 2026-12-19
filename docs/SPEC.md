# Project 3: FAVAR with a central bank text factor (build spec)

Status: planned, Dec 2026. Repo: EmilDavidzzon/favar-text-factor (confirm the name Emil actually used). The FRED API key is stored as the GitHub Actions secret `FRED_API_KEY` and locally in a gitignored `.env` file. Never print it, log it, commit it or ask for it in chat. Read it from the environment variable `FRED_API_KEY`.

## Goal and research questions
A factor-augmented VAR for the US and Sweden, extended with a monthly factor built from central bank speeches.

1. Replication: do Bernanke, Boivin & Eliasz (2005, QJE) style impulse responses to a US policy shock come out as expected on current FRED-MD data?
2. Sweden: what does a Riksbank policy shock do to around 80 Swedish macro series, in an open-economy FAVAR with a foreign (euro area) block?
3. Text: does a hawkishness/uncertainty factor from speeches (a) improve forecasts and (b) change the identified policy shocks compared with the rate-only FAVAR?

A null result on question 3 is fine and gets reported honestly.

## Data (all via code, no manual downloads)
Verify each endpoint before relying on it. If a source does not work as described here, stop and report instead of guessing.

- **US panel:** FRED-MD monthly CSV (McCracken & Ng), current file plus historical monthly vintages, from the St. Louis Fed research site. It includes transformation codes (tcode). Use the vintages for real-time evaluation.
- **US extras:** FRED API (`FRED_API_KEY`) for series missing from FRED-MD, e.g. the Wu-Xia shadow rate if available, otherwise a 1-year Treasury yield.
- **Sweden:** SCB PxWeb API (api.scb.se): industrial production, CPI/CPIF, unemployment (LFS), employment, retail trade, housing, trade, money. Riksbank API (api.riksbank.se): policy rate, government bond yields, SEK exchange rates. Eurostat API: harmonised Swedish series where SCB is awkward. Respect each API's rate limits.
- **Foreign block:** ECB Data Portal API (data-api.ecb.europa.eu): ECB policy rate, euro area HICP, euro area industrial production, EUR/SEK.
- **Speeches:** BIS central bank speeches (www.bis.org/cbspeeches). First check whether BIS offers a bulk download. If not, scrape politely (1 request/second, cache everything, clear user agent). Keep Riksbank, ECB and Fed speakers. Store text and metadata (date, institution, speaker, title, URL).

Cache raw downloads in `data/raw/` with download date, and never overwrite older vintages.

## Panel construction
- Sweden sample: monthly, start around 2000 (check coverage; inflation targeting began in 1993, but many series start later). Target a balanced panel of 60 to 100 series after transformations.
- Transform each series to stationarity using FRED-MD tcode logic (levels, logs, differences, log differences). Store the chosen code in `config/series_sweden.yaml`, with a one-line reason per series.
- Seasonal adjustment: prefer series that are already adjusted. Otherwise use X-13 or STL and flag it.
- Classify each series as slow-moving or fast-moving (BBE identification).
- Produce `reports/panel_report.md` listing gaps, breaks, short series and every judgment call. **Checkpoint: Emil approves this list before any modelling on Sweden.**
- Known problem to flag, not solve silently: Riksbank rates were negative from 2015 to 2019, and asset purchases took place. Propose a policy indicator (policy rate, 1 to 2 year yield, or a shadow rate) and let Emil choose.

## Models
- **Factors:** PCA on the standardized panel. Choose the number of factors with the Bai-Ng information criteria, and report sensitivity for 3, 5 and 7 factors.
- **FAVAR (BBE two-step):** remove the policy rate's direct effect from the slow-moving factors, then run a VAR in [factors, policy indicator]. Recursive identification with the policy indicator ordered last. Lag length by BIC, capped at 13. Bootstrap confidence bands with at least 500 draws. Plot impulse responses for a chosen set of around 20 variables through the factor loadings.
- **Sweden open-economy:** add a foreign block (euro area factors plus the ECB rate) with block exogeneity, so Swedish variables do not affect the foreign block.
- **Optional, later:** Bayesian FAVAR via Gibbs sampling, only if the two-step version works.

## Text factor
- Unit: one speech. Scores: hawkishness (−1 to 1) and uncertainty (0 to 1).
- **Version 1 (free):** run FinBERT locally for sentiment plus a hawk/dove word list. Document the dictionary source.
- **Version 2 (paid, only if Emil says so):** LLM scoring through the Claude Batch API with a fixed prompt, a fixed model version, a hard budget cap set by Emil, and scores cached so nothing is paid for twice. Validate on about 100 speeches Emil labels himself, or at least check agreement between version 1 and version 2.
- Aggregate to monthly per institution (mean, plus speech count). Months without speeches are carried forward and flagged.
- Avoid look-ahead: a speech counts only in the month it was given.

## Forecast evaluation
- Targets: US industrial production, CPI inflation and unemployment; Sweden industrial production, CPIF inflation and unemployment. Horizons 1, 3, 6 and 12 months.
- Pseudo out-of-sample with an expanding window. For the US, real-time evaluation using FRED-MD vintages.
- Competitors: AR (benchmark), diffusion index (Stock-Watson), FAVAR, FAVAR + text, BVAR with a Minnesota prior, LASSO/elastic net, random forest, LightGBM. Choose ML hyperparameters by time-series cross-validation inside each training window only.
- Metrics: RMSE relative to AR, Diebold-Mariano tests, model confidence set (Hansen-Lunde-Nason).
- Freeze model specs before running the final evaluation, and write them to `config/preregistration.yaml` with a commit hash. No re-tuning after the results are in.

## Repo layout
```
config/        series lists, tcodes, model specs, preregistration
data/raw/      cached downloads (gitignored if too large; keep a manifest)
data/processed/
src/fetch/     one module per source
src/panel/     transforms, seasonal adjustment, balancing
src/models/    factors, favar, bvar, ml
src/text/      scraping, scoring, aggregation
src/eval/      forecasting loop, DM, MCS
reports/       panel report, results write-up
site/          dashboard (GitHub Pages)
tests/
```
Python 3.12 with pandas, numpy, statsmodels, scikit-learn and lightgbm, plus transformers for FinBERT. Pin versions.

## Automation and update cadence
The dashboard lives on GitHub Pages (repo must be public on a free GitHub plan) and is linked from the portfolio site. It should visibly update often, but each part only updates as often as its data does:
- **Weekly (e.g. Monday morning):** fetch new BIS speeches, score them with version 1 (FinBERT + word list), update the text factor chart and a "latest speeches" list showing date, institution, speaker and score. Cache the FinBERT model between runs.
- **Weekly:** refresh fast series (Riksbank policy rate, Swedish and US yields, EUR/SEK) for a "current conditions" panel.
- **Monthly (after the new FRED-MD vintage is out):** full refresh of the US and Sweden panels, re-estimate factors and FAVARs, update the IRFs and append new out-of-sample forecasts to the leaderboard. Preregistered model specs are not changed by these runs.
- Every page section shows a "last updated" date, and each Actions run writes a short line to `reports/run_log.md`.
- Secrets: only `FRED_API_KEY`. An Anthropic API key is needed only if Emil switches on version 2 scoring, in which case it goes in as the secret `ANTHROPIC_API_KEY` with a monthly spending cap set in the Claude Console. Building the dashboard itself must never require any secret.
- If a run fails, the site keeps the last good data and shows the failure date rather than breaking.

## Dashboard and portfolio
- GitHub Pages dashboard: impulse response explorer (pick a variable, see US and Sweden responses with bands), text factor time series with major events annotated, and a forecast leaderboard with DM/MCS results.
- Same visual identity as the portfolio (paper #f2f4f1, ink #18202b, Schibsted Grotesk + Newsreader).
- Add a project card to EmilDavidzzon.github.io when results exist.

## Phases and checkpoints
1. Scaffold the repo and the FRED-MD fetch; replicate BBE on the US. Checkpoint: the impulse responses look like the paper's (price puzzle noted if present).
2. Build the Sweden panel. Checkpoint: Emil signs off on the panel report and the choice of policy indicator.
3. Sweden FAVAR with the foreign block.
4. Text factor version 1. Checkpoint: Emil decides whether to pay for version 2.
5. Forecast evaluation (preregistered).
6. Dashboard, write-up and portfolio card.

## Writing
All prose (README, write-up, dashboard text) follows Emil's ai-writing-tells rules: no hype, no stock AI phrasing, no em dashes.

## Decisions log

### 2026-12-18: Phase 1 checkpoint

1. Main US spec uses BBE-style transformations: interest rates and bond yields in levels; prices, wages and money in log first differences; every other series on its FRED-MD tcode. The run on published FRED-MD tcodes stays as a labelled robustness check. Reason: Phase 1's target, set in this spec before any estimation, is to replicate BBE. The first run on FRED-MD tcodes did not match BBE on interest rates, and the shock-share diagnostic showed why: with rates in first differences the factors took most of the funds rate innovation, leaving 24% of it for the policy shock (FRED-MD tcodes, K = 6, 2 lags) against 94% in the new main spec (K = 3, 13 lags). Holding K and lags fixed the gap is smaller but still there: 74% against 94% at K = 3 and 13 lags.
   - Applied as: group 6 interest rates and yields with tcode 2 go to tcode 1; prices (group 7), the three average hourly earnings series and M1, M2, monetary base and total reserves go from tcode 6 to 5. Credit series stay at tcode 6 and the S&P dividend yield stays at tcode 2. Counting total reserves as money and the dividend yield as a stock market ratio are interpretations to confirm.
2. Factors: K = 3 for the main spec, K = 5 as robustness. Bai-Ng criteria are computed and reported but not used to choose K for the replication.
3. Lags: fixed at 13 for the main spec, as in BBE. The BIC run is kept as robustness, and the finding that lag length drives the size of the price puzzle stays in the write-up.
4. Sample: 1959:03 to 2001:08 is the main sample; 1959:03 to 2007:12 is the pre-ZLB extension. No post-2007 runs yet.
5. Transformations, the slow/fast classification (housing and orders in particular) and the proxy variables are to be checked against BBE's data appendix, with differences listed rather than changed silently. Open: the paper did not reach the session, so this check has not been done.
6. Reading the FRED-MD file links from the St. Louis Fed research page, instead of the retired files.stlouisfed.org path, is accepted.
7. The Phase 1 write-up states that the switch away from FRED-MD tcodes was made to match BBE and shows the shock-share diagnostic as the reason.

### 2026-12-18: Phase 1 review against the BBE paper

1. Checked against the Federal Reserve working paper version (FEDS 2004-03, revised December 2003): Appendix B, Figures 1 and 3, Table 1. The QJE version has not been checked. Differences in transformations, slow/fast classification, plotted variables and method are listed in `reports/us_bbe_phase1.md` and not changed, with the one exception in point 2.
2. Total reserves count as money, which agrees with BBE. The S&P dividend yield moves to levels: the earlier agreement to keep it in first differences was conditional on the appendix, and BBE's appendix has it in levels (FSDXP, code 1).
3. Every plotted variable gets its R2 on the factors and the funds rate, reported next to BBE's Table 1, and panels below 0.2 are marked in the figures.
4. Consumer sentiment stays plotted, marked as outside the factor panel with its shorter loading sample. The runner now refuses to plot a variable outside the factor panel unless the config gives a reason.
5. The write-up keeps the wording that matching BBE was the target set before any estimation, while the switch away from FRED-MD tcodes was made after the first run.
6. Crops of the paper's figures and the PDF stay out of the repository, which is public; `src/models/compare_bbe_figure.py` rebuilds the side-by-side locally from a copy of the paper.

### 2026-12-18: second Phase 1 review

1. Transformation codes: the main spec uses BBE's Appendix B code for every FRED-MD series that matches one of BBE's series, and the FRED-MD code for series BBE do not have. The match list is `series_map` in `config/bbe_reference.yaml` (92 series, 43 with a code different from FRED-MD's). The appendix is the replication target; the choice does not depend on which results look better. The previous hybrid (rates and yields in levels, prices, wages and money in log first differences, everything else FRED-MD) becomes a robustness run.
   - Applied as: Michigan sentiment is not counted as a match for BBE's Michigan expectations index, so it keeps its FRED-MD code. The commercial paper rate has no BBE counterpart and stays in first differences.
2. First step: the main spec takes K + M principal components (M = 1), purges the funds rate with the slow-factor regression, and keeps the K-dimensional subspace of the purged components with the most variance (first K left singular vectors of the demeaned purged components). Plain K components and the version that keeps all K + M columns are robustness runs.
   - Result reported, not acted on: the main version matches BBE's Figure 1 and Table 1 worse than plain K. The dropped direction is mostly inflation (correlation 0.88 with CPI inflation), and the main run's CPI response stays positive for four years. The first step is left as decided; whether to keep it is open.
3. Average hourly earnings: BBE's manufacturing series (LEHM, FRED-MD CES3000000008). BBE's label does not say whether they plot LEHM or LEHCC; manufacturing was taken because it covers more workers.
4. Employment: in the BBE-layout comparison figures the employment panel shows payroll growth, to match the shape of BBE's panel; their units for that panel are inferred. Our own main figure keeps cumulated levels.
5. CPI: the write-up keeps the point that BBE's Figure 1 shows a small early CPI rise despite their text, worded as our reading of their figure.
6. The write-up states that all comparisons are against the FEDS 2004-03 working paper.
7. A `main` branch was created at the spec-only commit as the pull request base. Changing the repository's default branch to `main` was refused by the session's GitHub access and needs to be done in the repository settings.

### 2026-12-18: third Phase 1 review

1. First step: the main spec uses plain K principal components. K + M reduced to K (the second review's main spec) and K + M with all columns kept are robustness runs.
2. Reason: reproducing BBE's published results is the Phase 1 target, set in the spec before any estimation. BBE's text says K + M components but not how they reduce to K factors. The K + M reading was tried first and does not reproduce the published results: 10 of 14 comparable R2 values within 0.1 of BBE's Table 1 (plain K: 13 of 14), and CPI rising for four years where BBE's falls. It was rejected on that basis. Using the published results as the tie-break for this passage was decided after the K + M run, not written down before it, and for this one choice it reverses the second review's instruction not to choose the first step by fit.
3. Mechanism, recorded in the write-up: the variance rule that reduces K + M purged columns to K is only valid when the panel has exactly K + M factors; this panel has about 9 (Bai-Ng IC_p2); the dropped direction correlates 0.88 with CPI inflation.
4. Unchanged from the second review: BBE's appendix codes for matched series, K = 3, 13 lags, LEHM for hourly earnings, payroll growth in the BBE-layout employment panel.
5. Emil sets `main` as the default branch and merges the Phase 1 pull request.

### 2026-12-18: Phase 2, during the build

1. Eurostat returned HTTP 500 on every interface when Phase 2 started. Decision (option 1): build the panel from SCB and the Riksbank, flag the missing survey series, retry Eurostat once before the checkpoint report and add the survey series if it is back. No other source replaces the surveys without Emil's approval; alternatives such as Konjunkturinstitutet are listed in `reports/panel_report.md` for Emil to decide.
2. The retry at 19:28 UTC worked, and ten EC business and consumer survey series for Sweden were added (group 9).
3. The Phase 2 branch is rebased onto `main` before anything is pushed.
4. The panel, the policy indicator and the other proposals in `reports/panel_report.md` wait for the Phase 2 checkpoint.

### 2026-12-18: Phase 2 closed by the unattended run

Made under `docs/RUNBOOK.md` without Emil's sign-off. "Rule" is the runbook's decision protocol (section 4).

1. Policy indicator: the 2-year government bond yield (Riksbank SEGVB2YC), kept out of the factor panel. Rule 1, the runbook's test: the first candidate with at least 95% coverage of 2001-02 to 2026-09 and non-zero monthly changes in at least 80% of the months from 2015-02 to 2022-04. The 12-month T-bill ends in 2010-10 (coverage 0.36) and fails; the 2-year yield has coverage 1.00 and moves in all 87 months. Alternatives run as robustness: the policy rate as indicator, and the 12-month T-bill on 2001-02 to 2010-09. Frozen before any Swedish impulse response.
2. Sample: 2001-02 to 2026-09 is the main sample; 2005-01 to 2026-09 is a robustness panel (105 series, 261 months). Rule 1.
3. CPIF at constant taxes (SCB KPIFKS2020) is added to the panel; the forecast target stays CPIF. Rule 1.
4. Agency seasonal adjustment is kept where it exists, and EC survey balances are not adjusted again, although consumer unemployment expectations fail the residual-seasonality test. The F-test rule for STL stays for the rest. Rule 1.
5. Stock market: the OECD monthly share price index for Sweden from FRED (SPASTT01SEM661N, 1950-01 to 2026-11) is added as a fast series with tcode 5. Rule 1, coverage 100%.
6. The ten EC survey series stay in the panel; no alternative survey source was fetched. Rule 5 (the more conservative option, and the surveys are already in the panel).
7. Slow/fast classification as proposed in `reports/panel_report.md`, following BBE's appendix by analogy. Rule 2.
8. The frozen panel has 99 series (62 slow, 37 fast) over 308 months; hashes of the config and the processed files are in `reports/results/sweden_panel_freeze.json`.

### 2026-12-18: Phase 3, Swedish FAVAR (unattended run)

1. Foreign policy indicator: 12-month Euribor (ECB FM dataset). Rule 1, the runbook's test: the euro-area 1-year yield (ECB yield curve, from 2004-09) covers 86% of the sample and fails; 12-month Euribor covers all of it and moves in all 87 months of 2015-02 to 2022-04. Robustness: 3-month Euribor, the next candidate that passes.
2. Foreign panel: 31 euro area series from Eurostat and the ECB (`config/series_euro_area.yaml`), same rules as the Swedish panel; 29 enter the factors after the indicator and the short 1-year yield are left out. Rule 4 for the series list (coverage of 2001 to 2026 and the groups of the Swedish panel).
3. Model as in RUNBOOK section 5: 3 domestic factors, 2 euro area factors, 6 lags, foreign block first and block exogenous, 25 bp shock to the 2-year yield, 500 bootstrap draws with all factors re-estimated, 90% and 68% bands.
4. The 12-month T-bill robustness run covers 2001-02 to 2009-06, its longest unbroken span (no data for 2009-07 to 2009-11), instead of the planned 2001-02 to 2010-09. Rule 4.
5. Reported, not acted on: with 6 lags the main VAR has a largest companion root of 1.016, in the domestic block (the 2-year yield has a first-order autocorrelation of 0.994). Its responses grow over the 48-month horizon. The 4-lag (1.006), AIC (2 lags, 0.994) and policy-rate (0.981) runs are kept as robustness. The lag choice was fixed before the responses were computed and is not changed after seeing them (RUNBOOK rule 7).

### 2026-12-18: Phases 4 to 6, text factor and forecast design (unattended run)

1. Speech corpus: the BIS yearly bulk files, 1996 to 2026. Speakers are assigned to the Riksbank, the ECB or the Federal Reserve from the description line; 5970 speeches (before deduplication; see point 7). The BIS `date` field is sometimes wrong (for example a January speech dated December); a speech is dated by that field only if it falls within 120 days before the publication date in the URL, otherwise by the publication date, which is never earlier than the speech (37 speeches). Rule 4.
2. Hawkishness dictionary: our own concept-direction pairs and policy phrases in the style of Apel and Blix Grimaldi (2014), listed in `config/text_dictionary.yaml`; their exact term list could not be retrieved. Uncertainty: our own short list, because the Loughran-McDonald list is distributed only through Google Drive, which the build cannot reach (runbook fallback). Tone: FinBERT of Huang, Wang and Yang (2023), Hugging Face model yiyanghkust/finbert-tone at a pinned commit, on up to 32 sentences per speech that mention an economic concept. Araci's FinBERT was not used because its citation could not be verified from the build environment (rule 3: cite what can be checked).
3. Validation: 150 speeches, 50 per institution, spread over years in proportion to the number of speeches with at least one per year; labelled hawkish, neutral or dovish by Claude in the build session from text excerpts (paragraphs on monetary policy and inflation, at most about 1100 words), committed before any score was looked at. The runbook asked for the model name with the labels; the session's rules do not allow model identifiers in committed files, so the labels say "Claude, in the build session".
4. Text factor in the FAVAR: the monthly mean of dictionary hawkishness per institution, carried forward in months without speeches (FinBERT tone is financial sentiment, not hawkishness). US text FAVAR: 1997-01 to 2026-09 with the 1-year Treasury yield as indicator, K = 3, 6 lags, same lag rule as Sweden (rule 4: sample length).
5. Forecast evaluation preregistered in `config/preregistration.yaml`, committed as e7ffea9 before the evaluation ran. Hyperparameters are re-selected every 12 origins and re-fitted every origin, because per-origin selection was estimated at more than 3 hours of compute (runbook rule). Before the freeze, and only for compute reasons, the elastic net grid was narrowed to alphas from 0.01 to 1 and random-forest cross-validation uses 100 trees; the development runs used only origins whose targets lie inside the first training window (Sweden) or no outcomes at all (US).
6. In the US, FAVAR plus text can only run on windows that start after the Fed speeches begin, so it is evaluated as a pair with FAVAR on windows from 1997-01, from the 2005-01 vintage on; the main US comparison (windows from 1960) has no text model.
7. Bug fix after the preregistration commit, before any evaluation output existed: the BIS publishes some speeches twice (a later re-release, or the old and new URL formats in 2026), which counted 15 speeches twice. Identical text from the same institution now counts once, at its first publication (5955 speeches: ECB 2856, Fed 2596, Riksbank 503). What moved: the monthly factors in the affected months; no validation speech was affected. The evaluation was restarted on the corrected factors.

### 2026-12-18: backlog runs (unattended run)

1. US extension: the main US specification (BBE appendix codes, K = 3, 13 lags, 500 draws) on 1959:03 to 2026:09 with the 1-year Treasury yield as indicator (RUNBOOK section 5), and the Wu-Xia shadow rate from the Atlanta Fed as robustness over its coverage, 1960:01 to 2022:02. The Atlanta Fed file gives the shadow rate only when the lower bound binds and the end-of-month effective funds rate otherwise; the two are combined into one series. Rule 1 for the indicator, rule 2 (the replication's specification) for the rest.
2. Swedish sub-samples: the main Swedish specification on 2001-02 to 2014-12 and 2015-01 to 2026-09, split at January 2015 (the runbook's 'before and after 2015'; the policy rate went below zero in February 2015, which the first version of this entry misdated as January). Rule 1.

### 2026-12-18: bug fix in the US forecast data (unattended run)

1. Bug fix after the preregistration commit, in the US forecast data handling: the October 2025 CPI and unemployment rate were never published (the 2025 federal shutdown), so vintages from 2025-12 on have a missing month inside the sample, and the FAVAR, BVAR and machine-learning models could not run (the 2025-12 origin recorded errors; the 2026-01 origin stopped the run). Fix: a month missing between observed months is interpolated in the (log) level within each vintage; outcomes are computed from the end points of the window in the latest vintage, which equals the cumulated monthly changes whenever no month is missing. What moved: the 2025-12 origin was rerun; outcomes for windows containing October 2025, previously missing, are now defined; no other forecast changed.
2. The evaluation script (`src/eval/evaluate.py`) was run twice. The first run left the US text pair (FAVAR_97 and FAVAR_TEXT_97) out of the pair table and the model confidence set, because those models carry their own window label; the script was corrected to include them as the preregistration says, and rerun. No forecast changed. In the same step, outcomes are recomputed for every row with the end-point definition of point 1.
3. The monthly speech factors now carry the last value forward to the last complete month, not only to the last month with a speech, as the rule for months without speeches already says. This affects only months after the last speech in the corpus (2026-10 onward) and therefore only the live ledger, not the evaluation.
4. The independent check (T10) found that the evaluation computed, but did not report, the US 1997-window models (FAVAR_97, FAVAR_TEXT_97) against AR on the 2005+ sample, which the preregistration asks for ("every model vs AR", "nothing is dropped"). The script now also writes `tab_fc_rmse_us_2005.csv` and `tab_fc_tests_us_2005.csv`, and was run a third time. No forecast and no earlier number changed.

### 2026-12-19: stability rule and the main Swedish result (Emil's instruction, written before any new response was computed)

1. **Validity rule, added after the first run.** A structural VAR is reported as a main result only if the largest root of its companion matrix (point estimate) is below 1. This rule was not in the original plan. It was added on 19 December 2026, at Emil's instruction, after the first run showed that the main Swedish FAVAR (2-year yield, 6 lags) has a largest root of 1.016 and the post-2015 sub-sample one of 1.18. A VAR with a root above one is explosive: its impulse responses do not die out but grow with the horizon, so they cannot be read as the effects of a policy shock, and the residual bootstrap, which assumes a stable VAR, does not give valid bands.
2. **Candidates for the main Swedish result**, run in this order; the first whose largest root is below 1 becomes the main result, and the later candidates are not run as main candidates. Candidates are not judged by the sign or shape of their responses.
   - (a) a proxy FAVAR that uses the Riksbank's high-frequency surprises as an external instrument for the policy indicator, if the series can be downloaded;
   - (b) the policy rate as the indicator;
   - (c) the 2-year yield with the sample ending in 2014-12;
   - (d) the 2-year yield with 4 lags.
3. **Data for (a).** The Riksbank's event study database (the one made available with Working Paper 445; first published 2024-12-20, last updated 2025-12-22) can be downloaded from riksbank.se. It holds event-level surprises for 289 announcements from 2004-08-20 to 2025-11-11 in swap rates from 1 month to 10 years, two exchange rates and the stock index; it does not hold the paper's target and path factors. Instrument, fixed here: the surprise in the 2-year swap rate, the maturity of the policy indicator (WP 445 uses the 2-year swap rate for its path factor), summed over each month as WP 445 does, over all event types; months without an event are zero and months after 2025-11 are missing. Identification by external instrument: the impact of the policy shock is proportional to the covariance of the reduced-form VAR residuals with the instrument, scaled to a 25 bp impact on the indicator; the first-stage F statistic is reported. Basis: identification from high-frequency surprises as external instruments (Gertler and Karadi 2015; Almerud et al. 2024).
4. **What follows from the rule before anything is run.** An external instrument changes the identification, not the reduced-form VAR. Candidate (a) has the same states and lags as the first main run, so its largest root is 1.016 and it cannot pass the rule. It is run and reported as a robustness result with this diagnosis.
5. **Disclosure.** Candidate (b) was already run in the first run, as the "policy_rate" robustness check (largest root 0.981), so its responses have been seen. The choice follows the rule mechanically.
6. **Local projections** (Jordà 2005), as a check that does not depend on VAR stability. For each target series and horizon h = 0, ..., 48: regress the change y(t+h) - y(t-1) on the indicator at t, controlling for the current values of the states ordered before the indicator (euro area factors and indicator, Swedish factors), 6 lags of all states and 6 lags of the target's own transformed series; multiply by 0.25 for a 25 bp change; Newey-West standard errors with h + 1 lags; 90% bands. Run for the selected main indicator, for the original 2-year yield specification, and as an instrumental-variable local projection for the 2-year yield with the instrument of point 3 (2004-08 to 2025-11).
7. **Robustness runs** (5 factors, 4 lags, AIC lags, sample from 2005, 3-month Euribor, no foreign block) are applied to the selected main specification; the 12-month T-bill run stays. The first main run (2-year yield, 6 lags), candidate (a) and the sub-samples stay in the report as robustness results with their roots and this diagnosis. The FAVAR with speech factors for Sweden is re-run on the selected main specification.
8. **Not changed.** The panel, the US results (all US structural VARs have largest roots below 1: replication 0.975, text FAVAR 0.974, 1-year yield extension 0.983, Wu-Xia 0.977) and the preregistered forecast evaluation, whose FAVAR forecasting models keep the 2-year yield as preregistered; the rule concerns structural results.
9. **Automation (second run).** The daily workflow re-applies this rule whenever new monthly data arrive, because it re-runs the candidate selection. If the selected candidate changes, the results log gets a dated line saying so. The local projections are re-run with the FAVARs. Rule 1 (this entry).

### 2026-12-19: tests of the text factor (second run, written before any test was run)

Emil's instruction F2. Everything below was fixed before the policy rates, the daily yields or any new label were loaded together with a score.

1. **Policy validity, monthly.** For each institution and each month t with at least one speech (months carried forward are left out), the score is the mean over that month's speeches: dictionary hawkishness, and FinBERT tone. The next decision is the change in the institution's policy rate from the last day of month t to the last day of month t+1: a hike if it is at least +0.05 percentage points, a cut if at most -0.05, a hold otherwise. Policy rates, daily: the Riksbank's policy rate (SWEA series SECBREPOEFF); the ECB deposit facility rate (ECB Data Portal, FM.D.U2.EUR.4F.KR.DFR.LEV); the Federal Reserve's target rate (FRED DFEDTAR to 2008-12-15, then the upper bound DFEDTARU). Basis: rule 4. Meeting calendars for the ECB and the Fed are not on hosts the build can reach, so a month without a meeting counts as a hold; the Riksbank test in point 2 uses meeting dates.
   - Reported per institution and pooled: AUC of the score for hikes against cuts; AUC for hikes against the rest and for cuts against the rest (score with the sign reversed); a confusion table in which the institution's score terciles (over its months with speeches) predict cut, hold and hike; and an ordered logit of the next decision on the standardised score with the decision in month t as a control, to see whether the score adds anything to the current stance of the policy cycle. Coefficient, standard error and p-value are reported.
2. **Policy validity, Riksbank meeting dates (robustness).** The Riksbank event study database lists 155 policy announcements (regular and extraordinary) from 2004 to 2025. For each Riksbank speech dated by its own date field in that span, the next decision is the change in the policy rate from the day before the next announcement to seven days after it (the new rate takes effect a few days after the announcement), with the same 0.05 point threshold. Same AUCs at the speech level.
3. **Market validity.** 2-year government yields: Sweden (Riksbank SEGVB2YC, daily), euro area (ECB AAA spot curve, YC.B.U2.EUR.4F.G_N_A.SV_C_YM.SR_2Y, daily from 2004-09-06), US (FRED DGS2, daily).
   - Monthly: Pearson and Spearman correlation between the institution's monthly score (months with speeches) and the change in its 2-year yield from the last day of month t-1 to the last day of month t.
   - Around the speech: for each speech dated by its own date field, the change in the 2-year yield from the last trading day before the speech date to the first trading day after it, in basis points; Pearson and Spearman correlation with the speech's score, per institution. Main sample: every English speech with a score. Robustness: only speeches with at least one hawkish or dovish match.
   - No sign or size of these correlations is a target; they are reported as they come out.
4. **Labels, 300 speeches.** The existing 150 labels stay as they are. 150 new English speeches are drawn with the same rule as the first sample (50 per institution, spread over years in proportion to the number of speeches, at least one per year where possible), from speeches not in the first sample, seed 20261219. Each is labelled hawkish, neutral or dovish from a text excerpt, by Claude subagents that see only the excerpt and the written instructions (`docs/labelling_instructions.md`), before any score of these speeches is looked at. The excerpt procedure of the first run was not kept in the repository (only its description: paragraphs on monetary policy and inflation, at most about 1100 words); the new excerpts come from `src/text/label_sample.py`, which follows that description and is committed. The excerpts themselves are not committed (they are speech text).
5. **Consistency check.** A random 100 of the 300 (seed 20261219) are labelled again by a fresh Claude subagent that has seen neither the first labels nor any score, with the same instructions and the same excerpt as the first pass (for the first 150, the excerpt files kept from the first run in the build session's scratch space). Reported: Cohen's kappa (unweighted and linearly weighted) and the cross-table. This measures consistency between two passes of the same kind of labeller, not correctness.
6. **Scores against labels on 300.** The statistics of the first run (Spearman correlation, AUC hawkish against dovish, tercile agreement with corpus terciles) are recomputed on all 300 labels and on the first 150 and the new 150 separately. The first-run results (Spearman 0.32 for hawkishness, 0.03 for tone) stay in the report next to the new ones.
7. **Human labels for later.** `data/scores/human_labels_template.csv` lists the same 100 speeches (identifiers and links only) with an empty label column for Emil, and `src/text/agreement.py` computes kappa against the Claude labels and the score statistics once it is filled.
8. **How the labelling was run (logged when it started).** The 150 new speeches were labelled by six subagents with 25 excerpts each, as in the first run. The second pass on 100 speeches was split over four fresh subagents with 25 excerpts each, so that each one reads a short context; none of them has seen the first-pass labels, any score or any other file. Each pass-2 excerpt is the same text the first pass saw. Rule 5 (the smaller change from "a fresh subagent"; it keeps every pass-2 labeller independent of the first pass).

### 2026-12-19: licence and README (second run)

1. **Licence.** The code is released under the MIT licence (`LICENSE`, copyright Emil Fekete Davidsson). Data, speech texts and models from outside sources are not covered by it and stay under their providers' terms, which the README says. Rule 5: a permissive licence for the code is easy to change later, and keeping third-party material out of it is the conservative choice. Emil can pick another licence.
2. **README.** Rewritten with a summary, headline results as of 19 December 2026, how to reproduce, the data sources and their terms. Only the BIS terms (non-commercial use) were checked in this build; the README says so.

### 2026-12-19: citations, report and dashboard (second run)

1. **Citations (F3).** The 21 claims that the first run had checked only against search snippets were retried against Crossref (the cited record and same-title NBER, FEDS and SSRN records) and doi.org. Publisher pages, RePEc, NBER and SSRN are not reachable from the build. One claim is now checked against an abstract (Bernanke, Boivin and Eliasz 2005, via the FEDS 2004-03 record); the other 20 were cut back to what their titles and bibliographic records support, and Sims (1992) is no longer cited. Rule 1 (your instruction: rewrite or drop). Stock and Watson (2016) and Araci (2019) stay unverified and uncited.
2. **Report length (F4).** To keep the body near 5,000 words, the detail of the design, the tests of the speech scores, the forecast experiment, the bootstrap and the data handling moved to a new appendix ("Details of the design and data"); nothing was deleted from the record. Rule 1 (your instruction).
3. **Interpretation (F4).** The interpretation paragraphs, the discussion and the conclusion were drafted by Claude from the generated numbers, at your instruction, and each is marked `% DRAFT by Claude, Emil to rewrite` in the source. Two generated tables were added so that the drafts cite generated numbers only: key Swedish responses across runs (`tab_se_keyresp`) and the local projections against the main FAVAR (`tab_se_lpcheck`).
4. **Bug fixes, not model changes.** The model-confidence-set table printed "nan" both for models excluded from the set and for models not run for a country; it now prints "out" and blank. The dashboard labelled the Swedish policy rate as the federal funds rate in its variable menu, cut off an event label and left cells blank for missing scores; fixed. No result moved.

### 2026-12-19: corrections after the final check (second run)

1. **Disclosure, completing point 5 of the stability-rule entry.** The final check found that point 5 disclosed less than was known. Before the rule was written, the roots of all four candidates could be known: (a) shares the first main run's reduced form (root 1.016); (b) had been run as the policy-rate robustness check (0.981); the pre-2015 sub-sample run of 2026-12-18 has the same specification as (c) and is stable (0.969); and the first round's 4-lag 2-year yield run, which is (d), has a root of 1.006. The candidate order came from your instruction and (b) comes before (c), so the rule was applied as written, but the selection was not blind. The report's design and limitations sections now say so.
2. **Bug fix in the WP 445 comparison.** Three criteria did not match their own descriptions. Unemployment ("rises somewhat in the first months, elevated for about two years") counted as agreeing if the response was positive at any horizon up to 24 months; it now requires a positive mean over months 1 to 6 and a positive response at 24 months. Output ("trough after more than two years") and CPIF ("falls until about two years") both counted a trough at 12 months or later; now output needs a trough after 24 months and CPIF one between 18 and 36 months. What moved: CPIF and unemployment change from agreeing to not agreeing for the main run; the krona and output rows are unchanged. The table was recomputed from the saved responses; no model was re-estimated.
3. **Wording.** The report said four candidates "were run" (only two were); that the main run agrees with WP 445 on prices and unemployment; that FinBERT tone does worse "in every case" (its AUC for cuts against the rest is higher than the dictionary score's for the ECB and the Fed); and that the Swedish responses with and without speech factors are "close" (the point estimates differ at long horizons, inside the bands). Each sentence now says what the numbers show.

### 2026-12-19: open full texts for the cut-back claims (third run)

1. **What was tried.** One request per open version found on the RePEc IDEAS page of each paper (runbook section 3: retry blocked hosts once per run). arXiv and RePEc IDEAS pages were reachable; the hosts of every other open version were not (Cowles Foundation, Boston College, Norges Bank, eScholarship, the Munich working-paper archive), and nber.org refused with HTTP 403.
2. **Restored.** Goulet Coulombe et al. (2021), checked against the arXiv working-paper version (abstract and Section 1, p. 1); the report cites the published article. Rule 1 (your instruction).
3. **Left as they are.** The other 19 cut-back claims and Sims (1992), because no full text was reachable; the IDEAS abstracts were read but were not used to restore claims, since the instruction asks for a check against the full text with a page or section reference. All remain on the hand-check list at the end of `report/citation_audit.md`, with the open versions Emil can read.

### 2026-12-19: reader pass on the report (third run)

1. **Figures.** All figures are redrawn from the saved result files (`python -m src.report.rerender`), with larger fonts, the unit in each panel title, readable run names and wrapped footnotes; no model was re-estimated. In robustness figures, a run that leaves the main band's range by more than twice its width no longer sets the y-axis; the legend marks it as leaving the plotted range. Rule 5 (presentation only; the numbers are unchanged).
2. **Forecast tests.** The full Diebold-Mariano, Clark-West and rolling-window tables moved to a new appendix ("Full forecast tests"); the results section shows one table of Diebold-Mariano p-values and one of Clark-West p-values per country, built from the same result files. Rule 5.
3. **Text.** Abbreviations defined at first use, references with capitalised names or stray marks cleaned (in `report/refs/verify.py` as well, for future runs), the orphan heading before the series lists removed, and the body trimmed to about 5,440 words outside results, tables and appendices. Two citations that only illustrated a point were dropped in the trim (Blinder et al. 2008, Hansen, McMahon and Prat 2018). Rule 1 (your instruction).

### 2026-12-19: deployment (third run)

1. **Pages after the daily run.** The daily workflow commits with the built-in Actions token, and pushes made with that token do not start other workflows, so `pages.yml` would never have redeployed the site after a daily update. It now also runs when a daily-update run finishes successfully (`workflow_run`), and checks out `main`. Rule 5 (bug fix in the automation; nothing else changes).
2. **Check script.** `scripts/verify_deploy.sh` checks, after the merge, the default branch, the workflow permissions, the Pages source, the `FRED_API_KEY` secret, the latest daily-update run and whether it committed (or why not, from its log), the latest Pages run, and that the dashboard, the report PDF and `data/updated.json` answer with HTTP 200. It was run from the build against the current state, where it correctly reports what is not set up yet; the build itself cannot reach github.io.

### 2026-12-19: corrections after the check of the third run

1. **Scope of the Swedish result.** The reframed text said no stable specification identifies a policy shock whose responses are significant or robust in sign. The check found that too broad: in all seven stable runs the unemployment rate's response on impact has a 90% band that excludes zero (it falls in six runs and rises in one), interest rates move significantly with the policy rate, and share prices respond significantly in four runs. What holds is that no stable run has a significant response of GDP, industrial production, CPIF or the krona at any horizon, and that the signs of those responses change across runs. The abstract, introduction, results, discussion, conclusion, README, card and portfolio entry now say "effects on output, prices or the krona", and the results paragraph names the responses that are significant. No number changed.
2. **Counts.** Point 3 of the "open full texts" entry said "the other 19 cut-back claims"; the claims table had 19 cut-back rows before the third run, so 18 remain after Goulet Coulombe et al. (2021) was restored, and 15 of them are cited after the length trim. The audit's hand-check list now says so and marks the uncited rows.
3. **Wording.** "Adds to what the current stance already says" became "adds to what this month's decision already says" (the logit controls for this month's decision only); "published variance shares" became the variance shares in the working paper; an untested explanation in the introduction is now marked as untested; the conclusion says the rule selected the policy-rate run rather than replaced the specification.

### 2026-12-19: sources reached after the network change (third run)

1. **Network.** After the main work was pushed, the environment was asked to allow www.riksdagen.se, cowles.yale.edu, fmwww.bc.edu and www.norges-bank.no, the hosts of the sources the run could not reach; Emil allowed them on the approval card. fmwww.bc.edu still resets the connection, so Bai and Ng (2002) and Giacomini and White (2006) stay unchecked.
2. **Restored.** Sims (1992), from the abstract of Cowles Foundation Discussion Paper 1011 (a scan, read from the page image), and Bjørnland (2009), from the abstract of Norges Bank Working Paper 2009/09; both checks are against working-paper versions and the report cites the published articles. Rule 1 (your instruction).
3. **Ravn and Wilkins (2026)**, Reports from the Riksdag 2025/26:RFR8, read on riksdagen.se and cited in the Swedish discussion for two points: their Table 3 (p. 49) lists timing assumptions that may not be realistic as a drawback of VARs with timing restrictions, and their executive summary (p. 9) calls the evidence on the effectiveness of QE mixed, with identification challenges. Rule 1 (your instruction; the citation rule of the runbook is met).
4. **Counts.** 17 cut-back claims remain in the claims table, 14 of them cited.

### 2026-12-19: speeches published after the newest bulk file

1. **Lag.** The BIS refreshes its yearly bulk files of speeches in batches. On 19 December 2026 the newest speech in `speeches-2026.zip` had been published on 30 September (downloaded again that day; same checksum as the daily run's copy), while the BIS speech listing showed Riksbank, ECB and Fed speeches published up to 10, 15 and 17 December. The text factors were carried forward from September.
2. **Choice.** The daily text step now also reads the BIS listing from seven days before the newest publication in the bulk files, and adds the Riksbank, ECB and Fed speeches it shows that the bulk files lack (`src/text/bis_listing.py`, `bis.load_corpus(listing=True)`). Institution, speech date and deduplication use the bulk rules unchanged; the `date` value comes from the description, which is how the BIS fills the bulk `date` field (509 of 510 rows in 2026). Text: the speech's PDF when its page links one, otherwise the page. This is what the bulk file holds for speeches in the new URL format, and on the 26 Riksbank, ECB and Fed speeches that are both in the 2026 bulk file and on the website it gives the same hawkish and dovish counts for all 26. Where the bulk files and the website both have a speech, the bulk version is kept, and its FinBERT tone is computed from the bulk text (`data/scores/finbert/listing.csv` holds tone for website speeches only). Requests go out one per second with a user agent that names the project, to paths robots.txt allows; each speech page and PDF is downloaded once. `speech_scores.csv` gains a `source` column. Rule 1 (your instruction). The dictionary, the FinBERT model, the monthly aggregation, the text-factor models and the preregistration are unchanged.
3. **Alternatives.** Waiting for the bulk files, which leaves the factors carried forward for months; or scraping the website for all years, which changes the text of speeches already scored.
4. **First run, from the build.** 61 speeches published from 5 October to 17 December: 31 ECB, 29 Fed, 1 Riksbank (the BIS lists no other Riksbank speech since 24 September). Scores and factors through August 2026 do not change; September gains 2 ECB and 5 Fed speeches given in late September and published in October. FinBERT did not run in the build; the first daily run after the merge computes the tone of these speeches.
5. **Found in the bulk file, not changed.** For the six Riksbank, ECB and Fed speeches in the 2026 bulk file that have no PDF (published 16 to 30 September), the bulk text is the whole web page, with about 15,000 characters of site navigation before the speech. Five are flagged as not English, because the flag reads the first 5,000 characters, so they are left out of the monthly factors and have no tone. The sixth, the Fed speech 20260929-update-ai-and-economy, starts with the same navigation as 20260928-discount-window-modernization-and-treasury-market-functioning and is dropped as a copy of it. The navigation adds no hawkish or dovish counts. Fixing this changes speeches that are already scored, so it is left for a separate decision.

### 2026-12-19: speeches stored as whole web pages (bug fix)

1. **Bug.** For speeches in the new URL format that have no PDF, the BIS bulk file holds the whole web page as markdown: about 15,000 characters of site navigation, the title block, the speech, the BIS disclaimer and the footer. There are 61 such rows in `speeches-2026.zip`, all published in September 2026, and 6 of them are Riksbank, ECB or Fed speeches. The language flag reads the first 5,000 characters, so five of the six were flagged as not English: they were left out of the monthly factors and had no FinBERT tone. The sixth, the Fed speech 20260929-update-ai-and-economy (given 28 September), starts with the same navigation as 20260928-discount-window-modernization-and-treasury-market-functioning and was dropped as a copy of it. Found while adding the website speeches (entry above, point 5). Rule 6: a bug fix after the preregistration was frozen, logged with what moved.
2. **Fix.** `bis.clean_page_dumps` replaces such a row's text with what the speech's web page gives: the author and title line, the description, and the paragraphs between the description and the BIS disclaimer (`bis.page_dump_text`). For five of the six the result is identical, character for character, to the text `bis_listing.parse_speech` reads from the live page. For the sixth (ECB, 20260916-heritage-renewal-building-europes-future) the only difference is the description: the bulk file has "at the the gala dinner", which the BIS has since corrected on the page. The sentences FinBERT reads are identical for all six. The deduplication rule is unchanged; without the navigation the six have different keys. As a safeguard, a page the cleaner cannot reduce is matched by URL only, never by its text. A speech whose tone was cached as empty because it was not English, and which is English now, is scored again (`run_text.finbert_year`); this applies to these five and to no other speech. The dictionary, the FinBERT model, the monthly aggregation, the models and the preregistration are unchanged.
3. **How the reruns were checked.** Every step that depends on the scores was run twice on identical inputs: once with the committed scores, which reproduced every committed result file exactly, and once with the corrected scores. The inputs were the same bulk files (checksums in `data/raw/MANIFEST.csv`) and the same Swedish panel (SHA-256 as in `sweden_panel_freeze.json`), and FinBERT reproduced the cached tone of eight other speeches exactly.
4. **What moved: speeches.** 5,955 speeches became 5,956. Every other speech is unchanged in every score except the normalised uncertainty, which moves by at most 0.00006 for all speeches because its scale, the 99th percentile over the English corpus, moves from 0.0268917 to 0.0268902. The navigation added no hawkish or dovish counts, so each of the six keeps its hawkishness; what changes is that the five now enter the monthly means. The six (tokens, tone and uncertainty before and after):
   - Fed, 20260916-economic-outlook-and-some-comments-my-policy-communication, given 3 September: tokens 4383 to 2567, hawkishness 0.676, tone none to 0.111, uncertainty 0.102 to 0.145.
   - ECB, 20260916-heritage-renewal-building-europes-future, 9 September: tokens 3068 to 1278, hawkishness 0, tone none to 0.348, uncertainty 0.048 to 0.058.
   - Riksbank, 20260924-transition-and-adjustment-changing-times, 18 September: tokens 3142 to 1400, hawkishness 0, tone none to 0.002, uncertainty 0.142 to 0.266.
   - Fed, 20260928-discount-window-modernization-and-treasury-market-functioning, 22 September: tokens 3989 to 2079, hawkishness 0, tone none to 0.000, uncertainty 0.065 to 0.089.
   - Fed, 20260929-update-ai-and-economy, 28 September, back in the corpus: 3242 tokens, hawkishness 0.200, tone -0.080, uncertainty 0.275.
   - ECB, 20260930-hearing-committee-economic-and-monetary-affairs-european-parliament, 28 September: tokens 4278 to 2193, hawkishness 0.684, tone none to 0.043, uncertainty 0.174 to 0.305.
5. **What moved: monthly factors.** Hawkishness, tone and speech counts change only in September 2026, and in October and November 2026, which carry September forward. In all other months only the normalised uncertainty moves, by at most 0.00005. The Fed's September was carried forward from August before and now has speeches.
   - Riksbank: speeches in September 1 to 2; hawkishness 0.857 to 0.429; tone -0.0106 to -0.0042; uncertainty 0.104 to 0.185.
   - ECB: speeches 7 to 9; hawkishness 0.210 to 0.239; tone 0.19500 to 0.19501; uncertainty 0.277 to 0.256.
   - Fed: speeches 0 to 3; hawkishness 0.568 to 0.292; tone -0.0919 to 0.0104; uncertainty 0.273 to 0.170.
6. **What moved: tests of the scores.** Label validation: the lower tercile cut of tone moves from -0.1248 to -0.1247; agreement and every other number are unchanged. Policy validity: the Fed sample now ends in September 2026 (356 months, was 355, one more hold month); the ordered-logit p-value moves from 0.0219 to 0.0203 for the Riksbank and from 0.1755 to 0.1799 for the Fed; the pooled AUC for hikes against cuts moves from 0.717 to 0.718; the AUC for hikes against cuts of each bank is unchanged. Market validity: correlations move in the third decimal (largest: Fed monthly Spearman 0.030 to 0.035, Riksbank monthly Pearson 0.038 to 0.033). No p-value in either test crosses 0.05 or 0.10.
7. **What moved: text FAVAR** (samples end September 2026). The correlation of the policy shock with the shock of the model without speech factors moves from 0.9720 to 0.9723 (Sweden, factor before the indicator), 0.9722 to 0.9723 (Sweden, after), 0.9880 to 0.9881 (US, before) and 0.9914 to 0.9911 (US, after). Point responses move by at most 5.6% of the width of their 90% band (median 0.1%). Whether a band excludes zero changes for 7 of 5,880 90% bands and 33 of 5,880 68% bands, in each case a bound within 0.05 of zero that crosses it. The models without speech factors are unchanged.
8. **What moved: forecast backtest.** The text factors enter the forecasts at an origin only up to that origin's data, so only the last origins use September 2026: FAVAR_TEXT at the Swedish origin 2026-09 (24 forecasts, 10 with outcomes) and FAVAR_TEXT_97 at the US vintage 2026-10 (12 forecasts, 3 with outcomes). They were rerun; every other model and origin is byte for byte as before. RMSE relative to AR for Swedish FAVAR_TEXT: IP one month ahead 0.990 to 0.989, inflation one month ahead 0.932 to 0.931. Diebold-Mariano, Clark-West, Giacomini-White and MCS p-values move in the second or third decimal (largest: Giacomini-White, Swedish inflation three months ahead, 0.438 to 0.422; Clark-West, US IP one month ahead, 0.280 to 0.297). No test crosses 0.05 or 0.10, no model enters or leaves a model confidence set, no row's lowest RMSE ratio changes, and `forecast_summary.json` and `tab_fc_mcs.csv` are unchanged.
9. **Live ledger, not changed.** The ten Swedish FAVAR_TEXT forecasts at origin 2026-11 (written 2026-12-19) used a Riksbank factor of 0.857 for September to November 2026; corrected it is 0.429. They stay in `live/forecasts.csv` as written. Recomputed with the corrected factor, for this note only: IP 26.94 to 25.96 (1 month), 7.27 to 7.06 (3), 3.62 to 3.62 (6), 1.39 to 1.43 (12); inflation 3.25 to 3.08 (3), 2.96 to 2.85 (6), 2.66 to 2.60 (12); unemployment 0.134 to 0.110 (3), 0.145 to 0.114 (6), 0.156 to 0.119 (12). The US live forecasts have no text model. Live forecasts from the next origin on use the corrected factors.
10. **Found, not changed.** In the committed backtest, the 12 FAVAR_TEXT_97 forecasts at the US vintage 2026-11 failed ("All-NaN slice encountered"): when the US backtest ran, the factor file ended in September 2026 and that vintage needs October. They hold no forecast and used no factor value, so this fix leaves them. Run today they would give forecasts; that is a separate change to the backtest.
