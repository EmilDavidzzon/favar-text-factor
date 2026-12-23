# Phase 1: BBE two-step FAVAR on US FRED-MD

Status: third review done (18 December 2026). Decisions are in `docs/SPEC.md`, "Decisions log". Numbers below come from `us_bbe_run_summary.md` and `results/`; figures are in `figures/`.

The replication target is the Federal Reserve working paper version of the paper: Bernanke, Boivin and Eliasz, "Measuring the Effects of Monetary Policy: A Factor-Augmented Vector Autoregressive (FAVAR) Approach", FEDS 2004-03, revised December 2003. Every comparison with "BBE" below is against that version. The published QJE (2005) version has not been checked. Values taken from the paper are in `config/bbe_reference.yaml`.

## Data

FRED-MD no longer lives at `files.stlouisfed.org`; that path redirects to the FRED home page. The files are linked from the St. Louis Fed research page (`stlouisfed.org/research/economists/mccracken/fred-databases`), and the link labelled "current.csv" points at the latest dated file, `2026-11-md.csv` on 18 December 2026. The fetcher reads that page to find it. The site drops requests with an unknown custom User-Agent, so the fetcher sends the default `python-requests` agent.

Cached: the current file, the 2026 dated files (August exists only as a revised file, `2026-rev-08-md.csv`), both vintage archives and the series appendix. Every monthly vintage from 1999-08 to 2026-11 (328 files) loads through `src.fetch.fred_md.load_vintage`.

All estimates use the November 2026 vintage. The main sample is 1959:03 to 2001:08, BBE's window minus the two months lost to second differences of the series that keep FRED-MD code 6. The panel has 120 series, 74 slow and 46 fast. Five were dropped for having more than 5% of the window missing: ACOGNO, ANDENOx, TWEXAFEGSMTHx, UMCSENTx and VIXCLSx. The McCracken-Ng ten-IQR outlier rule and an EM fill handle the remaining outliers and gaps.

## Main specification

Transformations. Every FRED-MD series that matches a series in BBE's Appendix B takes BBE's transformation code; series BBE do not have keep their FRED-MD code. 92 FRED-MD series match one of BBE's (`series_map` in `config/bbe_reference.yaml`, each marked as an exact or close match), and 43 of them get a different code from FRED-MD's. The appendix is the replication target, so this choice follows the paper and does not depend on which set of results looks better.

First step, with K = 3:

1. C: the first K principal components of the standardised panel.
2. F^s: the first K principal components of the slow-moving series.
3. Regress each column of C on [1, F^s, funds rate] and subtract the funds-rate term: F = C - b_y Y.
4. VAR in [F, funds rate].

Everything else: 13 lags, funds rate ordered last, a 25 bp shock, 500 bootstrap draws with the factors re-estimated in each draw, 90% percentile bands. Average hourly earnings is BBE's manufacturing series (LEHM, FRED-MD CES3000000008); BBE's figure label does not say whether it shows manufacturing (LEHM) or construction (LEHCC), and manufacturing covers far more workers.

## Why plain K components, not K + M

BBE's text says the first step uses the first K + M principal components (section 2), with M = 1 for the funds rate, but it does not say how BBE get from K + M purged columns to the K factors in their VAR. Reproducing BBE's published results was the Phase 1 target, set in the spec before any estimation.

The K + M reading was tried first. At the second review it became the main spec: K + M components, purge the funds rate, then keep the K-dimensional subspace of the purged components with the most variance (the first K left singular vectors). That instruction also said not to choose the first step by fit. It was run, and it does not reproduce BBE's published results:

| | K + M reduced to K | plain K | BBE |
|---|---|---|---|
| plotted variables with R2 within 0.1 of BBE's Table 1 (of 14 comparable) | 10 | 13 | |
| mean absolute R2 gap to Table 1 | 0.116 | 0.033 | |
| CPI R2 | 0.47 | 0.87 | 0.87 |
| CPI response | rises to +0.11% by month 20, +0.08% at month 48 | +0.03% at month 5, negative from month 12 | falls after the first months |
| IP trough, standard deviation units | -0.36 | -0.69 | about -0.5 |
| hourly earnings at month 48 | +0.04% | -0.18% | falls |

