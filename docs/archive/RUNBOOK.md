# Overnight runbook: favar-text-factor

Written 2026-12-18. Emil is asleep and will not answer. This file is the instruction set for every unattended run in this repo, both the first session and later resume runs. Precedence when documents disagree: this runbook, then the decisions log in docs/SPEC.md, then the rest of docs/SPEC.md.

## 1. Mission

Finish the project end to end without asking questions: Sweden panel decisions, Sweden FAVAR with a foreign block, the speech text factor, the preregistered forecast evaluation, the automation that keeps the repo and the report updated, the dashboard, and a thesis-style LaTeX report of about 5000 words with verified citations. When the mandatory tasks are done, keep going with the backlog in section 9. Do not stop early because a phase is finished.

## 2. Rules that hold all night

1. Never ask a question and never wait for an answer. Decide with the protocol in section 4, log the decision, continue.
2. Secrets: FRED_API_KEY is read from the environment only. Never print, log or commit it. No paid APIs and nothing that costs money. Do not use an Anthropic API key even if one is present.
3. Git: work only on the branch `claude/overnight-build`. Never force-push, never rewrite pushed history, never delete a branch. Do not push to main. The single exception is in task T0.
4. Never commit: paper PDFs, figures cropped from papers, raw speech text, licensed dictionaries, `.env`, anything under `reports/local/`. Commit scores, metadata, URLs and code instead.
5. Never invent a number, a citation, a page reference or a result. If something could not be checked, write that it was not checked.
6. Once `config/preregistration.yaml` is frozen (task T6), no model choice changes. Only bug fixes, each logged with what the bug was and what moved.
7. No choice may be made because its result looks better. Section 4 says what choices may be based on.
8. Prose in the repo follows Emil's writing rules: plain sentences, no hype, no stock AI phrasing, no em dashes.

## 3. State, heartbeat and handover between runs

A single session can end at any time (usage limit, reclaimed container). An hourly scheduled run picks the work up. That only works if state lives in the repo.

- `docs/PROGRESS.md` on `claude/overnight-build` holds: `status` (RUNNING or DONE), `heartbeat` (UTC, from `date -u`), `run_id`, the task list from section 6 with a state per task (todo, doing, done, blocked plus reason), and a one-line `next_step` precise enough for a fresh session to continue.
- Commit and push after every finished task and at least every 30 minutes, each time with a fresh heartbeat. Split any job longer than 20 minutes into resumable chunks that cache their output (for example one file per forecast origin), and push a heartbeat between chunks. Do not start a background loop that pushes heartbeats on its own.
- If a push is rejected because the remote has commits you do not have, another run has taken over. Stop at once. Do not merge, rebase or force-push.
- A run that starts fresh: fetch, check out `claude/overnight-build`, read `docs/PROGRESS.md`. If `status` is DONE, stop. If the heartbeat is less than 45 minutes old, another run is active: stop and change nothing. Otherwise write a new heartbeat and run_id, push, and continue from the first unfinished task. If that push is rejected, stop.
- Cached raw data is gitignored, so a fresh run re-fetches it. Fetchers must be idempotent and polite (existing rate limits).
- Network: if a host is blocked or down, retry once after a minute, then use the fallback named in this runbook or skip that item, log it in PROGRESS as blocked, and move on. Retry blocked hosts once at the start of each new run, since the allowlist may have changed.

## 4. Decision protocol

For every open choice, in this order:

1. If section 5 or the decisions log settles it, follow that.
2. If the choice is about replicating a paper, follow the paper. Where the paper is ambiguous, pick the reading that reproduces its published tables and figures, and say so.
3. Otherwise pick from the published literature in `docs/LITERATURE.md`, and cite it.
4. Otherwise decide on properties of the data that do not involve the outcome of interest: coverage, breaks, stationarity tests, measurement quality.
5. If still tied, take the option that is more conservative and easier to reverse.

Then: write one entry in the decisions log (date, choice, rule number used, alternatives, why), and run the main alternative as a labelled robustness check when it costs under 15 minutes of compute. Fix the choice before looking at impulse responses or forecast scores that depend on it.

## 5. Decisions already made

US replication (Phase 1)
- Main spec: BBE appendix transformation codes for matched series, FRED-MD codes for the rest, K = 3, 13 lags, 1959:03 to 2001:08, plain K principal components with the BBE cleaning regression on slow factors and the funds rate. K+M reduced to K is a robustness run, with the mechanism reported (the dropped direction correlates 0.88 with CPI inflation). If this switch is not yet in the repo, make it first.
- Note for the report: the FEDS 2004-03 working paper prefers 5 factors and the QJE version prefers 3. The working paper's Table 1 reports the variance share of the common component, the QJE Table I the share of the variable itself. Our comparison is against the working paper. Verify these statements against both texts before printing them.

