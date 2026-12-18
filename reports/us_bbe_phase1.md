# Phase 1: BBE two-step FAVAR on US FRED-MD

Status: rerun after the Phase 1 checkpoint (18 December 2026; decisions in `docs/SPEC.md`, "Decisions log"). Still open: the check against BBE's data appendix and a side-by-side with the paper's figures, because the paper has not reached this environment. Numbers below come from `us_bbe_run_summary.md` and `results/`; figures are in `figures/`.

## Data

FRED-MD no longer lives at `files.stlouisfed.org`; that path redirects to the FRED home page. The files are linked from the St. Louis Fed research page (`stlouisfed.org/research/economists/mccracken/fred-databases`), and the link labelled "current.csv" points at the latest dated file, `2026-11-md.csv` on 18 December 2026. The fetcher reads that page to find it. The site drops requests with an unknown custom User-Agent, so the fetcher sends the default `python-requests` agent.

Cached: the current file, the 2026 dated files (August exists only as a revised file, `2026-rev-08-md.csv`), both vintage archives and the series appendix. Every monthly vintage from 1999-08 to 2026-11 (328 files) loads through `src.fetch.fred_md.load_vintage`.

All estimates use the November 2026 vintage. The main sample is 1959:03 to 2001:08, BBE's window minus the two months lost to differencing. The panel has 120 series, 74 slow and 46 fast. Five were dropped for having more than 5% of the window missing: ACOGNO, ANDENOx, TWEXAFEGSMTHx, UMCSENTx and VIXCLSx. Consumer sentiment still gets a response through its own loadings, estimated on 1978 to 2001. In the main panel the McCracken-Ng ten-IQR rule removed 41 points, 30 of them oil price months; EM filled those and the 50 missing permit observations.

## Main specification and why it changed

The main run uses BBE-style transformations: interest rates and bond yields in levels; prices, wages and money (M1, M2, monetary base, total reserves) in log first differences; every other series on its FRED-MD tcode, so credit stays in second log differences. K = 3 factors plus the funds rate, 13 lags, funds rate ordered last, a 25 bp shock, and 500 bootstrap draws with factors re-estimated in each draw. Bands are 90% percentile intervals.

Replicating BBE was the Phase 1 target, written into the spec before any estimation. The first run used the published FRED-MD tcodes, as the spec asked, and did not match BBE on interest rates: the 3-month bill and the 5-year yield did not move on impact. The switch to BBE-style transformations was made after that run, to match the paper. The diagnostic below is the reason. It measures how much of the funds rate's VAR innovation is left for the policy shock once the factor innovations, which are ordered first, are projected out.

| comparison | FRED-MD tcodes | BBE-style |
|---|---|---|
| first run (K = 6, 2 lags) against main spec (K = 3, 13 lags) | 24% | 94% |
| same K and lags: K = 3, 13 lags | 74% | 94% |
| same K and lags: K = 5, 13 lags | 51% | 78% |
| same K and lags: K = 7, BIC (2 lags) | 24% | 66% |

The first row is the headline comparison, but it also changes K and lags. The other rows hold those fixed and isolate the transformations, which still account for a gap of 20 to 42 points. The mechanism: with rates in first differences, one factor tracks the month's change in the funds rate (the rotated factors explain 32 to 42% of it, against 14 to 16% with rates in levels), and the recursive ordering then treats that movement as a non-policy innovation.

## Responses against the paper

This comparison is from memory of the paper's qualitative results, not a side-by-side with its figures. That is still to do.

In the main run (`figures/us_bbe_main.png`):

- The funds rate rises 0.25 pp on impact, peaks at 0.33 pp after a month and is back to zero after about a year. The 3-month bill and 5-year yield move 0.21 and 0.19 pp on impact.
- Industrial production falls to -0.56% after 16 months and is still -0.20% at month 48; the band excludes zero at every horizon after impact. Capacity utilization falls 0.47 pp, payroll employment 0.20% and real consumption 0.10%. Unemployment rises 0.09 pp, peaking after 18 months.
- Housing starts drop 1.4% within seven months, and new orders for durables fall 1.1%.
- PPI crude materials, standing in for BBE's commodity price index, falls 1.3% by month 48.
- The yen per dollar rate rises 0.24% by month 20, so the dollar appreciates; the band includes zero from month 15 on.

These signs and shapes are what I remember from BBE. Two responses do not fit:

