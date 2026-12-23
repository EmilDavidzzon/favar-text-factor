# Sentences in your 13 paragraphs that the corrections touch

**Status, 23 December 2026: closed.** Emil has rewritten the 13 paragraphs, and the new text is in the report. The quotes and line numbers below are those of the old one.

The results were corrected on 22 December 2026 (decisions log of that day in `docs/SPEC.md`; Appendix "Corrections of 22 December 2026" in the report). On 23 December runs of the first round were added (C1), and the audit's findings that no correction touches were worked into the other texts. The wording of your 13 paragraphs was not edited, so some sentences now contradict the tables next to them. This file lists those sentences with the old number, the new number and the audit's finding number. It proposes no wording. Under most tables a line says what was checked and still holds. Until you have rewritten the paragraphs, `report/sections/results.tex:3` tells the reader that some of their statements describe the old results; delete its last two sentences afterwards.

- **false**: the corrected tables contradict the sentence.
- **number**: the statement holds, but a typed number in it is out of date. Numbers that come from macros update by themselves and are not listed. The last section has macros for most of the typed numbers below, so that the new text can use them too.
- **incomplete**: still true, but a check added after the results, or the count of cases, qualifies it.

"Old" is the report as published, "new" the corrected code on the data frozen on 22 December. Line numbers are those of the source files on this branch; every paragraph is one line.

Two things first, because they come back in five paragraphs.

**The signs.** In the corrected tables the six stable Swedish runs, all with the policy rate, agree on the signs: the responses of GDP and CPIF are negative from month 10 to 48, that of KIX is positive (a weaker krona) from month 16 to 48. That agreement depends on how the empty cells of the panels are filled. With three factors in the filling step instead of eight and four, seven runs are stable and the signs vary again: GDP after four years runs from -0.76 to +1.03, CPIF from -0.66 to +0.40 (Table `tab:addfilling`). So "the signs vary" no longer follows from the main tables, and "the signs agree" would lean on a choice in the filling step. No band excludes zero for GDP, industrial production, CPIF or KIX in any stable run with the policy rate on the full sample, with either filling. With the restricted bootstrap, which was added as a check, that of KIX does in the run with five factors (23 of 49 horizons) and that of CPIF in the run with 3-month Euribor (one). On data up to 2014 the main model's band lies below zero for GDP at 38 horizons and for industrial production at 34; this run was added after the results. Those are the two-step runs. One-step estimation of the run without the euro area block does give bands that exclude zero: below zero for GDP at 42 of 49 horizons and for CPIF at 6, above zero for KIX at 41. At least half of that comes from the paper's approximate factor draw. With the exact draw the counts are 20, 0 and 15 (paragraph 6). The counts for KIX and CPIF move with the random draws: a rerun on another type of processor gives 36 and 2 with the paper's draw, and 42 again for GDP.

**Two stable runs that were left out (C1).** On 18 December, before there was a stability rule, two runs with the 2-year yield on the full sample had a largest root below one. A day later the runs with the policy rate replaced them, and no text mentioned their responses. They have now been estimated again with the corrected code and are still stable, with roots of 0.9936 and 0.9755. A third, the FAVAR with speeches of that day, had a root of 0.9974. With the corrected code it is 1.0001, so it is not counted among the stable runs here. Its band for KIX lies below zero in 41 of 49 months.

- With 2 lags and the euro area block the band for KIX lies below zero, a stronger krona, in months 1 to 48. This holds with either filling and with the restricted bootstrap. KIX is -1.41 per cent after one year and -2.72 after two. After one and two years GDP, industrial production and CPIF are higher, with bands that include zero.
- Without the euro area block the bands for GDP and industrial production lie above zero in months 1 to 5. Those for CPIF and KIX include zero.

So "none differs significantly from zero" holds for the six runs in your tables, not for all eight stable runs. The signs are the other way round. The six agree from month 16 on, while over all eight the signs of GDP, CPIF and KIX differ at nearly every horizon (GDP all but month 3, CPIF and KIX at all 49). A sentence that says both, signs that vary and nothing significant, is right for neither group. Table `tab:firstround`, the design section and the limitations have the details.

