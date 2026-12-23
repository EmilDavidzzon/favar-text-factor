# Swedish panel: Phase 2 report

This is the list for the Phase 2 checkpoint in `docs/SPEC.md`: gaps, breaks, short series and every judgment call behind the Swedish panel, plus a proposal for the policy indicator. Nothing has been modelled on Swedish data. The numbers come from `reports/sweden_panel_summary.md` and `reports/results/sweden_panel_series.csv`, both written by `python -m src.panel.run_sweden_panel`. The series list, with a one-line reason per transformation, is `config/series_sweden.yaml`. All data were downloaded on 18 December 2026.

Status: closed on 18 December 2026 by the unattended run under `docs/archive/RUNBOOK.md`, without Emil's sign-off. Each open item was settled by the runbook's decision protocol (its section 4; rule 1 means the runbook or the decisions log settles it, rule 2 follows the paper, rule 5 takes the more conservative option). The table gives the answer and the rule. The sections below keep the analysis written for the checkpoint, with the decisions added where they change something. The frozen panel is recorded in `reports/results/sweden_panel_freeze.json`.

## Decisions

| # | item | proposal at the checkpoint | decision (rule) | section |
|---|---|---|---|---|
| 1 | Policy indicator | 2-year government bond yield, policy rate as robustness | 2-year government bond yield (GVB_2Y), by the runbook's test: the 12-month T-bill covers 36% of the sample (it ends in 2010-10) and fails; the 2-year yield covers all of it and moves in all 87 months from 2015-02 to 2022-04. Robustness: the policy rate, and the 12-month T-bill on 2001-02 to 2010-09 (rule 1) | 11 |
| 2 | Sample start | 2001-02; alternative 2005-10 | 2001-02 main (99 series, 308 months); 2005-01 robustness (105 series, 261 months) (rule 1) | 2 |
| 3 | Survey series | keep the ten EC series; alternatives listed | kept; no alternative source fetched (rule 5) | 8 |
| 4 | Tax changes in 2026 | keep published series, note the two months | CPIF at constant taxes (CPIF-CT, SCB table KPIFKS2020) added to the panel; the forecast target stays CPIF (rule 1) | 6 |
| 5 | Residual seasonality in one survey series | leave the EC's adjustment | EC survey balances are not adjusted again (rule 1) | 5 |
| 6 | No stock market series | accept the gap or approve a source | OECD monthly share price index for Sweden from FRED (SPASTT01SEM661N), complete over the sample, added as fast with tcode 5 (rule 1) | 9 |
| 7 | Slow/fast split | BBE's appendix by analogy | as proposed (rule 2) | 4 |
| 8 | Seasonal adjustment rule | STL where the F-test finds seasonality | kept (rule 1); how STL is handled inside forecast windows is decided in Phase 5 | 5 |

## 1. Sources

| source | used for | access | series |
|---|---|---|---|
| SCB, PxWeb API v1 (api.scb.se) | output, labour, housing, trade, money, prices | 30 tables (incl. CPIF-CT, added at closing), one query per table, paced at one call per 1.1 s | 74, three of them spliced from two tables each |
| SCB, PxWeb API v2 beta | table notes only (breaks, revisions) | notes saved next to the raw data | none |
| Riksbank, SWEA API (api.riksbank.se) | policy rate, T-bills, government and mortgage bond yields, KIX, exchange rates | no key; paced at one call per 2 s; daily data averaged to months, current month dropped | 18 |
| Eurostat, dissemination API (JSON-stat) | business and consumer surveys | three datasets, `geo=SE` | 10 |
| FRED API (api.stlouisfed.org) | OECD share price index for Sweden (added at closing, decision 6) | key from `FRED_API_KEY`, never stored | 1 |
| derived | spreads, computed as differences of monthly averages | | 5 |

Every raw response is cached under `data/raw/<source>/2026-12-18/` with its query, and listed in `data/raw/MANIFEST.csv`. Nothing older is overwritten.

Eurostat. When Phase 2 started on 18 December 2026, every Eurostat interface I tried (the JSON-stat API, SDMX 2.1, SDMX 3.0 and the catalogue) returned HTTP 500. I stopped and reported it, and the panel was built from SCB and the Riksbank (option 1). At the retry before this report, at 19:28 UTC the same day, Eurostat answered normally, so the survey series were added (section 8). No other source was swapped in.

The ECB Data Portal was checked and works. It is not used until the foreign block in Phase 3.

X-13ARIMA-SEATS was not available: the Census Bureau binary cannot be downloaded from this environment. The spec allows STL as the alternative (section 5).

## 2. Sample

2001-02 to 2026-09, 308 months.

- Start. The seasonally adjusted labour force survey (LFS) series in SCB's table AKURLBefM start in 2001-01, and growth rates need one earlier month. The spec asks for a start around 2000.
- End. 2026-09 is the last month for the two wage indexes. Of the 98 series in the panel, 51 end in 2026-11, 45 in 2026-10 and 2 in 2026-09.
- Six series start later and are dropped by the 5% missing rule (section 7): LFS hours (2005-01), MFI loans to households and to firms (2004-01), the two MFI lending rates (2005-09) and the household deposit rate (monthly from 2005-09, sparse before).

Decision: 2001-02 is the main sample and 2005-01 the robustness sample (105 series, 261 months). The text below is the analysis written for the checkpoint.

