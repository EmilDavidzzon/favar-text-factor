# Rewrite guide for the draft paragraphs

**Status, 20 December 2026: all 13 paragraphs are rewritten by Emil.** The markers are deleted and the report is rebuilt (`report/report.pdf`, copied to `site/report.pdf`). The notes below are kept as the record of what each paragraph had to claim and avoid; their file and line references are to the sources before the rewrite.

**Update, 22 December 2026:** the numbers below are from before the corrections of that day. `REWRITE_2.md` in this folder lists the sentences in the 13 paragraphs that the corrected results touch.

Thirteen paragraphs in the report were drafted by Claude. Each is marked `% DRAFT by Claude, Emil to rewrite` on the line above it. Rewrite them in your own words, delete the marker, rebuild with `make -C report` (it writes `report/report.pdf`), and copy `report/report.pdf` to `site/report.pdf`.

Use the macros (from `report/generated/numbers.tex`), not typed numbers, wherever a macro exists: they update when the data do. Numbers without a macro come from the table named. Line numbers are as of 19 December 2026.

General limits for every paragraph:
- Sweden: do not describe any Swedish response as an effect of monetary policy. No stable run has a significant response of output, prices or the krona, and signs change across runs. Do not widen this to "no significant responses": unemployment on impact, interest rates and share prices are significant in some runs.
- The stability rule was added after the first run and the selection was not blind. Do not imply otherwise.
- All labels are Claude labels. Do not call the label agreement validation by humans, and do not present the two-pass kappa as accuracy.
- The speech factor gives no significant forecast gain. A ratio below 1 without a significant test is not an improvement.
- Ravn and Wilkins (2026) is cited for two points only: their Table 3 lists timing assumptions that may not be realistic as a drawback of VARs with timing restrictions, and they call the evidence on the effectiveness of QE mixed. Do not attribute any view on our results to them.

## 1. Abstract

`report/sections/abstract.tex:4` (second half of the abstract; keep it under 200 words in total)

- Claim: the speech score predicts the direction of rate decisions; the US replication works; no significant forecast gain from the speech factor; for Sweden no stable specification identifies a shock with significant or sign-robust effects on output, prices or the krona, and the high-frequency instrument is weak.
- Numbers: none needed. If you add some, use `\polAucEcb`, `\polAucRb`, `\polAucFed`, `\usMainWithin`/`\usMainComparable`, `\seProxyF`.
- Must not claim: an effect of Swedish monetary policy; that the speech factor improves forecasts.

## 2. Conclusion

`report/sections/discussion.tex:17`

- Claim: three results stand (speech score and rate decisions; replication; forecast null), then the Swedish result with the disclosure. The 13 of 14 comes from plain K, the main US first step (settled on 20 December, decisions log; the two K + M readings give 11 and 10 of 14 and are robustness runs). If you keep the number, say that it comes from the first K components.
- Numbers: `\usMainWithin`, `\usMainComparable`. "Weakly for the Federal Reserve" rests on `\polAucFed` and `\polPFed` (not significant).
- Must not claim: that the rule was decided before the first run; that the local projections confirm the selected run (they disagree on CPIF and the krona).
- The last sentence (next step: high-frequency surprises with a longer sample or a stronger instrument) is opinion; keep it or replace it with yours.

## 3. Discussion

`report/sections/discussion.tex:5` (Swedish policy shocks)

- Claim: no stable specification identifies a shock with significant or sign-robust effects on output, prices or the krona; why that is plausible (short sample, small open economy, policy rate flat 2015 to 2022); the krona differs most from WP 445; high-frequency identification does not help here.
- Numbers and citations: `\seProxyF`; `almerud2024measuring`; `ravn2026riksbank` (Table 3, p. 49; p. 9); the krona comparison from `tab:wp445` and `tab:selpcheck`.
- Must not claim: why the monthly instrument is weak (not investigated); that WP 445's results are right and ours wrong, or the reverse.

`report/sections/discussion.tex:9` (the speech factor)

