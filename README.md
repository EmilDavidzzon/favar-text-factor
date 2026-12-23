# favar-text-factor

Factor-augmented VARs in the style of Bernanke, Boivin and Eliasz for the United States and Sweden, extended with monthly factors built from central bank speeches. The US model replicates their FAVAR (QJE 2005) on current FRED-MD data. The Swedish model has 99 monthly series from 2001 to 2026 and a block-exogenous euro area block. Speeches by the Riksbank, the ECB and the Federal Reserve are scored for hawkishness and tone, tested against policy decisions, yields and labels, and added to the FAVARs, and every model's forecasts are compared in a preregistered out-of-sample exercise. Data, models, report and dashboard are updated by a daily GitHub Actions workflow.

- Report (PDF, draft): [report/report.pdf](report/report.pdf)
- Dashboard: https://emildavidzzon.github.io/favar-text-factor/ (live once GitHub Pages is switched on for this repository)

## Headline results

As of 22 December 2026, after an audit of the code found nine errors that affected results. The report's appendix has the numbers before and after the corrections, and the decisions log gives the reason for each. The report has the tables, the bands and the caveats.

- **Speech factor.** In the months just before a policy rate change, the dictionary hawkishness score separates hikes from cuts (AUC: Riksbank 0.75, ECB 0.85, Fed 0.61, where the 95% interval includes 0.5). The sign of the last change, a rule that needs no speeches, does about as well or better (0.81, 0.84 and 0.86). Adding the score to the FAVAR leaves the identified shock almost unchanged (correlation 0.98 in Sweden, 0.99 in the US) and improves no forecast significantly in the preregistered comparison. All validation labels were made by Claude, not by human annotators. Human labels are optional future work: `data/scores/human_labels_template.csv` holds 100 speeches to label, and `python -m src.text.agreement` compares them with the Claude labels.
- **US replication.** On the November 2026 FRED-MD vintage the two-step FAVAR reproduces the published results: for 13 of the 14 comparable series the share of variance explained by the factors and the funds rate is within 0.1 of the paper's Table I (the working paper's Table 1 has the same values).
- **Forecasts.** In Sweden the FAVAR has a lower error than the autoregression for inflation and unemployment at every horizon over 2013 to 2026, but all of the gain comes from forecasts made since 2020; before that its error is higher at every horizon. In the US the random forest and LightGBM do best for inflation 6 and 12 months ahead. By the Diebold-Mariano test few models differ significantly from the autoregression, and in the preregistered comparison the speech factor improves no forecast significantly. In the US that depends on two origins, May and June 2020, at which both models in the comparison explode. Without them its gain for industrial production one, three and six months ahead has p-values of 0.011, 0.007 and 0.036, but it is small (1 to 2 per cent), the origins were left out after the results were known, and the p-values are not adjusted for 12 tests. They also depend on how the gaps in the panel are filled. That step has several solutions, and with another one that fits about as well the p-values are 0.02, 0.04 and 0.07.
- **Sweden.** In the main tables, which use the full sample, no stable two-step run has a 90 per cent band that excludes zero for GDP, industrial production, CPIF or the krona. With a restricted bootstrap, added as a check, the run with five factors has one for the krona index (KIX) at 23 of 49 horizons. On data up to 2014 the main specification does show a significant fall in GDP (38 horizons) and industrial production (34). For CPIF and KIX it shows none, and against the euro the krona weakens at 13 horizons, by a narrow margin. That run was added after the results were known. One-step estimation without the euro area block does give bands that exclude zero, at 42 of 49 horizons for GDP, 41 for the krona and 6 for CPIF. Those bands are too narrow, because the original paper's factor draw is an approximation: with an exact draw they are 1.8 times as wide and the counts are 20, 15 and 0. The counts also move a little with the random draws (on another type of processor 36 for the krona and 2 for CPIF). The first main run, with the 2-year government bond yield as policy indicator, has an explosive VAR (largest root 1.025); under a stability rule added after that run, the main result uses the policy rate (largest root 0.980), and local projections disagree with it on CPIF and the krona. From month 16 on, the stable runs agree on the signs for all three, but both signs and size depend on how a few empty cells in the panels are filled, above all nine cells of the euro area panel, five of them in April 2020: with three factors in that step instead of eight and four, the main estimate for GDP after two years is -0.28 per cent instead of -1.08, and the signs vary between the stable runs. The selection under the rule was not blind; the decisions log says why.

## Forecast targets and units