Alternative considered then: starting in 2005-10 keeps 104 series (everything except IP food and IP chemicals, which SCB suppresses) over 252 months. It gives up 2001-02 to 2005-09, which has the 2001 slowdown and four and a half years of conventional rate changes. The six series it would add have rough stand-ins already in the panel: LFS employment for hours, M1 to M3 for loans, T-bill and mortgage bond rates for lending and deposit rates. I propose keeping 2001-02. With 13 lags, 56 extra months matter more than six series that overlap with others.

## 3. Panel size and makeup

After closing: 108 series considered, 99 in the factor panel: 62 slow, 37 fast. The spec's target is 60 to 100 series. The policy indicator (the 2-year yield) is kept out of the factor panel, as the funds rate is in the US panel. At the checkpoint the counts were 106 considered and 98 in the panel; CPIF-CT and the share price index were added at closing.

| group | name | in panel | considered |
|---|---|---|---|
| 1 | Output and income | 21 | 23 |
| 2 | Labour market | 8 | 9 |
| 3 | Housing | 1 | 1 |
| 4 | Consumption, orders and trade | 14 | 14 |
| 5 | Money and credit | 3 | 5 |
| 6 | Interest and exchange rates (2-year yield excluded as the indicator) | 22 | 26 |
| 7 | Prices | 19 | 19 |
| 8 | Stock market | 1 | 1 |
| 9 | Business and consumer surveys (not a FRED-MD group) | 10 | 10 |

Compared with the US panel, interest and exchange rates make up a larger share (23 of 98), and housing and the stock market are thin or missing. Housing has a single series, the average purchase price of one- or two-dwelling buildings. I did not find a monthly housing starts or building permits series in SCB's database, but I did not search all of it.

## 4. Transformations and slow/fast classification

Transformation codes follow the US main spec, which uses BBE's appendix codes:

- Interest rates, bond yields, spreads, the unemployment rate, the employment and participation rates: levels (tcode 1).
- Prices, wages, money, credit, exchange rates and the KIX index, output, sales, orders, trade, registrations: log first differences (tcode 5). Prices are tcode 5, not FRED-MD's 6, as in BBE.
- Survey balances and the sentiment index: levels (tcode 1), as BBE treat the NAPM and Michigan indexes.

Spreads are computed here as differences of monthly averages: 3-month T-bill, 2-year, 5-year and 10-year government bonds minus the policy rate (the FRED-MD convention of spreads against the policy rate), and the 5-year mortgage bond minus the 5-year government bond.

Slow/fast follows BBE's appendix by analogy:

| group | speed | BBE counterpart |
|---|---|---|
| output, labour, wages, consumption, retail, trade values, prices (incl. import and export prices) | slow | slow (asterisk) |
| industrial orders | fast | NAPM new orders and manufacturing orders, no asterisk |
| housing (house prices) | fast | housing starts and permits, fast |
| money, credit, interest rates, spreads, exchange rates | fast | fast |
| surveys: ESI, industrial and services confidence, industry production over the past 3 months | slow | NAPM PMI, production and employment, slow |
| surveys: industry production expectations, order books, selling price expectations; consumer confidence, unemployment and price expectations | fast | NAPM new orders, inventories and commodity prices, Michigan expectations, fast |

Judgment calls in this table:

- Industrial orders are fast here, as in BBE. In the US replication orders and inventories are slow; moving them changes the US responses by at most 0.022 (an earlier version of this report said "less than 0.00001", which was wrong). Here I followed BBE directly.
- House prices are fast. BBE have no house price series; their housing series (starts, permits) are fast.
- Trade values (exports and imports, SEK) are slow, like other quantities. Part of their monthly movement is the exchange rate, which is fast.
- The ESI is slow because it is a composite like the PMI, although one of its five components is consumer confidence, which I put in fast.
- Consumer confidence is fast because most of its questions ask about the next 12 months, like the Michigan expectations index.

## 5. Seasonal adjustment

Rule: use the source's seasonally adjusted series where one exists (SCB or the EC). Otherwise adjust with STL (statsmodels, robust, period 12, on log levels, over each series' full history), but only if a stable-seasonality F-test rejects at the 0.1% level. The test is the one X-11 and X-13 use: a one-way ANOVA of monthly log growth by calendar month. After adjustment the test is rerun on every series, including those the source adjusted, to look for residual seasonality.

- Why the F-test and not STL's seasonal-strength measure: on simulated white noise the strength measure comes out at 0.16 to 0.30, so any fixed threshold on it adjusts noise. In the tests, the F-test rejects for at most 1 of 10 simulated noise series, and finds nothing left after STL removes a known season.
- 34 series were candidates for STL; 24 were adjusted: electricity supply and use, LFS hours, both wage indexes, house prices, household consumption, exports, imports, car and lorry registrations, M1, M2, M3, loans to households, CPI, CPIF, CPIF-XE, HICP, CPIF services, goods and food, home market prices and PPI energy. F statistics before and after are in `reports/sweden_panel_summary.md`.
- Not adjusted because the test found no stable seasonality: loans to firms (p = 0.002), CPIF energy (p = 0.012), CPIF capital stock, export prices, import prices, PPI total, domestic supply prices, and PPI intermediate, capital and consumer goods. PPI intermediate goods (p = 0.0018) and loans to firms (p = 0.002) are close to the threshold.
- Residual seasonality after adjustment: none of the STL-adjusted series and none of the SCB-adjusted series. One EC-adjusted series fails: consumer unemployment expectations (F = 3.40, p = 0.0002 over 1995 to 2026; p = 0.0001 over the panel window). Its month-of-year means of monthly changes range from -3.2 to +4.2 points, against a standard deviation of monthly changes of 6.1. In the halves 2001 to 2014 and 2015 to 2026 the test does not reject at 0.1% (p = 0.04 and 0.03). I left the EC's adjustment as it is rather than adjusting an adjusted series a second time. The alternative is STL on top of the EC series.
- Caveat for Phase 5. STL is a two-sided filter, so an adjusted value uses data from later months. The same holds for the source-adjusted series, which SCB and the EC revise as new data arrive. This panel uses one vintage, downloaded on 18 December 2026, for every series. For out-of-sample forecasting, the STL step has to be rerun inside each training window, and the revisions to source-adjusted data cannot be undone with what SCB's API offers.