## 1. Abstract, `report/sections/abstract.tex:3`

| sentence | status | old | new | finding |
|---|---|---|---|---|
| "In Sweden, the estimated responses of GDP, consumer prices and the krona vary in sign across stable specifications, ..." | false for the main tables beyond month 15 | 7 stable runs; signs mixed for GDP in months 1 to 2, 4 to 13 and from 30, for CPIF from month 1, for KIX until month 21 | 6 stable runs; same sign for GDP and CPIF from month 10, for KIX from month 16. Counting the two first-round runs: 8 stable runs, and the signs differ at nearly every horizon | C2, C1 |
| "... and none differs significantly from zero." | incomplete | 0 horizons in any stable run | 0 horizons in any stable run. With the restricted bootstrap, KIX in the run with five factors at 23 horizons and CPIF in the run with 3-month Euribor at one. On 2001 to 2014 alone, GDP in the main model at 38 of 49 horizons. With one-step estimation without the euro area block, GDP, KIX and CPIF at 42, 41 and 6 horizons (20, 15 and 0 with the exact draw). In the two first-round runs with the 2-year yield, KIX at 48 horizons in one, GDP and industrial production at 5 in the other | C1, C4, C3, B1 |
| "The dictionary score predicts the direction of the following month's rate decision, most clearly for the ECB and the Riksbank." | incomplete | AUC 0.855 and 0.733 | 0.854 and 0.752. The sign of the last change alone gives 0.842 and 0.807 | D6 |
| "The US replication closely matches the published variance shares for most comparable series." | holds; incomplete (audit, not corrected) | as in 2 | as in 2 | H2 |
| "Adding the speech factor to the FAVAR yields no statistically significant forecast gain." | holds for the preregistered tests; incomplete | 0 of 24 tests at the 10 per cent level, also without the US origins May and June 2020 | 0 of 24. In the US this depends on one origin, May 2020, where the forecasts explode (for every target without speeches, and for inflation with them). Without it 7 of the 12 US tests have a p-value below 0.10. Four of these are below 0.05: industrial production one, three and six months ahead (p 0.0155, 0.0067 and 0.0359) and unemployment three months ahead (0.0485). At the origin June 2020 the forecasts of both models for unemployment explode. Without both origins it is again 7 below 0.10, and three below 0.05, all for industrial production (p 0.0106, 0.0069 and 0.0356; ratios 0.994, 0.989 and 0.976). Without June alone none is below 0.10 (lowest p 0.1243). Before 2020 three are below 0.10 and none below 0.05. The origins were left out after the results were known, and nothing is adjusted for 12 tests (Table `tab:addfcpairtests`). The filling step matters as well (Table `tab:addfcfilling`). With the solution that fits best at each origin, and with another that fits about as well, it is again 7 of 12 below 0.10 without the two origins, and 4 and 2 below 0.05. With every origin, one test is then below 0.10 (unemployment one month ahead, p 0.0861 and 0.0814), so even "none of the 24" depends on the filling | C2, A11 |
| "High-frequency surprises around Riksbank announcements provide a weak instrument when summed by month." | incomplete (audit, not corrected) | F 5.3 | F 5.1. One pair only, the 2-year swap surprise against the 2-year yield; Working Paper 445 reports 27.8 for its target factor and 7.5 for its path factor | C9 |

## 2. Introduction, `report/sections/introduction.tex:11`

| sentence | status | old | new | finding |
|---|---|---|---|---|
| "In Sweden, the estimates for GDP, consumer prices and the krona change sign across stable specifications, ..." | false for the main tables beyond month 15 | as in 1 | as in 1 | C2, C1 |
| "... and their 90 per cent bands always include zero." | incomplete | 0 horizons in any stable run | as in 1 | C1, C4, C3 |
| "Using the first $K$ principal components, we reproduce the variance shares in Table I ... to within 0.1 for \usMainWithin{} of the \usMainComparable{} comparable US series." | holds; incomplete (audit, not corrected) | 13 of 14 | 13 of 14. The paper's text says $K+M$ components, and the two ways to do that give 11 and 10. Only its passage on normalisation allows the first $K$, which were kept because they fit the published table best | H2 |
| "At the Riksbank and the ECB, the dictionary score helps predict next month's rate decision even after we control for this month's decision." | incomplete | p 0.0203 and 0.0015 | p 0.0063 and 0.0008. With the sign of the last change added, 0.0347 and 0.1165 | D6 |
| "Adding speeches ... yields no significant gain in the preregistered forecast comparison." | holds; incomplete | as in 1 | as in 1 | C2, A11 |

