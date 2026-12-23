# favar-text-factor

Factor-augmented VARs (FAVARs) for the United States and Sweden, in the style of Bernanke, Boivin and Eliasz, extended with monthly factors built from central bank speeches. A FAVAR sums up a large set of monthly series in a few factors and models them together with the policy rate. The US model replicates Bernanke, Boivin and Eliasz (QJE 2005) on current FRED-MD data. The Swedish model has 99 monthly series from 2001 to 2026 and a block of euro area variables that Swedish shocks do not affect. Speeches by the Riksbank, the ECB and the Federal Reserve are scored for hawkishness and tone and tested against policy decisions, yields and labels, and the hawkishness score is added to the FAVARs. A preregistered out-of-sample comparison sets a small forecasting FAVAR against an autoregression, a diffusion index model, a Bayesian VAR and three machine learning models.

- Report (PDF, draft): [report/report.pdf](report/report.pdf)
- Dashboard: https://emildavidzzon.github.io/favar-text-factor/

## Who did what

Emil Fekete Davidsson chose the project, made the decisions recorded in the [decisions log](docs/SPEC.md) and wrote the 13 interpretation paragraphs of the report: one each in the abstract and the introduction, seven in the results, and four in the discussion and the conclusion. Claude, Anthropic's AI model, wrote the code, ran the analyses and drafted the remaining text, this page included. It also checked the 13 paragraphs against the results and suggested corrections. Some choices came up while Claude worked unattended. A written protocol settled those, and the log names the rule behind most of them. Nearly all the commits are Claude's, so GitHub's list of contributors does not show who did what.

## Headline results

As of 23 December 2026. The day before, an audit of the code, also done by Claude, found nine errors in the calculations, and the results they touch were computed again. The report's appendix has the numbers before and after the corrections, and the decisions log gives the reason for each. The report has the tables, the bands and the caveats.