- Claim: the dictionary score measures the stance (AUC above 0.6 for all three; adds to the current decision for the Riksbank and the ECB), yet does not change the shock or the forecasts; tone is weaker; the labels are the weakest evidence.
- Numbers: `\polAucRb`, `\polAucEcb`, `\polAucFed`, `\polPRb`, `\polPEcb`, `\polPFed`; tone against labels `\toneSpearmanAll`.
- Must not claim: that tone is weaker in every test (it has a higher AUC than the dictionary score for cuts against the rest for the ECB and the Fed).

`report/sections/discussion.tex:13` (forecasts)

- Claim: in Sweden the FAVAR beats the autoregression for inflation and unemployment with significant Clark-West tests; nothing beats it for industrial production at 12 months; in the US tree models do best for inflation at long horizons; the model confidence set keeps nearly every model.
- Numbers: `tab:tabfcrmsesweden`, `tab:fccwsweden`, `tab:tabfcrmseus`, `tab:tabfcmcs`.
- Must not claim: that the pandemic or 2022 drive the results (not measured).

## 4. Introduction

`report/sections/introduction.tex:12` (the answers)

- Claim: a short preview of the four findings in the order of the abstract.
- Numbers and citations: `\usMainWithin`, `\usMainComparable`; `almerud2024measuring`.
- Must not claim: that the Riksbank uses high-frequency surprises *because* monthly VARs fail (only that its estimates use them).

## 5. Results

`report/sections/results.tex:21` (Sweden)

- Claim: no stable run has a significant or sign-robust response of output, prices or the krona (unemployment on impact, interest rates and share prices do have significant responses in some runs); the selected run's responses; the proxy cannot settle it; the comparison with WP 445 (agrees on the krona on impact and the timing of output only).
- Numbers: `\seStableRuns`, `\seMaxRoot`, `\seProxyF`; -0.41, -0.58, -0.30, +0.13 from `tab:sekeyresp`; signs by run from the same table; WP 445 rows from `tab:wp445`.

`report/sections/results.tex:24` (local projections)

- Claim: the local projections disagree with the selected run on CPIF and the krona; runs that fail the rule are a diagnosis only.
- Numbers: `\lpInCpif`, `\lpInKix`, `\lpInGdp`, `\lpInIp` (and up); `tab:selpcheck`, `tab:sesub`.

`report/sections/results.tex:32` (US extension)

- Claim: both runs are stable; a tightening lowers production and payrolls and raises unemployment; CPI rises, so the price puzzle stays.
- Numbers: roots in `tab:usext`. Signs read from the figures; no band claims.

`report/sections/results.tex:38` (one-step estimation)

- Claim: the one-step estimates differ from the two-step ones; no explosive draws were kept; the stationarity restriction may explain part of the difference (not tested).
- Must not claim: which estimator is right.

`report/sections/results.tex:51` (speech factors, tests)

- Claim: the policy test (AUCs, logit), tone weaker on hikes against cuts and the logit, the market test mostly null, label correlations on 150 and 300.
- Numbers: `\polAucRb`, `\polAucEcb`, `\polAucFed`, `\polPRb`, `\polPEcb`, `\polPFed`, `\mktEcbMonth`, `\hawkSpearmanAll`, `\toneSpearmanAll`, `\hawkSpearman`, `\toneSpearman`; tables `tab:textpolicy`, `tab:textmarket`, `tab:textval`.

`report/sections/results.tex:54` (speech factors, shock)

- Claim: the shock hardly changes (0.97 Sweden, 0.99 US); US responses close; Swedish point estimates smaller at long horizons but inside the bands.
- Numbers: `tab:textshock`; -0.31 against -0.58 for GDP after four years from `reports/results/text_favar_irf.csv` (no macro; check it if you keep it).

`report/sections/results.tex:67` (forecasts)

- Claim: as in the discussion paragraph, with the numbers.
- Numbers: inflation ratios 0.88 to 0.95 (`tab:tabfcrmsesweden`); Clark-West (`tab:fccwsweden`); US ratios down to 0.79 (`tab:tabfcrmseus`); speech pair ratios 1.004 to 1.03 (Sweden) and 0.83 to 1.02 (US), no Clark-West p-value below 0.10 (`tab:tabfctextpair`).