## 3. Swedish FAVAR, `report/sections/results.tex:20`

| sentence | status | old | new | finding |
|---|---|---|---|---|
| "The Swedish estimates change sign even among models that pass the stability rule." | false beyond month 15 for the runs in the table | as in 1 | as in 1 | C2, C1 |
| "... the GDP indicator estimates are -0.41 per cent at two years and -0.58 per cent at four." | number | -0.41, -0.58 | -1.08, -1.26 | C2 |
| "In the sample starting in 2005, the four-year estimate is +1.22 per cent." | false as an example of a stable run | +1.22, largest root 0.9957 | +1.83, largest root 1.0126, so this run fails the stability rule | C2 |
| "The main model puts CPIF at -0.30 per cent after four years and KIX at +0.13 per cent after one year ..." | number | -0.30, +0.13 | -0.83, +0.26 | C2 |
| "Increasing the number of domestic factors from three to five reverses both signs." | false | CPIF +0.22 after four years, KIX -0.20 after one | CPIF -0.44, KIX +0.12 | C2 |
| "In all \seStableRuns{} stable runs, the 90 per cent bands for GDP, industrial production, CPIF and the krona include zero at every horizon." | incomplete | 7 runs | 6 runs (the macro updates). Under the restricted bootstrap the band excludes zero for KIX with five factors at 23 horizons and for CPIF with 3-month Euribor at one. "All" leaves out the two first-round runs | C2, C4, C1 |
| "Interest rates, and unemployment in the month of the shock, respond significantly in all \seStableRuns{} stable runs, economic sentiment in six, and share prices in four." | number | sentiment 6 of 7, share prices 4 of 7 | sentiment 6 of 6, share prices 6 of 6 | C2 |
| "Our estimates show a weaker krona after a year, a later trough in CPIF and an initial decline in unemployment." | incomplete | the lowest CPIF value is in month 48, the last one, so there is no trough; the comparison table marked no band as excluding zero | the same for CPIF. In the month of the shock the band for unemployment lies below zero, and the table now says so | C10, E1 |
| whole paragraph | incomplete (audit, not corrected) | the factors and the policy rate explain 23 per cent of the variance of KIX, and less than 20 per cent of that of 11 of the 24 plotted series | 24 per cent, and 12 of 24. The Bai-Ng criterion picks 8 factors, the model has 3 (Table `tab:addrtwo`) | C7 |

Still true: the model agrees with Working Paper 445 only on the initial appreciation and on an output trough more than two years out (month 36, was 40). As before, "4 lags" and "lags by AIC" are the same model, so six runs are five models (C10). Every plotted interest rate responds significantly in all six, and in the run without the foreign block services production (months 21 to 39) and domestic producer prices (29 to 48) still fall significantly.

## 4. Local projections, `report/sections/results.tex:22`

| sentence | status | old | new | finding |
|---|---|---|---|---|
| "The local projections put CPIF at +0.68 per cent and KIX at -0.48 per cent." | number | +0.68, -0.48 | +0.13, -0.36 | C2 |
| "The corresponding FAVAR estimates are -0.20 and +1.14 per cent." | number | -0.20, +1.14 | -0.67, +1.41 | C2 |
| whole paragraph | incomplete (audit, not corrected) | the local projections' bands exclude zero for GDP at 27 of 49 horizons, CPIF at 25, KIX at 18 | GDP 27, CPIF 5, KIX 12 | C5 |
| "The FAVAR estimate lies inside the local projection's 90 per cent band at just \lpInCpif{} of the 49 horizons for CPIF and \lpInKix{} for KIX." | incomplete (audit, not corrected) | the bands of the local projections are too narrow for their label | in samples simulated from the main model they hold the true response 74 per cent of the time instead of 90, and 65 per cent at 48 months (appendix, "Swedish robustness runs and local projections"). With wider bands these shares would be higher | C6 |
| "The two-year yield VAR is stable in the sample ending in 2014 but explosive from 2015 onwards ..." | incomplete | roots 0.969 and 1.181 | 0.969 and 1.175. The main model with the policy rate splits the same way: 0.969 to 2014, 1.079 from 2015. Over the full sample the yield VAR is explosive with 6 lags and the euro area block, but stable with 2 lags or without the block | C3, C1 |

