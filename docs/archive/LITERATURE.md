# Literature foundation for the report

Compiled 2026-12-18 from a research pass. Status labels:
- V: checked in that pass against the publisher, DOI page, RePEc, NBER or the issuing institution.
- M: standard bibliographic details that were not re-checked. Verify before citing.
- U: something specific is unverified. Do not cite until it is checked.

Every entry must be verified again when `report/references.bib` is built. Leave out what cannot be verified.

## Findings that matter for the design

BBE, working paper against published version (read from both texts, re-check before printing)
- The working paper (FEDS 2004-03) prefers the two-step estimator with 5 factors (its Figure 3). The QJE article prefers 3 factors (its Figure II).
- Working paper Table 1 reports the variance share of the common component. QJE Table I reports the share of the variable itself. The QJE numbers look like the working paper numbers times R-squared. That link is an inference, not something the paper states.
- Only the working paper has the Gibbs sampling appendix.
- Cleaning regression in the QJE: regress the principal components C on the slow-moving factors and R, then F = C minus b_R times R. A footnote explains why regressing on R alone is invalid. The text says the first step uses the first K+M principal components.
- Same in both: 120 series, 1959:01 to 2001:08, transformation codes 1, 2, 4, 5, slow series marked, 13 lags, 90% bands based on Kilian (1998). The number of bootstrap replications is not documented. The QJE still finds a small positive price response in the first year.
- BBE mention the Bai-Ng criteria but do not use them to set K.

Sweden at the lower bound
- On 12 February 2015 the Riksbank cut the repo rate to minus 0.10% and announced SEK 10 bn of government bond purchases (Riksbank press release). Check the release before citing.
- The first purchase programme ended at SEK 290 bn. Riksbank Study no. 2 (2022) gives about 6.5% of GDP; Di Casola and Stockhammar (WP 404) say roughly 7%.
- The same study reports that the 2015 to 2017 purchases corresponded to an approximately 0.9 percentage point lower policy rate, citing De Rezende and Ristiniemi (2018).
- No study was found that ranks the 1-year yield, the 2-year yield and the repo rate as policy indicators for Sweden. Riksbank WP 445 documents that Swedish 2-year rates react to euro-area news.
- Riksbank WP 445 builds a high-frequency shock database, 2004 to 2024, 269 communication events. Its proxy VAR finds that a tightening appreciates the krona at once and lowers output and CPI gradually. Use it as the external benchmark for the Swedish responses.
- Laséen (WP 396): separating central bank information shocks does not change the picture for Sweden.
- Ravn and Wilkins (January 2026), the external evaluation for the Riksdag, call the evidence on the 2020 to 2022 purchases mixed.

Text
- The BIS offers a bulk download of central bankers' speeches since 1996 as text files, for non-commercial use, also through the `gingado` library, with a suggested citation. The BIS selects which speeches it publishes, so coverage of Riksbank speakers is incomplete.
- Hansen and McMahon (2016) put text measures of FOMC statements into a FAVAR. It is the closest precedent. No verified published paper was found that puts a speech-based hawkishness factor into a small-open-economy FAVAR.
- There are two different models called FinBERT (Araci 2019; Huang, Wang and Yang 2023). State which one is used.
- Gorodnichenko, Pham and Talavera (2023): vocal tone carries information beyond text. A caveat for text-only measures.

Forecast evaluation
- Diebold-Mariano is not valid for nested models under recursive estimation. Use Clark-West there, Giacomini-White under rolling windows, the HLN correction for Diebold-Mariano, and the model confidence set across models.
- Goulet Coulombe et al. (2022): nonlinearity is what helps, the factor model remains the best regulariser, K-fold cross-validation works best. Goulet Coulombe et al. (2021): the choice of data transformation changes machine learning performance.
- Croushore and Stark (2001): revisions can change forecast rankings, so final-vintage Swedish results may be optimistic. Iversen et al. (2016) evaluate the Riksbank's own real-time forecasts.

Data documentation
- SCB: KPIF is official statistics since 2018 and was computed for the Riksbank from July 2008. KPIF-KS holds direct taxes and subsidies on consumer products constant, published since 2014 with history from January 1987. The CPI shadow index uses revised values.
- Riksbank SWEA API v1 replaced the SOAP API, which closed on 27 May 2024. Exchange rates are indicative.
- NIER runs the Swedish part of the EC business and consumer surveys.
- Not verified: SCB's documentation of the labour force survey linking, and the ECB Data Portal citation format.