Sweden panel (Phase 2)
- Sample starts 2001-02 (SCB links the labour force survey back to 2001). A 2005-01 start is a robustness run.
- Add CPIF at constant taxes (KPIF-KS) to the panel. Forecast target stays CPIF. Use the CPI shadow index.
- Keep agency seasonal adjustment where it exists. Do not re-adjust EC survey balances. Keep the F-test rule already implemented for the rest.
- Stock prices: check FRED for an OECD monthly share price index for Sweden. Add it as a fast series if coverage is at least 95% of the sample. Otherwise record the gap.
- Resolve the remaining items in the table at the top of `reports/panel_report.md` with section 4, and write each answer into that table.

Policy indicators
- Sweden: take the first candidate with at least 95% coverage of the sample and non-zero monthly changes in at least 80% of months between 2015-02 and 2022-04: (1) 12-month treasury bill rate, (2) 2-year government bond yield. Robustness: the policy rate, and the other candidate. Basis: Gertler and Karadi (2015) for a roughly one-year yield under forward guidance; Riksbank WP 445 for the warning that 2-year rates move with euro-area news; no published Swedish shadow rate series was found. Freeze this before any Swedish impulse response is computed.
- Foreign block indicator, same test: (1) euro-area 1-year yield, (2) 12-month Euribor, (3) 3-month Euribor.
- US after 2008 (extension only): 1-year Treasury yield as main, Wu-Xia shadow rate as robustness if it can be downloaded.

Sweden FAVAR (Phase 3)
- K = 3 domestic factors (K = 5 robustness, Bai-Ng reported but not used). Lags fixed at 6, with 4 and AIC-selected (cap 6) as robustness. Basis: about 300 monthly observations.
- Foreign block: 2 euro-area factors plus the foreign indicator, ordered first, block exogenous (Cushman and Zha 1997; Mumtaz and Surico 2009). Domestic policy indicator ordered last among domestic variables. Bootstrap as in Phase 1, 500 draws, factors re-estimated in every draw.
- External check: compare signs and timing with the Riksbank's own proxy-VAR results in WP 445 (krona appreciates on impact, output and CPI fall gradually). Report agreement and disagreement. Do not tune toward it.

Text factor (Phase 4)
- Source: the BIS bulk download of central bankers' speeches (bis.org/cbspeeches/download.htm, also reachable through the `gingado` package). Keep Riksbank, ECB and Federal Reserve speakers. The BIS selects which speeches it publishes, so report monthly counts per institution.
- Scores per speech: hawkishness from a hawk/dove dictionary in the style of Apel and Blix Grimaldi (2014), with the term list documented and labelled as ours where it departs from theirs; uncertainty as the share of Loughran-McDonald uncertainty words if the list can be downloaded (do not commit the list), otherwise a short documented list of our own; FinBERT tone as a third score, stating which FinBERT (Araci 2019 or Huang, Wang and Yang 2023). FinBERT tone is financial sentiment, not hawkishness, and the report says so.
- Validation: draw 150 speeches stratified by institution and year. Label each hawkish, neutral or dovish from the text alone, before looking at its dictionary score, and commit the labels with the model name. Describe them in the report as labels made by Claude in the build session, not human labels. Report agreement with the dictionary score.
- Monthly aggregation per institution: mean score and speech count. Months without speeches carry the last value forward with a flag. A speech counts only in the month it was given.
- In the FAVAR the text factor enters as an observable. Main ordering: before the policy indicator. Robustness: after it. For Sweden the Riksbank factor is domestic and the ECB factor sits in the foreign block. For the US use the Fed factor.

Forecast evaluation (Phase 5)
- Targets and horizons as in SPEC. Models as in SPEC, with FAVAR and FAVAR plus text as the pair of interest.
- Sweden: final-vintage data, expanding window, first window 2001-02 to 2012-12, evaluation from 2013-01. Lag slow series by one month to mimic publication delay. Re-estimate standardisation, factors and models at every origin. Rolling window as robustness. US: real-time FRED-MD vintages, evaluation from 2000-01, latest vintage as the truth.
- Tests: Diebold-Mariano with the Harvey-Leybourne-Newbold correction for non-nested pairs, Clark-West for nested pairs under the expanding window, Giacomini-White under the rolling window, and the model confidence set across all models.
- Hyperparameters: fixed grids written into the preregistration, chosen by time-series cross-validation inside each training window. If the estimated compute exceeds 3 hours, re-select hyperparameters every 12 origins and re-fit parameters every origin, and log that.
- Develop and debug only on simulated data or on data inside the first training window. Then freeze `config/preregistration.yaml`, commit it, record the commit hash, and only then run the evaluation, once.

## 6. Tasks, in order

T0. Secure the state. Create `claude/overnight-build` from the newest work available (the local Phase 2 branch if this session has it, otherwise the newest pushed `claude/` branch) and push it immediately. Save this runbook as `docs/RUNBOOK.md` and the literature file as `docs/LITERATURE.md`, create `docs/PROGRESS.md`, push. If the Phase 2 commits exist nowhere, rebuild Phase 2 from SPEC and log that. If PR #1 is open and already contains the plain-K switch, merge it into main if your access allows. That is the one permitted write to main. If the merge is refused, continue.

T1. Close Phase 2: apply section 5, resolve the panel report table, freeze the panel, rerun tests.

