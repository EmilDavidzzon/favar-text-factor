# Status

As of 20 December 2026, 11:00 UTC. The earlier handovers are in the git history of this file.

## What is live

- `main` holds PRs 5 to 7 (citations checked against full texts, the QJE comparison, author names, forecast units, the fix for daily runs that overlap a merge, this status) and the daily update of 20 December (commit 7a17eb2).
- The dashboard, https://emildavidzzon.github.io/favar-text-factor/, was redeployed from that commit at 10:46 UTC; the deployment reports success. The build session cannot open github.io, so the page itself was checked only by rendering `site/` locally, and `scripts/verify_deploy.sh` could not check the site, the workflow permissions, the Pages source or the `FRED_API_KEY` secret from there.
- The report is `report/report.pdf`, copied to the site as `report.pdf`.
- Speech corpus: 6,017 Riksbank, ECB and Fed speeches, the newest given on 16 December 2026. Speeches after the newest BIS bulk file (30 September) come from the BIS website. October to December 2026: ECB 12, 10 and 7; Fed 6, 12 and 6; Riksbank 0, 0 and 1. The ECB and Fed factors move every month; the Riksbank factor carries September's value through October and November, because the BIS lists no Riksbank speech for those months.
- Live ledger: 164 forecasts at origin 2026-11 for both countries, none scored yet (`live/README.md` gives the units).
- Settled on 20 December: plain K stays the main US first step, and the two K + M readings are robustness runs (decisions log, 20 December, item 4).

## What runs by itself

- `daily-update`, every day at 04:17 UTC (GitHub often starts it hours late; on 20 December at 10:09): fetches the data and new speeches, scores them, writes live forecasts at a new monthly origin and scores those whose outcome is out, re-estimates the FAVARs only when a new FRED-MD vintage or Swedish month arrives, rebuilds the report and the site data, runs the tests and commits if anything changed. If something is merged into `main` while it runs, it rebases its commit, or queues one fresh run when both changed the same files.
- `pages` redeploys the site after every successful daily run and on every push to `main` that touches `site/`.
- `tests` runs on every pull request and every push to `main`.

## What is left for you

1. Rewrite the 13 draft paragraphs with `docs/REWRITE_GUIDE.md` open beside you, then `make -C report` and copy `report/report.pdf` to `site/report.pdf`.
2. Fetch these nine papers through the Bocconi library for the last citation checks (the claims each one supports are in the hand-check list at the end of `report/citation_audit.md`): Kilian (1998); Harvey, Leybourne and Newbold (1997); Mumtaz and Surico (2009); Huang, Wang and Yang (2023); Krippner (2013); Clark and McCracken (2001); Loughran and McDonald (2011); Croushore and Stark (2001); Cushman and Zha (1997).

## Optional future work

- Human labels. All validation labels in the report were made by Claude, and the report says so. `data/scores/human_labels_template.csv` holds 100 speeches for human labels (definitions in `docs/labelling_instructions.md`), and `python -m src.text.agreement` compares them with the Claude labels. Not needed for the report as it stands.