## References

FAVAR and factor models
- Bernanke, Boivin, Eliasz (2005). Measuring the Effects of Monetary Policy: A Factor-Augmented Vector Autoregressive (FAVAR) Approach. Quarterly Journal of Economics 120(1), 387-422. doi:10.1162/0033553053327452. V
- Bernanke, Boivin, Eliasz (2004). Same title. Finance and Economics Discussion Series 2004-03, Federal Reserve Board. https://www.federalreserve.gov/pubs/feds/2004/200403/200403pap.pdf. Also NBER WP 10220, doi:10.3386/w10220. V
- Bernanke, Boivin (2003). Monetary Policy in a Data-Rich Environment. Journal of Monetary Economics 50(3), 525-546. M
- Stock, Watson (2002). Forecasting Using Principal Components from a Large Number of Predictors. JASA 97(460), 1167-1179. M
- Stock, Watson (2002). Macroeconomic Forecasting Using Diffusion Indexes. JBES 20(2), 147-162. M
- Bai, Ng (2002). Determining the Number of Factors in Approximate Factor Models. Econometrica 70(1), 191-221. M
- Bai, Ng (2006). Confidence Intervals for Diffusion Index Forecasts and Inference for Factor-Augmented Regressions. Econometrica 74(4), 1133-1150. M
- Boivin, Ng (2006). Are More Data Always Better for Factor Analysis? Journal of Econometrics 132(1), 169-194. M
- McCracken, Ng (2016). FRED-MD: A Monthly Database for Macroeconomic Research. JBES 34(4), 574-589. M
- Boivin, Giannoni, Mihov (2009). Sticky Prices and Monetary Policy: Evidence from Disaggregated US Data. AER 99(1), 350-384. M
- Boivin, Giannoni (2009). Global Forces and Monetary Policy Effectiveness. In Galí and Gertler (eds.), International Dimensions of Monetary Policy, University of Chicago Press. U (pages)
- Forni, Hallin, Lippi, Reichlin (2000). The Generalized Dynamic-Factor Model: Identification and Estimation. REStat 82(4), 540-554. M
- Forni, Hallin, Lippi, Reichlin (2005). The Generalized Dynamic Factor Model: One-Sided Estimation and Forecasting. JASA 100(471), 830-840. M
- Stock, Watson (2016). Dynamic Factor Models, Factor-Augmented Vector Autoregressions, and Structural Vector Autoregressions in Macroeconomics. Handbook of Macroeconomics 2A, 415-525. M
- Kilian (1998). Small-Sample Confidence Intervals for Impulse Response Functions. REStat 80(2), 218-230. M
- Koop, Korobilis (2010). Bayesian Multivariate Time Series Methods for Empirical Macroeconomics. Foundations and Trends in Econometrics 3(4), 267-358. M
- Sims (1992). Interpreting the Macroeconomic Time Series Facts: The Effectiveness of Monetary Policy. European Economic Review 36(5), 975-1000. M
- Christiano, Eichenbaum, Evans (1999). Monetary Policy Shocks: What Have We Learned and to What End? Handbook of Macroeconomics 1A, 65-148. M
- Hanson (2004). The "Price Puzzle" Reconsidered. Journal of Monetary Economics 51, 1385-1413. U (issue)
- Castelnuovo, Surico (2010). Monetary Policy, Inflation Expectations and the Price Puzzle. Economic Journal 120(549), 1262-1283. M

