# Status

As of 20 December 2026, 11:00 UTC. The earlier handovers are in the git history of this file.

## What is live

- `main` holds everything up to PR 5 (citations checked against full texts, the QJE comparison, author names, forecast units) and the daily update of 20 December (commit 7a17eb2).
- The dashboard, https://emildavidzzon.github.io/favar-text-factor/, was redeployed from that commit at 10:46 UTC; the deployment reports success. The build session cannot open github.io, so the page itself was checked only by rendering `site/` locally.
- The report is `report/report.pdf` (73 pages), copied to the site as `report.pdf`.
- Speech corpus: 6,017 Riksbank, ECB and Fed speeches, the newest given on 16 December 2026. Speeches after the newest BIS bulk file (30 September) come from the BIS website. October to December 2026: ECB 12, 10 and 7; Fed 6, 12 and 6; Riksbank 0, 0 and 1. The ECB and Fed factors move every month; the Riksbank factor carries September's value through October and November, because the BIS lists no Riksbank speech for those months.
- Live ledger: 164 forecasts at origin 2026-11 for both countries, none scored yet (`live/README.md` gives the units).

## What runs by itself

- `daily-update`, every day at 04:17 UTC (GitHub often starts it hours late; on 20 December at 10:09): fetches the data and new speeches, scores them, writes live forecasts at a new monthly origin and scores those whose outcome is out, re-estimates the FAVARs only when a new FRED-MD vintage or Swedish month arrives, rebuilds the report and the site data, runs the tests and commits if anything changed.
- `pages` redeploys the site after every successful daily run and on every push to `main` that touches `site/`.
- `tests` runs on every pull request and every push to `main`.

## What is left for you

1. Rewrite the 13 draft paragraphs with `docs/REWRITE_GUIDE.md` open beside you, then `make -C report` and copy `report/report.pdf` to `site/report.pdf`.
2. Fetch these through the Bocconi library for the last citation checks (the claims each one supports are in the hand-check list at the end of `report/citation_audit.md`): Kilian (1998); Harvey, Leybourne and Newbold (1997); Mumtaz and Surico (2009); Huang, Wang and Yang (2023); Krippner (2013); Clark and McCracken (2001); Loughran and McDonald (2011); Croushore and Stark (2001); Cushman and Zha (1997).
3. Review and merge [EmilDavidzzon/favar-text-factor#6](https://github.com/EmilDavidzzon/favar-text-factor/pull/6). The scheduled run of 20 December lost its commit because PR 5 was merged while it ran; the PR makes the run rebase, or queue one fresh run, instead.
4. Review and merge [EmilDavidzzon/EmilDavidzzon.github.io#2](https://github.com/EmilDavidzzon/EmilDavidzzon.github.io/pull/2), two corrections to the portfolio card.
5. Fill the `label` column of `data/scores/human_labels_template.csv` (100 speeches, `docs/labelling_instructions.md`) and run `python -m src.text.agreement`. All validation labels so far were made by Claude.
6. Decide K or K + M for the US first step. The main specification uses the first K components; keeping all K + M columns is the literal reading of BBE (p. 405) and fits industrial production better (decisions log, 19 December, fourth run, item 3).
7. Run `scripts/verify_deploy.sh` from your own machine. From the build it could not check the workflow permissions, the Pages source, the `FRED_API_KEY` secret, or whether the site, the PDF and `data/updated.json` answer with HTTP 200.
8. Optional: delete the merged `claude/` branches (the runbook does not let the build delete branches).