## 6. Splices, substitutions and fallbacks

| series | what was done | check |
|---|---|---|
| Wage index, wage-earners and salaried employees (LÖI, private sector) | The SNI 2002 tables (LOIAK, LOITK) end in 2008; the SNI 2007 tables (LOIAK07, LOITK07) start in 2008-01. The old series is rescaled to the new by the mean ratio over 2008-01 to 2008-12. Definitive old values end in 2007-12, so the 2008 overlap uses the old tables' preliminary values. | Ratio 0.6181 (sd 0.0010) and 0.5903 (sd 0.0018). The splice month, 2008-01, shows growth of 0.0001 against a median January of 0.0014. The jump in 2008-03 is in SCB's new index, not an artifact of the splice. |
| Wage indexes, latest months | Definitive values lag. Where they are missing, the preliminary values are used. | |
| Household consumption indicator | The old table (HushKonIndN) and the new one (HE0203KIndVarM) overlap from 2019-01 to 2026-03; the new table's seasonally adjusted variant is empty. Both unadjusted series are spliced (the new one is used wherever it exists) and STL is applied to the result. | Ratio 2080.0 with sd 26.3 over 87 months, so the two indexes' levels drift apart by up to about 1.3% over the overlap. |
| CPI | Shadow index numbers (KPI2020M, code 00000807, from 1980). The fixed index numbers in the same table exist only from 2026. | SCB's notes say the shadow index numbers are consistent with the sub-group indexes. |
| Retail sales | Codes 47 and 47.11+47.2 have data only from 2023. Used instead: 47 excluding 47.3 (fuel), food (47.11+.21-24+.26+.29) and durables (47.19+47.4-47.9), which go back to 2000. | |
| Effective exchange rate | KIX (SEKKIX92). The TCW index ends in 2021. | |
| Short rates | STIBOR in the Riksbank database ends in 2020-07, so T-bills are used. The 12-month T-bill ends in 2010, so there is no 1-year rate for the whole sample. | |

Tax effects in 2026. CPIF food falls 4.5% in 2026-04 (from 129.50 to 123.68). To check whether this is a tax change, I compared CPIF with SCB's CPIF at constant taxes (KPIFKS2020, fetched for this check only). In 2026-04 CPIF fell 0.59% and CPIF at constant taxes rose 0.17%, a gap of 0.76 percentage points. In 2026-07 the gap was 0.56 points. Since 2001 the monthly gap has had a standard deviation of 0.09 points, and the next-largest gaps are 0.38 points (2009-05) and 0.31 points (2001-09). So both 2026 months contain a tax change. Which taxes changed, I have not checked against an official source. The size of the April gap fits a cut in food VAT, but that is an inference from the numbers. Neither month is flagged by the outlier rule. Constant-tax versions exist for CPI, CPIF and HICP totals, not for the CPIF sub-indexes. Decision 4: CPIF-CT is added to the panel next to CPIF (STL applied, F = 16.1), and CPIF stays the forecast target.

## 7. Gaps, short series and dropped series

Rule, as in the US panel: a series with more than 5% of the window missing is dropped from the factor panel. Remaining gaps and outliers are filled by EM with 8 factors.

| id | series | first | last | missing in window | reason |
|---|---|---|---|---|---|
| IP_10 | IP: food products | 2000-01 | 2002-06 | 94.5% | SCB suppresses the series after 2002-06 in every variant |
| IP_20 | IP: chemicals | 2000-01 | 2012-01 | 57.1% | SCB suppresses the series after 2012-01 in every variant |
| LFS_HOURS | Hours worked per week, LFS | 2005-01 | 2026-11 | 15.6% | starts in 2005 |
| LOANS_HH | MFI loans to households | 2004-01 | 2026-10 | 11.7% | starts in 2004 |
| LOANS_NFC | MFI loans to non-financial corporations | 2004-01 | 2026-10 | 11.7% | starts in 2004 |
| LEND_RATE_HH | MFI lending rate, households, new agreements | 2005-09 | 2026-10 | 17.9% | monthly from 2005-09 |
| LEND_RATE_NFC | MFI lending rate, firms, new agreements | 2005-09 | 2026-10 | 17.9% | monthly from 2005-09 |
| DEP_RATE_HH | Bank deposit rate, households | 1989-03 | 2026-10 | 12.0% | 38 months missing between 2001 and 2005-08 |

EM filled 8 cells: 7 outliers and one missing month in the 6-month T-bill.

Outliers (more than ten interquartile ranges from the median of the transformed series, set to missing and filled by EM):

