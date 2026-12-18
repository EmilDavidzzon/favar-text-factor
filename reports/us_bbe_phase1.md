# Phase 1: BBE two-step FAVAR on US FRED-MD

Status: checked against the BBE paper (18 December 2026). Decisions are in `docs/SPEC.md`, "Decisions log". Numbers below come from `us_bbe_run_summary.md` and `results/`; figures are in `figures/`.

The paper used for the check is the Federal Reserve working paper version: Bernanke, Boivin and Eliasz, "Measuring the Effects of Monetary Policy: A Factor-Augmented Vector Autoregressive (FAVAR) Approach", FEDS 2004-03, revised December 2003. The published QJE (2005) version may differ in details and has not been checked. Values taken from the paper are in `config/bbe_reference.yaml`.

## Data

FRED-MD no longer lives at `files.stlouisfed.org`; that path redirects to the FRED home page. The files are linked from the St. Louis Fed research page (`stlouisfed.org/research/economists/mccracken/fred-databases`), and the link labelled "current.csv" points at the latest dated file, `2026-11-md.csv` on 18 December 2026. The fetcher reads that page to find it. The site drops requests with an unknown custom User-Agent, so the fetcher sends the default `python-requests` agent.

Cached: the current file, the 2026 dated files (August exists only as a revised file, `2026-rev-08-md.csv`), both vintage archives and the series appendix. Every monthly vintage from 1999-08 to 2026-11 (328 files) loads through `src.fetch.fred_md.load_vintage`.

All estimates use the November 2026 vintage. The main sample is 1959:03 to 2001:08, BBE's window minus the two months lost to second differences of the credit series. The panel has 120 series, 74 slow and 46 fast. Five were dropped for having more than 5% of the window missing: ACOGNO, ANDENOx, TWEXAFEGSMTHx, UMCSENTx and VIXCLSx. In the main panel the McCracken-Ng ten-IQR rule removed 41 points, 30 of them oil price months; EM filled those and the 50 missing permit observations.

## Main specification and why it changed

The main run uses BBE-style transformations: interest rates, bond yields and the S&P dividend yield in levels; prices, wages and money (M1, M2, monetary base, total reserves) in log first differences; every other series on its FRED-MD tcode, so credit stays in second log differences. K = 3 factors plus the funds rate, 13 lags, funds rate ordered last, a 25 bp shock, and 500 bootstrap draws with factors re-estimated in each draw. Bands are 90% percentile intervals.

Replicating BBE was the Phase 1 target, written into the spec before any estimation. The first run used the published FRED-MD tcodes, as the spec asked, and did not match BBE on interest rates: the 3-month bill and the 5-year yield did not move on impact. The switch to BBE-style transformations was made after that run, to match the paper. The diagnostic below is the reason. It measures how much of the funds rate's VAR innovation is left for the policy shock once the factor innovations, which are ordered first, are projected out.

| comparison | FRED-MD tcodes | BBE-style |
|---|---|---|
| first run (K = 6, 2 lags) against main spec (K = 3, 13 lags) | 24% | 94% |
| same K and lags: K = 3, 13 lags | 74% | 94% |
| same K and lags: K = 5, 13 lags | 51% | 74% |
| same K and lags: K = 7, BIC (2 lags) | 24% | 66% |

The first row is the headline comparison, but it also changes K and lags. The other rows hold those fixed and isolate the transformations, which still account for a gap of 20 to 42 points. The mechanism: with rates in first differences, one factor tracks the month's change in the funds rate (the rotated factors explain 32 to 42% of it, against 14 to 16% with rates in levels), and the recursive ordering then treats that movement as a non-policy innovation. The paper confirms that BBE kept interest rates in levels (Appendix B, code 1 for every rate, yield and spread).

## Check against BBE's data appendix and method

Differences are listed here and not changed, except the dividend yield (see the decisions log). "Effect" comes from point-estimate reruns of the main spec with the BBE choice swapped in.

### Transformations

| series | BBE (Appendix B) | ours, main spec |
|---|---|---|
| unemployment rate, capacity utilization, mean unemployment duration, overtime hours | levels (1) | first differences (2) |
| unemployed by duration, four series | levels (1) | log differences (5) |
| help-wanted index | log differences (5) | first differences (2) |
| help-wanted to unemployed ratio | log level (4) | first differences (2) |
| S&P price-earnings ratio | level (1) | log differences (5) |
| nonborrowed reserves | log differences (5) | FRED-MD code 7 |
| C&I loans, nonrevolving consumer credit | log differences (5) | second log differences (6), per checkpoint decision 1 |
| consumer expectations | Michigan expectations index, level (1), in the panel | Michigan sentiment, first differences (2), outside the panel |
| S&P dividend yield | level (1) | level (1), changed at this review |