- **Speech factor.** In the months just before a policy rate change, the dictionary hawkishness score separates hikes from cuts (AUC: Riksbank 0.75, ECB 0.85, Fed 0.61, where the 95% interval includes 0.5). The sign of the last change, a rule that needs no speeches, does about as well or better (0.81, 0.84 and 0.86). The BIS collection behind the score also holds press statements, interviews and hearings, and on speeches alone the values are 0.74, 0.79 and 0.56. Adding the score to the FAVAR leaves the identified shock almost unchanged (correlation 0.98 in Sweden, 0.99 in the US) and improves no forecast significantly in the preregistered comparison. All validation labels were made by Claude, not by human annotators; [docs/labelling_instructions.md](docs/labelling_instructions.md) says how to add human ones.
- **US replication.** On the November 2026 FRED-MD vintage the two-step FAVAR comes close to the published results. For 13 of the 14 comparable series the share of variance explained by the factors and the funds rate is within 0.1 of the paper's Table I. Part of that match is built in. The paper's text says K+M principal components in the first step, and only its passage on normalisation allows the first K. K was kept here because it fits the published table best; the two ways to use K+M give 11 and 10 of 14. Industrial production falls further than in the paper, and the fall in consumer prices depends on the number of lags: with the paper's 13 it is there, with 6 it is gone.
- **Forecasts, Sweden.** Over 2013 to 2026 the FAVAR has a lower error than the autoregression for inflation and unemployment at every horizon, and a higher one for industrial production 3, 6 and 12 months ahead (by 7, 5 and 20 per cent). All of the gain comes from forecasts made since 2020; before that its error for inflation and unemployment is higher at every horizon. The two tests disagree about these eight gains: Clark-West, which asks whether the extra predictors would help if the parameters were known, rejects at 5 per cent in seven of them, and Diebold-Mariano, which compares the errors as they are, in one. The forecasts use today's data at every origin, not the data published at the time, and the inflation outcome is CPIF adjusted for seasonal variation by this project.
- **Forecasts, US.** The random forest and LightGBM do best for inflation 6 and 12 months ahead. By the Diebold-Mariano test the gains of the random forest there are significant (p-values 0.03 and 0.02) and those of LightGBM are not. Of the 72 Diebold-Mariano tests against the autoregression one more rejects: the FAVAR has a 32 per cent higher error for industrial production 12 months ahead. The speech factor improves no forecast significantly. This depends on one origin in the pandemic, May 2020, where the forecasts of the model without speeches explode for all three targets and those of the model with speeches for inflation. Without it 7 of the 12 tests have a p-value below 0.10, and four are below 0.05. Leaving out only the next origin, June 2020, where both models' forecasts for unemployment explode, changes no verdict. Without both it is again 7, and three are below 0.05: industrial production one, three and six months ahead (0.011, 0.007 and 0.036). Over the origins before 2020 none is below 0.05. These three gains are small (1 to 2 per cent), the origins were left out after the results were known, and the p-values are not adjusted for 12 tests. They also depend on how the gaps in the panel are filled. That step has several solutions. With the one that fits best at each origin the p-values are 0.008, 0.017 and 0.034, and with another one that fits about as well 0.02, 0.04 and 0.07.
- **Sweden, main result.** With the policy rate as indicator, six two-step runs without speeches on the full sample are stable (two of them are the same model), and none has a 90 per cent band that excludes zero for GDP, industrial production, CPIF or the krona. In all six unemployment falls significantly in the month of the shock, which is not what a tightening should do. The first main run used the 2-year government bond yield and has an explosive VAR (largest root 1.025). Under a stability rule added after that run, the main result uses the policy rate (largest root 0.980). The selection was not blind; the decisions log says why.
- **Sweden, what does not fit.** Two runs of the first round, with the 2-year yield, are also stable and do have significant responses. With two lags the krona is stronger for four years; without the euro area block GDP and industrial production are higher in months 1 to 5. In both unemployment is lower for two years or more. A third, the FAVAR with speeches of that day, had a root of 0.997 and a stronger krona as well; with the corrected code its root is 1.0001. Runs with the policy rate replaced all three on 19 December, and until 23 December neither this page nor the report said that they had significant responses. On data up to 2014 the main specification shows a significant fall in GDP (38 of 49 horizons) and industrial production (34); against the euro the krona weakens at 13, by a narrow margin. The bootstrap of the main tables lets Swedish factors move the euro area series a little. With one that keeps them out, as the model assumes, the run with five factors has a band that excludes zero for the krona index (KIX) at 23 horizons and for the euro at 32. Local projections have the opposite signs for CPIF and KIX after three years, and their band for GDP lies below zero in 27 of 49 months, though these bands are too narrow. One-step estimation without the euro area block gives bands that exclude zero at 42 horizons for GDP, 41 for KIX and 6 for CPIF. They are too narrow as well, because the original paper's factor draw is an approximation: with an exact draw they are 1.8 times as wide and the counts are 20, 15 and 0. The one-step counts also move a little with the random draws (with the linear algebra library set to another type of processor, 36 for KIX and 2 for CPIF).
- **Sweden, signs and sizes.** From month 16 on the stable runs with the policy rate agree on the signs for GDP, CPIF and the krona. But both signs and sizes depend on how a few cells in the panels are filled, nearly all of them emptied by this project's outlier rule, above all nine cells of the euro area panel, five of them in April 2020. With three factors in that step instead of eight and four, the main estimate for GDP after two years is -0.28 per cent instead of -1.08, and the signs vary between the stable runs.

## Forecast targets and units

Every forecast, in the report, on the dashboard and in the live ledger, is a transformed rate, not a level:

| target | series (US / Sweden) | what is forecast | unit |
|---|---|---|---|
| `ip` | INDPRO / IP_BD | industrial production, average annualised growth over the h months ahead: 1200 times the log change, divided by h | per cent |
| `inflation` | CPIAUCSL / CPIF | CPI inflation, average annualised rate over the h months ahead, same formula | per cent |
| `unemployment` | UNRATE / LFS_UNEMP_RATE | change in the unemployment rate over the h months ahead | percentage points |

At h = 1 the growth targets are annualised monthly rates. A Swedish IP forecast of 26.94 at h = 1 therefore means growth of about 2.2 per cent from one month to the next, annualised; it is not an index level. The RMSE of the autoregression in the result tables is in the same units; the other models' columns are ratios to it.

The live ledger (`live/forecasts.csv`) holds the frozen models' forecasts for each new monthly origin; [live/README.md](live/README.md) describes its columns and rules. Of the first 164 rows, 143 were written before their outcome was published. The other 21 are the US forecasts one month ahead, for 3 targets and 7 models. They were written on 19 December 2026, when the November figures were already out: unemployment on 4 December, consumer prices on 10 December and industrial production on 16 December. The check for a published outcome looked only in the FRED-MD file behind the forecasts, which ends in October. The models did not see the November figures, but a row dated after its outcome proves nothing, so the 21 rows stay in the ledger and are not scored. Before it writes a US row the ledger now asks FRED whether the outcome is out. All 164 rows come from the code as it was before the corrections of 22 December.

