# Results before the corrections of 22 December 2026

`published/` holds the result files as they stood on 22 December 2026 (commit a1979d8), before the errors found in the audit
were corrected. `published/scores/` has the speech scores and monthly factors of that day, `published/numbers.tex` the numbers
the report used.

`old_code_frozen_data/` holds what the same, uncorrected code gives on the input files frozen on 22 December 2026
(`data/frozen_2026-12-22.sha256`). The difference between the two folders is the effect of data revisions, except in
`gibbs_irf.csv`: the old one-step sampler also draws other numbers on another processor, with the same data and seed (US medians
moved by up to 0.47 in a test). The difference between `old_code_frozen_data/` and the corrected results is the effect of the
corrections. Files that would be identical to the published ones are left out. The US forecasts were rerun with the old code
only at every 24th origin and at all origins of 2026.

The daily run updates the speech scores but not `text_policy_validity.json` and `text_market_validity.json`. The published
versions of these two were computed on 19 December with that day's scores and rates, so the scores in `published/scores/`, last
changed on 20 December, do not reproduce them exactly. What the old code gives with those scores is in `old_code_frozen_data/`.

The corrections and their reasons are in `docs/SPEC.md`, entry of 22 December 2026. The numbers side by side are in the
report's appendix and in `reports/results/corrections_2026-12-22.csv`.
