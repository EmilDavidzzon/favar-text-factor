# favar-text-factor

Factor-augmented VARs (Bernanke, Boivin and Eliasz 2005) for the US and Sweden, extended with a monthly factor built from central bank speeches. The full build plan is in [docs/SPEC.md](docs/SPEC.md).

Status: Phase 1 (US replication of the BBE two-step FAVAR on FRED-MD) is done, see [reports/us_bbe_phase1.md](reports/us_bbe_phase1.md). Phase 2 (the Swedish panel) is at its checkpoint: [reports/panel_report.md](reports/panel_report.md) lists the judgment calls and the policy indicator proposal.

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
