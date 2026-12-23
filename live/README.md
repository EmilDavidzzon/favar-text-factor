# Live forecast ledger

Written by `src/eval/live.py` in the daily workflow. The files only grow. Before each commit the workflow compares them with `main` (`src/eval/check_ledger.py`): the old version must be the beginning of the new one, new rows must have a later origin than the country's rows before them, and every row needs its hash in `forecasts.sha256`. Pull requests are checked against `main` in the same way. The hash file lies next to the ledger and could be rewritten with it, so the proof that no row was changed is the git history of `main`, where force pushes are blocked: `git log -p live/forecasts.csv`.

The forecasting code was corrected on 22 December 2026 (`docs/SPEC.md`, entry of that day: Swedish data lag, gap filling, Bayesian VAR, speakers' affiliations). Rows written before the correction was merged come from the old code and stay as they are.

## Which rows count

A row counts only if it was written before its outcome was first published.

- **Sweden.** The data that the run has just downloaded show whether the outcome is out. If it is, no row is written.
- **US.** The FRED-MD file behind a forecast can be older than the newest figures, so the ledger asks FRED for the day on which the outcome was first published. If it is out, no row is written. A row that was written on that day or later gets no score. The day itself is left out because FRED gives no hour. `first_releases.csv` keeps the days that have been looked up.

**143 of the first 164 rows count.** The other 21 are the US forecasts one month ahead at origin 2026-11 (3 targets, 7 models). They were written on 19 December 2026, but the November figures had come out on 4 December (UNRATE), 10 December (CPIAUCSL) and 16 December (INDPRO). At that time the ledger looked for the outcome only in the FRED-MD file, which ends in October. The models did not see the November figures, but a row dated after its outcome proves nothing. The 21 rows stay in the file as written and are not scored.

## Hyperparameters

The elastic net, the random forest, LightGBM and the BVAR have settings that are chosen by cross-validation. The ledger chooses them as the backtest does, at every twelfth origin. Counted from the backtest's first origin (2013-01 for Sweden, 2000-01 for the US), that is each January, and the choice then holds for the twelve origins from January to December. It is worked out again at each origin, from the data up to January, so revised Swedish data, or a corrected bug like those of 22 December 2026, can still change it within the year.

The first 164 rows (origin 2026-11) used another rule: they chose the settings at their own origin. Under the backtest's rule 21 of the 48 US rows from these four models would have been different, the BVAR's one-month forecast of industrial production for example 5.09 instead of -0.13.

## forecasts.csv

| column | meaning |
|---|---|
| `country` | `sweden` or `us` |
| `origin` | forecast origin (month). Sweden: the month after the last month of target data; the US: the FRED-MD vintage |
| `data_end` | last month of data in the panel the models saw |
| `target` | `ip`, `inflation` or `unemployment` (units below) |
| `h` | horizon in months: 1, 3, 6 or 12 |
| `model` | one of the preregistered models (`config/preregistration.yaml`) |
| `forecast` | the forecast, in the target's unit (below); empty if the model returned none; for the model with speeches the step stops instead, writes nothing for that country and tries again the next day |
| `input_sha256` | hash of the input data file |
| `written_at` | when the row was written (UTC) |

## Units

| target | series (US / Sweden) | the `forecast` value is | unit |
|---|---|---|---|
| `ip` | INDPRO / IP_BD | average annualised growth of industrial production over the h months ahead: 1200 times the log change, divided by h | per cent |
| `inflation` | CPIAUCSL / CPIF | average annualised CPI inflation over the h months ahead, same formula | per cent |
| `unemployment` | UNRATE / LFS_UNEMP_RATE | change in the unemployment rate over the h months ahead | percentage points |

The h months ahead are, for Sweden, the origin month and the h - 1 months after it (the targets enter with a one-month lag, so the last target month the models saw is the month before the origin); for the US, the h months after `data_end`.

Example: `sweden,2026-11,...,ip,1,FAVAR_TEXT,26.9355,...` is a forecast that Swedish industrial production grows by 26.9 per cent at an annualised rate in November 2026, about 2.2 per cent from October. It is not an index level.

## scores.csv

Appended when an outcome is in the data: the forecast, the `outcome` in the same unit, `error` (outcome minus forecast) and `scored_at`. Rows that do not count and empty forecasts have no score.

An outcome is fixed on the first day on which it is in the data and is not changed when the data are revised later. For Swedish inflation it is CPIF, adjusted for seasonal variation by this project with the data of that day. The backtest adjusts the whole sample at once, so that later months also affect its outcomes. Live errors for Swedish inflation can therefore not be compared one to one with those of the backtest.

## first_releases.csv

For the US series: the `month` of an outcome and the day on which FRED first had a value for it (`first_release`), from FRED's real-time data.