Every forecast, in the report, on the dashboard and in the live ledger, is a transformed rate, not a level:

| target | series (US / Sweden) | what is forecast | unit |
|---|---|---|---|
| `ip` | INDPRO / IP_BD | industrial production, average annualised growth over the h months ahead: 1200 times the log change, divided by h | per cent |
| `inflation` | CPIAUCSL / CPIF | CPI inflation, average annualised rate over the h months ahead, same formula | per cent |
| `unemployment` | UNRATE / LFS_UNEMP_RATE | change in the unemployment rate over the h months ahead | percentage points |

At h = 1 the growth targets are annualised monthly rates. A Swedish IP forecast of 26.94 at h = 1 therefore means growth of about 2.2 per cent from one month to the next, annualised; it is not an index level. The RMSE of the autoregression in the result tables is in the same units; the other models' columns are ratios to it.

The live ledger (`live/forecasts.csv`) holds the frozen models' forecasts for each new monthly origin; [live/README.md](live/README.md) describes its columns and rules. Of the first 164 rows, 143 were written before their outcome was published. The other 21 are the US forecasts one month ahead, for 3 targets and 7 models. They were written on 19 December 2026, when the November figures were already out: unemployment on 4 December, consumer prices on 10 December and industrial production on 16 December. The check for a published outcome looked only in the FRED-MD file behind the forecasts, which ends in October. The models did not see the November figures, but a row dated after its outcome proves nothing, so the 21 rows stay in the ledger and are not scored. Before it writes a US row the ledger now asks FRED whether the outcome is out.

## How to reproduce

Python 3.12; dependencies are pinned in `requirements.txt` (FinBERT also needs `requirements-text.txt` and a CPU build of torch).

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt
```

The FRED API key is read from the environment variable `FRED_API_KEY`. Then, in order:

```bash
.venv/bin/python -m src.fetch.fred_md && .venv/bin/python -m src.models.run_us_bbe
.venv/bin/python -m src.fetch.sweden && .venv/bin/python -m src.fetch.euro_area && .venv/bin/python -m src.panel.run_sweden_panel
.venv/bin/python -m src.models.run_sweden_favar && .venv/bin/python -m src.models.run_lp
.venv/bin/python -m src.text.run_text && .venv/bin/python -m src.text.validate && .venv/bin/python -m src.text.validity
.venv/bin/python -m src.models.run_text_favar
.venv/bin/python -m src.eval.run_forecasts --country sweden && .venv/bin/python -m src.eval.run_forecasts --country us && .venv/bin/python -m src.eval.evaluate
.venv/bin/python -m src.models.run_us_extension && .venv/bin/python -m src.models.run_subsample && .venv/bin/python -m src.models.run_gibbs --jobs 4
.venv/bin/python -m src.models.run_added --jobs 4 && .venv/bin/python -m src.text.policy_added && .venv/bin/python -m src.eval.added && .venv/bin/python -m src.eval.added_filling --jobs 4
.venv/bin/python -m src.report.generate && .venv/bin/python -m src.report.site_data && make -C report
.venv/bin/python -m pytest -o addopts=""
```

The results of 22 December 2026 were computed on input files frozen that day. The files are not in the repository; `data/frozen_2026-12-22.sha256` has their hashes, and `python tools/frozen.py <module>` runs a module on them without network access. New downloads give slightly different numbers.

The reproducibility appendix of the report lists the steps with what each produces. Every choice made along the way, and the rule behind it, is in the decisions log in [docs/SPEC.md](docs/SPEC.md). `.github/workflows/daily.yml` runs the whole chain every day and commits only what changed. If a step of the update fails, the job commits what worked and then ends with an error, and the dashboard names the step. The dashboard also says when its last update is more than two days old. If something is merged into `main` while it runs, `scripts/commit_daily.sh` rebases its commit onto the new `main`, or, when both changed the same files, queues one fresh run instead of pushing outputs built from the old code. After merging into `main`, `scripts/verify_deploy.sh` checks the repository settings, the latest daily run, whether it committed, and that the dashboard and the report PDF are online. A check it cannot run (no admin rights, no network) is reported as "could not check", not as a problem.

## Documentation

- Reading list: [docs/READING_LIST.md](docs/READING_LIST.md) gives every reference the report cites, with its DOI and the open version each citation was checked against.

## Data sources and terms

Raw downloads are not committed; `data/raw/MANIFEST.csv` lists each download with its date, address and checksum. The data stay under their sources' terms:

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