| month | series | transformed value | likely cause |
|---|---|---|---|
| 2020-04 | IP: motor vehicles | -1.26 | pandemic shutdowns of car plants |
| 2018-07 | new car registrations | -1.24 | a pull-forward of registrations before a vehicle tax change in mid-2018 or before the WLTP test cycle; not verified which |
| 2018-07 | new lorry registrations | -1.82 | as above, not verified |
| 2020-01 | new lorry registrations | -1.16 | not explained |
| 2021-04 | new lorry registrations | -1.14 | not explained |
| 2017-01 | CPIF capital stock (owner-occupied housing) | 0.029 | not explained |
| 2023-01 | home market price index | -0.089 | probably the fall in electricity prices after December 2022; not verified |

The causes in this table are my reading, not checked against SCB's commentary, except where the data show it directly.

## 8. Business and consumer surveys

Added after the Eurostat retry. All ten are seasonally adjusted by the EC, start in 1996 or earlier and have no gaps in the window. None has an outlier.

| id | indicator | Eurostat dataset, code | speed |
|---|---|---|---|
| SURV_ESI | Economic sentiment indicator | ei_bssi_m_r2, BS-ESI-I | slow |
| SURV_IND_CONF | Industrial confidence | ei_bsin_m_r2, BS-ICI | slow |
| SURV_SERV_CONF | Services confidence | ei_bssi_m_r2, BS-SCI-BAL | slow |
| SURV_IND_PROD_PAST | Industry: production over the past 3 months | ei_bsin_m_r2, BS-IPT | slow |
| SURV_IND_PROD_EXP | Industry: production expectations | ei_bsin_m_r2, BS-IPE | fast |
| SURV_IND_ORDERS | Industry: order books | ei_bsin_m_r2, BS-IOB | fast |
| SURV_IND_PRICE_EXP | Industry: selling price expectations | ei_bsin_m_r2, BS-ISPE | fast |
| SURV_CONS_CONF | Consumer confidence | ei_bsco_m, BS-CSMCI | fast |
| SURV_CONS_UNEMP_EXP | Consumers: unemployment expectations | ei_bsco_m, BS-UE-NY | fast |
| SURV_CONS_PRICE_EXP | Consumers: price expectations | ei_bsco_m, BS-PT-NY | fast |

Notes:

- The ESI is built by the EC from the industry, services, consumer, construction and retail confidence indicators, three of which are also in the panel. BBE's panel has the same kind of overlap (the NAPM PMI and its components). I kept both.
- Construction and retail confidence were left out to keep the survey block from outweighing the groups that are thin.
- In Sweden the EC's survey programme is carried out by Konjunkturinstitutet (the National Institute of Economic Research, NIER). How the EC's published balances differ from NIER's own Economic Tendency Survey indicators (question weights, seasonal adjustment) I have not checked.

Possible alternatives or additions, none fetched, for Emil to decide on:

- Konjunkturinstitutet's own Economic Tendency Survey, from its statistical database. It has more questions and sectors than the EC selection. It would need NIER's host added to the network allowlist, and I have not checked its terms of use.
- The Swedbank/Silf purchasing managers' indexes for manufacturing and services. Closest to BBE's NAPM series. I have not checked the terms; historical PMI data are usually licensed, so this would need permission.
- Inflation expectations from the Prospera survey, run for the Riksbank. I have not checked its frequency over the whole sample or how it can be downloaded.

## 9. Gaps that cannot be filled from the three sources

- Stock market (FRED-MD group 8). Filled at closing with the OECD share price index from FRED (decision 6). The checkpoint text: neither SCB nor the Riksbank publishes a Swedish stock index, and Eurostat's catalogue (searched for share and stock price datasets on 18 December 2026) has none. Options: accept the gap; ask whether the ECB Data Portal carries a Swedish index (not checked); or approve a source such as Nasdaq OMX Stockholm, whose index data would need permission.
- Housing beyond prices (section 3).
- A 1-year interest rate for the whole sample (section 6).

## 10. Breaks and revisions documented by SCB

From the table notes (saved with the raw data):

- LFS. 2001 to 2020 are linked data: macro-linked for 2001 to 2004 and micro-linked for 2005 to 2020. SCB says the estimates for the first quarter of 2005 are less reliable. Seasonally adjusted values are revised backwards when new data come in.
- Industrial production, orders and turnover. A method change in April 2015 was recalculated back to 2000 to reduce breaks. Since April 2024, orders for small and medium-sized firms are calculated from VAT data. From April 2025 the handling of VAT data changed, with small revisions back to 2019. Recent months are revised often.
- Service production. Head offices were reclassified from 2022.
- Wages. Ericsson was moved from industry C to J in January 2017, which affects the manufacturing and services split of the private sector index. The 2008 splice is in section 6.
- Retail. The base year moved to 2021 in 2024, and the deflator for 47.61 to 47.62 changed.
- Trade. The last three months are revised each month.
- Household consumption. Revisions from 2022.
- Producer prices. From 2028 the commodity classification changes from SPIN 2015 to CPA 2.2, and SCB says the current table will not be updated after 2029. This is a future break, outside the sample.

The panel figures (`reports/figures/sweden_panel_group1.png` to `group9.png`) show no visible level shifts at 2005, 2015 or 2021 in the transformed series.

## 11. Policy indicator

### The problem

The spec's flag: Riksbank rates were negative from 2015 to 2019, and the Riksbank bought assets. In the data:

- The monthly average of the policy rate is below zero from 2015-02 to 2020-01 (60 months), with a minimum of -0.50, held from 2016-03 to 2018-12 (34 months). It is then exactly zero from 2020-02 to 2022-04 (27 months).
- From 2015-02 to 2022-04 (87 months) the rate changed six times. Its monthly average moved in 11 months, because a change that takes effect during a month moves two monthly averages.
- The 3-month T-bill was negative for 87 months (minimum -0.79), the 2-year government bond for 86 months (minimum -0.85, in 2017-11). From 2016-02 to 2018-12 the 2-year yield ranged from -0.85 to -0.35.
- Asset purchases, from Riksbank Study 2022:2, "The Riksbank's asset purchases 2015-2022": government bond purchases started in February 2015, together with the cut to -0.10%; SEK 290 billion had been bought by the end of 2017, after which the Riksbank reinvested; the pandemic programme ran from March 2020 to the end of December 2021, with a ceiling of SEK 700 billion; holdings declined from 2022. The shading in the figure covers 2015-02 to 2017-12 and 2020-03 to 2021-12. Reinvestment in 2018 and 2019 is not shaded.

Figure: `reports/figures/sweden_policy_indicators.png`.

Monthly changes of the candidates, by period:

| period | months | months the policy rate's average moved | sd change, policy rate | sd change, 3m T-bill | sd change, 2y bond | corr(Δpolicy, ΔT-bill) | corr(Δpolicy, Δ2y) | mean 2y minus policy rate |
|---|---|---|---|---|---|---|---|---|
| 2001-02 to 2008-08 | 91 | 42 | 0.130 | 0.124 | 0.189 | 0.74 | 0.17 | 0.52 |
| 2008-09 to 2014-12 | 76 | 38 | 0.209 | 0.232 | 0.233 | 0.82 | 0.43 | 0.08 |
| 2015-01 to 2019-12 | 60 | 9 | 0.037 | 0.058 | 0.082 | 0.74 | 0.21 | -0.11 |
| 2020-01 to 2021-12 | 24 | 2 | 0.044 | 0.070 | 0.049 | 0.85 | 0.01 | -0.31 |
| 2022-01 onwards | 59 | 30 | 0.194 | 0.175 | 0.201 | 0.63 | 0.23 | -0.11 |

Correlation of this month's change with the change in the policy rate over the next six months:

| period | 2y bond | 3m T-bill |
|---|---|---|
| 2001-02 to 2008-08 | 0.30 | 0.32 |
| 2008-09 to 2014-12 | 0.66 | 0.65 |
| 2022-01 to 2026-09 | 0.60 | 0.78 |

### Options

1. **Policy rate** (Riksbank, SECBREPOEFF). It is what the Riksbank sets, and it is the closest analogue to BBE's funds rate. But from 2015 to early 2022 it moves six times in seven years, so a shock to it is identified almost entirely from 2001 to 2014 and from 2022 on. Asset purchases and guidance in 2015 to 2021 are not in the indicator; their effects end up in the other shocks. This answers a narrower question: the effect of a conventional rate shock.
2. **2-year government bond yield** (Riksbank, SEGVB2YC). It moves through the whole sample, including the years at -0.50 and 0, and it prices the expected path of the policy rate over two years, which the Riksbank published as a forecast from 2007. It is the "1 to 2 year yield" option in the spec, and it matches the spec's US fallback (a 1-year Treasury yield). Costs: its changes also carry term-premium moves and moves in foreign yields, so part of what the VAR calls a policy shock will not be policy. Before 2008 its monthly changes correlate only 0.17 with policy rate changes. Some of that is anticipation (0.30 with the next six months' policy changes), but much of its pre-2008 movement is not about Riksbank policy. The Phase 3 foreign block (the ECB rate and euro area factors, block-exogenous) should take out part of the foreign component. How much of the asset purchases the 2-year yield reflects, these data cannot show.
3. **3-month T-bill** (Riksbank, SETB3MBENCH). It tracks the policy rate closely (correlation of changes 0.63 to 0.85) and anticipates it about as well as the 2-year yield. In 2015 to 2021 it moves a little more than the policy rate, but those moves are small (sd 0.058 and 0.070) and probably mostly money-market noise. It adds little over the policy rate.
4. **Shadow rate.** The model-based rate that can go below the effective lower bound. For Sweden, De Rezende and Ristiniemi ("A shadow rate without a lower bound constraint", Bank of England Staff Working Paper 864, 2020, cited in Riksbank Working Paper 404, 2021) estimate one, but I found no published series to download. Using one would mean asking the authors for their data or estimating a term-structure model ourselves, which is a project of its own with its own judgment calls; shadow-rate estimates depend heavily on the model and its settings. It is also not among the spec's sources.

There is no 1-year yield for the whole sample (the 12-month T-bill ends in 2010).

### Decision

Settled by the runbook's rule (section 5 of `docs/archive/RUNBOOK.md`): take the first candidate, in the order 12-month T-bill, 2-year government bond yield, with at least 95% coverage of the sample and non-zero monthly changes in at least 80% of the months from 2015-02 to 2022-04.

| candidate | first | last | coverage | moving share 2015-02 to 2022-04 | passes |
|---|---|---|---|---|---|
| 12-month T-bill (SETB12MBENCH) | 1990-01 | 2010-10 | 0.36 | no data | no |
| 2-year government bond (SEGVB2YC) | 1990-01 | 2026-11 | 1.00 | 1.00 | yes |