Still true: the shares of horizons inside the band come from macros. They are now 29% for CPIF, 18% for KIX, 37% for GDP and at least 65% for the other three (14%, 14%, 39% and 82% before).

## 5. US extension, `report/sections/results.tex:29`

| sentence | status | old | new | finding |
|---|---|---|---|---|
| "The largest root is 0.9834 with the one-year Treasury yield over 1959--2026 and 0.9773 with the Wu--Xia shadow rate over 1960--2022." | number | 0.9834, 0.9773 | 0.9832, 0.9783 | C2 |
| "After a 25 basis point tightening, industrial production and payroll employment fall and unemployment rises, but the CPI also rises ..." | incomplete | with the one-year yield, the band for industrial production lies below zero at 25 of 49 horizons | at none. In months 1 to 3 it lies above zero (months 1 and 2 before), so the only clear response is a short rise. With three factors in the filling step the band is below zero in months 11 to 26. The point estimate is positive until month 5 (month 3 before) and negative after that. For payroll employment the band is above zero in months 1 to 3 and below it from month 15 (month 6 before). With the shadow rate the band for industrial production is below zero at 42 horizons (45 before) | C2 |

## 6. One-step estimation, `report/sections/results.tex:34`

| sentence | status | old | new | finding |
|---|---|---|---|---|
| "With one-step estimation, the median response of the federal funds rate turns negative within a year, well before the two-step estimate does ..." | false, apart from one month | below zero from month 3 on, -0.37 at month 12; the two-step estimate is first below zero in month 13 | +0.07 at month 12. It is at -0.02 in month 8 and stays below zero only from month 21 on; two-step unchanged | B1 |
| "US industrial production also falls more sharply at first, ..." | false | -1.19 after 12 months, two-step -0.52 | -0.47 after 12 months; the trough is -0.50, two-step -0.58. With the exact draw it does fall more: -0.81 after 12 months | B1 |
| "Here too, the one-step policy rate response turns negative within a year, ..." | false | below zero from month 6 on, -0.31 at month 12 | +0.39 at month 12, two-step +0.37; first below zero in month 29 | B1 |
| "... and the bands are wide." | false for the draw the paragraph describes | GDP after 24 months: band 1.40 wide, two-step 2.49. It excludes zero at 13 of 49 horizons, that of KIX at 16 | GDP: 0.90 wide, two-step 2.51. It lies below zero at 42 of 49 horizons, and that of KIX above zero at 41 (36 in a rerun on another type of processor). BBE's approximate draw makes the bands too narrow: with the exact draw they are 1.8 times as wide and the counts are 20 and 15 (Table `tab:addgibbs`) | B1 |
| "The stationarity restriction may explain part of the gap between estimators, a possibility we did not test." | incomplete, most of the gap was the error | gap to the two-step estimate at month 12: 0.39 for the funds rate, 0.67 for the Swedish policy rate | 0.05 and 0.03 | B1 |

Still holds: the CPI decline is larger with one-step estimation, but by less (-0.38 against -0.27 after 48 months; it was -1.19, and is -1.08 with the exact draw). Both Swedish models omit the foreign block. No explosive draw was kept in any run.

## 7. Speech validation, `report/sections/results.tex:46`