- M2 and the monetary base barely move (M2 at most -0.02%), and their bands include zero throughout. I would expect a clear fall in money. With K = 5, M2 falls 0.10% after a year and the band excludes zero for 22 months.
- Consumer sentiment dips slightly and then rises to +0.8 points by month 41. The band includes zero at every horizon. I would expect it to fall. Its loadings rest on 1978 to 2001 only.

## Price puzzle

It shows up in the main run, small and short-lived. CPI rises 0.03% by month 5, and the band is above zero for months 0 to 6. CPI turns negative after 14 months and reaches -0.24% at month 48, but from month 7 on the band includes zero, so the fall is never significant. That fits BBE's main point, that adding factors shrinks the puzzle relative to a small VAR. I cannot say from memory whether their two-step K = 3 responses show the same early blip.

| run | peak CPI rise, months 0-24 | months with band above zero (0-24) | CPI at 48 months |
|---|---|---|---|
| plain VAR: IP growth, inflation, funds rate; 13 lags | +0.10% at 23 | 22 | +0.07% |
| main: BBE-style, K = 3, 13 lags | +0.03% at 5 | 7 | -0.24% |
| K = 5, 13 lags | +0.05% at 6 | 9 | -0.21% |
| BIC lags (2), K = 3 | +0.25% at 24 | 25 | +0.30% |
| FRED-MD tcodes, K = 3, 13 lags | +0.17% at 24 | 4 | +0.39% |
| first run: FRED-MD tcodes, K = 6, 2 lags | +0.07% at 12 | 7 | -0.23% |
| pre-ZLB extension (to 2007:12), main spec | +0.05% at 6 | 9 | -0.18% |

Lag length drives the size of the puzzle. In the point-estimate grid (`results/us_bbe_grid.csv`), with BBE-style transformations the largest CPI rise in the first two years falls as lags go from BIC's 2 to 6 to 13: from 0.25 to 0.10 to 0.03% at K = 3, from 0.19 to 0.09 to 0.05% at K = 5, and from 0.15 to 0.09 to 0.06% at K = 7. With 2 lags CPI keeps rising for four years. Once lags are fixed at 13, K matters much less.

## Robustness

`figures/us_bbe_robustness.png` changes one thing at a time from the main run.

- K = 5: close to the main run. The IP trough is shallower (-0.43%), M2 falls (see above) and the dollar appreciates more (0.61% at month 25).
- BIC lags: BIC picks 2. The funds rate is far more persistent (still 0.22 pp after a year), and so are the bill and the 5-year yield. CPI rises steadily to +0.30% at month 48.
- FRED-MD tcodes with the same K and lags: the bill and the 5-year yield never rise more than 0.03 pp, the IP trough is half as deep (-0.28%), and CPI and M2 drift up over four years (+0.39% and +1.2%). Second differences make the CPI and money bands very wide.
- First run (`figures/us_bbe_fred_md_first.png`): kept for the record. Its interest rates do not move on impact, and its CPI and money bands are very wide.
- Pre-ZLB extension to 2007:12 (`figures/us_bbe_pre_zlb.png`): very close to the main run. IP bottoms at -0.50% after 15 months; CPI peaks at +0.05% after 6 months and turns negative after 17.

## Bai-Ng (reported, not used to choose K)

| panel | IC_p1 | IC_p2 | IC_p3 |
|---|---|---|---|
| BBE sample, FRED-MD tcodes | 6 | 6 | 12 |
| BBE sample, BBE-style | 11 | 10 | 12 |
| pre-ZLB sample, BBE-style | 11 | 9 | 12 |

12 is the search cap. The criteria assume stationary data; rates in levels are close to a unit root, which probably explains the larger counts on the BBE-style panels.

## Open items

1. Check against BBE's data appendix (checkpoint item 5): transformation codes, the slow/fast split (housing is fast and orders and inventories are slow here) and the five proxies marked in `config/us_bbe.yaml`. Not done; needs the paper.
2. Two interpretations of the transformation decision to confirm: total reserves (TOTRESNS) counted as money and moved to log first differences, and the S&P dividend yield read as a stock market ratio and left in first differences.
3. Main-run M2 and consumer sentiment responses, described above.
4. No runs after 2007. The funds rate sat at the lower bound in 2009-2015 and 2020-2022, so a later sample needs a different policy indicator.

## Not done in Phase 1

- No real-time evaluation. The vintages are cached and loadable; they are used in Phase 5.
- The FRED API key was checked once with a single metadata request and is not used yet.
- No Bayesian (one-step) FAVAR.