## How to reproduce

Python 3.12; the dependencies are pinned in `requirements.txt`.

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt
export OMP_NUM_THREADS=1
```

One thread matters: on a machine with four cores the Swedish FAVAR takes about two minutes that way, and with the default it had not finished after 44 while the machine was busy. The FRED API key is read from the environment variable `FRED_API_KEY`. Then, in order:

```bash
.venv/bin/python -m src.fetch.fred_md && .venv/bin/python -m src.models.run_us_bbe
.venv/bin/python -m src.fetch.sweden && .venv/bin/python -m src.fetch.euro_area && .venv/bin/python -m src.panel.run_sweden_panel
.venv/bin/python -m src.models.run_sweden_favar && .venv/bin/python -m src.models.run_lp
.venv/bin/python -m src.text.run_text --no-finbert && .venv/bin/python -m src.text.validate && .venv/bin/python -m src.text.validity
.venv/bin/python -m src.models.run_text_favar
.venv/bin/python -m src.eval.run_forecasts --country sweden && .venv/bin/python -m src.eval.run_forecasts --country us && .venv/bin/python -m src.eval.evaluate
.venv/bin/python -m src.models.run_us_extension && .venv/bin/python -m src.models.run_subsample && .venv/bin/python -m src.models.run_gibbs --jobs 4
.venv/bin/python -m src.models.run_added --jobs 4 && .venv/bin/python -m src.models.run_first_round && .venv/bin/python -m src.text.policy_added
.venv/bin/python -m src.eval.added && .venv/bin/python -m src.eval.added_filling --jobs 4 && .venv/bin/python -m src.report.disclosures
.venv/bin/python -m src.report.rerender && .venv/bin/python -m src.report.generate && .venv/bin/python -m src.report.site_data && make -C report
.venv/bin/python -m pytest -o addopts=""
```

The last step but one builds the PDF and needs LaTeX with `latexmk`. `--no-finbert` keeps the tone scores that are in the repository, and newer speeches get none. No FAVAR uses the tone. To compute it for them too, install FinBERT's requirements and leave the option out:

```bash
uv pip install --python .venv/bin/python torch==2.16.0 --index-url https://download.pytorch.org/whl/cpu
uv pip install --python .venv/bin/python -r requirements-text.txt
```

How close will you get?

- **Forecasts: nothing is computed again unless you ask for it.** The forecasts of the comparison are in the repository, one file for each origin, and `run_forecasts` skips every origin that has a file. As long as November 2026 is the newest FRED-MD file it computes nothing in a fresh clone, and says so. `evaluate` makes the tables from the stored forecasts, but it takes the outcomes from the data you downloaded, so the Swedish tables move with every revision and the US ones with a newer FRED-MD file. To compute an origin again, delete its file in `reports/results/forecasts/`. All 488 take hours.
- **US: the same numbers, on the same vintage.** The US scripts read the newest FRED-MD file. With `--vintage 2026-11`, which `run_us_bbe`, `run_us_extension`, `run_gibbs`, `run_text_favar`, `run_added` and `disclosures` accept, they use the one behind the published results. The one-step estimates (`run_gibbs`) differ somewhat between types of processor.
- **Speeches: the same hawkishness scores** for every speech in the BIS files.
- **Sweden: close, not equal.** Statistics Sweden and Eurostat revise their data, the interfaces used here return only the current version, and each new month changes the seasonal adjustment a little. The corrected results of 22 December 2026 were computed on files frozen that day. The files are not in the repository; `data/frozen_2026-12-22.sha256` has their hashes, and `python tools/frozen.py <module>` checks them and runs a module on them without network access. With `--partial` it accepts that files are missing; the Swedish models, for example, need only a small part of the 240 MB. The hashes of each Swedish panel are kept in `reports/results/sweden_panel_freezes/`.
- **The report.** For some of its sentences `src.report.generate` checks that the results still support them. If they do not, it stops and says which.

## What runs when

The daily job (`.github/workflows/daily.yml`) runs a part of these steps and commits only what changed.

- **Every day:** the downloads, the scores of new speeches and their comparison with the labels, the live ledger, and the tables, the report and the dashboard, built from the saved results. The wording of the 13 interpretation paragraphs stays as it is, so `src.report.claims` compares their main claims with the results. If one no longer holds, the dashboard says so and names the paragraphs, and the update goes on.
- **When a new FRED-MD vintage or a new month of Swedish consumer prices has arrived:** the US replication, the Swedish panel with its FAVARs, the stability rule and the local projections, and the FAVARs with speech factors. They are published together. If one of them fails, all of them stay as they were.
- **Only by hand:** the tests of the scores against decisions and yields, the preregistered forecast comparison, the US extension, the one-step estimates, the runs before and after 2015, and the checks that the report marks as added after the results.
- **Not part of a rerun:** `src.report.corrections` (the results before and after the corrections of 22 December), `src.models.check_first_step` and `src.models.compare_bbe_figure` (comparisons with the paper), `src.text.label_sample` and `src.text.agreement` (the second label sample, and human labels against Claude's), and `src.eval.live` (the live ledger, which the daily job runs).

The samples of the models end in a month that is set in `config/`: August 2001 and December 2007 for the US replication, September 2026 for the Swedish models and the FAVARs with speeches. A new month of data is not added to them, but it can still change the results: earlier data are revised, speeches from the sample months can appear late, and the seasonal adjustment of the Swedish series uses every month there is. The report prints the days on which the models were last estimated.

If a step of the update fails, the job commits what worked and then ends with an error, and the dashboard names the step. The dashboard also says when its last update is more than two days old. If something is merged into `main` while the job runs, `scripts/commit_daily.sh` rebases its commit onto the new `main`. If the two conflict, it pushes nothing and queues one fresh run. If they do not, that day's outputs still come from the code before the merge. After merging into `main`, `scripts/verify_deploy.sh` checks the repository settings, the latest daily run, whether it committed, and that the dashboard and the report PDF are online. A check it cannot run (no admin rights, no network) is reported as "could not check", not as a problem.

## Documentation

- [docs/SPEC.md](docs/SPEC.md): the plan, and the decisions log with the choices made along the way and the reasons for them. The report has a short table of the entries that matter for how the results are read.
- [config/preregistration.yaml](config/preregistration.yaml): the forecast comparison as it was fixed in this repository before it was run. It is not in a public registry.
- [live/README.md](live/README.md): columns and rules of the live ledger.
- [docs/READING_LIST.md](docs/READING_LIST.md): every reference the report cites, with its DOI if it has one and what the citation was checked against.
- [docs/labelling_instructions.md](docs/labelling_instructions.md): how the second 150 speeches were labelled, and how to add human labels.
- [docs/archive/](docs/archive/): working documents of the build, no longer kept up to date.

## Data sources and terms

Raw downloads are not committed; `data/raw/MANIFEST.csv` lists the downloads of the build and of the daily job with date, address and checksum. The data stay under their sources' terms:

- FRED and FRED-MD, Federal Reserve Bank of St. Louis (US panel, Fed target rate, US 2-year yield, OECD share prices for Sweden)
- Statistics Sweden (SCB), PxWeb API (Swedish panel)
- Sveriges Riksbank, SWEA API and the event study database published with Working Paper 445 (rates, exchange rates, high-frequency surprises)
- Eurostat and the ECB Data Portal (euro area panel, surveys, ECB rates and yields)
- Federal Reserve Bank of Atlanta (Wu-Xia shadow rate)
- BIS, central bankers' speeches, from the bulk download files and, for recent speeches, the BIS website; the BIS allows use for non-commercial purposes. The repository keeps scores, metadata and links, not the speech text.
- FinBERT tone model, `yiyanghkust/finbert-tone` on Hugging Face

Only the BIS terms were checked in this build. Check the other providers' terms before reusing their data.

The BIS refreshes its yearly bulk files of speeches in batches, weeks or months behind its website. On 19 December 2026 the newest speech in them had been published on 30 September. So the daily run also reads the BIS speech listing for anything published after the newest bulk speech. From the turn of 2026 to 2027 on it reads the listing for the days between the old year's file and the new one as well, because the BIS posts a new file some time into the year. Nine speeches published from 3 to 17 February 2026 are in neither of the two files and are not in the corpus. A new speech's text comes from its PDF, or from its web page when there is no PDF, which is what the bulk files hold for speeches in the current URL format. The run sends one request per second with a user agent that names the project, and downloads each speech once. Speeches already in the bulk files are dropped by URL and by text. The rest are scored with the same frozen pipeline, and `data/scores/speech_scores.csv` records where each one came from (`source`: `bulk` or `listing`). When the bulk files catch up, their version replaces the website's.

## Licence

The code is released under the MIT licence ([LICENSE](LICENSE)). Data, speech texts and models from the sources above are not covered by it and remain under their providers' terms.