| sentence | status | old | new | finding |
|---|---|---|---|---|
| "The dictionary score distinguishes hikes from cuts most clearly at the ECB." | incomplete | AUC 0.855 | 0.854, 95 per cent interval 0.726 to 0.962. The sign of the last change alone gives 0.842 | D6, D7 |
| "The area under the receiver operating characteristic curve (AUC) is \polAucEcb{} for the ECB, \polAucRb{} for the Riksbank and \polAucFed{} for the Federal Reserve." | holds, macros update; incomplete | 0.855, 0.733, 0.619 | 0.854, 0.752, 0.605. The Fed's interval, 0.434 to 0.759, includes 0.5 | D1, D7 |
| the same sentence | incomplete (audit, not corrected) | | the BIS files press statements, interviews, hearings and a few articles as speeches: 30 per cent of the ECB's items, 12 of the Fed's and 8 of the Riksbank's. On speeches alone the values are 0.786, 0.743 (Riksbank) and 0.559 (Fed) (Table `tab:textitems`) | D8 |
| "The coefficient on the score is significant for the ECB ($p=\polPEcb$) and the Riksbank ($p=\polPRb$) ..." | incomplete | p 0.0015 and 0.0203 | 0.0008 and 0.0063 (macros update). With the sign of the last change in the model, 0.1165 for the ECB and 0.0347 for the Riksbank | D6 |
| "For the first 150 excerpts labelled by Claude, the rank correlations with the labels are \hawkSpearman{} for the dictionary score and \toneSpearman{} for tone." | false count, macros update | 150 excerpts, 0.323 and 0.034 | 141 of the 150, 0.305 and 0.009. The other nine speeches were by people who do not work at the three banks | D1 |
| "Across all 300 excerpts they are \hawkSpearmanAll{} and \toneSpearmanAll{}, respectively." | false count, macros update | 300 excerpts, 0.347 and 0.117 | 285 of the 300, 0.335 and 0.105. The one for tone is no longer significant at 5 per cent (p 0.0772, was 0.0421) | D1 |

The comparisons between tone and the dictionary score in this paragraph all hold (for the Fed barely: AUC 0.600 for tone against 0.605), and so do the statements about bond yields.

## 8. FAVAR with speeches, `report/sections/results.tex:48`

| sentence | status | old | new | finding |
|---|---|---|---|---|
| "... the correlation with the original shock series rounds to 0.97 in Sweden and 0.99 in the US." | number | 0.972, 0.99 | 0.977, which rounds to 0.98; 0.99 | C2 |
| "The US response paths almost coincide." | holds; incomplete (audit, not corrected) | in both versions a tightening raises industrial production: without speeches by 0.75 per cent after a year, with a band above zero in months 1 to 15 (with speeches 0.81, months 1 to 17) | the same: 1.09 per cent and months 1 to 24 (with speeches 1.12, months 1 to 25). Unemployment falls, -0.27 points after a year | E4 |

The sentences on GDP, CPIF and KIX in Sweden hold: with speeches the estimates are closer to zero from month 16 on for all three, and they stay inside the bands.

## 9. Forecasts, `report/sections/results.tex:60`

