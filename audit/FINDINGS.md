# Audit 2026-12: findings

This is a read-only audit of commit c53624b, done on 22 December 2026 by Claude, at your request; nothing in the project was changed. The core holds up. The US two-step replication comes out again from raw data with separate code, the bands for GDP, consumer prices and the krona include zero in the seven stable Swedish runs that the report lists (C1 is about two that it leaves out), the forecast tables and tests come out again from the stored forecasts, the preregistration file hasn't been touched since it was committed, and there is no key or speech text in the git history. Four errors change numbers in the report: the Swedish backtest sees one month of the future through the seasonal adjustment (A2), the one-step FAVAR leaves out a constant (B1), about 280 speeches are credited to the wrong bank (D1), and four rate changes are coded as holds (D2). Only B1 overturns what a section says. A fifth problem is rated misleading but reaches the abstract: a filling step that stops too early sets the size of the Swedish responses and causes most of their sign changes (C2). Most of the other findings are sentences that are true as written and leave out something a careful reader would want to know, and many of those are in README.

**61 findings: 12 wrong, 32 misleading, 17 unclear, and one group of cosmetic points.** Eight auditors, one per area, raised most of them, and a few came up while others were being checked. Sixty claims were rated wrong or misleading, and each went to a separate checker who got the claim and the location and nothing else and was asked to refute it. 43 kept their rating, 16 were downgraded and one was dropped. Auditors and checkers were all Claude, so they may share blind spots.

## Top 10

1. 21 of the 164 live ledger rows were written after the outcome was out, yet README and the dashboard say all of them came first. (A1, wrong)
2. The Swedish backtest adjusts for season before it lags the data, so it sees the month it is about to forecast; corrected, seven of the eight Swedish tests are significant, not eight. (A2, wrong)
3. From 1 January the daily job asks the BIS for speeches-2027.zip, gets a 404 and scores no new speech until that file exists. Fix this one before New Year. (G1, wrong)
4. The step that fills nine missing cells stops long before it has settled; when it is allowed to finish, the Swedish responses of GDP and prices are two to three times as large and most of the sign changes named in the abstract go away. (C2, misleading)
5. The one-step (Gibbs) FAVAR leaves out a constant although the policy rate isn't centred; with that corrected, the policy rate no longer turns sharply negative in either country, which is the main point of that section. (B1, wrong)
6. The lead claim, that the speech score predicts the next rate change, is matched or beaten at all three banks by the rule "same sign as the last change"; the report gives no interval, and for the Fed the score can't be told apart from chance (D7). (D6, misleading)
7. The Swedish FAVAR shows no forecast gain before 2020, the US unemployment gains sit in the pandemic months, and neither README nor the report says so. (A3, misleading)
8. A stable first-round run gave a significantly stronger krona; the report never mentions its result while the abstract says no stable run is significant. (C1, misleading)
9. About 280 of 6,017 speeches are credited to the wrong bank; two rows shown as ECB on the dashboard are by the governors of the Albanian and Ukrainian central banks. (D1, wrong)
10. README, the dashboard and the cards don't say that Claude wrote the code, although GitHub's contributor list shows it to everyone; one paragraph fixes it. (H1, misleading)

## All findings

Sorted by severity, then by area: A forecasts and ledger, B US replication, C Sweden, D speech factor, E report, F code and reproducibility, G daily job, H public pages. "Touches results" says whether a fix changes a published number. The Refuter line says what the second checker found, and the severity shown is the one after that check. Claims about the same thing were merged into one finding, and findings rated unclear from the start weren't sent to a checker. "I" is the Claude session that ran the audit.

| ID | severity | finding | changes results |
|---|---|---|---|
| A1 | wrong | 21 of the 164 live forecasts were written after their outcomes were published | see entry |
| A2 | wrong | The Swedish backtest sees one month of the future through the seasonal adjustment | yes |
| B1 | wrong | The one-step FAVAR has a bug, and its section describes the bug | yes |
| D1 | wrong | About 280 speeches are credited to the wrong central bank | yes |
| D2 | wrong | The Riksbank meeting test codes four rate changes as holds | yes |
| D3 | wrong | The tone score is defined differently from what the dashboard and the report say | no |
| D4 | wrong | The labellers saw the bank, the date and the title, not only an excerpt | no |
| D5 | wrong | The ECB AUC is 0.85, not 0.86 | no |
| E1 | wrong | Table 6 says the unemployment band includes zero, and the text says it doesn't | see entry |
| E2 | wrong | "Less than 10^-5" is really up to 0.02 | no |
| F1 | wrong | The daily job does not run "the whole chain" | no |
| G1 | wrong | On 1 January the speech update stops until the BIS posts its 2027 file | no |
| A3 | misleading | The forecast gains come from 2020 onwards, and nobody says so | see entry |
| A4 | misleading | The Swedish forecast claim cites the one test that supports it, and the number of tests isn't mentioned | no |
| A5 | misleading | The Bayesian VAR has one column too many, and in most US vintages a series is missing | see entry |
| A6 | misleading | The model confidence sets use another bootstrap than the preregistration says | see entry |
| A7 | misleading | The Swedish inflation outcome is the project's own full-sample seasonal adjustment, and the vintage caveat is missing next to the results | no |
| A8 | misleading | The Clark-West captions describe the test wrongly | no |
| A9 | misleading | The live ledger tunes its models by another rule than the backtest | see entry |
| A10 | misleading | The append-only test misses any change that is made to the ledger and its hash file together | no |
| B2 | misleading | The fall in US consumer prices hangs on the lag length, and the replication section doesn't say so | no |
| B3 | misleading | More is significant here than in the paper, and the replication section doesn't mention it | no |
| C1 | misleading | Two stable runs from the first round, one of them with a significant krona response, are left out of the Swedish conclusion | see entry |
| C2 | misleading | The gap filling stops too early, and the Swedish sizes and most of the sign changes in the abstract come from that | see entry |
| C3 | misleading | All the Swedish robustness runs end in the same month, and the check that would show it was done on the rejected model | see entry |
| C4 | misleading | The Swedish bootstrap lets euro area series react to Sweden, which the model rules out | see entry |
| C5 | misleading | The local projections do give significant responses, and no sentence says so | no |
| C6 | misleading | The local projection bands are called wide, but they are too narrow | see entry |
| C7 | misleading | The factor-count test promised for Sweden is missing, and so is the poor fit of the krona | no |
| C8 | misleading | README and both cards claim more for Sweden than the report does | no |
| C9 | misleading | The abstract turns one weak instrument into a general statement | no |
| D6 | misleading | The speech score does no better than "the next change has the same sign as the last one" | see entry |
| D7 | misleading | The speech headline says more than the AUC shows, above all for the Fed | see entry |
| D8 | misleading | More than a quarter of the "ECB speeches" are press statements, interviews and hearings | no |
| D9 | misleading | The speech results rest on 5,956 speeches, the report counts 6,017 | see entry |
| E3 | misleading | The limitations section leaves out the weaknesses that bear most on the two main results | no |
| E4 | misleading | The US model used to test speeches shows output rising after a tightening | no |
| F2 | misleading | The README's forecast step does nothing, and doesn't say so | no |
| G2 | misleading | When the daily job fails or stops, somebody isn't told | no |
| H1 | misleading | README, the dashboard and the cards don't say that Claude wrote the code | no |
| H2 | misleading | README gives "13 of 14" without saying that the method was picked for that fit | no |
| H3 | misleading | README lists the FAVAR's forecast wins and skips its losses | no |
| H4 | misleading | The dashboard's speech section hides how noisy single months and single speeches are | see entry |
| H5 | misleading | README says the dashboard isn't live yet | no |
| A11 | unclear | The US speech comparison pits two models that both lose to the autoregression | no |
| A12 | unclear | What each forecast could know is described more simply than it is | no |
| B4 | unclear | What differs from the paper, and what "14 comparable series" and "12 of 15 panels" count, takes some digging | no |
| C10 | unclear | Details in the Swedish results paragraph | no |
| C11 | unclear | Tables 1 and 26 still describe the first run, not the main run | no |
| D10 | unclear | Three things about the speech score that the report doesn't say | see entry |
| E5 | unclear | The report's dates don't date the results, and its typed numbers will drift from its tables | no |
| F3 | unclear | The code behind every forecast claim has no tests | no |
| F4 | unclear | The README steps stop at the speech step, and three sets of printed results have no documented command | no |
| F5 | unclear | The exact Swedish numbers can no longer be rebuilt | no |
| G3 | unclear | Three rare events would put bad rows into the ledger | no |
| G4 | unclear | Two kinds of change at the sources go through without an error | no |
| G5 | unclear | One timeout is enough to stop three of the five daily steps | no |
| G6 | unclear | If a monthly update fails halfway, new US and old Swedish results go out under today's date | no |
| H6 | unclear | The build log and the working documents are written for you, and everybody reads them | no |
| H7 | unclear | The charts and the leaderboard don't work on a phone | no |
| H8 | unclear | What the dashboard doesn't tell its visitors | no |

### Wrong (12)

#### A1. 21 of the 164 live forecasts were written after their outcomes were published

- **Severity, area, confidence:** wrong; live ledger, high
- **Location:** `live/forecasts.csv`, rows with country us, origin 2026-11, h = 1 (3 targets x 7 models). The claims are in `README.md:29`, `live/README.md:19` and `site/index.html:188` ("164 forecasts written before their outcomes"). `docs/RUNBOOK.md:131` promises rows "committed before the outcome is published". The guard is `src/eval/live.py:95`.
- **Evidence:** `written_at` is 2026-12-19T00:24:31Z. FRED's real-time dates put the first November 2026 values at 4 December (UNRATE), 10 December (CPIAUCSL) and 16 December (INDPRO). The guard looks for the outcome in the FRED-MD vintage the forecast is made from. That file ends in October, so the guard can't see a newer release. The same slip was caught for Sweden, where 16 rows were left out (`docs/PROGRESS.md:93`). The models did not see the outcomes: the input hash is that of the 2026-11 vintage, and AR, DI and FAVAR rebuilt from it match the ledger.
- **Why it matters:** the ledger exists to show that the forecasts came first. Anyone who knows the date of the US jobs report can see that these did not, and `score()` will count them as live once FRED-MD includes November.
- **Fix (small):** leave the rows as they are. Write 143 of 164 on the dashboard and in both README files, let `score()` mark or skip rows written after the first release, and check US rows against release dates from now on.
- **Touches results:** no published result. It decides which live rows count, so it needs a decisions-log entry.
- **Refuter:** reproduced.

#### A2. The Swedish backtest sees one month of the future through the seasonal adjustment

- **Severity, area, confidence:** wrong; Swedish backtest, high
- **Location:** `src/eval/run_forecasts.py:80-88`; `report/sections/appendix_details.tex:29` ("redone on the data available at each origin"), `data.tex:5`; `config/preregistration.yaml:18` ("at origin t the predictors hold slow series through t-1"); `live/README.md:29`.
- **Evidence:** at origin t the code cuts the data at month t, runs the seasonal adjustment, the outlier rule and the gap filling, and only then lags the slow series by a month. The adjustment has then already used their value for month t, which wasn't out yet and is the one-month outcome. Raising only those values by 2 per cent changes the model inputs at every origin tested; changing month t+1 changes nothing. All 165 origins rerun with the slow series cut at t-1 first, for inflation:

  | | as published | corrected |
  |---|---|---|
  | RMSE of the autoregression, 1 month | 4.60 | 5.74 |
  | FAVAR ratio at 1, 3, 6, 12 months | 0.92, 0.88, 0.95, 0.91 | 0.82, 0.94, 0.89, 0.93 |
  | Clark-West p at 1 month | 0.006 | 0.075 |

  Unemployment ratios move by at most 0.008, and the ratio for industrial production at 12 months goes from 1.16 to 1.20.
- **Why it matters:** "significant at 5 per cent in all eight comparisons" becomes seven. The FAVAR still beats the autoregression in all eight, and speeches still add nothing (lowest p 0.21). The size says less about leaked information than about the filter: two origins, April 2022 and January 2023, make up the whole rise in the autoregression's error, because the filter misbehaves at the last observation.
- **Fix (medium):** cut the slow series at t-1 before the adjustment, rerun the Swedish backtest and publish both versions. Leave the preregistration file alone.
- **Touches results:** yes. Every Swedish forecast table, the leaderboard, README's Swedish sentence and `results.tex:60` change. It is a bug fix, and the numbers move both ways. Needs a decisions-log entry.
- **Refuter:** reproduced, every number. The models left out of the rerun are the BVAR, the elastic net, the random forest and LightGBM.

#### B1. The one-step FAVAR has a bug, and its section describes the bug