T2. References and report skeleton. Build `report/references.bib` from `docs/LITERATURE.md`. Verify every entry against Crossref, the DOI page, the publisher or the issuing institution, and record the check in `report/citation_audit.md` (key, where verified, date). Entries that cannot be verified are left out. Then write the LaTeX skeleton and the sections that do not depend on results: introduction, literature, institutional background, theory. See section 7.

T3. Sweden FAVAR with the foreign block.

T4. Text factor and its validation.

T5. FAVAR plus text, both orderings, US and Sweden.

T6. Preregister, then run the forecast evaluation.

T7. Finish the report: data, methodology, replication check, generated results, limitations, appendices. Compile it.

T8. Automation, section 8.

T9. Dashboard in `site/` as in SPEC, reading only committed JSON, with a link to the report PDF and a "last updated" date per section.

T10. Independent check and handover. Start a fresh subagent that has not seen the work and have it check: every number in the report against the result files, every citation key against the audit, the preregistration hash against the evaluation run, and that no file from rule 4 is tracked. Fix what it finds. Write `docs/MORNING.md`: what was done, a table of every decision with the rule used, what failed or is blocked, what was not verified, the weakest parts of the analysis, and the exact clicks Emil needs (merge, default branch, enable Pages, Actions write permission, any workflow files to move). Open one pull request from `claude/overnight-build` to main and do not merge it. Add `docs/portfolio_card.html`, a project card for the portfolio site in its existing style. Set `status: DONE` only when T0 to T10 are done or marked blocked with a reason.

## 7. The report

Location `report/`: `main.tex`, `sections/*.tex`, `references.bib`, `generated/` (written by code only), a Makefile using latexmk. Article class, A4, 11pt, natbib with author-year citations. Try to install TeX with apt. If that fails, still write the LaTeX and let the Actions build compile it, and say in MORNING.md that it was not compiled locally.

Target about 5000 words outside the results section, tables, appendices and references. Check with texcount if available.

Sections:
1. Abstract. The results sentence is a marked placeholder.
2. Introduction: question, what is new (a speech-based factor inside a small-open-economy FAVAR), outline.
3. Literature: FAVAR and factor models, policy identification at the lower bound, small open economy VARs, central bank communication as data, forecast comparison with machine learning.
4. Institutional background: the Riksbank 2001 to 2026, negative rates from February 2015, asset purchases 2015 to 2022, with figures taken from the Riksbank's own study and checked there.
5. Model: observation and transition equations, the two-step estimator, slow and fast identification, the foreign block, where the text factor enters. Each equation names the source it follows.
6. Data: US panel, Swedish panel, speech corpus, transformations, every judgment call or a pointer to the decisions log.
7. Empirical design: specifications, bootstrap, the forecast experiment, tests, the preregistration and its hash.
8. Replication check: the Phase 1 comparison with BBE, written in full, including what does not match.
9. Results: only `\input` of files in `generated/` (tables, figures, a `numbers.tex` of macros, a dated results log). No interpretive prose. One marked placeholder paragraph per subsection for Emil.
10. Discussion and conclusion: headings and marked placeholders only.
11. Limitations, written in full: final-vintage Swedish data, the BIS selection of speeches, dictionary measures, recursive identification, decisions made by an unattended run under fixed rules.
12. Appendices: series lists, the decisions log, reproducibility steps.

Citation rules: cite a source for a claim only after checking the claim in its abstract or text. Prefer the published version. Mark working-paper-only facts as such. The recent LLM hawkishness papers listed as unverified in the literature file are cited only if you verify authors, title and venue.

## 8. Automation that keeps the report current

Everything runs in GitHub Actions without Claude and with `FRED_API_KEY` as the only secret.

- Daily workflow: fetch all sources, score new speeches with the frozen text pipeline, refresh daily financial series, update the live ledger, regenerate `report/generated/` and `site/data/`, compile the PDF, and commit only if something changed. Most days only speeches and market rates change. Monthly releases change the rest. The page and the results log show this honestly, with dates.
- Live ledger: at each monthly origin the frozen models write real forecasts for every target and horizon to an append-only `live/forecasts.csv` (origin, target, horizon, model, value, hash of the input data, timestamp), committed before the outcome is published. When the outcome arrives, the workflow appends to `live/scores.csv`. A test fails if an existing ledger row changes.
- The results section therefore fills itself: backtest tables and impulse responses now, live scores as months pass. `generated/results_log.tex` gets one dated line per change, produced from templates, never free text.
- The PDF is committed as `report/report.pdf` when its inputs changed, and copied to the site.
- If pushing files under `.github/workflows/` is refused, put them in `ci/workflows/` and add the move to MORNING.md.

## 9. Backlog once T0 to T10 are done

In order: a Bayesian FAVAR by Gibbs sampling as a robustness check on the two-step results; the US full-sample extension with the 1-year yield; sub-sample stability of the Swedish responses (before and after 2015); a second pass on the report for clarity and length; more tests for the fetchers and the ledger. Log each in PROGRESS as it is finished.