**Update, 19 December 2026.** The VAR with the 2-year yield turned out to be explosive (largest root 1.016). Under a stability rule added afterwards (decisions log in `docs/SPEC.md`, 2026-12-19), the main structural result now uses the policy rate, the first of four fixed candidates whose VAR has all roots below 1. The 2-year yield remains the indicator of the preregistered forecasting models and of the structural robustness runs that use it. The rest of this section describes the choice as it was made at the time.

**Update, 22 December 2026.** After the corrections of that day (decisions log) the largest root with the 2-year yield is 1.025. The policy rate is still the first candidate that passes.

The indicator is the 2-year government bond yield. Robustness runs: the policy rate as indicator, and the 12-month T-bill over 2001-02 to 2010-09, the only span it covers. The runbook's basis: Gertler and Karadi (2015) for a roughly one-year yield under forward guidance, Riksbank Working Paper 445 for the warning that Swedish 2-year rates move with euro-area news, and the absence of a published Swedish shadow rate series. The choice was frozen before any Swedish impulse response was computed. Results are in `reports/results/sweden_policy_rule.csv`.

### Proposal at the checkpoint

Main indicator: the 2-year government bond yield. Robustness: the policy rate. The reason is the spec's question, what a Riksbank policy shock does. With the policy rate, seven of the 25 years carry almost no policy variation, and the policy that did happen in those years is assigned to other shocks. The 2-year yield sees more of it, at the cost of a noisier shock.

This is a close call, and the policy rate is the better choice if the aim is to stay as close as possible to BBE. If the policy rate is chosen, a pre-2015 sample (2001-02 to 2014-12, 167 months) is another possible check, though short for 13 lags.

Whichever is chosen leaves the factor panel, and the spreads against the policy rate stay in it. That means the panel still contains the indicator as an exact combination of two of its series: the 3-month T-bill minus its spread gives the policy rate, and the policy rate plus the 2-year spread gives the 2-year yield. The US panel has the same property through FRED-MD's spreads against the funds rate, so I left it as it is.

## Appendix: series list

`SA`: SCB or EC, adjusted by the source; STL, adjusted here; "STL tested, not applied", no stable seasonality found; none, financial series. `first`: first observation as downloaded. Labels are shortened; full definitions are in `config/series_sweden.yaml`.

**1. Output and income**

| id | series | source | tcode | SA | speed | first | in panel |
|---|---|---|---|---|---|---|---|
| IP_BD | IP: mining, manufacturing and energy | scb | 5 | SCB | slow | 2000-01 | yes |
| IP_BC | IP: mining and manufacturing | scb | 5 | SCB | slow | 2000-01 | yes |
| IP_B | IP: mining and quarrying | scb | 5 | SCB | slow | 2000-01 | yes |
| IP_C | IP: manufacturing | scb | 5 | SCB | slow | 2000-01 | yes |
| IP_D | IP: electricity, gas and heating | scb | 5 | SCB | slow | 2000-01 | yes |
| IP_INS | IP: intermediate goods | scb | 5 | SCB | slow | 2000-01 | yes |
| IP_INV | IP: capital goods | scb | 5 | SCB | slow | 2000-01 | yes |
| IP_IVKON | IP: non-durable consumer goods | scb | 5 | SCB | slow | 2000-01 | yes |
| IP_VKON | IP: durable consumer goods | scb | 5 | SCB | slow | 2000-01 | yes |
| IP_ERV | IP: energy-related goods excl. utilities | scb | 5 | SCB | slow | 2000-01 | yes |
| IP_10 | IP: food products | scb | 5 | SCB | slow | 2000-01 | no |
| IP_16 | IP: wood products | scb | 5 | SCB | slow | 2000-01 | yes |
| IP_17 | IP: paper products | scb | 5 | SCB | slow | 2000-01 | yes |
| IP_20 | IP: chemicals | scb | 5 | SCB | slow | 2000-01 | no |
| IP_24 | IP: basic metals | scb | 5 | SCB | slow | 2000-01 | yes |
| IP_25 | IP: fabricated metal products | scb | 5 | SCB | slow | 2000-01 | yes |
| IP_28 | IP: machinery and equipment | scb | 5 | SCB | slow | 2000-01 | yes |
| IP_29 | IP: motor vehicles | scb | 5 | SCB | slow | 2000-01 | yes |
| GDP_IND | GDP indicator, constant prices | scb | 5 | SCB | slow | 2000-01 | yes |
| SERV_PROD | Service production, excl. financial services | scb | 5 | SCB | slow | 2000-01 | yes |
| SERV_TRADE | Service production, wholesale and retail trade | scb | 5 | SCB | slow | 2000-01 | yes |
| ELEC_SUPPLY | Electricity supply, total | scb | 5 | STL | slow | 1974-01 | yes |
| ELEC_USE | Electricity consumption, domestic | scb | 5 | STL | slow | 1990-01 | yes |

**2. Labour market**

