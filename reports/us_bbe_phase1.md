# Phase 1: BBE two-step FAVAR on US FRED-MD

Status: second review done (18 December 2026). Decisions are in `docs/SPEC.md`, "Decisions log". Numbers below come from `us_bbe_run_summary.md` and `results/`; figures are in `figures/`.

The replication target is the Federal Reserve working paper version of the paper: Bernanke, Boivin and Eliasz, "Measuring the Effects of Monetary Policy: A Factor-Augmented Vector Autoregressive (FAVAR) Approach", FEDS 2004-03, revised December 2003. Every comparison with "BBE" below is against that version. The published QJE (2005) version has not been checked. Values taken from the paper are in `config/bbe_reference.yaml`.

## Data

FRED-MD no longer lives at `files.stlouisfed.org`; that path redirects to the FRED home page. The files are linked from the St. Louis Fed research page (`stlouisfed.org/research/economists/mccracken/fred-databases`), and the link labelled "current.csv" points at the latest dated file, `2026-11-md.csv` on 18 December 2026. The fetcher reads that page to find it. The site drops requests with an unknown custom User-Agent, so the fetcher sends the default `python-requests` agent.

Cached: the current file, the 2026 dated files (August exists only as a revised file, `2026-rev-08-md.csv`), both vintage archives and the series appendix. Every monthly vintage from 1999-08 to 2026-11 (328 files) loads through `src.fetch.fred_md.load_vintage`.

All estimates use the November 2026 vintage. The main sample is 1959:03 to 2001:08, BBE's window minus the two months lost to second differences of the series that keep FRED-MD code 6. The panel has 120 series, 74 slow and 46 fast. Five were dropped for having more than 5% of the window missing: ACOGNO, ANDENOx, TWEXAFEGSMTHx, UMCSENTx and VIXCLSx. The McCracken-Ng ten-IQR outlier rule and an EM fill handle the remaining outliers and gaps.

## Main specification

Transformations. Every FRED-MD series that matches a series in BBE's Appendix B takes BBE's transformation code; series BBE do not have keep their FRED-MD code. 92 FRED-MD series match one of BBE's (`series_map` in `config/bbe_reference.yaml`, each marked as an exact or close match), and 43 of them get a different code from FRED-MD's. The appendix is the replication target, so this choice follows the paper and does not depend on which set of results looks better. The previous main spec, a hybrid with rates and yields in levels, prices, wages and money in log first differences and everything else on FRED-MD codes, is now a robustness run.

First step. BBE estimate the common components with the first K + M principal components (section 2 of the paper), with M = 1 for the funds rate. The main spec does the same and then reduces to K factors for the VAR:

1. C: the first K + M = 4 principal components of the standardised panel.
2. F^s: the first K = 3 principal components of the slow-moving series.
3. Regress each column of C on [1, F^s, funds rate] and subtract the funds-rate term: F~ = C - b_y Y. F~ has 4 columns.
4. Demean F~, take its singular value decomposition and keep the first K = 3 left singular vectors, scaled so F'F/T = I. These span the 3-dimensional subspace that explains most of F~'s variance. Each is a linear combination of the purged columns, so none carries the funds rate's direct effect. In the main run the dropped direction holds 7.9% of F~'s variance.
5. VAR in [F, funds rate].

The paper does not say how BBE reduce the K + M purged columns to K; step 4 is my choice, made before seeing the results. Plain K components and the version that keeps all K + M columns are robustness runs.

Everything else: K = 3, 13 lags, funds rate ordered last, a 25 bp shock, 500 bootstrap draws with the factors re-estimated in each draw, 90% percentile bands. Average hourly earnings is now BBE's manufacturing series (LEHM, FRED-MD CES3000000008). BBE's figure label does not say whether it shows manufacturing (LEHM) or construction (LEHCC); I took manufacturing because it covers far more workers.

## How the specification got here

1. First run: published FRED-MD codes, K = 6 (Bai-Ng), 2 lags, K principal components. The 3-month bill and the 5-year yield did not move on impact.
2. First review: the hybrid codes, K = 3, 13 lags, K principal components, chosen to match BBE after the first run. The reason given was the policy shock share: the share of the funds rate's VAR innovation left for the policy shock after the factor innovations are projected out. It was 24% in the first run and 94% under the hybrid; holding K = 3 and 13 lags fixed, 74% against 94%.
3. Second review: BBE's appendix codes for matched series, and K + M components in the first step.

With the K + M first step the shock share no longer separates the transformation sets:

| K and lags (first step K + M) | FRED-MD codes | hybrid | BBE appendix |
|---|---|---|---|
| K = 3, 13 lags | 83% | 90% | 84% |
| K = 5, 13 lags | 80% | 70% | 70% |
| K = 7, BIC lags | 72% | 67% | 60% |