| sentence | status | old | new | finding |
|---|---|---|---|---|
| "The Swedish FAVAR forecasts CPIF inflation and changes in the unemployment rate more accurately than the autoregression at one, three, six and twelve months." | incomplete | the eight ratios are below 1 over the whole period. For origins before 2020 all eight are above 1 (1.02 to 1.17), from 2020 all are below 1 | the same: 1.02 to 1.17 before 2020, 0.77 to 0.93 from 2020 | A3 |
| the same sentence | incomplete (audit, not corrected) | the outcome for inflation is CPIF adjusted for seasonal variation by this project, with one filter over the whole sample, so it cannot be looked up anywhere | the same | A7 |
| "... ranges from 0.88 to 0.95 for inflation and from 0.83 to 0.97 for unemployment." | number | 0.878 to 0.947, 0.832 to 0.971 | 0.818 to 0.938, 0.831 to 0.978 | A2, C2 |
| "The one-sided Clark--West tests are significant at 5 per cent in all eight comparisons." | false | 8 of 8 | 7 of 8. For inflation one month ahead p is 0.0745 | A2, C2 |
| the same sentence | incomplete | the Diebold-Mariano test rejects in 2 of the 8, the Giacomini-White test in none | 1 of 8 (unemployment three months ahead), and none | A4 |
| "At twelve months the random forest's relative RMSE is 0.79." | number | 0.792 | 0.797, which rounds to 0.80 | C2 |
| "The ratios range from 1.005 to 1.03 in Sweden and from 0.834 to 1.021 in the US." | number | as quoted | 1.003 to 1.027 in Sweden, 0.114 to 1.225 in the US. Without the origins May and June 2020, where some of the US forecasts explode, 0.816 to 1.044 | C2, A2, A11 |
| "The lowest ratio is for US inflation a year ahead, where the Clark--West p-value is 0.1317." | false | 0.834, p 0.1317 | the lowest is for US unemployment a year ahead, 0.114 with p 0.1526, and it comes from one forecast: at the origin May 2020 the model without speeches puts the unemployment rate up by 564 points. US inflation a year ahead has 0.658, p 0.1526. Without May and June 2020 it is again the lowest, 0.816, p 0.1268 | C2, A11 |
| "None of the 24 tests finds a significant gain at the 10 per cent level." | holds; incomplete | lowest p 0.1105 | lowest p 0.1351. Without May 2020 as in 1 | C2, A11 |

Not said anywhere in the paragraph (H3): the same FAVAR is worse than the autoregression for Swedish industrial production three, six and twelve months ahead (1.074, 1.046 and 1.205; not significant at 5 per cent), and the US FAVAR has a ratio of 1.318 for industrial production a year ahead, with a Diebold-Mariano p-value of 0.0018 (1.193 and 0.0074 before).

These hold: the autoregression is still the best model for Swedish industrial production a year ahead (the next one has 1.194). For US inflation the random forest still ranks first and LightGBM second at six and twelve months (0.876 and 0.901, 0.797 and 0.857).

Not corrected, from the audit (A11): both US models in the speech comparison do worse than the autoregression in most cells, 10 of 12 without speeches and 11 of 12 with them, so the comparison is between two weak models. This one depends on both origins of 2020: without May alone it is 9 and 8 of 12, without June alone 10 and 8, and without both 5 and 6.

## 10. Discussion of Sweden, `report/sections/discussion.tex:4`

| sentence | status | old | new | finding |
|---|---|---|---|---|
| "Across the stable FAVARs, the signs for GDP, CPIF and the krona vary, ..." | false for the main tables beyond month 15 | as in 1 | as in 1 | C2, C1 |
| "... and none of these three responses is statistically significant." | incomplete | 0 horizons in any stable run | as in 1 | C1, C4, C3 |
| "A year later, our FAVAR points to a weaker krona and our local projection to a stronger one." | holds; incomplete | +0.13 and -1.10 | +0.26 and -0.93. The first-round run with the 2-year yield and 2 lags also has a stronger krona, and significantly so (-1.41). The main model explains 24 per cent of the variance of KIX | C1, C7 |
| "The Riksbank changed its policy rate just six times between February 2015 and April 2022 ..." | holds by the day the rate took effect | 6 | 6. Counted by announcement, as the corrected speech test does, the rise decided on 28 April 2022 is a seventh | D2 |

For you to judge: the paragraph starts with "The clearest difference between our main estimates and Riksbank Working Paper 445 concerns the krona." In the comparison table the only band that excludes zero is that of unemployment in the month of the shock. It falls there, and the paper has a rise (E1).

## 11. Discussion of speeches, `report/sections/discussion.tex:7`