At the third review the K + M reading was rejected on that basis and plain K became the main spec. Plain K departs from the letter of BBE's text but reproduces their published results; the K + M reading follows the text but needs a reduction step the paper does not describe, and the one tried does not reproduce the results. The tie-break used is the replication target, the reading that reproduces BBE's published results. That tie-break was applied after the K + M results were in. It was not written down as a rule before the K + M run, and for this one choice it reverses the second review's instruction not to choose the first step by fit.

The mechanism behind the K + M failure, which is a reason to distrust that rule independent of fit:

- The variance rule is only valid if the panel has exactly K + M factors. Then, once the funds rate is purged, the K + M columns span only K dimensions and the dropped direction is noise.
- This panel has about 9 factors (Bai-Ng IC_p2 on the main panel), so the extra component is a real factor.
- The dropped direction correlates 0.88 with CPI inflation. Inflation loads mainly on the first two principal components (correlations 0.53 and 0.69), which are also the two most correlated with the funds rate (0.73 and 0.51). Purging the funds rate removes 43% and 25% of their variance, so the inflation direction ends up with the least variance of the four and is dropped (7.9% of the purged variance). Dropping it cuts CPI inflation's R2 from 0.88 to 0.47, and the CPI rise then peaks as high as in the plain VAR.

K + M reduced to K and K + M with all four columns kept are robustness runs.

## How the specification got here

1. First run: published FRED-MD codes, K = 6 (Bai-Ng), 2 lags, K components. The 3-month bill and the 5-year yield did not move on impact.
2. First review: hybrid codes (rates and yields in levels; prices, wages and money in log first differences; everything else FRED-MD), K = 3, 13 lags, K components. Switched to match BBE after the first run. The reason given was the policy shock share, the share of the funds rate's VAR innovation left for the policy shock: 24% in the first run, 94% under the hybrid.
3. Second review: BBE's appendix codes for matched series, as the replication target, and K + M components in the first step.
4. Third review: plain K components, for the reasons above.

Policy shock share with the main spec's first step, holding K and lags fixed:

| K and lags | FRED-MD codes | hybrid | BBE appendix |
|---|---|---|---|
| K = 3, 13 lags | 74% | 94% | 80% |
| K = 5, 13 lags | 51% | 74% | 69% |
| K = 7, BIC lags | 24% | 66% | 61% |

With FRED-MD codes the factors explain 32 to 42% of the month's change in the funds rate, against 14 to 16% under the other two sets, and the 3-month bill moves 0.005 pp on impact: a rate in first differences hardly loads on the level of the funds rate, so its response cannot track the funds rate on impact.

## Main results

`figures/us_bbe_main.png`, in percent and percentage points:

- The funds rate rises 0.25 pp on impact, peaks at 0.33 pp after a month, is back near zero after a year and slightly negative after that. The 3-month bill and the 5-year yield move 0.20 and 0.17 pp on impact.
- Industrial production falls to -0.58% after 20 months and is still -0.22% at month 48; its band excludes zero at every horizon after impact. Capacity utilization falls 0.22 pp, payroll employment 0.20% and real consumption 0.11%; unemployment rises 0.07 pp after 13 months.
- Housing starts drop 1.5% within five months; new orders for durables fall 1.2%.
- PPI crude materials falls 1.4% by month 48; hourly earnings in manufacturing fall 0.18%.
- The dollar appreciates against the yen (+0.28% after 11 months, band above zero for 16 months).
- M2 dips 0.03% after 11 months; the monetary base barely moves.
- Consumer sentiment rises after the first months, to +0.9 points at month 48.

## Check against BBE's appendix and method

### Transformations

All 92 matched series use BBE's codes. The codes that differ from FRED-MD's: capacity utilization, the unemployment rate, mean duration, overtime hours, the four unemployed-by-duration counts, the P/E ratio, the dividend yield and all interest rates in levels; the help-wanted ratio in log levels; the help-wanted index, M1, M2, the monetary base, total and nonborrowed reserves, C&I loans, nonrevolving credit, four PPIs, ten CPIs and both of BBE's hourly earnings series in log differences. The full list is in the run summary.

