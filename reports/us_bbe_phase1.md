# Phase 1: BBE two-step FAVAR on US FRED-MD

Status: done, waiting for the Phase 1 checkpoint. Numbers come from `us_bbe_run_summary.md` and `results/us_bbe_irfs.csv`; figures are in `figures/`.

## Data

FRED-MD no longer lives at `files.stlouisfed.org`. That path now redirects to the FRED home page. The files are linked from the St. Louis Fed research page (`stlouisfed.org/research/economists/mccracken/fred-databases`), and there is no fixed URL for the current file: the link labelled "current.csv" points at the latest dated file, which was `2026-11-md.csv` on 18 December 2026. The fetcher reads that page to find it. The site also drops requests that send an unknown custom User-Agent, so the fetcher sends the default `python-requests` agent.

Cached: the current file, the 2026 dated files (August exists only as a revised file, `2026-rev-08-md.csv`), both vintage archives and the series appendix. Every monthly vintage from 1999-08 to 2026-11 (328 files) loads through `src.fetch.fred_md.load_vintage`. The newer archive names some members `FRED-MD_2024m03.csv` instead of `2024-03.csv`; the loader handles both.

All estimates use the November 2026 vintage. Sample 1959:03 to 2001:08, which is BBE's window minus the two months lost to second differences. The panel has 120 series (74 slow, 46 fast). Five series were dropped for having more than 5% of the window missing: ACOGNO, ANDENOx, TWEXAFEGSMTHx, UMCSENTx and VIXCLSx. Consumer sentiment still gets a response through its own loadings, estimated on 1978 to 2001. The McCracken-Ng ten-IQR rule removed 35 points. 19 of them are oil price months (1973-74, 1986, 1990 and a few later), probably because the price hardly moved in the 1960s, which keeps its interquartile range small. EM filled those and the 50 missing permit observations.

## Runs

Every run uses a 25 bp funds rate shock, the funds rate ordered last, and 500 bootstrap draws with 90% percentile bands. Factors, rotation, VAR and loadings are re-estimated in every draw.

| run | transformations | K | lags | figure |
|---|---|---|---|---|
| main | FRED-MD | 6 (Bai-Ng IC_p2) | 2 (BIC) | `us_bbe_main.png` |
| K3, K5, K7 | FRED-MD | 3, 5, 7 | BIC | `us_bbe_factor_sensitivity.png` |
| paper | FRED-MD | 3 | 13 | `us_price_puzzle.png` |
| pre_zlb (to 2007:12) | FRED-MD | 7 (Bai-Ng IC_p2) | 2 (BIC) | `us_bbe_pre_zlb.png` |
| bbe_tc | BBE-style | 6 | 2 (BIC) | `us_bbe_transform_comparison.png` |
| bbe_tc_paper | BBE-style | 3 | 13 | `us_bbe_paper_setup.png` |
| var3 | IP growth, inflation, funds rate | none | 13 | `us_price_puzzle.png` |

"BBE-style" keeps interest rates in levels and uses log first differences for prices, money, credit and wages. FRED-MD differences rates and uses second log differences for those groups. As far as I know BBE did the former. I could not check their data appendix from this environment, so that is unverified.

## How the responses compare with the paper

The comparison is from memory of the paper's qualitative results, not a side-by-side with its figures.