| id | series | source | tcode | SA | speed | first | in panel |
|---|---|---|---|---|---|---|---|
| LFS_UNEMP_RATE | Unemployment rate 15-74 (LFS) | scb | 1 | SCB | slow | 2001-01 | yes |
| LFS_EMP | Employed 15-74 (LFS) | scb | 5 | SCB | slow | 2001-01 | yes |
| LFS_UNEMP | Unemployed 15-74 (LFS) | scb | 5 | SCB | slow | 2001-01 | yes |
| LFS_LF | Labour force 15-74 (LFS) | scb | 5 | SCB | slow | 2001-01 | yes |
| LFS_EMP_RATE | Employment rate 15-74 (LFS) | scb | 1 | SCB | slow | 2001-01 | yes |
| LFS_PART_RATE | Participation rate 15-74 (LFS) | scb | 1 | SCB | slow | 2001-01 | yes |
| LFS_HOURS | Hours actually worked per week, total (LFS) | scb | 5 | STL | slow | 2005-01 | no |
| WAGES_WORKERS | Wage index, wage-earners, private sector (LÖI) | splice | 5 | STL | slow | 1996-01 | yes |
| WAGES_SALARIED | Salary index, salaried employees, private sector (LÖI) | splice | 5 | STL | slow | 1996-01 | yes |

**3. Housing**

| id | series | source | tcode | SA | speed | first | in panel |
|---|---|---|---|---|---|---|---|
| HOUSE_PRICE | Average purchase price, one- or two-dwelling buildings | scb | 5 | STL | fast | 1997-01 | yes |

**4. Consumption, orders and trade**

| id | series | source | tcode | SA | speed | first | in panel |
|---|---|---|---|---|---|---|---|
| RETAIL | Retail sales volume, excl. fuel | scb | 5 | SCB | slow | 1991-01 | yes |
| RETAIL_FOOD | Retail sales volume, mostly food (excl. Systembolaget) | scb | 5 | SCB | slow | 1991-01 | yes |
| RETAIL_DUR | Retail sales volume, mostly durables | scb | 5 | SCB | slow | 1991-01 | yes |
| HH_CONS | Household consumption indicator, constant prices | splice | 5 | STL | slow | 2000-01 | yes |
| ORDERS_TOT | Industrial orders, manufacturing, total | scb | 5 | SCB | fast | 2000-01 | yes |
| ORDERS_DOM | Industrial orders, manufacturing, domestic | scb | 5 | SCB | fast | 2000-01 | yes |
| ORDERS_EXP | Industrial orders, manufacturing, export | scb | 5 | SCB | fast | 2000-01 | yes |
| ORDERS_INV | Industrial orders, capital goods, total | scb | 5 | SCB | fast | 2000-01 | yes |
| TURNOVER_DOM | Industrial turnover, manufacturing, domestic | scb | 5 | SCB | slow | 2000-01 | yes |
| TURNOVER_EXP | Industrial turnover, manufacturing, export | scb | 5 | SCB | slow | 2000-01 | yes |
| EXPORTS | Exports of goods, SEK million | scb | 5 | STL | slow | 1975-01 | yes |
| IMPORTS | Imports of goods, SEK million | scb | 5 | STL | slow | 1975-01 | yes |
| CAR_REG | New registrations, passenger cars | scb | 5 | STL | slow | 1975-01 | yes |
| LORRY_REG | New registrations, lorries | scb | 5 | STL | slow | 1975-01 | yes |

**5. Money and credit**

| id | series | source | tcode | SA | speed | first | in panel |
|---|---|---|---|---|---|---|---|
| M1 | Money supply M1 | scb | 5 | STL | fast | 1999-01 | yes |
| M2 | Money supply M2 | scb | 5 | STL | fast | 1999-01 | yes |
| M3 | Money supply M3 | scb | 5 | STL | fast | 1999-01 | yes |
| LOANS_HH | MFI loans to households | scb | 5 | STL | fast | 2004-01 | no |
| LOANS_NFC | MFI loans to non-financial corporations | scb | 5 | STL tested, not applied | fast | 2004-01 | no |

**6. Interest and exchange rates**

| id | series | source | tcode | SA | speed | first | in panel |
|---|---|---|---|---|---|---|---|
| POLICY_RATE | Riksbank policy rate | riksbank | 1 | none | fast | 1994-06 | yes |
| TB_1M | Treasury bill, 1 month | riksbank | 1 | none | fast | 1990-01 | yes |
| TB_3M | Treasury bill, 3 months | riksbank | 1 | none | fast | 1990-01 | yes |
| TB_6M | Treasury bill, 6 months | riksbank | 1 | none | fast | 1990-01 | yes |
| GVB_2Y | Government bond, 2 years | riksbank | 1 | none | fast | 1990-01 | indicator |
| GVB_5Y | Government bond, 5 years | riksbank | 1 | none | fast | 1990-01 | yes |
| GVB_7Y | Government bond, 7 years | riksbank | 1 | none | fast | 1990-01 | yes |
| GVB_10Y | Government bond, 10 years | riksbank | 1 | none | fast | 1990-01 | yes |
| MB_2Y | Mortgage bond, 2 years | riksbank | 1 | none | fast | 1994-01 | yes |
| MB_5Y | Mortgage bond, 5 years | riksbank | 1 | none | fast | 1990-01 | yes |
| SPR_TB3M | Spread: 3-month T-bill minus policy rate | derived | 1 | none | fast | 1994-06 | yes |
| SPR_2Y | Spread: 2-year government bond minus policy rate | derived | 1 | none | fast | 1994-06 | yes |
| SPR_5Y | Spread: 5-year government bond minus policy rate | derived | 1 | none | fast | 1994-06 | yes |
| SPR_10Y | Spread: 10-year government bond minus policy rate | derived | 1 | none | fast | 1994-06 | yes |
| SPR_MB5Y | Spread: 5-year mortgage bond minus government bond | derived | 1 | none | fast | 1990-01 | yes |
| LEND_RATE_HH | MFI lending rate, households, new agreements | scb | 1 | none | fast | 2005-09 | no |
| LEND_RATE_NFC | MFI lending rate, non-financial corporations, new agreements | scb | 1 | none | fast | 2005-09 | no |
| DEP_RATE_HH | Bank deposit rate, households, outstanding | scb | 1 | none | fast | 1989-03 | no |
| KIX | SEK effective exchange rate (KIX) | riksbank | 5 | none | fast | 1992-11 | yes |
| FX_EUR | SEK per EUR | riksbank | 5 | none | fast | 1993-01 | yes |
| FX_USD | SEK per USD | riksbank | 5 | none | fast | 1993-01 | yes |
| FX_GBP | SEK per GBP | riksbank | 5 | none | fast | 1993-01 | yes |
| FX_JPY | SEK per 100 JPY | riksbank | 5 | none | fast | 1993-01 | yes |
| FX_NOK | SEK per 100 NOK | riksbank | 5 | none | fast | 1993-01 | yes |
| FX_DKK | SEK per 100 DKK | riksbank | 5 | none | fast | 1993-01 | yes |
| FX_CHF | SEK per CHF | riksbank | 5 | none | fast | 1993-01 | yes |