- **Severity, area, confidence:** wrong; one-step estimation, US and Sweden, high that the published estimates are wrong, medium on the corrected sizes
- **Location:** `src/models/gibbs_favar.py:41-57`, `:93` and `:111`; `src/models/run_gibbs.py:50` and `:65`; `reports/results/gibbs_irf.csv`; `report/sections/results.tex:34`; Figure 15.
- **Evidence:** the sampler explains standardised series, which have mean zero, by the factors and the policy rate, without a constant. The rate goes in with its mean (6.50 in the US, 1.54 in Sweden), so the factors have to cancel it, and they end up as near copies of the rate: they explain 98 and 99 per cent of it, against 11 and 15 per cent once it is centred. I reran the project's own script with the same seed and changed one thing, taking the mean out of the rate:

  | median response, per cent (rate in points) | two-step | published | corrected |
  |---|---|---|---|
  | US funds rate, month 12 | +0.02 | -0.37 | +0.08 |
  | US industrial production, month 12 | -0.52 | -1.19 | -0.46 |
  | US industrial production, month 48 | -0.22 | +1.21 | +0.04 |
  | US CPI, month 48 | -0.27 | -1.19 | -0.36 |
  | Swedish policy rate, month 12 | +0.37 | -0.31 | +0.40 |
  | Swedish GDP indicator, month 24 | -1.09 | +0.35 | -0.84 |
  | Swedish CPIF, month 48 | -0.66 | +0.03 | -0.35 |

  In `results.tex:34`, the Swedish rate turns negative in month 32, not within a year. The US rate touches -0.01 in month 8 and stays below zero, by 0.06 at most, from month 21. The paper's own one-step estimate points the same way: the path printed in the report lies outside the paper's 90% band in 37 of 47 months, the corrected path in 2. The gap between the two methods, which the paragraph tentatively puts down to the stationarity restriction, is mostly this bug; switching the restriction off barely moves the corrected numbers.

  Two of the paragraph's US claims are open. The backward draw is an approximation, the one the paper describes, and with 13 lags it matters: with an exact draw as well, industrial production is at -0.71 after 12 months and the CPI at -1.16 after 48, so "falls more sharply" and "the CPI decline is larger" may come back. The Swedish results are the same either way.
- **Why it matters:** a section and a figure present a coding error as a difference between methods. The two-step results, which carry the report, aren't affected. The only test of the sampler uses a rate with mean zero, so it can't see the problem.
- **Fix (medium):** centre the rate or add a constant, add a test that a constant added to the rate leaves the responses unchanged, use the exact backward draw or say that it is approximate, run several chains, then regenerate the file and the figure and revisit the claims named above. Publish whatever comes out.
- **Touches results:** yes, `gibbs_irf.csv`, Figure 15 and that paragraph. Needs a decisions-log entry.
- **Refuter:** reproduced. An auditor and a checker found the bug separately, another checker confirmed it blind, and I reran both countries. The share of the rate explained by the factors, the comparison with the paper's figure, the run without the restriction and the exact draw are the last checker's.

#### D1. About 280 speeches are credited to the wrong central bank

- **Severity, area, confidence:** wrong; speech corpus, high
- **Location:** `src/text/bis.py:105-116` (`institution`); `report/sections/data.tex:21` ("504 by the Riksbank, 2887 by the ECB and 2626 by the Federal Reserve"); `site/data/text.json`, rows of 2026-11-26.
- **Evidence:** the rule takes the first of three bank names found in the BIS description or title, so a speaker from any other central bank is tagged by the venue, the co-organiser or the topic. Two independent readings of every suspicious description give 286 and 281 wrong tags (4.7 per cent): about 160 ECB, 107 Fed and 14 Riksbank. The two dashboard rows are by Gent Sejko (Bank of Albania) and Andriy Pyshnyy (National Bank of Ukraine). In the other direction, 33 Riksbank speeches from 1997 to 2000 are missed because the BIS wrote "Bank of Sweden" or similar.
- **Why it matters:** the counts in the report are wrong, and a visitor can see it on the front page of the dashboard. The conclusions survive: without the wrong tags the policy AUC goes from 0.854 to 0.851 (ECB), 0.619 to 0.605 (Fed) and 0.733 to 0.736 (Riksbank).
- **Fix (medium):** tag by the speaker's own affiliation, add the old names of the Riksbank, and add tests with two banks in one description. The reruns make it medium. The alternative is to disclose the error rate and correct the dashboard rows.
- **Touches results:** yes. Speech counts, monthly factors, policy and market tests, the speech FAVAR and the speech forecasts would all change a little. Needs a decisions-log entry. The reason is the wrong speakers, not the direction in which an AUC moves.
- **Refuter:** reproduced. About half of the wrong ECB tags are governors who sit on the Governing Council, but the rule doesn't follow membership, and leaving them out still gives 204.

#### D2. The Riksbank meeting test codes four rate changes as holds

- **Severity, area, confidence:** wrong; speech factor, high
- **Location:** `src/text/validity.py:129` (`days=7`); `docs/SPEC.md:208`; `report/generated/tab_text_policy.tex:17-18`.
- **Evidence:** the test reads the rate seven days after each announcement. The changes announced on 2018-12-20, 2019-12-19, 2024-12-19 and 2025-09-23 took effect 8 to 20 days later, so eight speeches get the wrong label. Correct coding moves the AUC from 0.760 to 0.735 and the counts from 48/191/99 to 51/183/104 (cut, hold, hike).
- **Why it matters:** the robustness row looks better than the main test (0.733) because of this. Corrected, the two are equal. README and the dashboard don't quote the number.
- **Fix (small):** take the decision from the announcement itself. A longer window is no cure, because it then catches later cuts in autumn 2008.
- **Touches results:** yes. Two rows of the table, one macro and `text_policy_validity.json`. Needs a decisions-log entry.
- **Refuter:** reproduced. The change is within sampling noise.

#### D3. The tone score is defined differently from what the dashboard and the report say

- **Severity, area, confidence:** wrong; speech factor, high
- **Location:** `site/index.html:65` ("Tone is n/a when a speech has no sentence that mentions one of the hawkishness concepts"); `report/sections/data.tex:23` and `appendix_details.tex`; `src/text/score.py:103`.
- **Evidence:** when no sentence mentions a concept, the code scores the first 32 sentences instead. That happens for 254 of 6,014 English speeches (4.2 per cent), and all 254 have a tone. "n/a" really means that the speech isn't in English, as for `r110110a`, which has 22 concept sentences and no tone. Only a docstring mentions the fallback.
- **Why it matters:** the sentence on the dashboard is false. The effect is small: tone enters neither the FAVARs nor the forecasts, and leaving these speeches out moves its correlation with the 300 labels from 0.117 to 0.119.
- **Fix (small):** correct the note and state the fallback in the data section.
- **Touches results:** no.
- **Refuter:** reproduced.

#### D4. The labellers saw the bank, the date and the title, not only an excerpt

- **Severity, area, confidence:** wrong; label validation, high for the second run
- **Location:** `report/sections/appendix_details.tex:23`, `docs/SPEC.md:213`, `docs/labelling_instructions.md:3`; `src/text/label_sample.py:105-106`.
- **Evidence:** the code writes institution, date and title above every excerpt. Rerun at commit 81bc8a8 it reproduces the second sample byte for byte, and one label reason mentions something that stands only in the title. How the first 150 were shown was not kept (`docs/SPEC.md:213`).
- **Why it matters:** a labeller who knows the rate history could use it. I found no sign that this happened, and the report already gives the label test the least weight.
- **Fix (small):** add "with the institution, date and title" in the three places.
- **Touches results:** no.
- **Refuter:** reproduced for 150 of the 300 labels; the other 150 can't be checked.

#### D5. The ECB AUC is 0.85, not 0.86

- **Severity, area, confidence:** wrong; headline numbers, high
- **Location:** `README.md:12`, `docs/portfolio_card.html:9`, portfolio site `index.html:483`.
- **Evidence:** 717 pairs ranked right plus 4 ties at half weight out of 841 give 0.8549. The report's 0.855 is right; 0.86 comes from rounding 0.855 again.
- **Why it matters:** a headline number is off by 0.01 in three public places. No conclusion changes.
- **Fix (small):** write 0.85, or 0.855 as in the report.
- **Touches results:** no.
- **Refuter:** reproduced; trivial in size.

#### E1. Table 6 says the unemployment band includes zero, and the text says it doesn't

- **Severity, area, confidence:** wrong; report, high
- **Location:** Table 6, last column; `src/models/run_sweden_favar.py:207`; `report/sections/results.tex:20`.
- **Evidence:** the table prints "90% band excludes 0: no". The main run's impact response is -0.059 with a band of -0.129 to -0.032. The code only asks whether the lower bound is above zero, so a significant fall is printed as "no". The text is right.
- **Why it matters:** table and text contradict each other on one of the few significant real responses in the main run.
- **Fix (small):** test both sides, or rename the column.
- **Touches results:** one cell of Table 6 changes if the code is corrected; no estimate does. Needs a decisions-log entry.
- **Refuter:** reproduced. For the horizons shown in that row the band does include zero; the code's own window (0 to 24 months) covers the impact month.

#### E2. "Less than 10^-5" is really up to 0.02

- **Severity, area, confidence:** wrong; report, high
- **Location:** `report/sections/appendix_details.tex:45`; `reports/us_bbe_phase1.md:100`; `reports/panel_report.md:92`.
- **Evidence:** the claim is that treating orders and inventories as fast changes the US responses by less than 10^-5. Moving AMDMNOx, AMDMUOx, BUSINVx and ISRATIOx gives changes of up to 0.022 (durable consumer goods), 0.008 for industrial production and 0.003 for unemployment. It was already false when it was written (cdcc02e).
- **Why it matters:** small in economic terms, but off by three orders of magnitude, and no result file backs it.
- **Fix (small):** "less than 0.03", or drop the number.
- **Touches results:** no.
- **Refuter:** reproduced; all 20 plotted series change by more than 10^-5.

#### F1. The daily job does not run "the whole chain"

- **Severity, area, confidence:** wrong; README, high
- **Location:** `README.md:53`; `src/automation/daily.py:65-70` and `:94`.
- **Evidence:** every day the job fetches data, scores new speeches, writes the ledger and rebuilds the report and dashboard. It re-estimates the FAVARs only when a new FRED-MD vintage or CPIF month arrives, so not on 20 or 21 December. It never runs `validity`, `run_forecasts` or `evaluate`, which the README lists as steps of the chain a few lines earlier, and no workflow runs the one-step, US extension or subsample scripts.
- **Why it matters:** a reader takes the speech tests and the forecast tables to be refreshed daily.
- **Fix (small):** say what runs daily, what runs when monthly data arrive and what is fixed.
- **Touches results:** no.
- **Refuter:** reproduced. README does date its headline results (19 December), so the staleness isn't hidden, but the sentence is false.

#### G1. On 1 January the speech update stops until the BIS posts its 2027 file

- **Severity, area, confidence:** wrong; daily job, high; how long it lasts is unknown
- **Location:** `src/text/bis.py:62-63` and `:246-253`; `src/text/bis_listing.py:276-281`. The promise is in `README.md:73`, `report/sections/appendix_details.tex:49` and `site/index.html:65`.
- **Evidence:** the code loops over every year up to the current one and raises on anything but HTTP 200. The BIS website listing, which has the new speeches, is read only after that loop. Today `speeches-2026.zip` answers 200 and `speeches-2027.zip` 404. With the clock set to 1 and 5 January 2027 the text step fails with "BIS speeches-2027.zip: HTTP 404" and the other steps work; with the loop stopped at 2026, a made-up speech of 4 January is found and scored. The wait can be long: the oldest speech in the 2026 file was published on 17 February. The README command will fail in the same way for anyone who reproduces the project.
- **Why it matters:** all three texts say that new speeches come in daily. A notice on the dashboard will name the failed step, so it isn't silent. If the file is still missing when the Swedish ledger rows for January are written, probably in February, their speech forecasts are stored empty and stay empty, because rows are never changed.
- **Fix (small):** treat a 404 for the current year as "no file yet" and go on to the listing. Start the listing where the 2026 file ends (30 September today), not at the newest date in any file. Otherwise the 61 speeches published since then drop out without an error on the day the 2027 file appears, unless the BIS has updated the 2026 file by then. And let the ledger step fail instead of writing empty speech forecasts.
- **Touches results:** no.
- **Refuter:** reproduced.

### Misleading (32)

#### A3. The forecast gains come from 2020 onwards, and nobody says so

- **Severity, area, confidence:** misleading; forecast claims, high
- **Location:** `README.md:14` ("at every horizon"); `report/sections/results.tex:60`, `discussion.tex:10`, `limitations.tex`; computed from the files in `reports/results/forecasts/`.
- **Evidence:** RMSE of the Swedish FAVAR relative to the autoregression at 1, 3, 6 and 12 months:

  | | origins 2013 to 2019 (84) | origins from 2020 (81) |
  |---|---|---|
  | inflation | 1.02, 1.05, 1.08, 1.17 | 0.91, 0.86, 0.93, 0.90 |
  | unemployment | 1.03, 1.02, 1.13, 1.12 | 0.91, 0.78, 0.86, 0.84 |

  Without the origins of 2022 and 2023 the inflation ratios are 1.00 to 1.02. A forecast that uses no model does as well: the latest 12-month inflation rate gives 0.92, 0.87, 0.97 and 1.04 over the full sample, and the average of that rate and 2 per cent gives 0.90, 0.82, 0.87 and 0.85, against the FAVAR's 0.92, 0.88, 0.95 and 0.91.

  In the US, targets that touch March 2020 to June 2021 are 16 to 27 of 322 origins and hold 84 to 97 per cent of the autoregression's squared error for unemployment. The FAVAR's ratios there are 0.82, 0.88, 0.88 and 0.91 with them and 1.01, 0.97, 1.03 and 1.07 without.