Lower bound and Sweden
- Gertler, Karadi (2015). Monetary Policy Surprises, Credit Costs, and Economic Activity. AEJ: Macroeconomics 7(1), 44-76. M
- Wu, Xia (2016). Measuring the Macroeconomic Impact of Monetary Policy at the Zero Lower Bound. JMCB 48(2-3), 253-291. M
- Krippner (2013). Measuring the Stance of Monetary Policy in Zero Lower Bound Environments. Economics Letters 118(1), 135-138. M
- De Rezende, Ristiniemi (2018). A Shadow Rate without a Lower Bound Constraint. Sveriges Riksbank Working Paper 355. V
- De Rezende, Ristiniemi (2023). Same title. Journal of Banking and Finance 146. U (article number, DOI)
- Di Casola, Stockhammar (2021). When Domestic and Foreign QE Overlap: Evidence from Sweden. Sveriges Riksbank Working Paper 404. V
- Sveriges Riksbank (2022). The Riksbank's Asset Purchases 2015-2022. Riksbank Studies no. 2, 21 December 2022. Authors per the Annual Report 2022: Andersson, Beechey, Gustafsson. V
- Almerud, Krygier, Lundvall, Njie (2024). Measuring Riksbank Monetary Policy: Shocks and Macroeconomic Transmission. Sveriges Riksbank Working Paper 445. V
- Laséen (2020). Monetary Policy Surprises, Central Bank Information Shocks, and Economic Activity in a Small Open Economy. Sveriges Riksbank Working Paper 396. V
- Iversen, Laséen, Lundvall, Söderström (2016). Real-Time Forecasting for Monetary Policy Analysis: The Case of Sveriges Riksbank. Sveriges Riksbank Working Paper 318. V
- Laséen, Lindé, Söderström (2022). How Much Is Inflation Affected by Monetary Policy? Riksbank Economic Commentary no. 13. V (listing only)
- Laséen, Nessén, Söderström (2025). The Quest for Nominal Stability. Sveriges Riksbank Economic Review 2025:1. V (listing only)
- Kolasa, Laséen, Lindé (2025). Unconventional Monetary Policies in Small Open Economies. CEPR Discussion Paper 20223. V (listing only)
- Ravn, Wilkins (2026). Riksbank Evaluation, 2015-2024. Report to the Riksdag Committee on Finance, 12 January 2026. V
- Riksbank Working Paper 365 (2019). The Interaction between Fiscal and Monetary Policies: Evidence from Sweden. U (authors)
- Sveriges Riksbank (2021). What Does Research Say about the Effects of Central Bank Balance Sheet Policies? Economic Commentary. U (author, number)

Small open economy
- Cushman, Zha (1997). Identifying Monetary Policy in a Small Open Economy under Flexible Exchange Rates. Journal of Monetary Economics 39(3), 433-448. M
- Mumtaz, Surico (2009). The Transmission of International Shocks: A Factor-Augmented VAR Approach. JMCB 41(s1), 71-100. doi:10.1111/j.1538-4616.2008.00199.x. V
- Bjørnland (2009). Monetary Policy and Exchange Rate Overshooting: Dornbusch Was Right After All. Journal of International Economics 79(1), 64-77. M
- Villani (2009). Steady-State Priors for Vector Autoregressions. Journal of Applied Econometrics 24(4), 630-650. M
- Adolfson, Laséen, Lindé, Villani (2008). Evaluating an Estimated New Keynesian Small Open Economy Model. JEDC 32(8), 2690-2721. M
- Potjagailo (2017). Spillover Effects from Euro Area Monetary Policy across Europe: A Factor-Augmented VAR Approach. Journal of International Money and Finance 72, 127-147. U (journal details)
- Boivin, Giannoni, Mojon (2009). How Has the Euro Changed the Monetary Transmission Mechanism? NBER Macroeconomics Annual 2008, vol. 23. U (pages)
- Lindé (2003). Riksbank Working Paper 153 on Swedish monetary policy shocks. U (number, title)

