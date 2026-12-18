# favar-text-factor

Factor-augmented VARs (Bernanke, Boivin and Eliasz 2005) for the US and Sweden, extended with a monthly factor built from central bank speeches. The full build plan is in [docs/SPEC.md](docs/SPEC.md).

Status: all phases built; the later ones by an unattended run that followed `docs/RUNBOOK.md` (progress in `docs/PROGRESS.md`, every decision and its rule in the decisions log of `docs/SPEC.md`).

- Phase 1, US replication: [reports/us_bbe_phase1.md](reports/us_bbe_phase1.md)
- Phase 2, Swedish panel: [reports/panel_report.md](reports/panel_report.md)
- Phases 3 to 6, Swedish FAVAR, speech factors, preregistered forecasts: results in `reports/results/`, figures in `reports/figures/`
- Report: `report/` (LaTeX, built with `make -C report`)
- Dashboard: `site/` (static, reads `site/data/*.json`)

## Setup

Python 3.12. Dependencies are pinned in `requirements.txt`.

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt
```

Data downloads that need a FRED API key read it from the environment variable `FRED_API_KEY` (locally from a gitignored `.env` file). FRED-MD itself needs no key.

## Layout

```
config/          series lists, tcodes, model specs
data/raw/        cached downloads, one folder per download date (gitignored, see MANIFEST.csv)
data/processed/  rebuilt panels (gitignored)
docs/            build spec
src/fetch/       one module per data source
src/panel/       transformations, outliers, missing values
src/models/      factors, FAVAR
src/text/        speech scraping and scoring (later phase)
src/eval/        forecast evaluation (later phase)
reports/         write-ups and figures
site/            dashboard (later phase)
tests/
```

## Running Phase 1

```bash
.venv/bin/python -m src.fetch.fred_md          # download current FRED-MD and all vintages
.venv/bin/python -m src.models.run_us_bbe      # estimate the US FAVARs (about 3 minutes), write figures and CSVs to reports/
.venv/bin/python -m pytest
```

To put our figures next to the paper's (output goes to the gitignored `reports/local/`, needs poppler's `pdftoppm`):

```bash
.venv/bin/python -m src.models.compare_bbe_figure --pdf /path/to/bbe-paper.pdf
```

## Running Phase 2

```bash
.venv/bin/python -m src.fetch.sweden            # download the Swedish series from SCB, the Riksbank and Eurostat (about 4 minutes)
.venv/bin/python -m src.panel.run_sweden_panel  # build the panel; write figures, CSVs and reports/sweden_panel_summary.md
```

## Running Phases 3 to 6

```bash
.venv/bin/python -m src.fetch.euro_area            # euro area panel for the foreign block
.venv/bin/python -m src.models.run_sweden_favar    # Swedish open-economy FAVAR, main and robustness runs
.venv/bin/python -m src.text.run_text              # BIS speeches: dictionary scores and FinBERT tone (resumes by year)
.venv/bin/python -m src.text.validate              # agreement with the 150 validation labels
.venv/bin/python -m src.models.run_text_favar      # FAVAR with speech factors, US and Sweden
.venv/bin/python -m src.eval.run_forecasts --country sweden   # preregistered forecasts, one file per origin
.venv/bin/python -m src.eval.run_forecasts --country us
.venv/bin/python -m src.eval.evaluate              # tests and tables
.venv/bin/python -m src.report.generate            # report/generated/
.venv/bin/python -m src.report.site_data           # site/data/
make -C report
```

FinBERT needs the packages in `requirements-text.txt` and a CPU build of torch.

## Automation

`.github/workflows/daily.yml` runs `python -m src.automation.daily` every day: it fetches all sources, scores new speeches, writes live forecasts to the append-only ledger in `live/` at each new monthly origin and scores them when outcomes arrive, re-estimates the models when monthly data change, regenerates the report and the dashboard data, builds the PDF and commits only if something changed. The only secret is `FRED_API_KEY`. `.github/workflows/pages.yml` publishes `site/`.