| sentence | status | old | new | finding |
|---|---|---|---|---|
| "The dictionary score distinguishes hikes from cuts with an AUC above 0.6 at all three banks." | holds for the estimates; incomplete | 0.855, 0.733, 0.619 | 0.854, 0.752, 0.605. The Fed's interval, 0.434 to 0.759, includes 0.5. On the Fed's speeches alone, without hearings and press statements, it is 0.559 | D1, D7, D8 |
| "For the ECB and the Riksbank it also adds information beyond the current month's decision." | holds; incomplete | p 0.0015 and 0.0203 | 0.0008 and 0.0063. Beyond the current decision and the sign of the last change, 0.1165 and 0.0347 | D6 |
| "... none of the forecasts improves significantly." | holds; incomplete | as in 1 | as in 1 | C2, A11 |
| "... Claude assigned every label from excerpts of the same speeches used to construct the scores." | holds; incomplete (audit, not corrected) | the texts said that the labellers saw excerpts only | in the second run, 150 of the 300 labels, the bank, the date and the title stood above each excerpt. For the first run that is not on record. Of the 300 speeches, 285 are still in the corpus | D4, D1 |

## 12. Discussion of the forecasts, `report/sections/discussion.tex:10`

| sentence | status | old | new | finding |
|---|---|---|---|---|
| "For Swedish inflation three months ahead, the FAVAR has an RMSE of 0.878 relative to the autoregression." | number | 0.878 | 0.938 | A2, C2 |
| "With speeches, the ratio rises to 0.901." | number | 0.901 | 0.946 | A2, C2 |
| "Attributing the gain over the autoregression to speeches would therefore be misleading." | holds; incomplete | the gain comes from 2020 on: 1.049 before, 0.860 from then | 1.056 before, 0.926 from then | A3 |
| "For inflation and changes in unemployment, the Clark--West test favours the FAVAR over the autoregression at the 5 per cent level at all four horizons." | false | 8 of 8 | 7 of 8, not for inflation one month ahead (p 0.0745) | A2, C2 |
| "... the 90 per cent model confidence set retains every model in 18 of the 24 comparisons, including US inflation at both of these horizons ..." | number | 18, with blocks of random length | 17 with blocks of h months, as preregistered; 16 with blocks of random length. With ten bootstrap seeds the first number is 16 or 17 and the second 16 to 19. US inflation at six and twelve months still keeps every model | A6, A2, C2, A5 |
| the same sentence | incomplete | | for US inflation a year ahead the set keeps the two models on windows from 1997 although their errors are more than 1,000 times the autoregression's. One huge error (May 2020) makes the test unable to reject | C2, A11 |

These hold: no model beats the autoregression for Swedish industrial production a year ahead, and the random forest and LightGBM have the lowest errors for US inflation six and twelve months ahead.

## 13. Conclusion, `report/sections/discussion.tex:13`

| sentence | status | old | new | finding |
|---|---|---|---|---|
| "The dictionary score helps predict the direction of the next rate decision, especially at the ECB and the Riksbank." | incomplete | as in 2 | as in 2 | D6 |
| "Even among the stable models, the signs vary ..." | false for the main tables beyond month 15 | as in 1 | as in 1 | C2, C1 |
| "... and the 90 per cent bands include zero for GDP, CPIF and the krona." | incomplete | 0 horizons in any stable run | as in 1 | C1, C4, C3 |
| "For \usMainWithin{} of the \usMainComparable{} comparable series, the share of variance ... is within 0.1 of the figure reported by [the paper]." | holds; incomplete (audit, not corrected) | as in 2 | as in 2 | H2 |
| "Adding speeches to the FAVAR ... yields no statistically significant gain in the preregistered forecasts." | holds; incomplete | as in 1 | as in 1 | C2, A11 |
| "We added the stability rule only after the VAR with the two-year yield proved explosive." | holds for the first main run; incomplete | the run with 6 lags and the euro area block | as in 4: with 2 lags, or without the block, the VAR with that yield is stable | C1 |
| "A longer sample of Riksbank announcements would let us test whether the monthly sum of swap surprises remains a weak instrument." | holds; incomplete (audit, not corrected) | as in 1 | as in 1 | C9 |

## Macros for the numbers

Numbers typed into a paragraph go out of date when the models are estimated again. These macros come from the result files, and a value inside a formula works too, as in `$\seGdpTwoYears$`. The monthly job estimates the Swedish models, the local projections, the models with speeches and the US replication again, so the macros of paragraphs 3, 4 and 8 and `\seKixYear` can change every month. The daily job counts `\nLabelsUsed`. The others change only when somebody runs their script by hand. There is no macro for three typed numbers: +1.22 (paragraph 3), 150 excerpts (paragraph 7) and p 0.1317 (paragraph 9). Where a printed number has not changed, the paragraph already uses its macro: `\seSentimentRuns`, `\textCorrUs`, `\fcSeUnLow` and `\mcsSets`.