Real activity looks like BBE in every run. Industrial production falls with a lag; in `bbe_tc_paper` it bottoms at -0.55% after 14 months and recovers partly by month 48. Capacity utilization, employment and consumption fall, and unemployment rises by about 0.1 pp. The yen per dollar rate rises, so the dollar appreciates. Commodity prices (PPI crude materials, standing in for BBE's spot index) fall by 1.4% by month 48 in the run closest to the paper.

Interest rates are where the transformations matter. With FRED-MD transformations the 3-month bill and the 5-year yield do not move on impact and peak at 0.05 pp and 0.04 pp while the funds rate peaks at 0.34 pp. In BBE they move with the funds rate. The problem is in the identification. With rates in first differences, one factor tracks the month's change in the funds rate: the rotated factors explain 41% of it. Because the factors are ordered before the funds rate, that factor takes most of the funds rate innovation. Only 24% of its variance is left for the policy shock. With rates in levels and K = 3 that share is 96%, the bill and the 5-year yield rise by 0.21 and 0.19 pp on impact, and the picture is close to BBE's.

Second differences also make the bands for CPI, money and wages very wide. The level response is a double cumulation, so small errors grow with the horizon. In the main run the 90% band for CPI at 48 months runs from -1.0% to +1.0%.

Two responses look off in every run. M2 barely moves, where I would expect a clear fall. Consumer sentiment dips and then rises above zero after about two years (+0.86 points at month 43 in `bbe_tc_paper`), though the band includes zero at every horizon. I would expect it to stay down. Its loadings rest on 1978 to 2001 only.

## Price puzzle

Yes, it shows up. CPI rises after the tightening in every specification I ran. What varies is how big the rise is and how long it lasts.

| run | peak CPI rise, months 0-24 | months with band above zero (0-24) | CPI at 48 months |
|---|---|---|---|
| var3 (plain VAR) | +0.10% at 23 | 22 | +0.07% |
| paper (FRED-MD, K = 3, 13 lags) | +0.17% at 24 | 3 | +0.39% |
| main (FRED-MD, K = 6, 2 lags) | +0.07% at 12 | 6 | -0.23% |
| bbe_tc (BBE-style, K = 6, 2 lags) | +0.15% at 20 | 25 | +0.16% |
| bbe_tc_paper (BBE-style, K = 3, 13 lags) | +0.03% at 5 | 8 | -0.26% |

The plain VAR has the textbook puzzle, with CPI significantly higher for almost two years. In the run closest to the paper the puzzle is small and short. CPI is up 0.03% for a few months, turns negative after 14 months and is significantly negative from month 36. That matches BBE's main point, that adding factors shrinks the puzzle, though I can't say from memory whether their two-step K = 3 responses show the same early blip.

Lag length matters more than K here. Without bootstrap, I ran a grid of K = 3, 5 and 6 against BIC, 6 and 13 lags under both transformation sets. Under BBE-style transformations the CPI rise falls from 0.15 to 0.24% with 2 lags, to 0.07% with 6 and 0.03 to 0.05% with 13, at every K. BIC picks 2 or 3 lags in all runs. With FRED-MD transformations more factors shrink the puzzle, but those runs also have the identification problem above, so I would not read much into that.

## Decisions for the checkpoint

1. Transformations for the FAVAR. The spec asks for FRED-MD tcodes, and the main run follows it. With differenced rates the recursive identification puts most of the funds rate innovation into the factors. I recommend keeping rates in levels in the panel (the `bbe_style` group 6 rule) and using log first differences for prices and money. The same question will come up for the Swedish panel.
2. Lag rule. The spec says BIC capped at 13. BIC picks 2, and with 2 lags the price puzzle is larger and lasts longer. Options: keep BIC and report 13 lags alongside it, or fix 13 lags as BBE did.
3. Number of factors. IC_p2 gives 6 on the FRED-MD panel and 7 on the pre-ZLB panel. On the BBE-style panel it gives 11 and IC_p3 hits the cap of 12. Bai-Ng assumes stationary data and rates in levels are close to a unit root, so I did not use the 11. If the BBE-style transformations are adopted, K needs a rule: Bai-Ng on the FRED-MD-transformed panel, or fixed values.
4. Slow and fast split. Housing is fast and orders and inventories are slow (`config/us_bbe.yaml`). I am not sure this matches BBE's split for those two groups.
5. Proxies. Five of the twenty response variables are substitutes for series FRED-MD does not carry, marked `proxy` in the config. Durable and nondurable consumption are the weakest, replaced by IP for durable and nondurable consumer goods.
6. Sample after 2007. Not estimated. The funds rate sat at the lower bound in 2009-2015 and 2020-2022, so a full-sample run needs a different policy indicator (the 1-year yield GS1 is in FRED-MD; a shadow rate would come from outside FRED-MD). That choice is open.

## Not done in Phase 1

- No real-time evaluation. The vintages are cached and loadable; they are used in Phase 5.
- The FRED API key was checked once with a single metadata request and is not used yet. Nothing in Phase 1 needs series outside FRED-MD.
- No Bayesian (one-step) FAVAR.