Central bank communication and text
- Hansen, McMahon (2016). Shocking Language: Understanding the Macroeconomic Effects of Central Bank Communication. Journal of International Economics 99(S1), S114-S133. M
- Hansen, McMahon, Prat (2018). Transparency and Deliberation within the FOMC: A Computational Linguistics Approach. QJE 133(2), 801-870. M
- Apel, Blix Grimaldi (2014). How Informative Are Central Bank Minutes? Review of Economics 65(1), 53-76. doi:10.1515/roe-2014-0104. Working paper: Riksbank WP 261 (2012). V
- Apel, Blix Grimaldi, Hull (2022). How Much Information Do Monetary Policy Committees Disclose? Evidence from the FOMC's Minutes and Transcripts. JMCB 54(5), 1459-1490. doi:10.1111/jmcb.12885. V
- Shapiro, Wilson (2022). Taking the Fed at its Word: A New Approach to Estimating Central Bank Objectives using Text Analysis. Review of Economic Studies 89(5), 2768-2805. doi:10.1093/restud/rdab094. V
- Gentzkow, Kelly, Taddy (2019). Text as Data. Journal of Economic Literature 57(3), 535-574. M
- Loughran, McDonald (2011). When Is a Liability Not a Liability? Textual Analysis, Dictionaries, and 10-Ks. Journal of Finance 66(1), 35-65. M
- Araci (2019). FinBERT: Financial Sentiment Analysis with Pre-trained Language Models. arXiv:1908.10063. M
- Huang, Wang, Yang (2023). FinBERT: A Large Language Model for Extracting Information from Financial Text. Contemporary Accounting Research 40(2), 806-841. M
- Baker, Bloom, Davis (2016). Measuring Economic Policy Uncertainty. QJE 131(4), 1593-1636. M
- Gorodnichenko, Pham, Talavera (2023). The Voice of Monetary Policy. AER 113(2), 548-584. doi:10.1257/aer.20220129. V
- Blinder, Ehrmann, Fratzscher, De Haan, Jansen (2008). Central Bank Communication and Monetary Policy: A Survey of Theory and Evidence. Journal of Economic Literature 46(4), 910-945. doi:10.1257/jel.46.4.910. M
- Bank for International Settlements. Central bank speeches (bulk download). https://www.bis.org/cbspeeches/download.htm. Cite the years used and the access date. V
- Recent LLM work, all U, do not cite until authors, title and venue are verified: Hansen and Kazinnik, "Can ChatGPT Decipher Fedspeak?"; BIS Working Paper 1215 (2024) on central bank language models; BIS Working Paper 1231 (2024), "Monetary Policy in the News"; arXiv:2505.09083.

Forecast evaluation and machine learning
- Diebold, Mariano (1995). Comparing Predictive Accuracy. JBES 13(3), 253-263. M
- Harvey, Leybourne, Newbold (1997). Testing the Equality of Prediction Mean Squared Errors. International Journal of Forecasting 13(2), 281-291. M
- Giacomini, White (2006). Tests of Conditional Predictive Ability. Econometrica 74(6), 1545-1578. M
- Hansen, Lunde, Nason (2011). The Model Confidence Set. Econometrica 79(2), 453-497. M
- Clark, McCracken (2001). Tests of Equal Forecast Accuracy and Encompassing for Nested Models. Journal of Econometrics 105(1), 85-110. M
- Clark, West (2007). Approximately Normal Tests for Equal Predictive Accuracy in Nested Models. Journal of Econometrics 138(1), 291-311. M
- Goulet Coulombe, Leroux, Stevanovic, Surprenant (2022). How Is Machine Learning Useful for Macroeconomic Forecasting? Journal of Applied Econometrics 37(5), 920-964. doi:10.1002/jae.2910. V
- Goulet Coulombe, Leroux, Stevanovic, Surprenant (2021). Macroeconomic Data Transformations Matter. International Journal of Forecasting 37(4), 1338-1354. V
- Kotchoni, Leroux, Stevanovic (2019). Macroeconomic Forecast Accuracy in a Data-Rich Environment. Journal of Applied Econometrics 34(7), 1050-1072. doi:10.1002/jae.2725. V
- Medeiros, Vasconcelos, Veiga, Zilberman (2021). Forecasting Inflation in a Data-Rich Environment: The Benefits of Machine Learning Methods. JBES 39(1), 98-119. M
- Bańbura, Giannone, Reichlin (2010). Large Bayesian Vector Auto Regressions. Journal of Applied Econometrics 25(1), 71-92. M
- Litterman (1986). Forecasting with Bayesian Vector Autoregressions: Five Years of Experience. JBES 4(1), 25-38. M
- Doan, Litterman, Sims (1984). Forecasting and Conditional Projection Using Realistic Prior Distributions. Econometric Reviews 3(1), 1-100. M
- Croushore, Stark (2001). A Real-Time Data Set for Macroeconomists. Journal of Econometrics 105(1), 111-130. M

Data documentation
- Statistics Sweden (2017). Beskrivning av KPIF-måtten. https://www.scb.se/contentassets/247ec9d912aa457fa9f656428809882e/beskrivning-av-kpif-matten.pdf. V
- Sveriges Riksbank. SWEA API v1. https://api.riksbank.se/swea/v1/. Cite the access date. V
- European Commission, DG ECFIN. The Joint Harmonised EU Programme of Business and Consumer Surveys: User Guide. https://economy-finance.ec.europa.eu/system/files/2023-02/bcs_user_guide.pdf. Confirm the edition date. V