| paragraph | number | macros | they print now |
|---|---|---|---|
| 3 | GDP after two and four years | `\seGdpTwoYears`, `\seGdpFourYears` | -1.08, -1.26 |
| 3 | CPIF after four years, KIX after one | `\seCpifFourYears`, `\seKixYear` | -0.83, +0.26 |
| 3 | stable runs with a significant response of sentiment and share prices | `\seSentimentRuns`, `\seSharesRuns` | six, six |
| 1, 10 | the two stable first-round runs: roots, KIX after one and two years, months with a band that excludes zero (KIX; GDP and industrial production) | `\frTwoRoot`, `\frClosedRoot`, `\frTwoKixYear`, `\frTwoKixTwoYears`, `\frTwoKixMonths`, `\frClosedMonths` | 0.9936, 0.9755, -1.41, -2.72, 1 to 48, 1 to 5 |
| 4 | local projections after three years, CPIF and KIX | `\lpCpifThreeYears`, `\lpKixThreeYears` | +0.13, -0.36 |
| 4 | the FAVAR after three years, CPIF and KIX | `\seCpifThreeYears`, `\seKixThreeYears` | -0.67, +1.41 |
| 4 | horizons at which the local projections' band excludes zero, GDP, CPIF, KIX | `\lpBelowGdp`, `\lpAboveCpif`, `\lpBelowKix` | 27, 5, 12 |
| 5 | largest roots of the two US extensions | `\usxTreasuryRoot`, `\usxShadowRoot` | 0.9832, 0.9783 |
| 7, 11 | AUC of the last change's sign: Riksbank, ECB, Fed | `\addLastAucRb`, `\addLastAucEcb`, `\addLastAucFed` | 0.807, 0.842, 0.858 |
| 2, 7, 11 | p-value of the score once the last change is in the model: Riksbank, ECB | `\addLastPRb`, `\addLastPEcb` | 0.0347, 0.1165 |
| 7, 11 | 95 per cent interval of the Fed's AUC; AUC on the Fed's speeches alone | `\addHawkLowFed`, `\addHawkHighFed`, `\spAucSpeechFed` | 0.43, 0.76, 0.559 |
| 7 | labelled excerpts still in the corpus | `\nLabelsUsed` | 285 |
| 8 | correlation of the shocks, Sweden and US | `\textCorrSe`, `\textCorrUs` | 0.98, 0.99 |
| 8 | industrial production after a year in the US model without speeches, and the months above zero | `\ustxIpYear`, `\ustxIpAbove` | +1.09, 1 to 24 |
| 9 | range of the ratios for inflation and for unemployment | `\fcSeInfLow`, `\fcSeInfHigh`, `\fcSeUnLow`, `\fcSeUnHigh` | 0.82, 0.94, 0.83, 0.98 |
| 9, 12 | Clark-West rejections among the eight Swedish comparisons, and Diebold-Mariano ones | `\addCwSe`, `\addDmSe` | seven, one |
| 9 | random forest, US inflation a year ahead | `\fcUsForestInfYear` | 0.80 |
| 9 | range of the ratios with over without speeches, Sweden and US | `\fcPairSeLow`, `\fcPairSeHigh`, `\fcPairUsLow`, `\fcPairUsHigh` | 1.003, 1.027, 0.114, 1.225 |
| 9 | the same for the US without May and June 2020, and the lowest p-value with every origin | `\addPairLow`, `\addPairHigh`, `\addPairLowestP` | 0.816, 1.044, 0.1351 |
| 12 | Swedish inflation three months ahead, without and with speeches | `\fcSeInfQuarter`, `\fcSeTextInfQuarter` | 0.938, 0.946 |
| 12 | confidence sets that keep every model | `\mcsAllIn` | 17 |