Series without a BBE counterpart keep FRED-MD codes. Among them: the commercial paper rate (first differences, the one interest rate not in levels), the oil price, the metals PPI, the four PCE price indexes, goods-producing earnings, real estate loans, two consumer loan series and bank securities holdings (all second log differences), and Michigan sentiment (first differences). Michigan sentiment is not treated as a match for BBE's Michigan expectations index, which is a component of it.

### Slow and fast variables

| group | BBE | ours |
|---|---|---|
| orders and inventories | fast (no asterisk) | slow |
| NAPM commodity prices | fast | not in FRED-MD; oil price and metals PPI, which BBE do not have, are slow here |
| housing | fast | fast |
| consumption, output, employment, prices, wages | slow | slow |
| consumer expectations | fast | fast (outside the panel) |

Moving the four orders and inventories series of the panel (AMDMNOx, AMDMUOx, BUSINVx, ISRATIOx) to fast changes no plotted response by more than 0.022, and industrial production by 0.008 at most (`reports/results/disclosures.json`). They stay slow. An earlier version of this note said "less than 0.00001", which was wrong (corrected on 23 December 2026, audit finding E2).

### Plotted variables

| BBE panel | BBE series | ours | match |
|---|---|---|---|
| FFR, IP, CPI, 3m bills, 5y bonds, M2, yen, capacity utilization, personal consumption, unemployment, housing starts, dividends | as in Appendix B | FRED-MD equivalent | same series |
| monetary base | adjusted for reserve requirement changes (FMFBA) | BOGMBASE | close; as far as I know not adjusted |
| commodity price index | most likely PMCP, the NAPM commodity prices index (only series of that name) | PPI crude materials (BBE's PWCMSA) | different series |
| durable and nondurable consumption | real PCE components | IP durable and nondurable consumer goods (BBE's IPCD, IPCN) | proxy |
| employment | LHEM or LPNAG; the label does not say | payroll employment (LPNAG) | same series if LPNAG; see the side-by-side on units |
| average hourly earnings | LEHM or LEHCC; the label does not say | manufacturing (LEHM) | BBE's series |
| new orders | NAPM, consumer goods or capital goods orders; not said | durable goods orders | not in BBE's panel |
| consumer expectations | Michigan expectations index (HHSNTN) | Michigan sentiment | proxy, outside the panel |

### Method

1. First step: K components; see above.
2. Bootstrap: BBE use a procedure "based on Kilian (1998)" that accounts for factor uncertainty, without further detail. Ours resamples VAR and observation residuals, rebuilds the panel and re-estimates everything in each draw, with percentile bands and no bias correction.
3. Units: BBE's figures are "in standard deviation units" (footnote 12). Our main figures are in percent and percentage points; the BBE-layout figures convert to standard deviation units.
4. Data: BBE use 120 DRI/McGraw-Hill series as in Stock and Watson, 1959:01 to 2001:08, balanced. Ours are 120 FRED-MD series from the November 2026 vintage, with later revisions, the McCracken-Ng outlier rule (BBE mention none) and EM-filled gaps. Several BBE series have no FRED-MD counterpart, among them the seven NAPM indexes, the four real PCE components, mobile home shipments, M3, three S&P sub-indexes, the NYSE index, the sensitive materials price index and the Michigan expectations index.

## Side-by-side with the paper

`figures/us_bbe_main_bbe_layout.png`, `figures/us_bbe_step_KM_bbe_layout.png` and `figures/us_bbe_K5_bbe_layout.png` show the main run, the K + M run and the K = 5 run in the layout and units of BBE's Figures 1 and 3. `python -m src.models.compare_bbe_figure --pdf <paper>` puts them next to crops of the paper's figures in `reports/local/` (gitignored, since the crops are the paper's own figures). The comparison is by eye.

In standard deviation units the main run matches BBE's Figure 1 in shape and roughly in size for the funds rate, the bill and the 5-year yield, industrial production (trough -0.69 against about -0.5), CPI, capacity utilization, unemployment, consumption, hourly earnings, housing starts, the dividend yield, the monetary base, M2 and consumer expectations. Panels built from different series (commodity prices, durable and nondurable consumption, new orders) differ, as expected.

Employment. In the BBE-layout figures the employment panel shows payroll growth, not the cumulated level. BBE's panel dips to about -0.08 standard deviations and returns to zero within about two years, which is the shape of a growth-rate response; ours bottoms at -0.088 at month 5. The paper does not say what the panel shows, so its units are inferred. Our own main figure keeps the cumulated level.

CPI. In our reading of BBE's Figure 1, the point estimate rises by about 0.1 standard deviations in the first months and turns negative around month 8, and the lower band sits at or just above zero for the first two or three months. So their figure shows a small early rise, although their text says the two-step FAVAR has no price puzzle. The main run shows the same pattern: +0.11 standard deviations at month 5, negative from month 12.

## R2 of the plotted variables

Share of each transformed series' variance explained by the factors and the funds rate, over the months the series is observed: the measure in BBE's Table 1. Panels with R2 below 0.2 are marked in the figures.

| variable | main | K + M reduced to K | K = 5 | hybrid | FRED-MD | BBE Table 1 | comparable with BBE |
|---|---|---|---|---|---|---|---|
| Federal funds rate | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | yes |
| Industrial production | 0.71 | 0.86 | 0.88 | 0.79 | 0.73 | 0.71 | yes |
| CPI | 0.87 | 0.47 | 0.88 | 0.88 | 0.68 | 0.87 | yes |
| 3-month T-bill | 0.97 | 0.97 | 0.98 | 0.97 | 0.37 | 0.98 | yes |
| 5-year Treasury | 0.94 | 0.94 | 0.94 | 0.90 | 0.41 | 0.93 | yes |
| Monetary base | 0.01 | 0.02 | 0.02 | 0.01 | 0.02 | 0.10 | yes |
| M2 | 0.05 | 0.10 | 0.38 | 0.06 | 0.05 | 0.05 | yes |
| Yen per dollar | 0.03 | 0.06 | 0.07 | 0.01 | 0.04 | 0.03 | yes |
| PPI crude materials | 0.17 | 0.07 | 0.17 | 0.16 | 0.21 | 0.65 | no, different series |
| Capacity utilization | 0.73 | 0.72 | 0.78 | 0.82 | 0.75 | 0.75 | yes |
| Real consumption | 0.13 | 0.11 | 0.14 | 0.13 | 0.13 | 0.11 | yes |
| IP durable consumer goods | 0.38 | 0.53 | 0.54 | 0.50 | 0.40 | 0.06 | no, proxy |
| IP nondurable consumer goods | 0.10 | 0.21 | 0.23 | 0.15 | 0.14 | 0.06 | no, proxy |
| Unemployment rate | 0.85 | 0.73 | 0.87 | 0.37 | 0.38 | 0.82 | yes |
| Payroll employment | 0.75 | 0.74 | 0.75 | 0.74 | 0.71 | 0.71 | yes |
| Avg hourly earnings, mfg | 0.20 | 0.16 | 0.25 | 0.28 | 0.01 | 0.07 | yes |
| Housing starts | 0.48 | 0.89 | 0.90 | 0.55 | 0.43 | 0.39 | yes |
| New orders, durables | 0.16 | 0.18 | 0.19 | 0.19 | 0.17 | 0.62 | no, different series |
| S&P dividend yield | 0.54 | 0.40 | 0.70 | 0.55 | 0.28 | 0.55 | yes |
| Consumer sentiment | 0.04 | 0.04 | 0.04 | 0.04 | 0.02 | 0.70 | no, see below |

In the main run, 13 of the 14 comparable variables are within 0.1 of BBE's Table 1; the exception is hourly earnings (0.20 against 0.07). The monetary base is within 0.1 in absolute terms but much lower relative to its size (0.01 against 0.10).

M2, the monetary base and the yen have very little fit, as in BBE's Table 1, so their responses are the small, imprecise part of each series that happens to load on the factors. BBE make the same point about money. With K = 5, M2's R2 rises to 0.38 and M2 falls (-0.07% after 9 months, band below zero for 10 months), which is BBE's Figure 3 pattern. Consumer sentiment has an R2 of 0.04; BBE's 0.70 is for a different series in levels.

## Consumer sentiment: why it has a response

UMCSENTx is out of the factor panel because 44% of the window is missing (it is quarterly before 1978). The factors are estimated without it. Its response comes from regressing the series on [1, factors, funds rate] over the 283 months where it exists (1978:02 to 2001:08) and mapping the VAR responses through those loadings, the same calculation used for every plotted variable. The config marks it `out_of_panel` with the reason, the runner refuses to plot any variable outside the factor panel without one, and the figures and the R2 table label it.

## Price puzzle

| run | peak CPI rise, months 0-24 | months with band above zero (0-24) | CPI at 48 months |
|---|---|---|---|
| plain VAR: IP growth, inflation, funds rate; 13 lags | +0.10% at 23 | 22 | +0.07% |
| main: appendix codes, K components, K = 3, 13 lags | +0.03% at 5 | 7 | -0.27% |
| K + M reduced to K | +0.11% at 20 | 14 | +0.08% |
| K + M, all kept | +0.04% at 6 | 7 | -0.19% |
| K = 5 | +0.05% at 6 | 9 | -0.17% |
| BIC lags (2) | +0.24% at 24 | 25 | +0.31% |
| hybrid codes | +0.03% at 5 | 7 | -0.25% |
| FRED-MD codes | +0.17% at 24 | 4 | +0.39% |
| first run: FRED-MD codes, K = 6, 2 lags | +0.07% at 12 | 7 | -0.23% |
| pre-ZLB extension (to 2007:12), main spec | +0.05% at 8 | 11 | -0.16% |

The main run has a small, short-lived price puzzle: CPI is 0.03% higher at month 5 and the band is above zero for months 0 to 6. CPI turns negative after 12 months and is significantly negative from month 33. In our reading, BBE's Figure 1 has a similar early rise.

Lag length drives the size of the puzzle. With the main spec's first step and appendix codes, the largest CPI rise in the first two years falls as lags go from BIC's 2 to 6 to 13: from 0.24 to 0.08 to 0.03% at K = 3, from 0.18 to 0.07 to 0.05% at K = 5, and from 0.16 to 0.08 to 0.05% at K = 7 (`results/us_bbe_grid.csv`). With 2 lags CPI keeps rising for four years. BBE report that 7 lags gave results similar to 13.

## Robustness

`figures/us_bbe_robustness_first_step.png` compares the three first steps; `figures/us_bbe_robustness.png` changes K, lags or transformation codes one at a time.

- K + M reduced to K: see "Why plain K components".
- K + M, all kept: between the two. CPI +0.04% at month 6, -0.19% at month 48; IP trough -0.33%.
- K = 5: IP trough -0.34%; M2 falls; the dollar appreciates more (+0.48%); CPI +0.05% at month 6, -0.17% at month 48.
- BIC lags: BIC picks 2. The funds rate is still 0.21 pp up after a year; CPI rises to +0.31% at month 48.
- Hybrid codes: very close to the main run (CPI +0.03% at month 5, -0.25% at month 48).
- FRED-MD codes: the bill and the 5-year yield do not move on impact; CPI and M2 drift up over four years (+0.39% and +1.2%), with very wide bands from the second differences.
- First run (`figures/us_bbe_fred_md_first.png`), kept for the record.
- Pre-ZLB extension to 2007:12 (`figures/us_bbe_pre_zlb.png`): close to the main run. IP trough -0.66% after 20 months; CPI +0.05% at month 8, -0.16% at month 48.

## Bai-Ng (reported, not used to choose K)

| panel | IC_p1 | IC_p2 | IC_p3 |
|---|---|---|---|
| BBE sample, appendix codes | 10 | 9 | 12 |
| BBE sample, hybrid codes | 11 | 8 | 12 |
| BBE sample, FRED-MD codes | 6 | 6 | 12 |
| pre-ZLB sample, appendix codes | 10 | 10 | 12 |

12 is the search cap. The criteria assume stationary data, and several series are in levels. BBE note that Bai-Ng does not say how many factors belong in the VAR, and use 3 and 5.

## Open items

1. The commercial paper rate is the one interest rate left in first differences, because BBE do not have it.
2. Remaining differences listed above: the slow/fast split for orders and inventories, the proxies and the consumer sentiment series.
3. No runs after 2007. The funds rate sat at the lower bound in 2009-2015 and 2020-2022, so a later sample needs a different policy indicator.

## Not done in Phase 1

- No real-time evaluation. The vintages are cached and loadable; they are used in Phase 5.
- The FRED API key was checked once with a single metadata request and is not used yet.
- No Bayesian (one-step) FAVAR.
