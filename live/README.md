# Live forecast ledger

Written by `src/eval/live.py` in the daily workflow. Rows are only ever appended; `tests/test_ledger.py` fails if a row already written changes (each row's hash is in `forecasts.sha256`). The forecasting code was corrected on 22 December 2026 (`docs/SPEC.md`, entry of that day: Swedish data lag, gap filling, Bayesian VAR, speakers' affiliations). Rows written before the correction was merged come from the old code and stay as they are.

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

A forecast is written only while its outcome is unpublished, so a target whose last month is already out at the origin has no row for that horizon.

## Units

| target | series (US / Sweden) | the `forecast` value is | unit |
|---|---|---|---|
| `ip` | INDPRO / IP_BD | average annualised growth of industrial production over the h months ahead: 1200 times the log change, divided by h | per cent |
| `inflation` | CPIAUCSL / CPIF | average annualised CPI inflation over the h months ahead, same formula | per cent |
| `unemployment` | UNRATE / LFS_UNEMP_RATE | change in the unemployment rate over the h months ahead | percentage points |

The h months ahead are, for Sweden, the origin month and the h - 1 months after it (the targets enter with a one-month lag, so the last target month the models saw is the month before the origin); for the US, the h months after `data_end`.

Example: `sweden,2026-11,...,ip,1,FAVAR_TEXT,26.9355,...` is a forecast that Swedish industrial production grows by 26.9 per cent at an annualised rate in November 2026, about 2.2 per cent from October. It is not an index level.

## scores.csv

Appended when an outcome is published: the forecast, the `outcome` in the same unit, `error` (outcome minus forecast) and `scored_at`.