**7. Prices**

| id | series | source | tcode | SA | speed | first | in panel |
|---|---|---|---|---|---|---|---|
| CPI | CPI | scb | 5 | STL | slow | 1980-01 | yes |
| CPIF | CPIF (fixed interest rate) | scb | 5 | STL | slow | 1987-01 | yes |
| CPIF_CT | CPIF at constant taxes (CPIF-CT) | scb | 5 | STL | slow | 1987-01 | yes |
| CPIF_XE | CPIF excluding energy | scb | 5 | STL | slow | 1987-01 | yes |
| HICP | HICP | scb | 5 | STL | slow | 1996-01 | yes |
| CPIF_SERV | CPIF services excl. capital stock | scb | 5 | STL | slow | 1987-01 | yes |
| CPIF_GOODS | CPIF goods excl. food and energy | scb | 5 | STL | slow | 1987-01 | yes |
| CPIF_FOOD | CPIF food, alcohol and tobacco | scb | 5 | STL | slow | 1987-01 | yes |
| CPIF_ENERGY | CPIF energy | scb | 5 | STL tested, not applied | slow | 1987-01 | yes |
| CPIF_KS | CPIF capital stock (housing) | scb | 5 | STL tested, not applied | slow | 1987-01 | yes |
| PPI_HOME | Home market price index, total | scb | 5 | STL | slow | 1990-01 | yes |
| PPI_EXP | Export price index, total | scb | 5 | STL tested, not applied | slow | 1990-01 | yes |
| PPI_IMP | Import price index, total | scb | 5 | STL tested, not applied | slow | 1990-01 | yes |
| PPI | Producer price index, total | scb | 5 | STL tested, not applied | slow | 1990-01 | yes |
| PPI_DOM_SUPPLY | Price index for domestic supply, total | scb | 5 | STL tested, not applied | slow | 1990-01 | yes |
| PPI_ING | PPI intermediate goods | scb | 5 | STL tested, not applied | slow | 1990-01 | yes |
| PPI_CAG | PPI capital goods | scb | 5 | STL tested, not applied | slow | 1990-01 | yes |
| PPI_COG | PPI consumer goods | scb | 5 | STL tested, not applied | slow | 1990-01 | yes |
| PPI_NRG | PPI energy | scb | 5 | STL | slow | 1990-01 | yes |

**8. Stock market**

| id | series | source | tcode | SA | speed | first | in panel |
|---|---|---|---|---|---|---|---|
| SHARE_PRICES | Share prices, all shares, Sweden (OECD, 2015=100) | fred | 5 | none | fast | 1950-01 | yes |

**9. Business and consumer surveys**

| id | series | source | tcode | SA | speed | first | in panel |
|---|---|---|---|---|---|---|---|
| SURV_ESI | Economic sentiment indicator | eurostat | 1 | EC | slow | 1990-01 | yes |
| SURV_IND_CONF | Industrial confidence indicator | eurostat | 1 | EC | slow | 1996-01 | yes |
| SURV_SERV_CONF | Services confidence indicator | eurostat | 1 | EC | slow | 1996-04 | yes |
| SURV_IND_PROD_PAST | Industry: production over the past 3 months | eurostat | 1 | EC | slow | 1990-01 | yes |
| SURV_IND_PROD_EXP | Industry: production expectations | eurostat | 1 | EC | fast | 1990-01 | yes |
| SURV_IND_ORDERS | Industry: order-book levels | eurostat | 1 | EC | fast | 1990-01 | yes |
| SURV_IND_PRICE_EXP | Industry: selling price expectations | eurostat | 1 | EC | fast | 1990-01 | yes |
| SURV_CONS_CONF | Consumer confidence indicator | eurostat | 1 | EC | fast | 1995-10 | yes |
| SURV_CONS_UNEMP_EXP | Consumers: unemployment expectations | eurostat | 1 | EC | fast | 1995-10 | yes |
| SURV_CONS_PRICE_EXP | Consumers: price expectations | eurostat | 1 | EC | fast | 1995-10 | yes |