The FRED-MD run still fails on interest rates, for a different reason: the 3-month bill moves 0.006 pp on impact. A rate in first differences hardly loads on the level of the funds rate in the observation equation, so its response cannot track the funds rate on impact. With FRED-MD codes the factors still explain 32 to 40% of the month's change in the funds rate, against 14 to 15% under the other two sets.

## First step: the main run matches BBE worse than plain K

The main run (K + M reduced to K) matches BBE's Figure 1 worse than the run with plain K components, on the figure and on BBE's Table 1.

- CPI. Main: CPI rises 0.11% by month 20, the band is above zero for 13 of the first 25 months, and CPI is still +0.08% at month 48. Plain K: +0.03% at month 5, negative from month 12, significantly negative from month 29, -0.27% at month 48. BBE's CPI falls (see the side-by-side).
- Average hourly earnings: main rises slightly (+0.05% at month 25); plain K falls (-0.18% at month 48), as in BBE.
- Industrial production: trough -0.30% in main against -0.58% in plain K; BBE's trough is about -0.5 standard deviations, close to plain K's -0.69 in the same units.
- Employment growth (standard deviation units): main bottoms at -0.054 at month 8, plain K at -0.088 at month 5; BBE's panel bottoms at about -0.08.
- R2 against BBE's Table 1, over the 14 plotted variables with the same series and transformation as BBE: main is within 0.1 for 10 of them, with a mean absolute gap of 0.116; plain K is within 0.1 for 13, with a mean gap of 0.033. Plain K reproduces Table 1 closely: IP 0.71 (BBE 0.71), CPI 0.87 (0.87), M2 0.05 (0.05), yen 0.03 (0.03), 3-month bill 0.98 (0.98).

Why: the direction dropped in step 4 is mostly inflation. Its correlation with CPI inflation is 0.88, and dropping it cuts CPI inflation's R2 on the factors and the funds rate from 0.88 to 0.47. Inflation loads mainly on the first two principal components (correlations 0.53 and 0.69), which are also the two most correlated with the funds rate (0.73 and 0.51; inflation and the funds rate correlate at 0.60 over the sample). Purging the funds rate removes 43% and 25% of their variance, and what is left along the inflation direction has the least variance of the four, so step 4 drops it. The variance rule in step 4 would be safe if the panel had exactly K + M factors, so that the extra column were pure funds rate. This panel has more (Bai-Ng IC_p2 gives 9), so the extra column is a real factor.

The main spec is unchanged: it follows the decision, and I have not picked a first step by how well it fits. Two things are for you to weigh. The R2 match to Table 1 is evidence about what BBE implemented (it points to K components), which is a different question from which responses look more plausible. And the mechanism above is a reason, independent of fit, to doubt the variance rule when the panel has more than K + M factors.

## Check against BBE's appendix and method

### Transformations

All 92 matched series now use BBE's codes. The codes that differ from FRED-MD's are: capacity utilization, the unemployment rate, mean duration, overtime hours, the four unemployed-by-duration counts, the P/E ratio, the dividend yield and all interest rates in levels; the help-wanted ratio in log levels; the help-wanted index, M1, M2, the monetary base, total and nonborrowed reserves, C&I loans, nonrevolving credit, four PPIs, ten CPIs and both of BBE's hourly earnings series in log differences. The full list is in the run summary.

Series without a BBE counterpart keep FRED-MD codes. Among them: the commercial paper rate (first differences, the one interest rate not in levels), the oil price, the metals PPI, the four PCE price indexes, goods-producing earnings, real estate loans, two consumer loan series and bank securities holdings (all second log differences), and Michigan sentiment (first differences). Michigan sentiment is not treated as a match for BBE's Michigan expectations index, which is a component of it.

### Slow and fast variables

| group | BBE | ours |
|---|---|---|
| orders and inventories | fast (no asterisk) | slow |
| NAPM commodity prices | fast | not in FRED-MD; oil price and metals PPI, which BBE do not have, are slow here |
| housing | fast | fast |
| consumption, output, employment, prices, wages | slow | slow |
| consumer expectations | fast | fast (outside the panel) |

At the first review, moving orders, inventories, oil and metals prices to fast changed the responses by less than 0.00001 (measured under the hybrid codes and K components). Not changed.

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

1. First step: K + M components reduced to K, as above. The reduction rule is not in the paper.
2. Bootstrap: BBE use a procedure "based on Kilian (1998)" that accounts for factor uncertainty, without further detail. Ours resamples VAR and observation residuals, rebuilds the panel and re-estimates everything in each draw, with percentile bands and no bias correction.
3. Units: BBE's figures are "in standard deviation units" (footnote 12). Our main figures are in percent and percentage points; the BBE-layout figures convert to standard deviation units.
4. Data: BBE use 120 DRI/McGraw-Hill series as in Stock and Watson, 1959:01 to 2001:08, balanced. Ours are 120 FRED-MD series from the November 2026 vintage, with later revisions, the McCracken-Ng outlier rule (BBE mention none) and EM-filled gaps. Several BBE series have no FRED-MD counterpart, among them the seven NAPM indexes, the four real PCE components, mobile home shipments, M3, three S&P sub-indexes, the NYSE index, the sensitive materials price index and the Michigan expectations index.