Everything else matches: industrial production, income, employment, hours, consumption, housing (log levels), orders, stock prices, exchange rates, interest rates and spreads, money and reserves, prices and average hourly earnings. Counting total reserves as money agrees with BBE, who list it under money in log differences.

Effect: switching the first seven rows to BBE's codes lowers the policy shock share from 94% to 84%, deepens the IP trough from -0.56% to -0.61%, cuts the peak unemployment rise from 0.09 to 0.07 pp, and leaves the early CPI rise about the same (0.026% against 0.032%).

### Slow and fast variables

| group | BBE | ours |
|---|---|---|
| orders and inventories | fast (no asterisk) | slow |
| NAPM commodity prices | fast | not in FRED-MD; oil price and metals PPI, which BBE do not have, are slow here |
| housing | fast | fast |
| consumption, output, employment, prices, wages | slow | slow |
| consumer expectations | fast | fast (outside the panel) |

Effect: moving orders, inventories, oil and metals prices to fast (68 slow series instead of 74) changes the responses by less than 0.00001.

### Plotted variables

| BBE panel | BBE series | ours | match |
|---|---|---|---|
| FFR, IP, CPI, 3m bills, 5y bonds, M2, yen, capacity utilization, personal consumption, unemployment, housing starts, dividends | as in Appendix B | FRED-MD equivalent | same concept |
| monetary base | adjusted for reserve requirement changes (FMFBA) | BOGMBASE | as far as I know not adjusted; not checked |
| commodity price index | most likely PMCP, the NAPM commodity prices index (only series of that name) | PPI crude materials (BBE's PWCMSA) | different series |
| durable and nondurable consumption | real PCE components | IP durable and nondurable consumer goods (BBE's IPCD, IPCN) | proxy; FRED-MD has no real PCE components |
| employment | LHEM (household) or LPNAG (payroll); the label does not say | payroll employment | see the side-by-side: the panel looks uncumulated |
| average hourly earnings | construction (LEHCC) or manufacturing (LEHM); not said | goods-producing | ours is in neither; FRED-MD has both of BBE's series |
| new orders | NAPM new orders, consumer goods orders or capital goods orders; not said | durable goods orders | not in BBE's panel |
| consumer expectations | Michigan expectations index (HHSNTN) | Michigan sentiment | proxy, see below |

### Method

1. First step. The paper says the common components are estimated with the first K + M principal components, 4 for K = 3 with the funds rate as the one observed factor (section 2). We use K. The paper does not say how the extra column is handled after the rotation. Keeping all four rotated columns in the VAR gives the same qualitative picture, but the IP trough is -0.36% instead of -0.56%, the early CPI rise is 0.042% instead of 0.032%, M2 falls more (-0.08%) and the policy shock share is 74% instead of 94%.
2. Bootstrap. BBE use a procedure "based on Kilian (1998)" that accounts for factor uncertainty, without further detail. Ours resamples VAR and observation residuals, rebuilds the panel and re-estimates everything in each draw, with percentile bands and no bias correction.
3. Units. BBE's figures are "in standard deviation units" (footnote 12). Our main figures are in percent and percentage points; the BBE-layout figures convert ours to standard deviation units.
4. Data. BBE use 120 series from DRI/McGraw-Hill as in Stock and Watson, 1959:01 to 2001:08, balanced. Ours are 120 FRED-MD series from the November 2026 vintage, with later data revisions, the McCracken-Ng outlier rule (BBE mention none) and EM-filled gaps. Several BBE series have no FRED-MD counterpart, among them the seven NAPM indexes, the four real PCE components, mobile home shipments, M3, three S&P sub-indexes, the NYSE index, the sensitive materials price index and the Michigan expectations index.

## Side-by-side with the paper

`figures/us_bbe_main_bbe_layout.png` and `figures/us_bbe_K5_bbe_layout.png` show our K = 3 and K = 5 runs in the layout and units of BBE's Figures 1 and 3. `python -m src.models.compare_bbe_figure --pdf <paper>` puts them next to crops of the paper's figures in `reports/local/` (gitignored, since the crops are the paper's own figures). The comparison below is by eye.

In standard deviation units the two match closely for the funds rate, the 3-month bill and the 5-year yield (peaks of 0.07 to 0.10 sd, back near zero within a year, slightly negative after), industrial production (trough around -0.5 to -0.67 sd after 15 to 20 months, partial recovery), capacity utilization, unemployment (peak about +0.05 to +0.06 sd), personal consumption (a dip, then a rise above zero by month 48), housing starts (a dip of about -0.07 sd within months, back to zero), the dividend yield (a jump on impact, then below zero) and the monetary base (flat). M2 shows the same pattern in both: a small late rise with K = 3, which BBE call a liquidity puzzle, and a fall with K = 5. Consumer expectations dips and then rises above zero in BBE's figure as in ours.

CPI: BBE's Figure 1 point estimate rises by about 0.1 sd in the first months and turns negative around month 8, and its lower band sits at or just above zero for the first two or three months. Ours rises by about 0.11 sd at month 5, turns negative after 13 months and has its band above zero for months 0 to 6. So the small early rise is in BBE's own figure too, at about the same size, although their text says the two-step FAVAR has no price puzzle. Ours lasts a few months longer and is more clearly above zero. Their Figure 3 (K = 5) shows the same early rise, as does our K = 5 run.

Employment is the one large mismatch. BBE's panel dips to about -0.08 sd by month 8 and returns to zero by about month 28. Our cumulated payroll response falls to -0.86 sd and stays below -0.5. The uncumulated monthly growth response of payrolls, in the same units, bottoms at -0.084 sd at month 5 and is back near zero by month 19 to 24, which is close to BBE's panel. That suggests their employment panel shows the growth rate, not the level, though the paper does not say so.

Panels built from different series (commodity prices, durable and nondurable consumption, new orders) differ, as expected. BBE's bands are wider at long horizons for IP and consumption; the bootstraps differ.

## R2 of the plotted variables

Share of each transformed series' variance explained by the factors and the funds rate (regression on [1, F, FFR] over the months the series is observed). This is the measure in BBE's Table 1. Panels with R2 below 0.2 are marked in the figures.

| variable | ours, K = 3 | ours, K = 5 | BBE Table 1 | same series and transformation as BBE |
|---|---|---|---|---|
| Federal funds rate | 1.00 | 1.00 | 1.00 | yes |
| Industrial production | 0.79 | 0.89 | 0.71 | yes |
| CPI | 0.88 | 0.88 | 0.87 | yes |
| 3-month T-bill | 0.97 | 0.98 | 0.98 | yes |
| 5-year Treasury | 0.90 | 0.94 | 0.93 | yes |
| Monetary base | 0.01 (low) | 0.04 | 0.10 | yes |
| M2 | 0.06 (low) | 0.26 | 0.05 | yes |
| Yen per dollar | 0.01 (low) | 0.07 | 0.03 | yes |
| PPI crude materials (BBE: commodity price index) | 0.16 (low) | 0.24 | 0.65 | no, different series |
| Capacity utilization | 0.82 | 0.88 | 0.75 | no, differences against levels |
| Real consumption | 0.13 (low) | 0.14 | 0.11 | yes |
| IP durable consumer goods (BBE: durable consumption) | 0.50 | 0.57 | 0.06 | no, proxy |
| IP nondurable consumer goods (BBE: nondurable consumption) | 0.15 (low) | 0.23 | 0.06 | no, proxy |
| Unemployment rate | 0.37 | 0.38 | 0.82 | no, differences against levels |
| Payroll employment | 0.74 | 0.75 | 0.71 | yes |
| Avg hourly earnings, goods-producing | 0.26 | 0.27 | 0.07 | no, different series |
| Housing starts | 0.55 | 0.88 | 0.39 | yes |
| New orders, durables | 0.19 (low) | 0.20 | 0.62 | no, different series |
| S&P dividend yield | 0.55 | 0.58 | 0.55 | yes |
| Consumer sentiment (BBE: expectations index) | 0.04 (low) | 0.06 | 0.70 | no, see below |

Where the series and transformation are the same, our R2 is within 0.1 of BBE's in every row but housing starts (0.55 against 0.39). The monetary base is within 0.1 in absolute terms but much lower relative to its size (0.01 against 0.10).

M2 looks odd because three factors barely explain it, not because of the economics. The factors and the funds rate account for 6% of M2 growth, the same as in BBE (5%), so its response is the small, imprecise part of the series that happens to load on the factors. BBE say the same about money in their text. With K = 5, R2 rises to 0.26 and M2 falls by 0.10% within a year, with a band below zero for 20 months, which matches BBE's Figure 3. The monetary base and the yen are in the same position.

Consumer sentiment also has very little fit (R2 0.04 over 283 months). BBE's 0.70 is for a different series in levels, inside the panel; a persistent index in levels is well fitted by slow-moving factors, while monthly changes in sentiment are mostly noise. Its response shape (a dip, then a rise above zero) matches BBE's, but with this fit it says little.

## Consumer sentiment: why it has a response

UMCSENTx is out of the factor panel because 44% of the window is missing (it is quarterly before 1978). The factors are estimated without it. Its response comes from the observation equation: regress the series on [1, factors, funds rate] over the 283 months where it exists (1978:02 to 2001:08) and map the VAR responses through those loadings. That is the same calculation used for every plotted variable, so the number itself is computed consistently.

The inconsistency was in the reporting: the earlier write-up said the series was dropped and then plotted it like the others, without saying that its loadings use a shorter sample and that it does not inform the factors. Fixed as follows. The config marks it `out_of_panel` with the reason; the runner now refuses to plot any variable outside the factor panel unless the config gives a reason; the figures and the R2 table label it "not in factor panel". The remaining difference from BBE (their expectations index is in levels and inside the panel) is listed above.

## Price puzzle

It shows up in the main run, small and short-lived, and BBE's own Figure 1 shows a similar early rise (see the side-by-side). CPI rises 0.03% by month 5, and the band is above zero for months 0 to 6. CPI turns negative after 13 months and reaches -0.25% at month 48, but from month 7 on the band includes zero, so the fall is never significant.

| run | peak CPI rise, months 0-24 | months with band above zero (0-24) | CPI at 48 months |
|---|---|---|---|
| plain VAR: IP growth, inflation, funds rate; 13 lags | +0.10% at 23 | 22 | +0.07% |
| main: BBE-style, K = 3, 13 lags | +0.03% at 5 | 7 | -0.25% |
| K = 5, 13 lags | +0.05% at 6 | 8 | -0.22% |
| BIC lags (2), K = 3 | +0.25% at 24 | 25 | +0.29% |
| FRED-MD tcodes, K = 3, 13 lags | +0.17% at 24 | 4 | +0.39% |
| first run: FRED-MD tcodes, K = 6, 2 lags | +0.07% at 12 | 7 | -0.23% |
| pre-ZLB extension (to 2007:12), main spec | +0.04% at 6 | 9 | -0.18% |

Lag length drives the size of the puzzle. In the point-estimate grid (`results/us_bbe_grid.csv`), with BBE-style transformations the largest CPI rise in the first two years falls as lags go from BIC's 2 to 6 to 13: from 0.25 to 0.08 to 0.03% at K = 3, from 0.18 to 0.09 to 0.05% at K = 5, and from 0.14 to 0.09 to 0.06% at K = 7. With 2 lags CPI keeps rising for four years. Once lags are fixed at 13, K matters much less. BBE report that 7 lags gave results similar to 13.

## Robustness

`figures/us_bbe_robustness.png` changes one thing at a time from the main run.

- K = 5: close to the main run. The IP trough is shallower (-0.43%), M2 falls (see above) and the dollar appreciates more (0.56% at month 21).
- BIC lags: BIC picks 2. The funds rate is far more persistent (still 0.22 pp after a year), and so are the bill and the 5-year yield. CPI rises steadily to +0.29% at month 48.
- FRED-MD tcodes with the same K and lags: the bill and the 5-year yield never rise more than 0.03 pp, the IP trough is half as deep (-0.28%), and CPI and M2 drift up over four years (+0.39% and +1.2%). Second differences make the CPI and money bands very wide.
- First run (`figures/us_bbe_fred_md_first.png`): kept for the record. Its interest rates do not move on impact, and its CPI and money bands are very wide.
- Pre-ZLB extension to 2007:12 (`figures/us_bbe_pre_zlb.png`): very close to the main run. IP bottoms at -0.52% after 15 months; CPI peaks at +0.04% after 6 months and turns negative after 16.

## Bai-Ng (reported, not used to choose K)

| panel | IC_p1 | IC_p2 | IC_p3 |
|---|---|---|---|
| BBE sample, FRED-MD tcodes | 6 | 6 | 12 |
| BBE sample, BBE-style | 11 | 8 | 12 |
| pre-ZLB sample, BBE-style | 9 | 8 | 12 |

12 is the search cap. The criteria assume stationary data; rates in levels are close to a unit root, which probably explains the larger counts on the BBE-style panels. BBE also note that Bai-Ng does not answer how many factors belong in the VAR, and use 3 and 5.

## Open items

1. First step with K or K + M principal components (method item 1).
2. Transformation and variable differences listed above, in particular the labour-market series in levels, the average hourly earnings series (FRED-MD has both of BBE's), and whether to plot employment as a growth rate to match BBE's panel.
3. No runs after 2007. The funds rate sat at the lower bound in 2009-2015 and 2020-2022, so a later sample needs a different policy indicator.

## Not done in Phase 1

- No real-time evaluation. The vintages are cached and loadable; they are used in Phase 5.
- The FRED API key was checked once with a single metadata request and is not used yet.
- No Bayesian (one-step) FAVAR.