- **Why it matters:** "at every horizon" sounds like a steady advantage. A reader from a central bank will ask about the pandemic and 2022 first. The draft that your paragraphs replaced named both (commit cdfb42a), and `docs/REWRITE_GUIDE.md:51` says that their role wasn't measured.
- **Fix (small):** report the split next to the headline and add a paragraph to the limitations, marked as a check made after the results. Keep the preregistered evaluation as it is.
- **Touches results:** no existing number changes. New rows need a decisions-log entry.
- **Refuter:** both parts reproduced, by two checkers. The Swedish losses before 2020 are not significant (p 0.18 to 0.74), so "no gain" is right and "worse" would be too strong. Two of the auditor's Swedish figures were wrong and are left out.

#### A4. The Swedish forecast claim cites the one test that supports it, and the number of tests isn't mentioned

- **Severity, area, confidence:** misleading; forecast claims, high
- **Location:** `report/sections/results.tex:60` ("more accurately", "significant at 5 per cent in all eight comparisons"), `discussion.tex:10`; Tables 21, 25 and 31; `docs/SPEC.md:346`.
- **Evidence:** for the eight cells (inflation and unemployment at 1, 3, 6 and 12 months):

  | test | below 5 per cent |
  |---|---|
  | Clark-West, one-sided | 8 of 8 |
  | Diebold-Mariano with the HLN correction | 2 of 8 (both at 3 months) |
  | Giacomini-White, rolling windows | 0 of 8 (lowest p 0.117) |

  The autoregression stays in the 90% model confidence set in every cell. For unemployment at 12 months it is the FAVAR that drops out (p 0.017). The tables show all of this, but the text cites only Clark-West. The replaced draft had said that the Diebold-Mariano test is less often significant.

  The evaluation computes 528 p-values and 24 confidence sets. 86 are below 0.05, where chance alone would give about 26. A Holm correction within the eight Swedish cells keeps four, at 1 and 3 months; corrections that allow for the tests moving together keep all eight in most settings; Holm over all 60 Swedish Clark-West tests keeps none of them. Chance doesn't explain the Clark-West results as a group (29 of 60 reject, 3 or 4 expected).
- **Why it matters:** Clark-West asks whether the extra predictors would help if the parameters were known. "Forecasts more accurately" is about the errors actually made, and there the evidence is weaker. The claim is solid at 1 and 3 months and fragile at 6 and 12.
- **Fix (small):** put the other two counts next to the claim, and one sentence on the number of tests. Keep Clark-West as the preregistered test for this pair.
- **Touches results:** no.
- **Refuter:** both parts reproduced. The first is at the low end, because Clark-West was fixed in advance for this pair. The second alone would be unclear, because every p-value is printed.

#### A5. The Bayesian VAR has one column too many, and in most US vintages a series is missing

- **Severity, area, confidence:** misleading; forecast evaluation, high
- **Location:** `src/eval/run_forecasts.py:164`, `:223` and `:249`; `config/preregistration.yaml:33-36`; `report/sections/appendix_details.tex:31` ("eleven key series").
- **Evidence:** the code puts the target in front of the preregistered list, which already contains it. Industrial production and inflation are then in the model twice, and unemployment is there both as a level and as a change. In 194 of the 323 US vintages (2000-01 to 2016-02) the producer price index is absent under the name the code looks for and is skipped without a message; it is in those files as PPIFGS. I had the BVAR rerun at every origin with the list as written. Inflation and industrial production move by at most 0.005 and 0.016. Swedish unemployment at 12 months goes from 0.809, the lowest ratio in the Swedish table, to 0.866, and that confidence set grows from five to eight models.
- **Why it matters:** the best Swedish cell comes from a model that neither the report nor the preregistration describes. With the list as written, "every model in 18 of the 24 comparisons" would be 19.
- **Fix (small):** log the deviation and describe the model as it was run. Make the code stop when a listed series is missing.
- **Touches results:** not if disclosed. A corrected BVAR changes its column in Tables 17 to 19 and its tests, and needs a decisions-log entry. In the one cell that moves much, it makes the BVAR worse, not better.
- **Refuter:** reproduced. The extra column was in the code before the freeze and adds no information for two of the three targets, so nothing suggests tuning.

#### A6. The model confidence sets use another bootstrap than the preregistration says

- **Severity, area, confidence:** misleading; forecast evaluation, high
- **Location:** `src/eval/stats.py:53` (`bootstrap="stationary"`); `config/preregistration.yaml:52` ("block bootstrap with block length h"); `report/sections/discussion.tex:10` ("retains every model in 18 of the 24 comparisons, including US inflation at both of these horizons"); Table 25.
- **Evidence:** in the stationary bootstrap the block length is random and h is only its mean. With fixed blocks of length h, everything else unchanged, 15 of 24 sets keep every model, not 18. The three that change are Swedish inflation at 6 months (DI, p 0.080) and US inflation at 3 (FAVAR_97, 0.064) and 6 months (FAVAR_TEXT_97, 0.090). So the half-sentence on US inflation would no longer hold at 6 months. An independent implementation gives the same counts, and the caption says only "block bootstrap".
- **Why it matters:** it is the one place I know of where the preregistered wording and the code differ and a quoted number depends on it. The conclusion that most models can't be told apart survives.
- **Fix (small):** add a line to the decisions log and the appendix that says which bootstrap was used and gives both counts. The line of code was committed 12 minutes before the freeze (b396668), so this is a slip in the wording and not a choice made after seeing results. Stationary keeps more models, so switching would not flatter anyone.
- **Touches results:** not if disclosed. Changing the bootstrap changes Table 25 and the count in the discussion, and needs a decisions-log entry.
- **Refuter:** reproduced, mild.

#### A7. The Swedish inflation outcome is the project's own full-sample seasonal adjustment, and the vintage caveat is missing next to the results

- **Severity, area, confidence:** misleading; forecasts, high
- **Location:** `src/eval/run_forecasts.py:65-67`; caption of Table 17; `README.md:3` and `:14`; `site/index.html:185`; `report/sections/appendix_details.tex:29`.
- **Evidence:** forecasts are scored against CPIF that the project adjusts itself with a two-sided filter over 1987 to 2026. Only a code comment says so; Table 17 calls it the log change in CPIF. Adjusted with data up to the outcome month only, the outcome differs by 1.3 points at one month (median; 3.2 on average, most of it in 2022), and the FAVAR ratios become 0.94, 0.94, 0.98 and 0.91 instead of 0.92, 0.88, 0.95 and 0.91. That version is noisier, not better. The caveat that the Swedish data are final-vintage is given on pp. 11, 34 and 40, but not in README, the captions, the results text or the dashboard note.
- **Why it matters:** the published outcome can't be looked up anywhere, and live errors won't compare with the backtest. The ledger fixes an outcome on the first day it exists, and for inflation one month ahead that version correlates only 0.34 with the backtest's. The first such score, three months ahead from November, is due around February.
- **Fix (small):** one sentence on how the outcome is made, "final-vintage data" in the captions, README and the dashboard, and one line in `live/README.md` on scoring, settled before the first score exists.
- **Touches results:** no.
- **Refuter:** partly reproduced. The part about the caveat alone is only unclear, since it stands in three places in the report.

#### A8. The Clark-West captions describe the test wrongly

- **Severity, area, confidence:** misleading; forecast tables, high
- **Location:** `src/report/generate.py:412`; `report/generated/tab_fc_cw_sweden.tex:24` and `tab_fc_cw_us.tex:24` ("small values: the larger model forecasts better").
- **Evidence:** the test asks whether the larger model would win if its parameters were known, so it can reject while the larger model has the higher error. That happens at p < 0.05 in nine cells: Swedish industrial production at 6 months (FAVAR p 0.014, RMSE ratio 1.010; ENET 0.034, 1.015), Swedish unemployment at 12 months (DI 0.0002, 1.057), and US inflation at 1 month (BVAR), 3 months (DI, FAVAR, BVAR) and 12 months (BVAR, ENET). In the DI case the project's own confidence set drops DI and keeps the autoregression.
- **Why it matters:** in these cells the caption says the opposite of the RMSE tables. No sentence in the text relies on them.
- **Fix (small):** for example "small values: evidence that the extra predictors help in population; the larger model's RMSE can still be higher".
- **Touches results:** no.
- **Refuter:** reproduced, downgraded from wrong because the caption's direction is right at population parameter values.

#### A9. The live ledger tunes its models by another rule than the backtest

- **Severity, area, confidence:** misleading; live ledger, high
- **Location:** `src/eval/live.py:97`; `src/eval/run_forecasts.py:288-295`; `config/preregistration.yaml:44` ("re-selected every 12 origins"); `README.md:29` ("the frozen models' forecasts").
- **Evidence:** the ledger selects hyperparameters at every origin, the backtest every twelfth. For the US at 2026-11, from the same input file, AR, DI and FAVAR agree in all 36 rows, but 21 of 48 rows of the tuned models differ. The BVAR's one-month forecast for industrial production is -0.13 in the ledger and 5.09 in the backtest. Each set of 48 comes out exactly with its own selection date. At the Swedish origin 9 of 24 settings differ as well.
- **Why it matters:** one model name gives two forecasts for the same month, so live errors won't be comparable with the backtest. Nothing is scored yet, so this is the cheapest moment to settle it.
- **Fix (small):** choose one rule for the ledger, log it, and say in `live/README.md` which rule the first rows used. Leave the rows alone.
- **Touches results:** no published result. It changes future ledger rows and needs a decisions-log entry.
- **Refuter:** reproduced, at the low end: the preregistration never mentions the ledger, and the twelve-origin rule was chosen to save computing time.

#### A10. The append-only test misses any change that is made to the ledger and its hash file together

- **Severity, area, confidence:** misleading; live ledger, high
- **Location:** `tests/test_ledger.py:8-17`; `live/README.md:3` ("fails if a row already written changes"); `.github/workflows/daily.yml:48` ("the ledger must be append-only"); `docs/RUNBOOK.md:131`.
- **Evidence:** the test compares `forecasts.csv` with `forecasts.sha256`, which lies in the same folder, and never with git. On scratch copies it passes with all 164 forecasts rewritten and rehashed, with either file deleted, and with the hash file cut short. It fails, as it should, when only the csv is edited. The next daily run notices a deleted csv and the next monthly one an emptied hash file. With the US rows removed from both files, the daily job writes 84 new forecasts for the same origin and the test passes.
- **Why it matters:** the ledger is only worth something if nobody could have changed it, and the thing that protects it is git history, not this test. The history is clean: 67 commits hold the same version of both files, all 164 rows match, and the branch rule on `main` blocks force pushes and deletion.
- **Fix (small):** in the workflow, compare the file with the previous commit and require the old version to be a prefix of the new one. In `live/README.md`, point to the git history as the proof.
- **Touches results:** no.
- **Refuter:** reproduced, mild.

#### B2. The fall in US consumer prices hangs on the lag length, and the replication section doesn't say so