## Side-by-side with the paper

`figures/us_bbe_main_bbe_layout.png`, `figures/us_bbe_step_K_bbe_layout.png` and `figures/us_bbe_K5_bbe_layout.png` show the main, plain-K and K = 5 runs in the layout and units of BBE's Figures 1 and 3. `python -m src.models.compare_bbe_figure --pdf <paper>` puts them next to crops of the paper's figures in `reports/local/` (gitignored, since the crops are the paper's own figures). The comparison is by eye.

Employment. In the BBE-layout figures the employment panel shows payroll growth, not the cumulated level. BBE's panel dips to about -0.08 standard deviations and returns to zero within about two years, which is the shape of a growth-rate response. The paper does not say what the panel shows, so its units are inferred. Our own main figure keeps the cumulated level.

CPI. In our reading of BBE's Figure 1, the point estimate rises by about 0.1 standard deviations in the first months and turns negative around month 8, and the lower band sits at or just above zero for the first two or three months. So their figure shows a small early rise, although their text says the two-step FAVAR has no price puzzle. Plain K shows the same pattern (+0.1 standard deviations at month 5, negative from month 12). The main run does not: its CPI stays above zero for four years.

Apart from CPI, hourly earnings and the depth of the IP trough, both runs match BBE's Figure 1 in shape for the funds rate, the bill and the 5-year yield, capacity utilization, unemployment, consumption, housing starts, the dividend yield, the monetary base, M2 and consumer expectations. Panels built from different series (commodity prices, durable and nondurable consumption, new orders) differ, as expected.

## R2 of the plotted variables

Share of each transformed series' variance explained by the factors and the funds rate, over the months the series is observed: the measure in BBE's Table 1. Panels with R2 below 0.2 are marked in the figures.

| variable | main | plain K | K = 5 | hybrid | FRED-MD | BBE Table 1 | comparable with BBE |
|---|---|---|---|---|---|---|---|
| Federal funds rate | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | yes |
| Industrial production | 0.86 | 0.71 | 0.87 | 0.87 | 0.60 | 0.71 | yes |
| CPI | 0.47 | 0.87 | 0.84 | 0.62 | 0.70 | 0.87 | yes |
| 3-month T-bill | 0.97 | 0.97 | 0.98 | 0.97 | 0.49 | 0.98 | yes |
| 5-year Treasury | 0.94 | 0.94 | 0.95 | 0.91 | 0.60 | 0.93 | yes |
| Monetary base | 0.02 | 0.01 | 0.03 | 0.02 | 0.02 | 0.10 | yes |
| M2 | 0.10 | 0.05 | 0.45 | 0.16 | 0.07 | 0.05 | yes |
| Yen per dollar | 0.06 | 0.03 | 0.07 | 0.06 | 0.11 | 0.03 | yes |
| PPI crude materials | 0.07 | 0.17 | 0.28 | 0.13 | 0.23 | 0.65 | no, different series |
| Capacity utilization | 0.72 | 0.73 | 0.78 | 0.87 | 0.54 | 0.75 | yes |
| Real consumption | 0.11 | 0.13 | 0.15 | 0.13 | 0.06 | 0.11 | yes |
| IP durable consumer goods | 0.53 | 0.38 | 0.54 | 0.56 | 0.30 | 0.06 | no, proxy |
| IP nondurable consumer goods | 0.21 | 0.10 | 0.22 | 0.21 | 0.10 | 0.06 | no, proxy |
| Unemployment rate | 0.73 | 0.85 | 0.86 | 0.37 | 0.31 | 0.82 | yes |
| Payroll employment | 0.74 | 0.75 | 0.76 | 0.71 | 0.70 | 0.71 | yes |
| Avg hourly earnings, mfg | 0.16 | 0.20 | 0.25 | 0.18 | 0.01 | 0.07 | yes |
| Housing starts | 0.89 | 0.48 | 0.90 | 0.88 | 0.72 | 0.39 | yes |
| New orders, durables | 0.18 | 0.16 | 0.19 | 0.19 | 0.11 | 0.62 | no, different series |
| S&P dividend yield | 0.40 | 0.54 | 0.76 | 0.38 | 0.14 | 0.55 | yes |
| Consumer sentiment | 0.04 | 0.04 | 0.04 | 0.05 | 0.02 | 0.70 | no, see below |

M2, the monetary base and the yen have very little fit in every run (BBE's Table 1 has the same), so their responses are the small, imprecise part of each series that happens to load on the factors. BBE make the same point about money. With K = 5, M2's R2 rises to 0.45 and M2 falls, which is BBE's Figure 3 pattern. Consumer sentiment has an R2 of 0.04; BBE's 0.70 is for a different series in levels.

## Consumer sentiment: why it has a response

UMCSENTx is out of the factor panel because 44% of the window is missing (it is quarterly before 1978). The factors are estimated without it. Its response comes from regressing the series on [1, factors, funds rate] over the 283 months where it exists (1978:02 to 2001:08) and mapping the VAR responses through those loadings, the same calculation used for every plotted variable. The config marks it `out_of_panel` with the reason, the runner refuses to plot any variable outside the factor panel without one, and the figures and the R2 table label it.

## Price puzzle

| run | peak CPI rise, months 0-24 | months with band above zero (0-24) | CPI at 48 months |
|---|---|---|---|
| plain VAR: IP growth, inflation, funds rate; 13 lags | +0.10% at 23 | 22 | +0.07% |
| main: appendix codes, K + M reduced to K, K = 3, 13 lags | +0.11% at 20 | 13 | +0.08% |
| plain K components | +0.03% at 5 | 7 | -0.27% |
| K + M components, all kept | +0.04% at 6 | 7 | -0.19% |
| K = 5 | +0.06% at 6 | 10 | -0.07% |
| BIC lags (3) | +0.20% at 18 | 25 | +0.16% |
| hybrid codes | +0.10% at 6 | 11 | -0.02% |
| FRED-MD codes | +0.10% at 24 | 3 | +0.10% |
| first run: FRED-MD codes, K = 6, 2 lags, K components | +0.07% at 12 | 7 | -0.23% |
| pre-ZLB extension (to 2007:12), main spec | +0.07% at 5 | 11 | -0.02% |

The main run's CPI rise peaks about as high as the plain VAR's, though its band is above zero for fewer months (13 against 22), for the reason given in the first-step section. Lag length still matters: with the main spec's first step and appendix codes, the largest CPI rise in the first two years falls as lags go from BIC to 6 to 13, from 0.20 to 0.17 to 0.11% at K = 3, from 0.15 to 0.13 to 0.06% at K = 5, and from 0.22 to 0.13 to 0.07% at K = 7 (`results/us_bbe_grid.csv`). BBE report that 7 lags gave results similar to 13.

## Robustness

`figures/us_bbe_robustness_first_step.png` compares the three first steps; `figures/us_bbe_robustness.png` changes K, lags or transformation codes one at a time.

- Plain K components: described in the first-step section.
- K + M components, all kept: between the two. CPI +0.04% at month 6, -0.19% at month 48; IP trough -0.33%.
- K = 5: IP trough -0.30%; M2 falls (-0.08% at month 6, band below zero for 12 months); CPI +0.06% at month 6, -0.07% at month 48.
- BIC lags: BIC picks 3. The funds rate and yields are more persistent; CPI rises to +0.16% at month 48.
- Hybrid codes: close to the main run on activity; CPI +0.10% at month 6, back to about zero by month 48.
- FRED-MD codes: the bill and the 5-year yield do not move on impact; M2 drifts up (+0.56%) and the base down (-1.0%) over four years, with very wide bands from the second differences.
- First run (`figures/us_bbe_fred_md_first.png`), kept for the record.
- Pre-ZLB extension to 2007:12 (`figures/us_bbe_pre_zlb.png`): close to the main run. IP trough -0.37% after 15 months; CPI +0.07% at month 5, about zero at month 48.

## Bai-Ng (reported, not used to choose K)

| panel | IC_p1 | IC_p2 | IC_p3 |
|---|---|---|---|
| BBE sample, appendix codes | 10 | 9 | 12 |
| BBE sample, hybrid codes | 11 | 8 | 12 |
| BBE sample, FRED-MD codes | 6 | 6 | 12 |
| pre-ZLB sample, appendix codes | 10 | 10 | 12 |

12 is the search cap. The criteria assume stationary data, and several series are now in levels. BBE note that Bai-Ng does not say how many factors belong in the VAR, and use 3 and 5.

## Open items

1. The first step: the main spec (K + M reduced to K by variance) against plain K components; see the first-step section.
2. The commercial paper rate is the one interest rate left in first differences, because BBE do not have it.
3. Remaining differences listed above: the slow/fast split for orders and inventories, the proxies and the consumer sentiment series.
4. No runs after 2007. The funds rate sat at the lower bound in 2009-2015 and 2020-2022, so a later sample needs a different policy indicator.

## Not done in Phase 1

- No real-time evaluation. The vintages are cached and loadable; they are used in Phase 5.
- The FRED API key was checked once with a single metadata request and is not used yet.
- No Bayesian (one-step) FAVAR.