- **Severity, area, confidence:** misleading; US replication, high
- **Location:** `report/sections/replication.tex:11-17`; `docs/SPEC.md:35` and `:101`; `reports/results/us_bbe_grid.csv`; `report/generated/fig_uspp.tex` (built, but not in the report).
- **Evidence:** the main model with nothing but the number of lags changed, CPI after 48 months in per cent with its 90% band:

  | lags | response | band |
  |---|---|---|
  | 2 (what BIC picks) | +0.31 | -0.01 to 0.42 |
  | 6 | +0.03 | -0.19 to 0.19 |
  | 7 | -0.04 | -0.23 to 0.12 |
  | 8 | -0.12 | -0.28 to 0.06 |
  | 13 (the paper's choice) | -0.27 | -0.45 to -0.03 |

  The paper says that seven lags give very similar results. Here they don't. In the PDF only the decisions log (p. 46) says that the lag length matters for the price puzzle, without a direction or a number.
- **Why it matters:** section 7.3 lists what does not match the paper and leaves this out. A reader takes the price fall as a robust match.
- **Fix (small):** two sentences in section 7.3, or the figure that already exists.
- **Touches results:** no.
- **Refuter:** partly reproduced, mild. In its favour: 13 lags is the paper's own choice, tests reject shorter ones, and prices fall at every length from 8 to 24. An earlier version said the fall disappears at 7 lags; it shrinks by 85 per cent.

#### B3. More is significant here than in the paper, and the replication section doesn't mention it

- **Severity, area, confidence:** misleading; US replication, high; compared with the free working paper (FEDS 2004-03), not with the journal version
- **Location:** `report/sections/replication.tex:11-17`; `model.tex:56`; `appendix_details.tex:13`. The method difference is stated only in `reports/us_bbe_phase1.md:118` and `docs/LITERATURE.md:17`.
- **Evidence:** the paper builds its bands on Kilian's bias correction, this project uses plain percentiles. `model.tex:56` discusses Kilian and says that the bands here aren't corrected, but not that the paper's are. Months in which the 90% band lies below zero:

  | | here | paper |
  |---|---|---|
  | industrial production | 1 to 48 | 2 to 22 |
  | CPI | 33 to 48 | none |
  | hourly earnings | 11 to 48 | none |
  | consumption | 1 to 22 | none |

  The bands for industrial production and consumption are about half as wide as the paper's. In ten of the 15 comparable panels the width is about the same.
- **Why it matters:** section 7 lists what doesn't match, and a reader who puts the two figures side by side will see this first.
- **Fix (small):** one sentence on the paper's method and one on where significance differs. Don't blame the missing correction: with it added, the band for industrial production is still only about two thirds as wide as the paper's. Neither the checker nor the auditor found out why.
- **Touches results:** no.
- **Refuter:** reproduced, mild. The report draws no conclusion about significance for these responses.

#### C1. Two stable runs from the first round, one of them with a significant krona response, are left out of the Swedish conclusion

- **Severity, area, confidence:** misleading; Swedish result, high
- **Location:** `report/sections/abstract.tex:3`, `introduction.tex:11`, `discussion.tex:4` and `:13`, `README.md:15`; `design.tex:7`; `docs/SPEC.md:162`, `:198`, `:233`. The runs are in git: `git show 8b7b13a:reports/results/sweden_favar_meta.json`.
- **Evidence:** on 18 December two full-sample runs with the 2-year yield passed what later became the stability rule. With 2 lags and the euro area block, the largest root is 0.9936 and the krona index is significantly stronger at 48 of 49 horizons (-1.39 at 12 months, -2.69 at 24). Without the euro area block the root is 0.9755, and GDP and industrial production are significantly higher in months 1 to 5. The rerun of 19 December (24649ae) moved the robustness set to the policy rate and overwrote both. What is left is "AIC (2 lags, 0.994)" in the decisions log, without its responses. `design.tex:7` lists the roots known beforehand and omits both. In four places the report calls the yield VAR explosive without saying that this depends on the lag length. Table 5 shows the same -1.39 for the explosive first run "for diagnosis only", so a reader blames the explosive root.
- **Why it matters:** the sentence on the seven stable runs in the results section is true. The abstract, the discussion and README say it without that limit. The sign of the krona turns on the choice of indicator, and that is the question the report asks.
- **Fix (small):** limit the claim to the policy-rate runs and describe the two earlier runs in `design.tex` and in the limitations. This is no reason to go back to the yield model.
- **Touches results:** no if it is text. Adding the two runs as rows adds results and needs a decisions-log entry.
- **Refuter:** partly reproduced, core confirmed. The log gives a reason for moving the robustness runs, written before the rerun, and nothing suggests that they were hidden on purpose.

#### C2. The gap filling stops too early, and the Swedish sizes and most of the sign changes in the abstract come from that

- **Severity, area, confidence:** misleading; Swedish FAVAR, US extension and US forecasts, high
- **Location:** `src/models/factors.py:99` and `:118-127`; `src/panel/sweden_panel.py:89`; `src/panel/us_panel.py:64`; `report/sections/appendix_details.tex:47`. Claims that depend on it: `abstract.tex:3` ("vary in sign across stable specifications"), `introduction.tex:11`, `results.tex:20`, `discussion.tex:4` and `:13`.
- **Evidence:** the outlier rule empties nine cells in the euro area panel, eight of them in March to May 2020, and an iterative step fills them. It stops when the fitted values change by less than a millionth, measured in the series' own units. One series, the economic sentiment index, makes up 93 per cent of that measure, so the step stops after 9 rounds and reports that it has converged. It needs 72. The main run on today's data, 500 draws, nothing else changed (the figures in the report, from data of 19 December, differ by about 0.02 at most):

  | | published rule | converged |
  |---|---|---|
  | GDP at 24 and 48 months, per cent | -0.41, -0.57 | -1.08, -1.26 |
  | industrial production at 24 months | -0.96 | -2.53 |
  | CPIF at 24 and 48 months | -0.05, -0.30 | -0.34, -0.83 |
  | krona index at 48 months | +1.36 | +1.83 |
  | explosive draws | 11 per cent | 21 per cent |

  *Signs.* The sample from 2005, which supplies the +1.22 for GDP at four years, goes from a largest root of 0.996 to 1.013 and would fail the stability rule. In the five other stable models, the number of months (of 49) in which the signs differ falls from 45 to 5 for CPIF, from 12 to 8 for GDP and from 22 to 16 for the krona. From month 16 on, all five agree on all three. Five factors no longer reverse the signs of CPIF and the krona, as `results.tex:20` says they do.

  *What survives.* No band for GDP, industrial production, CPIF or the krona index excludes zero in the five models that stay stable. The US replication to 2001 doesn't move, and neither do the Swedish forecasts.

  *United States.* With the one-year yield, the band for industrial production is below zero in months 8 to 32 as published and in no month when converged. The forecasts move mainly at origins from March 2020 on. The FAVAR's ratio for unemployment goes from 0.82, 0.88, 0.88 and 0.91 to 0.87, 0.98, 1.04 and 1.12. The random forest and LightGBM stay first and second for inflation at 6 and 12 months.
- **Why it matters:** four places in the report present the changing signs as a property of the Swedish data. Much of it is a stopping rule that no reader is told about.
- **Fix (small to disclose, medium to correct):** this is a flaw in the code and not a choice: `converged` comes back true when it isn't. Measure the change in standardised units (that alone gives -1.01 and -1.19 for GDP) or tighten the limit, publish both versions of the FAVAR side by side, and log it. Leave the preregistered forecast tables as they are and state the difference next to them. The converged numbers aren't the truth either. With three factors instead of eight in the filling step, GDP comes out at -0.27 and -0.42, so a few cells from spring 2020 decide the size whichever rule is used.
- **Touches results:** not if disclosed. A correction changes the Swedish and US extension files, figures and text, and possibly the US forecast tables. Needs a decisions-log entry.
- **Refuter:** reproduced. I reran every number here except the US responses and the run with three factors, which are the checker's.

#### C3. All the Swedish robustness runs end in the same month, and the check that would show it was done on the rejected model

- **Severity, area, confidence:** misleading; Swedish FAVAR, high on the numbers
- **Location:** `src/models/run_subsample.py`; Table 8; `reports/results/sweden_favar_subsample_meta.json:5`; `reports/panel_report.md:260`; `docs/PROGRESS.md:105`; `report/sections/discussion.tex:4` and `:13`.
- **Evidence:** the split at 2015 is reported only for the 2-year yield model that was dropped. With the project's own code, the main model on 2001-02 to 2014-12 is stable (largest root 0.969), and its GDP band excludes zero at 38 of 49 horizons (-2.54 at 24 months, band -3.94 to -0.31). All seven runs stay stable on that sample, and none keeps all of its GDP, CPIF and krona bands around zero. With data to 2019-12 the main model is back at 0 of 49. The panel report names a sample ending in 2014 as a check in case the policy rate is chosen. The progress log says that the sub-samples were rerun "on the new main", but the result file shows the 2-year yield.
- **Why it matters:** the seven runs look like a broad robustness check, but they don't vary the end date. The conclusion that the models can't reliably establish the responses still stands.
- **Fix (medium):** run the split for the main model and report it whatever it shows, or say that it was only done for the dropped model. The early GDP result is no better answer: it disappears when September 2008 to June 2009 is left out.
- **Touches results:** no existing number changes. The new rows need a decisions-log entry.
- **Refuter:** partly reproduced. The null breaks only for samples that end in 2014 to 2017, and the pandemic isn't what causes it.

#### C4. The Swedish bootstrap lets euro area series react to Sweden, which the model rules out

- **Severity, area, confidence:** misleading; Swedish FAVAR, high
- **Location:** `src/models/open_favar.py:190`, `:207`, `:209`; `report/sections/model.tex:37` ("the foreign block does not respond to Swedish shocks at any horizon"); `report/sections/appendix_details.tex:13`; `results.tex:20`.
- **Evidence:** in each bootstrap draw the euro area panel is rebuilt from loadings on the whole state vector, Swedish factors and policy rate included. The VAR keeps its block of zeros, but the euro area factors are then re-estimated from series that contain Swedish movements. In the main run 11 per cent of the draws are explosive. With the euro area series loading on the euro area states only, it is about 1 per cent, and four seeds agree. A placebo with unrelated but equally persistent components gives 1.3 per cent, so the Swedish link is the cause. In the sample from 2005 the share falls from 57 to 12 per cent, and the 90% band for CPIF then lies below zero at 9 to 15 horizons.
- **Why it matters:** the claim that the CPIF band includes zero in all seven stable runs depends on this choice in one of them. The runs table prints the explosive shares without the reason, and only a docstring mentions the choice. The main run's bands are mostly wider because of it, and its point estimates don't change.
- **Fix (small to disclose, medium to change):** describe it in the appendix, next to the explosive shares. If you decide it is a bug, the reason has to be that it contradicts the model, not what the bands show afterwards.
- **Touches results:** not if disclosed. A corrected bootstrap changes every Swedish band and the explosive shares, and needs a decisions-log entry.
- **Refuter:** reproduced. The refuter calls the choice defensible as a reduced-form projection.

#### C5. The local projections do give significant responses, and no sentence says so

- **Severity, area, confidence:** misleading; Swedish local projections, high
- **Location:** `report/sections/results.tex:22`, Table 7 (p. 21), `reports/results/sweden_lp.csv` (`lp_main`).
- **Evidence:** with the same identification as the main FAVAR, the 90% band excludes zero for GDP at 27 of 49 horizons (all negative; -1.18 [-1.58, -0.78] at 24 months), CPIF at 25 (all positive), KIX at 18 and industrial production at 18 (all negative). This is visible only as a column in Table 7 and in Figure 10.
- **Why it matters:** the abstract, introduction and README say the Swedish responses are not significant. That is true of the seven VAR runs, but the project's own second method disagrees at about half the horizons for GDP and CPIF. Because those bands under-cover, the counts are weak evidence of real effects. Both facts belong in the text.
- **Fix (small):** one sentence in `results.tex` with the counts and the caveat.
- **Touches results:** no.
- **Refuter:** partly reproduced. The counts hold. The finding first said the result was visible only in the table; Figure 10 shows it too.

#### C6. The local projection bands are called wide, but they are too narrow

- **Severity, area, confidence:** misleading; Swedish local projections, high
- **Location:** `report/sections/limitations.tex:11` ("have wide bands"), `model.tex:50` ("at the cost of wider bands"), `results.tex:22`; Table 7; Figure 11; `src/models/local_projections.py:35` and `:63`.
- **Evidence:** on average over 0 to 48 months the 90% band is narrower than the main FAVAR's for GDP (0.42 of its width), industrial production (0.48), the krona index (0.50) and house prices (0.63). It is about equal for CPIF and wider only for unemployment. With 56 regressors, 254 to 302 observations and no correction for that, the bands are also too narrow for their label. In samples simulated from the project's own main model they cover the true response 75 per cent of the time instead of 90, and 67 per cent at 48 months. With 5,000 months of data the same code gives 90. If the bands had the right width, the FAVAR would lie inside them at 84 per cent of the horizons for CPIF and 55 per cent for the krona index. The report says 14 per cent for each. Figure 11 goes the other way: the instrumented projection reaches about -6.6 per cent for GDP and -17 for industrial production with no band at all, although the stored 90% bands there run from -13.8 to +0.5 and from -33.8 to -0.4.
- **Why it matters:** the reader is told to discount the local projections for the wrong reason, and Table 7 counts horizons with these bands. The opposite signs at three years are point estimates and don't depend on this.
- **Fix (small):** correct both sentences and say how much the bands under-cover, and note the weak first stage under Figure 11. A correction in the code is optional; the usual degrees-of-freedom factor only gets the coverage to 80 per cent.
- **Touches results:** not if disclosed. A correction changes Table 7 and two figures and needs a decisions-log entry.
- **Refuter:** both parts reproduced. The sentences on width were downgraded from wrong, since "wider" holds as a statement about the method. The point about Figure 11 was not checked separately.

#### C7. The factor-count test promised for Sweden is missing, and so is the poor fit of the krona

- **Severity, area, confidence:** misleading; Swedish FAVAR, high
- **Location:** `report/sections/appendix_details.tex:5` ("The Bai-Ng criteria are reported but not used"); `report/generated/numbers.tex:50-51`; `reports/results/sweden_favar_meta.json`.
- **Evidence:** `\seBaiNg` and `\seBaiNgF` (both 8) are generated and never used; the PDF gives only the US value. In the main run the criteria pick 8, against K = 3. The stored R2 on the factors and the policy rate is 0.23 for KIX, 0.19 for SEK/EUR, 0.36 for GDP and 0.02 for house prices, and 11 of the 24 series are below 0.2. With five factors KIX goes to 0.86 and its response changes sign. The US figure prints R2 and shades panels below 0.2; the Swedish figure does neither.
- **Why it matters:** the krona is called the clearest difference from Working Paper 445, and the main model barely explains it. The reader can't see that.
- **Fix (small):** report the criteria and the R2 values. The numbers exist already.
- **Touches results:** no.
- **Refuter:** reproduced, downgraded from wrong to mild misleading. Low fit is not special to Sweden (9 of 20 US series are below 0.2), and 8 is a true minimum for one of the three criteria, not only the cap.

#### C8. README and both cards claim more for Sweden than the report does

- **Severity, area, confidence:** misleading; Swedish result, high
- **Location:** `README.md:15`, `docs/portfolio_card.html:12`, portfolio site `index.html:484`: no stable specification has significant effects on "output, prices or the krona".
- **Evidence:** in `reports/results/sweden_favar_irf.csv` the stable run without a foreign block (`closed`, root 0.982) has a 90% band below zero for home-market producer prices in months 29 to 48 and for services production in months 21 to 39. `results.tex:20` says so itself. Commit 86c6422 narrowed the abstract, introduction and conclusion to GDP, consumer prices and the krona, but README and the cards were missed. The services result disappears with seven other bootstrap seeds; the producer price result holds in all eight.
- **Why it matters:** the card links to a report that contradicts it.
- **Fix (small):** use "GDP, industrial production, CPIF or the krona" and name the seven runs (see C1).
- **Touches results:** no.
- **Refuter:** reproduced, downgraded from wrong to the low end of misleading.

#### C9. The abstract turns one weak instrument into a general statement

- **Severity, area, confidence:** misleading; proxy FAVAR, high
- **Location:** `report/sections/abstract.tex:3` ("High-frequency surprises around Riksbank announcements provide a weak instrument when summed by month"); `reports/results/sweden_favar_meta.json:72-73`.
- **Evidence:** the result covers one pair, the 2-year swap surprise against the 2-year yield (F 5.29, robust 4.94). Working Paper 445, which also sums by month, reports F = 27.8 for its target factor against the policy rate and 7.5 for its path factor (p. 17). The report cites the paper but not these values, and does not say that 5.3 is the non-robust statistic.
- **Why it matters:** the paper the report compares itself with contradicts the sentence as written.
- **Fix (small):** name the maturity and the indicator in the abstract, as the introduction already does, and mention the paper's values. Do not switch instruments because of this.
- **Touches results:** no.
- **Refuter:** partly reproduced. The numbers and the main point hold. The two sets of F values are not computed the same way, and the report's pair resembles the path factor, which is also below 10. A side claim about timing was cut to a detail.

#### D6. The speech score does no better than "the next change has the same sign as the last one"

- **Severity, area, confidence:** misleading; speech factor, high
- **Location:** `report/sections/appendix_details.tex:19`, `design.tex:15`, `discussion.tex:7`; `src/text/validity.py:65`.
- **Evidence:** the report controls for the decision in month t so that a score that only follows the rate cycle would add nothing. That control is a hold in 78 to 82 per cent of the months. On the project's own sample and with its own functions:

  | | AUC, speech score | AUC, sign of last change | p of the score, project's logit | p, sign of last change added |
  |---|---|---|---|---|
  | Riksbank | 0.733 | 0.817 | 0.020 | 0.083 |
  | ECB | 0.855 | 0.845 | 0.0015 | 0.177 |
  | Fed | 0.619 | 0.858 | 0.180 | 0.691 |

  In 45 of 55, 48 of 58 and 67 of 78 of those months, the next change had the same sign as the last one. Scores made of nothing but the last change plus noise pass the project's logit at 5 per cent in 44 of 45 draws (Riksbank) and 39 of 39 (ECB).
- **Why it matters:** a central bank economist will ask this first. The sentences about "this month's decision" are literally true, but much of the ECB result, and part of the Riksbank's, is already in the last rate change.
- **Fix (small):** correct the reason given in the appendix and show the rate-only benchmark next to the AUCs, marked as added afterwards.
- **Touches results:** no existing number changes. The new row needs a decisions-log entry.
- **Refuter:** reproduced. The Riksbank case is borderline (p between 0.035 and 0.083 depending on the standard errors), and at the ECB the two AUCs are about equal.

#### D7. The speech headline says more than the AUC shows, above all for the Fed

- **Severity, area, confidence:** misleading; speech factor, high
- **Location:** `README.md:12`, `docs/portfolio_card.html:9`, `report/sections/discussion.tex:7` ("above 0.6 at all three banks"), `src/text/validity.py`.
- **Evidence:** the AUC uses only the months directly followed by a change: 55 of 227 (Riksbank), 58 of 328 (ECB) and 78 of 356 (Fed). No interval is given anywhere. Block bootstrap intervals (24-month blocks, 95 per cent) are 0.60 to 0.85, 0.72 to 0.96 and 0.44 to 0.78, so the Fed can't be told apart from 0.5. README says "next policy rate change". Taken literally, with every month that has speeches and the next change whenever it comes, my own recomputation gives 0.62, 0.73 and, for the Fed, 0.38, which is worse than chance. The live portfolio card does say that the Fed gain is not significant; README and the card in the repository do not.
- **Why it matters:** this is the lead claim of the project, and a lay reader takes 0.86 as the odds of calling the next meeting.
- **Fix (small):** say what is measured (in months just before a change, the score separates hikes from cuts), add the intervals, and say that the Fed value can't be told apart from chance.
- **Touches results:** no. The intervals add numbers and change none.
- **Refuter:** reproduced. The literal reading was found by the refuter and the original auditor separately, and I recomputed it.

#### D8. More than a quarter of the "ECB speeches" are press statements, interviews and hearings

- **Severity, area, confidence:** misleading; speech corpus, high
- **Location:** `report/sections/data.tex:21`, `limitations.tex:5`, `README.md:3`.
- **Evidence:** of the 2,887 ECB items, 281 come from press conferences, 295 are interviews, 207 are parliamentary hearings and 26 are articles, together 28 per cent. For the Fed, 267 of 2,626 (10 per cent) are testimony. 71 per cent of the ECB months contain the official policy statement of a decision day. On speeches alone the AUC falls from 0.855 to 0.785 for the ECB and from 0.619 to 0.564 for the Fed. Most of the ECB drop comes from having fewer texts per month; the Fed drop does not.
- **Why it matters:** a decision-day statement is not a speech, and "above 0.6 at all three banks" fails for Fed speeches alone. The BIS files these items as speeches, which explains the label, but the report never says so.
- **Fix (small):** give the counts in the data section and one sentence in the limitations.
- **Touches results:** no.
- **Refuter:** reproduced. The first count was 687 (24 per cent) from titles; the refuter's 809 from descriptions is used here.

#### D9. The speech results rest on 5,956 speeches, the report counts 6,017

- **Severity, area, confidence:** misleading; speech factor, high
- **Location:** `report/sections/data.tex:21`; Tables 10 to 16; `reports/results/text_policy_validity.json`, `text_market_validity.json`, `text_favar_irf.csv`; `src/text/validity.py:87`.
- **Evidence:** the tests, the speech FAVAR and the speech forecasts were last run on 19 December (28ea805). The next day 61 speeches from September to December were added to the scores (7a17eb2), and nothing that uses them was rerun. The old scores reproduce the stored results exactly. Today's scores give 330, 358 and 915 months instead of 328, 356 and 911, a Fed AUC of 0.625 instead of 0.619, and 10.77 instead of 11.04 for the speech model's one-month forecast of US industrial production at 2026-10. No p-value crosses 1, 5 or 10 per cent. The next rerun has a trap of its own: the test only drops the last month in the data, so in the middle of a month it can record a hold before that month's decision.
- **Why it matters:** a reader takes 6,017 speeches as the basis of the speech tables. The gap will grow, because speeches come in daily and the tests are only run by hand.
- **Fix (small):** state the corpus date and number under the speech tables, and drop the current calendar month in `policy_monthly`.
- **Touches results:** no if it is only stated. A rerun moves the numbers above and needs a line in the results log.
- **Refuter:** reproduced, at the low end. README does date its headline numbers (19 December).

#### E3. The limitations section leaves out the weaknesses that bear most on the two main results

- **Severity, area, confidence:** misleading; report, high
- **Location:** `report/sections/limitations.tex:3-15`.
- **Evidence:** the section is candid about final-vintage data, the BIS selection, labels made by Claude, the rule added after the first run and the weak proxy. It says nothing about the pandemic's weight in the forecasts (A3), what the other two tests say about the Swedish claim (A4), how poorly the main model fits the krona (C7), the uncertainty of the AUCs (D7), the gap filling that sets the size of the Swedish responses (C2), or the methods that disagree with the main Swedish result (C5, C1).
- **Why it matters:** it reads as complete. A careful reader who finds one of these alone will trust the rest less.
- **Fix (small to medium):** one paragraph on how fragile the Swedish result is and one on the forecast evaluation.
- **Touches results:** no.
- **Refuter:** partly reproduced. Two items on the first list were dropped because the report does disclose them (explosive draws in Table 4, the choice of the US first step in section 7).

#### E4. The US model used to test speeches shows output rising after a tightening

- **Severity, area, confidence:** misleading; speech FAVAR, high
- **Location:** `report/sections/results.tex:48` ("The US response paths almost coincide"); Figure 17; `reports/results/text_favar_irf.csv` (`us_no_text`).
- **Evidence:** in the model for 1997 to 2026, a 25 basis point tightening raises industrial production (+0.75 per cent at 12 months, 90% band 0.10 to 1.33, above zero in months 1 to 15) and lowers unemployment (-0.24 points at 13 months, below zero in months 0 and 2 to 20). The version with speeches looks the same. The figure shows it, no sentence says it, and section 8.2 reports the opposite signs for 1959 to 2026.
- **Why it matters:** "speeches leave the US shock unchanged" (correlation 0.99) is a finding about a shock that doesn't look like a tightening.
- **Fix (small):** one sentence in the results and one in the limitations.
- **Touches results:** no.
- **Refuter:** reproduced, at the low end: the funds rate and the money stock do behave as in a tightening.

#### F2. The README's forecast step does nothing, and doesn't say so

- **Severity, area, confidence:** misleading; reproducibility, high
- **Location:** `README.md:48`; `report/sections/appendix.tex:33`; `src/eval/run_forecasts.py:282`.
- **Evidence:** both forecast commands finish in about seven seconds together, print nothing and change none of the 488 origin files. The files are committed, and the script skips any that exist. `evaluate` then returns identical tables. With one file deleted per country, the US origin comes back exactly (144 of 144 rows). The Swedish one matches in 64 of 168 rows, most likely because Statistics Sweden has revised its data.
- **Why it matters:** someone who follows the steps gets identical tables and will think the preregistered backtest was rerun, when only its evaluation was. The Swedish differences stay hidden.
- **Fix (small):** print how many origins were skipped, and say in README and the appendix that committed forecasts are reused, how to force a rerun, and that a full one takes hours.
- **Touches results:** no.
- **Refuter:** reproduced, at the low end: neither text claims that the backtest is rebuilt, and seven silent seconds are a hint.

#### G2. When the daily job fails or stops, somebody isn't told

- **Severity, area, confidence:** misleading; daily job and dashboard, high
- **Location:** `.github/workflows/daily.yml`; `.github/workflows/pages.yml:25`; `src/automation/daily.py:28-37` and `:88-106`; `src/report/site_data.py:146-149`; `site/index.html:81` and `:114`; `scripts/verify_deploy.sh:64`; `docs/SPEC.md:76` (promises the date of a failure).
- **Evidence:**

  | what goes wrong | GitHub Actions | dashboard |
  |---|---|---|
  | a step in the daily script (a source is down, a series is renamed) | green, even with all five steps failing | a notice names the step |
  | a test, LaTeX or the push, or no model passes the stability rule | red | nothing, the old "ok" stays |
  | the scheduled runs stop | nothing | nothing |

  The second case happened on 20 December: run 50611628747 failed at the push, the Pages run was skipped, and `status.json` kept saying ok from the day before. For the third, a status file from 1 July with every step ok raises no notice on the page, and `verify_deploy.sh`, which you run by hand after a merge, says "All checks passed." with a last successful run in July. The leaderboard's "Last updated" is no help: it is the newest `written_at` in the ledger, so it moves with an unchanged table.
- **Why it matters:** a green run and a missing notice both look like a successful update. The first case can hide a source that has been broken for weeks from anyone who only looks at Actions.
- **Fix (small):** let the page compare the date of the last update with today and say when it is more than two days old. Commit first, then end the job with an error if any step failed, and let Pages deploy after failed runs too; it deploys `main`, so nothing half-built goes out. Take the leaderboard's date from the evaluation.
- **Touches results:** no.
- **Refuter:** reproduced by two checkers who ran the workflow's own steps in private copies. One of them rated the green runs alone as unclear, because the page does name the step. Whether GitHub e-mails you about red runs depends on your settings and was not checked.

#### H1. README, the dashboard and the cards don't say that Claude wrote the code

- **Severity, area, confidence:** misleading; authorship, high
- **Location:** `README.md`, `site/index.html`, `docs/portfolio_card.html`, portfolio site `index.html:480-491`; disclosed in the report on p. 39 (after the references), p. 35 and p. 55.
- **Evidence:** GitHub's contributor list shows claude with 125 commits and EmilDavidzzon with 9, all merges. README names Claude only as the maker of the labels. On the same portfolio page the GigoMe card says that Claude Code wrote the code under your direction (`index.html:497`). The report's p. 39 speaks of a "first draft", while the description of PR 8 says the other sections are still Claude's prose. Your own 13 paragraphs were committed by Claude, so the commit list understates your part.
- **Why it matters:** a recruiter sees the contributor list within seconds and will wonder why nothing else mentions it. The other card shows you're willing to say it.
- **Fix (small):** one paragraph in README and one sentence on the card on what you decided and wrote and what Claude did.
- **Touches results:** no.
- **Refuter:** partly reproduced. The omission holds; the report discloses it in more places than first claimed.

#### H2. README gives "13 of 14" without saying that the method was picked for that fit

- **Severity, area, confidence:** misleading; US replication, high
- **Location:** `README.md:13` ("reproduces the published results"); `report/sections/introduction.tex:11`, `discussion.tex:13`; `docs/SPEC.md:131`.
- **Evidence:** `docs/SPEC.md:131` says plain K was kept because it matches the published table, which "reverses the second review's instruction not to choose the first step by fit". The other two readings of the paper give 11 and 10 of 14 (`reports/results/us_bbe_meta.json`). The responses also differ in size: industrial production falls to -0.69 against about -0.48 in the paper, and the CPI to -0.90 against about -0.64 (`replication.tex:11`). The live portfolio card says "the literal reading gives 11 of 14", and sections 4.2, 7.2 and 7.3 of the report are open about all of it. README, the introduction and the conclusion are not.
- **Why it matters:** the match is partly built in. A specialist will ask how the first step was chosen, and README's own Swedish bullet does admit a selection that wasn't blind.
- **Fix (small):** copy the portfolio card's sentence into README. While you're there, correct one line of the log: git shows plain K was coded first (7883613), then K + M (1759647), then plain K again (5586013), so "the K + M reading was tried first" is wrong.
- **Touches results:** no.
- **Refuter:** partly reproduced. Numbers and the README omission hold; the first version of the finding understated how openly the report itself discloses the choice.

#### H3. README lists the FAVAR's forecast wins and skips its losses

- **Severity, area, confidence:** misleading; forecast headline, high
- **Location:** `README.md:14`; `reports/results/tab_fc_rmse_sweden.csv`, `tab_fc_rmse_us.csv`, `tab_fc_tests_us.csv`.
- **Evidence:** the bullet says the Swedish FAVAR beats the autoregression for inflation and unemployment at every horizon. It doesn't say that the same model is worse for industrial production at 3, 6 and 12 months (1.05, 1.01, 1.16; not significant), or that the US FAVAR is significantly worse for industrial production at 12 months (1.19, Diebold-Mariano p 0.007, and the only model the confidence set drops there). No sentence in the report mentions the US loss either. The bullet names no test, although "most differences are not significant" and the eight Swedish wins refer to different ones.
- **Why it matters:** the comparison was preregistered so that it would be reported whole.
- **Fix (small):** name the test and add one sentence on industrial production.
- **Touches results:** no.
- **Refuter:** reproduced, mild. README also leaves out a FAVAR win (US unemployment).

#### H4. The dashboard's speech section hides how noisy single months and single speeches are

- **Severity, area, confidence:** misleading; dashboard, high
- **Location:** `site/index.html:93`, `:106`, `:154` (chart) and `:160` (table); `src/report/site_data.py:103`; `src/text/score.py:88`.
- **Evidence:** the chart's axis is set by the six-month mean, so 24 monthly dots fall outside it and are never visible (7 Riksbank, 7 ECB, 10 Fed), among them all seven Riksbank months at 1 or -1. The note says "Dots: months with speeches", and Figure 2 in the report shows every dot. In the "Latest speeches" table 9 of the 25 rows show 1 or -1, five of them on a single dictionary match. A speech on AI and cryptography gets 1 on one match, above "The economic mixdown" with 0.857 on 13 against 1. Eight rows show 0, and six of those had no match at all, which looks the same as a balanced speech.
- **Why it matters:** the chart drops the evidence of noise, and the table shows noise as a strong signal. A visitor who opens one of those speeches will stop trusting the measure.
- **Fix (small):** use a fixed axis from -1 to 1, show "no match" instead of 0, and add a column with the number of matches.
- **Touches results:** no, display only.
- **Refuter:** both parts reproduced, by two checkers.

#### H5. README says the dashboard isn't live yet

- **Severity, area, confidence:** misleading; README, high
- **Location:** `README.md:6` ("live once GitHub Pages is switched on for this repository"); the repository's About box.
- **Evidence:** the GitHub API reports `has_pages: true`, and all 11 deployments since 19 December succeeded. Description, homepage and topics are empty.
- **Why it matters:** these are the first things a visitor to the repository sees.
- **Fix (small):** delete the half-sentence and fill in the description and the link.
- **Touches results:** no.
- **Refuter:** reproduced, downgraded from wrong: the sentence is conditional, so it is out of date, not false.

### Unclear (17)

#### A11. The US speech comparison pits two models that both lose to the autoregression

- **Severity, area, confidence:** unclear; forecasts, high
- **Location:** `report/sections/results.tex:60` ("0.834 to 1.021"); `reports/results/tab_fc_rmse_us_2005.csv`; `reports/results/forecasts/us/2020-05.csv:168`.
- **Evidence:** FAVAR_97 and FAVAR_TEXT_97 have a higher RMSE than the autoregression in 11 of 12 cells. For unemployment at 3, 6 and 12 months the ratios are 1.42, 1.97 and 3.60 without speeches and 1.44, 2.02 and 3.66 with them. At origin 2020-05 the baseline forecasts a change in the unemployment rate of +131.3 points over 12 months (outcome -8.7), and that one forecast is 96.7 per cent of its squared error in the cell. The VAR's largest root at that origin is 1.045, so this is the model exploding and not a coding error. The 0.834 for inflation at 12 months moves a model from 1.24 to 1.03 times the autoregression's error. Table 19 shows all this, but no sentence refers to it.
- **Why it matters:** "speeches add nothing" is tested on a weak baseline in the US, and the reader isn't told. The null itself holds: without 2020-05 the smallest Clark-West p is 0.105.
- **Fix (small):** cite Table 19 next to the ratios and mention the 2020-05 forecast. Do not trim or cap forecasts.
- **Touches results:** no.
- **Refuter:** partly reproduced, downgraded from misleading because the tables do show the comparison with the autoregression.

#### A12. What each forecast could know is described more simply than it is

- **Severity, area, confidence:** unclear; both backtests, high
- **Location:** `report/sections/appendix_details.tex:29` ("to mimic publication delays"), `data.tex:5`; `config/series_sweden.yaml`; `src/eval/run_forecasts.py:146`.
- **Evidence, Sweden:** series are lagged by whether they react slowly to policy, not by when they come out. Industrial orders for month t are released together with industrial production for the same month, which is the one-month outcome, and M1, M2 and M3 come after CPIF and unemployment. Seven such series are in the panel. The report also doesn't say that one month ahead in Sweden means the origin month itself, with that month's yields and surveys known to the FAVAR but not to the autoregression.
- **Evidence, US:** the St. Louis Fed's notes say that the vintages for 1999-08 to 2014-12 were built later from archived data. Up to 17 series are dropped from 263 of the 323 vintages because the current appendix gives them no group, which only a code comment says.
- **Why it matters:** a reader assumes a real-time information set. This was preregistered, and lagging the seven Swedish series one month more moves the FAVAR ratios by at most 0.02, so it is a matter of description.
- **Fix (small):** change the wording and add two sentences to the appendix.
- **Touches results:** no.
- **Refuter:** not checked separately (unclear).

#### B4. What differs from the paper, and what "14 comparable series" and "12 of 15 panels" count, takes some digging

- **Severity, area, confidence:** unclear; US replication, high
- **Location:** `report/sections/replication.tex:7`, `:11`, `:15` and `:17`; `report/generated/tab_us_r2.tex`; `src/report/generate.py:103`; `src/models/check_first_step.py`.
- **Evidence:**
  - *Timing.* The report gives the depth of the industrial production trough (-0.69 against -0.48 standard deviations) but not that it comes eight months later (month 20 against 12). Hourly earnings lie outside the paper's band in 24 of 49 months. Neither is mentioned.
  - *14 or 15.* The table marks 15 rows as comparable and the text counts 14. The funds rate, whose R2 is 1 by construction, is left out of the count in the code and nowhere explained.
  - *The cut-off.* Two of the 13 pass narrowly (gaps of 0.094 and 0.093). At a cut-off of 0.09 plain K and the literal reading tie at 11 of 14. The average gap, 0.033 against 0.082, is the better argument for plain K, and the report doesn't give it.
  - *12 of 15 panels* means that plain K lies closer to the paper than the literal reading does. It doesn't mean that 12 panels match. The report words this correctly, but the number can't be recomputed from the repository, because the script needs the article's PDF.
- **Why it matters:** these are the numbers a specialist checks first. All of them are right.
- **Fix (small):** a table note on the funds rate, the average gap next to the counts, and one sentence on timing. The free working paper (FEDS 2004-03) has the same figure as vector graphics, so the script could use that.
- **Touches results:** no.
- **Refuter:** not checked separately (unclear). An independent rebuild from raw data gives the same 13, 11, 10 and 12.

#### C10. Details in the Swedish results paragraph

- **Severity, area, confidence:** unclear; Swedish FAVAR, high
- **Location:** `report/sections/results.tex:20`; Tables 4, 5 and 6; `abstract.tex:3`; `reports/results/sweden_favar_irf.csv`.
- **Evidence:**
  - *Seven stable runs are six models.* The AIC picks 4 lags, so "4 lags" and "lags by AIC" are identical in all 1,225 cells. "Economic sentiment in six" is five of six models.
  - *Unemployment on impact.* It is one of the few significant responses, but it is a slow series, meaning that it should hardly react within the month. In the two-step method the impact is just its loading on the policy rate. It falls in six runs and rises in the sample from 2005 (+0.195, above its own 90% band), which only the decisions log mentions.
  - *Interest rates* do not respond significantly in all seven runs: the 5-year mortgage rate does so at no horizon in the sample from 2005.
  - *"A later trough in CPIF"* is month 48, the last horizon, where the response is still falling (-0.286, -0.293, -0.299). There is no trough.
  - *Signs*, as published (see C2 for why they may not hold). CPIF varies throughout. GDP is negative in all seven runs from month 14 to 29, and the krona index points the same way in all seven from month 22. The +1.22 for GDP at four years comes from the run with a root of 0.9957, in which 56 per cent of the bootstrap draws explode.
- **Why it matters:** the robustness count looks larger than it is, and a path that is cut off is read as a turning point. No conclusion changes.
- **Fix (small):** small changes of wording, in your own words.
- **Touches results:** no.
- **Refuter:** the first two points were partly reproduced and downgraded from misleading. A stronger version, that the GDP sign change rests on the 2005 run alone, was refuted. The others were not checked separately.

#### C11. Tables 1 and 26 still describe the first run, not the main run

- **Severity, area, confidence:** unclear; Swedish FAVAR, high
- **Location:** `report/sections/data.tex:11`; Table 1 (`report/generated/tab_policy_rule.tex`); Table 26 (`report/generated/app_series_sweden.tex:64` and `:68`).
- **Evidence:** the indicator rule asks for a change in at least 80 per cent of the months from 2015-02 to 2022-04. The policy rate changes in 11 of those 87 months (six decisions, seen in monthly averages), or 12.6 per cent. Table 1 tests only the bill and the yields, under a caption that says the first candidate that passes is the indicator. Table 26 marks the policy rate as part of the panel and the 2-year yield as the indicator; in the main run it is the other way round.
- **Why it matters:** the stability rule replaced one rule with another, and a reader of Table 1 won't notice that the winner fails the first. Anyone who rebuilds the main panel from Table 26 gets the wrong one. The consequence, that the shocks come from other years, is stated in the background and the limitations.
- **Fix (small):** add the policy rate to Table 1 and one sentence to the caption of Table 26.
- **Touches results:** no.
- **Refuter:** not checked separately (unclear); I recomputed the first and confirmed the second.

#### D10. Three things about the speech score that the report doesn't say

- **Severity, area, confidence:** unclear; speech factor, high
- **Location:** `report/sections/data.tex:23`, `appendix_details.tex:29`; `src/text/score.py:79-88`; `config/text_dictionary.yaml:15-16` and `:71-96`; `src/eval/run_forecasts.py:93`.
- **Evidence:**
  - *No match.* 1,235 of the 6,010 speeches in the monthly means (20.5 per cent) have no dictionary match. The formula in the report is undefined for them, and the code counts them as 0. Another 1,157 score exactly 1 or -1, half of them on a single match. Leaving out the no-match speeches gives AUCs of 0.735, 0.842 and 0.627 instead of 0.733, 0.855 and 0.619.
  - *Publication lag.* 14 per cent of the speeches appear at the BIS in a later month than they were given. At 24 of 165 Swedish and 17 of 263 US origins the factor could not have been built from the BIS at month end. With published speeches only, the RMSE ratios move by at most 0.0015.
  - *Double counting.* "Rate cuts", "rate hikes" and "rate increases" also match their singular, which adds 1,057 matches, and "withdraw stimulus" always cancels itself. Counting each phrase once gives a score that correlates 0.999 with the committed one.
- **Why it matters:** the formula can't be applied to a fifth of the corpus. None of the three changes a conclusion, and the lag can only have helped the speech model, which still gains nothing.
- **Fix (small):** three sentences in the data section.
- **Touches results:** no. Only a change of the counting code would, and that would need a decisions-log entry.
- **Refuter:** the first two were partly reproduced and downgraded from misleading: zero is a reasonable value (all 50 such speeches in the labelled sample were labelled neutral), and the null result stands. The third was not checked separately.

#### E5. The report's dates don't date the results, and its typed numbers will drift from its tables

- **Severity, area, confidence:** unclear; report, high
- **Location:** `report/main.tex:24` (`\today`); `src/report/generate.py:506`; `report/sections/results.tex:3`, `:20`, `:22` and `:48`; `replication.tex:7`; `src/automation/daily.py:65-79`.
- **Evidence:** the title date and "numbers were last generated on" both show the day of the last build. The models were last estimated on 19 December. The results section holds 23 typed decimals. All are right today, but 11 of them quote runs that the daily job repeats when a new FRED-MD vintage or CPIF month arrives. With Swedish results re-estimated on data from 22 December, the PDF's text says -0.58 and +1.22 where Table 5 says -0.57 and +1.24, and +1.14 where Table 7 says +1.12. All tests pass. Of the 94 generated macros, 29 only change when somebody reruns a script by hand (the speech tests, the forecast comparison), and nothing says from when they are. "The November 2026 vintage" is typed too (`data.tex:5`, `replication.tex:7`). The build also commits a new 4 MB PDF every day because of the date.
- **Why it matters:** the first re-estimation, probably within weeks, will put a report online whose text and tables disagree in the second decimal.
- **Fix (medium):** decide whether the report is frozen. If it is, let the daily job update only the scores, the ledger and the dashboard. If it isn't, use macros for these numbers or add a test that compares them. In both cases print the date of the last estimation.
- **Touches results:** no.
- **Refuter:** reproduced, downgraded from misleading because nothing printed is wrong today and the results log does date the files.

#### F3. The code behind every forecast claim has no tests

- **Severity, area, confidence:** unclear; tests, high
- **Location:** `src/eval/run_forecasts.py`, `evaluate.py`, `live.py`, `src/automation/daily.py`; `tests/`; `.github/workflows/tests.yml`.
- **Evidence:** in a scratch copy, four bugs were put in at once: a look-ahead in the Swedish predictors, the Swedish outcome window moved by a month, US growth not annualised, and the RMSE ratio inverted. All 143 tests still passed. The tests cover 42 per cent of the statements, 0 per cent of `evaluate.py`, `daily.py` and `generate.py`, and 18 per cent of `run_forecasts.py`. No test or workflow compares `config/preregistration.yaml` with its recorded sha256 either; by hand it matches.
- **Why it matters:** the data alignment is what the forecast claims rest on, and a green badge says nothing about it.
- **Fix (medium):** a small made-up panel and three checks: `at(t)` holds nothing published after t, `truth()` equals a value worked out by hand, and `evaluate` returns known ratios. Plus one test of the hash.
- **Touches results:** no.
- **Refuter:** not checked separately (unclear); two auditors found the gap independently, and I confirmed that no test names these functions.

#### F4. The README steps stop at the speech step, and three sets of printed results have no documented command

- **Severity, area, confidence:** unclear; reproducibility, high
- **Location:** `README.md:36-50`; `report/sections/appendix.tex:24-37`; `src/text/run_text.py:125`; `src/fetch/ecb.py`.
- **Evidence:** in a clean environment built with the two install commands, the block ends at `src.text.run_text` with `No module named 'torch'`. The tone of every speech is already cached, but FinBERT is loaded first. `README.md:33` says that FinBERT needs more, but not the command, and `--no-finbert` is documented nowhere. In my own rebuild one ECB request timed out and two later steps failed with it; the fetchers retry server errors but not timeouts. `run_us_extension`, `run_gibbs` and `run_subsample` produce printed tables and figures and are named in no document. The appendix lists `rerender` after `generate`, so redrawn figures don't reach the PDF, and its country option is printed with a long dash instead of two hyphens, which fails when copied. With default threads on a busy 4-core machine `run_sweden_favar` had not finished after 44 minutes; with one thread it takes under 2.
- **Why it matters:** the first person who tries will get stuck.
- **Fix (small):** add the torch line or `--no-finbert`, retry on timeouts, list the three scripts, swap the order, and mention `OMP_NUM_THREADS=1`.
- **Touches results:** no.
- **Refuter:** not checked separately (unclear); I ran into the timeout and the slow run myself and confirmed the missing scripts.

#### F5. The exact Swedish numbers can no longer be rebuilt

- **Severity, area, confidence:** unclear; reproducibility, high
- **Location:** `README.md` ("How to reproduce"); `report/sections/appendix.tex:37`; `reports/results/sweden_panel_freeze.json`; `src/panel/run_sweden_panel.py:202-207`; `src/fetch/fred_md.py:320`.
- **Evidence:** the panel fetched on 22 December no longer has the hashes in the freeze file (`sweden_levels.csv` 5b11f75e, now 8dc4ac3b). Statistics Sweden and Eurostat changed six tables between 21 and 22 December alone. The frozen panel isn't in the repository, its history or the Actions cache, so nobody can check those hashes. `run_sweden_panel` also overwrites the freeze file every time it runs. The US steps always read the newest FRED-MD file; `load_vintage` exists, but no command offers it. The damage so far is small for the FAVAR (largest root 0.9808 to 0.9809, no change of significance in 1,225 bands) and larger for single forecasts (LightGBM moves by up to 4.35 points at origin 2026-09).
- **Why it matters:** the hashes are offered as proof, and that proof can't be used. The appendix does say that revisions "will change some numbers".
- **Fix (small):** say in README what reproduces exactly and what only approximately, write the freeze record once under a dated name, and add a `--vintage` option. If you still have the frozen panel and the providers' terms allow it, archive it.
- **Touches results:** no.
- **Refuter:** not checked separately (unclear).

#### G3. Three rare events would put bad rows into the ledger

- **Severity, area, confidence:** unclear; live ledger, high on the mechanisms, low on how likely they are
- **Location:** `src/eval/live.py:46-57`, `:69-75`, `:84-86` and `:119`.
- **Evidence:** all three were simulated with the project's own code.
  - *A source steps back a month.* With October missing from Statistics Sweden's answer, the ledger wrote rows for the October origin on 22 December, after the October figure was out. The same happens for the US when the newest vintage is missing.
  - *An empty forecast.* It is meant to be skipped when scores are made, but pandas reads the blank as NaN, so the test for an empty string never holds and the row gets a NaN score.
  - *A crash between the two writes.* If the csv is written and the hash file isn't, the append-only test passes that day (167 rows, 164 hashes) and fails after the next monthly append, and then nothing is committed until somebody repairs it.
- **Why it matters:** rows in an append-only file can't be taken back.
- **Fix (small):** accept only origins later than the last one in the ledger, use `pd.isna`, and let the test require as many hashes as rows.
- **Touches results:** no.
- **Refuter:** not checked separately (unclear).

#### G4. Two kinds of change at the sources go through without an error

- **Severity, area, confidence:** unclear; daily job, high
- **Location:** `src/text/bis_listing.py:88`; `src/eval/run_forecasts.py:148-149` and `:164-165`; `src/panel/us_panel.py:68`; `src/automation/daily.py:73-77`.
- **Evidence:** with one CSS class renamed on the BIS listing pages, the text step reports success, finds 4 new speeches instead of 61 and drops 57 that had been scored; the ECB's December score moves from -0.09 to +0.33. With housing starts or the producer price index missing from a FRED-MD file, or the S&P 500 column renamed, the ledger's BVAR runs on ten series instead of eleven and says nothing. The US replication, on the other hand, stops with an unclear message when a column is renamed, and the Swedish models wait behind it. FRED-MD changed its columns in 8 of the 143 vintages since 2015, last in December 2021. A changed address or page layout at FRED-MD does raise an error.
- **Why it matters:** the frozen models would no longer be frozen, and speeches would vanish from the dashboard under a green tick.
- **Fix (small):** stop when a BVAR series is missing or when the number of scored speeches falls, name the unmatched column, and let Sweden run when the US model fails.
- **Touches results:** no.
- **Refuter:** not checked separately (unclear).

#### G5. One timeout is enough to stop three of the five daily steps

- **Severity, area, confidence:** unclear; daily job, high
- **Location:** `src/automation/daily.py:5` ("each isolated so that one failure keeps the last good data of the others") and `:40-44`; `src/fetch/*.py`; `.github/workflows/daily.yml:39-41`.
- **Evidence:** the fetch step sends about 114 requests a day. Eight of the nine fetchers give up at the first timeout; only `fred_api.py` tries again. With one dropped FRED-MD or Statistics Sweden request, the run ends "ok text, report; failed fetch, ledger, monthly". The ledger and monthly steps fail because the workflow keeps only the speech files between runs, so the Swedish file that they need was never written. An ECB timeout stops only the fetch step, and the monthly one if new data came that day. My own fetch for this audit hit such a timeout today.
- **Why it matters:** no published number is touched, the dashboard names the steps, and the next run repairs it. But on a day when an origin is due, a single hiccup delays the ledger row, and a late row is exactly the problem in A1.
- **Fix (small):** one shared request helper with a few retries on timeouts, and a fetch step for each source.
- **Touches results:** no.
- **Refuter:** reproduced, downgraded from misleading because nothing published is affected.

#### G6. If a monthly update fails halfway, new US and old Swedish results go out under today's date

- **Severity, area, confidence:** unclear; daily job, high
- **Location:** `src/automation/daily.py:62-80`; `src/report/site_data.py:144-147`; `src/models/run_sweden_favar.py:108-109`; `site/index.html:114`; `docs/SPEC.md:76`.
- **Evidence:** the models write their files one after another. In a simulation with a new FRED-MD month and the Riksbank's event file unreachable, the US responses were new, the Swedish ones were the old ones, and the page said "The page shows the last good data" above "Data last updated 2026-12-22". The run ended green.
- **Why it matters:** the date for Sweden would be false. The numbers would hardly show it: in 54 of 58 vintage changes since 2022, the US responses move by at most 1 per cent of the width of their bands.
- **Fix (small to medium):** write the monthly results to a temporary folder and copy them over when every model has finished, or give each country its own date.
- **Touches results:** no.
- **Refuter:** reproduced, downgraded from misleading. It can only happen on about 24 days a year, hasn't happened yet, and the next successful run repairs it.

#### H6. The build log and the working documents are written for you, and everybody reads them

- **Severity, area, confidence:** unclear; report and repository, high
- **Location:** report Appendix C, pp. 46 to 66 of 75; `report/sections/literature.tex:3`, `results.tex:3`; `docs/SPEC.md:3`, `docs/RUNBOOK.md:3`, `docs/PROGRESS.md:25` and `:46`, `docs/REWRITE_GUIDE.md`, `docs/LITERATURE.md:14`.
- **Evidence:** 21 of the report's 75 pages are the decisions log, which says "your instruction" 20 times. In the main text, p. 4 rests claims on a text read "in this or an earlier run", and p. 15 says "This section contains only tables and figures" just before paragraphs of interpretation. In `docs/`, SPEC opens with "Status: planned", RUNBOOK says "Emil is asleep and will not answer", PROGRESS has a task "doing" and another "not yet run in Actions", and REWRITE_GUIDE lists what each of your paragraphs should claim. LITERATURE.md:14 contradicts `docs/SPEC.md:299` on whether the two versions of Table 1 report the same measure.
- **Why it matters:** an outside reader wonders who "you" is, the project looks unfinished, and REWRITE_GUIDE invites doubt about who wrote the interpretation. The log itself is one of the best things about the project.
- **Fix (medium):** keep the full log in `docs/SPEC.md`, cite it by commit, and put a one or two page table of deviations and later choices in the report. Move the working files to an archive folder and correct the status lines.
- **Touches results:** no.
- **Refuter:** not checked separately (unclear); I confirmed the quotes.

#### H7. The charts and the leaderboard don't work on a phone

- **Severity, area, confidence:** unclear; dashboard, high
- **Location:** `site/index.html`, viewed at 375 px.
- **Evidence:** the hawkishness chart shrinks to 307 by 92 px with text of about 3.4 px. The leaderboard shows target, horizon and origins, and every model column is off screen with no hint that the table scrolls. At 768 px the LGBM and RF columns are hidden, so rows they win show no bold number.
- **Why it matters:** many people will open the link on a phone.
- **Fix (medium):** draw the charts at the actual width and give the tables a visible scroll hint.
- **Touches results:** no.
- **Refuter:** not checked separately (unclear).

#### H8. What the dashboard doesn't tell its visitors

- **Severity, area, confidence:** unclear; dashboard, high
- **Location:** `site/index.html:113-185`; `src/report/site_data.py:64` and `EVENTS` in the same file.
- **Evidence:**
  - *Stars.* A star marks membership of the 90% model confidence set, so it means "can't be ruled out". It sits on 168 of 180 cells, including the autoregression in all 24 rows and 34 cells with a ratio above 1. Economists read a star as "significant".
  - *Sweden.* The note under the Swedish chart gives roots and the stability rule, but not that the GDP, CPIF and krona responses are insignificant or that the rule came after the first run. README says both.
  - *Events.* The ECB and Fed charts carry two Riksbank events and none of their own.
  - *Failures.* If a data file doesn't load, the page shows empty boxes or "The evaluation has not been run yet".
- **Why it matters:** a visitor sees a falling GDP line and a table full of stars and takes both as findings.
- **Fix (small):** one sentence under the table and one under the chart, each bank's own events, and a "could not be loaded" message.
- **Touches results:** no.
- **Refuter:** the point on stars was partly reproduced and downgraded from misleading, because both marks are defined on the page. The others were not checked separately.

## Checked and fine

### A. Forecast evaluation

- The preregistration file is unchanged. Its sha256 (60f32459...) matches the recorded one, it has a single commit (e7ffea9, pushed 18 December 22:19 UTC), and the first forecast files came half an hour later.
- A second implementation written from scratch matches every RMSE, all 144 Swedish Diebold-Mariano and Clark-West p-values and all 60 rolling Giacomini-White p-values. In the US, 324 of 324 match once the outcomes are computed from the November vintage.
- The formulas are right: the sign and the adjustment term of Clark-West, the HLN factor, h-1 lags in the long-run variance, Giacomini-White on rolling windows only, Clark-West on the preregistered pairs only.
- Scrambling every observation after the origin month leaves all model inputs unchanged, at three Swedish origins and three US vintages. The leak in A2 sits in the origin month itself.
- Tuning uses only data up to the first origin of each 12-month cycle, and the folds leave a gap of h months. The stability rule plays no part in the forecasts.
- "None of the 24 speech tests is significant at 10 per cent" is right (lowest p 0.1105). It also holds with speeches entered only once the BIS had published them.
- "Every model retained in 18 of 24" matches the stored results, given the bootstrap that was used.
- The ledger is intact: 164 rows, 164 hashes, one commit. All 143 other rows were written before their outcomes.

### B. US replication

- The two-step model is computed correctly. A rebuild from raw FRED-MD with separate code gives every R2 within 0.0001 and every response within 0.16 per cent of its size.
- 13, 11 and 10 of 14 for the three first steps come out again. The count is not trivial (the funds rate alone gives 5 of 14, one factor 8, two factors 9), and the average gap favours plain K on every older vintage tried from 2002 to 2024.
- 12 of 15 panels comes out again, with the paper's curves read from the vector graphics of the free working paper instead of traced by hand.
- Sample (1959:03 to 2001:08), 120 series, 74 slow, 30 outliers and 50 gaps are as stated, and the data file has the recorded hash.
- Transformation codes and the slow/fast split agree with the paper's appendix for the 92 matched series.
- K = 3, 13 lags, the cleaning regression, the ordering, the 25 basis point shock and the conversion to the paper's units are right. The largest root is 0.975.
- The bootstrap re-estimates the factors, the cleaning regression, the VAR and the loadings in every draw and uses percentile bands, as the report says.
- The rule for comparable series is written down in `config/bbe_reference.yaml`. It came in with the first results, but before the choice of first step, and I found no sign of picking.
- The US extensions reproduce exactly, and the signs in `results.tex:29` hold.

### C. Sweden

- The headline count is right. In the seven stable runs, 0 of 1,715 cells (GDP, industrial production, CPIF, KIX and SEK/EUR over 49 horizons) have a 90% band that excludes zero, in the committed file and in my rebuild on fresh data. How it depends on the gap filling is in C2.
- The rebuild gives the same largest roots to within 0.0002 and no change of significance in the main run. The largest shift of any point estimate is 2.3 per cent of its band's width.
- The largest roots match a separate implementation: 0.981 for the main run, 1.016 for the first run, 0.996 from 2005, 1.18 from 2015.
- The euro area block is exogenous in the estimated VAR. The Swedish coefficients in its equations are exactly zero in every draw. The bootstrap is another matter, see C4.
- The stability rule is described as added afterwards, and as not blind, in the abstract, introduction, design, results, conclusion, limitations and README, and the git history agrees.
- The weak instrument (F 5.3) is flagged in five sections. No weak-instrument inference is used, but the proxy run is explosive and supports no claim.
- The Newey-West standard errors of the local projections match a separate implementation and statsmodels.
- The comparison with Working Paper 445 (3 of 7 items agree) is fair.

### D. Speech factor

- Rescoring the 6,017 speeches from a fresh BIS download gives the committed dictionary scores exactly, and the three AUCs, the class counts and the market correlations reproduce.
- No navigation or cookie text is left in the speeches, no speech is counted twice between the bulk files and the website, and no speech in another language gets a score that matters. Three re-released speeches do count twice.
- Speech dates: 25 of 5,988 descriptions disagree with the assigned month, mostly typing errors at the BIS that the 120-day rule handles.
- Announcements made during the speech month do not drive the policy test. Dated by announcement, the AUCs are 0.711, 0.852 and 0.612.
- The second label pass is not independent (same model, same excerpt), and the report says so: it measures consistency, not correctness. Kappa 0.98 and 99 of 100 are right, and the labels were committed before the first scores.
- The market test finds one significant correlation in 18 (ECB, monthly, 0.21), which survives a Bonferroni correction. The report calls the others close to zero, which is right.
- Tone is never presented as hawkishness.

### E. Report

- Every generated number traced agrees with its result file, and all 23 groups of hand-typed numbers that could be checked are right today except one (E2).
- All 47 cited keys exist, none is undefined, and page references agree with `report/citation_audit.md`. "Rule of thumb of 10" for the first-stage F has no citation.
- The build gives 75 pages, no LaTeX warnings and no undefined references, with three overfull boxes (28, 8 and 6 pt, nothing cut off).
- A fresh build differs from the committed PDF only in its date lines, and `site/report.pdf` is the same file as `report/report.pdf`. The PDF on the live site is the one the daily job committed on 22 December, and its text is identical to a fresh build of that commit.

### F. Reproducibility and code

- The two install commands work, versions are pinned, and all 143 tests pass in a clean clone.
- From fresh downloads these come out byte for byte: the US replication, the US extension, the speech scores and the monthly factors. `evaluate` returns every forecast table exactly from the committed forecasts.
- Of the 488 forecast origins, four were recomputed. The two US ones are identical. The two Swedish ones differ only as far as revised data explain, which can't be proved without the frozen panel.
- Seeds are fixed. Two runs on the same data give the same files, and GitHub's machine gave the same results as the original one. The one-step sampler is the exception: rerun here with the same seed, its medians for industrial production differ from the committed ones by up to 0.13.
- The full history (138 commits, 1,585 files, all pull request heads) holds no key, token or `.env`, no speech text beyond titles and one ten-word phrase in a label note, no licensed word list, and no PDF other than 24 versions of the report itself.

### G. Pipeline

- The daily job ran once while this audit was open (a1979d8, 22 December). All five steps passed, the site was deployed a minute later, and only dates, the download log and the rebuilt PDF changed. No result file and no ledger row did.
- I found no way for the daily code to change or delete a ledger row that is already written.
- Overlapping runs are handled: a second run waits for the first, and if `main` moves during a run the commit is rebased or the run is queued once more. Two runs that both add the same origin end with one set of rows.
- The failed run on 20 December had a harmless cause: pull request 5 was merged while it was running, and the push was rejected. `scripts/commit_daily.sh`, added afterwards, handles that case.
- Scoring works as intended on made-up later data: 29 rows scored, outcomes equal to a calculation by hand, nothing added by a second run.
- With the date set to January 2027, every step except the speech step works (G1).
- If the BIS is down, the text step fails openly and keeps the old scores.
- If the stability rule picked another main model, all later steps would run and the results log would get a dated line.
- The FRED key is masked in the five logs read and is passed only to the step that needs it.

### H. Public pages

- The dashboard's three data files are reproduced byte for byte from the committed results. All seven files of the live site are identical to `site/` on `main` (a1979d8, 22 December), and your live portfolio page is identical to its repository.
- All 37 response charts and the three speech charts draw without errors, and the live page loads without a failed request. There is no page overflow at 1280, 768, 375 or 320 px, and heading order, labels and keyboard focus are fine.
- About 100 links were tested. All 40 DOIs resolve, and every BIS link on the page and every link to the dashboard and the PDF works.
- The other shared numbers agree between README, dashboard, report and cards.

## Not checked

- **The full backtests.** 484 of the 488 forecast origins were not recomputed as published. That takes hours, and it is why the size of A2 is known for four models and not for the BVAR, the elastic net, the random forest, LightGBM or the confidence sets.
- **What the wrong speaker tags do to the speech FAVAR and the speech forecasts.** Only the three AUCs were recomputed without them (D1).
- **What the gap filling does elsewhere.** C2 covers the Swedish runs, the US extension with the one-year yield, and the two factor models in both backtests. The speech FAVAR, the Wu-Xia extension, the BVAR and the elastic net were not tried.
- **Whether the one-step chains have converged.** No formal test was run. Extra seeds agree on the policy rate, but across the checkers' versions of the sampler Swedish GDP at 24 months ranged from -0.28 to -0.94. The corrected numbers in B1 show the direction and rough size of the error and are not new results.
- **The coverage of the FAVAR bands.** Only the local projection bands were tested by simulation (C6).
- **The journal version of the replicated paper.** Comparisons with "the paper" use the free working paper (FEDS 2004-03).
- **Working Paper 445 and the other sources** beyond the pages the citation audit names, apart from a few that checkers opened.
- **FinBERT.** The model was not rerun. The tone scores come from the committed cache.
- **How the first 150 labels were shown to the labeller.** The batches were not kept.
- **The exact Swedish panel of 19 December.** It is gone (F5), so Swedish comparisons use data fetched on 22 December.
- **When the BIS has posted its first file of a year in the past**, and so how long G1 would last.
- **GitHub settings that need admin rights**, such as branch rules and e-mail notifications.
- **Safari, Firefox, real phones and screen readers.** Everything was viewed in Chromium at set widths.
- **Whether the providers' terms allow the frozen panel to be archived.**

## The first two minutes

**A professor** would like that page 1 states the null results and says the stability rule came after an explosive first run, that the forecasts are preregistered with a commit hash, and that section 7 gives all three readings of the paper's first step. They would then stop at five things: the speech AUC is compared only with chance (D6); README says 13 of 14 without saying the method was picked for that fit (H2); README's sentence on Sweden is contradicted by the results section (C8); forecasts of November US data are dated 19 December (A1); and the stars on the leaderboard don't mean significance (H8).

**A recruiter** would like the dashboard on a laptop, the short and honest card on your portfolio, and the green tests. They would then notice that GitHub's About box is empty and README says the dashboard isn't switched on (H5); that the contributor list shows Claude with 125 commits and nothing explains it (H1); that `docs/` says "Emil is asleep" (H6); that the charts can't be read on a phone (H7); and that the first paragraph of README uses "FAVAR" and "block-exogenous" without explaining either.

## Cosmetic

One group, none of it checked by a second person. All are small, and none touches results.

- **Report layout.** Text is cut off at the edge of Figure 3 and in the panel titles of Figure 5. 21 of 48 tables and figures are never referred to in the text, among them the main Swedish figure. In section 8.5 nine tables come before the only paragraph. Figures 10 and 11 give the local projection's band the FAVAR's colour. Figures 16 and 17 have raw run names in their legends. Small p-values are printed as "0.0", and Table 2 mixes one and two decimals. The PDF has no title or author metadata.
- **Counts in Figure 2** start in 1999 (503, 2,867 and 2,509 speeches), while the text has 504, 2,887 and 2,626.
- **Build language in print.** "RUNBOOK section 5" in Table 1 and "Backlog run" under Figures 13 to 15.
- **Card.** "Code and data on GitHub" overstates it, since raw data are not committed.
- **Dashboard.** No description or preview image for shared links and no favicon. The contrast of event lines, dots and the line on its band is below 3 to 1. Fonts load from Google. README, dashboard, card and report have four different titles.
- **Daily job.** It downloads the same 90 MB of FRED-MD archives every day. Python's output is buffered, so the lines of the 14-minute step carry two timestamps between them. The results log in the report gains an item on every day with new speeches, more than 100 a year.
- **Dead code.** `tools/checkpoint.sh`, `tools/progress.py`, `report/refs/abstracts.py`, and unused functions in `site_data.py:133`, `eurostat.py:51` and `scb.py:135`.
- **`pyproject.toml`** lacks scikit-learn, lightgbm, arch and openpyxl, so installing from it gives an environment that can't run the forecasts. The README route is fine.
- **Stale comments.** `validate.py` says 150 labels (300 are used), `evaluate.py` names a file it no longer writes, and `run_subsample.py` calls the first run the main run.
- **Trivial departures from the preregistration.** The final elastic net fit uses 5,000 iterations and a tolerance of 1e-4 instead of 2,000 and 1e-3, which moves a forecast by at most 0.012.

## What was downloaded

One FRED-MD download with its archives (about 90 MB), the Swedish and euro area series once, plus a second try for the euro area after a timeout, and one BIS bulk download (about 137 MB). Smaller requests: a few FRED series and release dates, some Riksbank and ECB files, Working Paper 445, two methods papers and the free version of the replicated paper (three times, by separate checkers), about 100 link tests, the seven files of the live dashboard, your portfolio page, and read-only calls to GitHub's API. Nothing in the repository was changed. The only workflow this started is the test run that every pull request gets.
