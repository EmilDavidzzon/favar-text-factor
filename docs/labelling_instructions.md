# Instructions for labelling speeches

Used for the second run's labels (decisions log, 2026-12-19, tests of the text factor). The labeller sees a batch file with excerpts of central bank speeches and these instructions, nothing else: no scores, no earlier labels, no other files. Above each excerpt the batch file gives the bank, the date and the title of the speech, so the labeller knows who spoke and when. The column `labeller` in `data/scores/validation_labels.csv` was filled in when the labels were made and still says "text excerpt only". (This sentence was added on 23 December 2026. Until then this file, the decisions log and the report spoke of the excerpt alone.)

## Task

For each speech in the batch, read the excerpt and give one label for the monetary policy stance the speaker signals:

- **hawkish**: the speaker argues for, or signals, tighter monetary policy than now or than markets might expect. Examples: rates need to rise or stay high, further hikes are likely, cuts are premature, inflation or inflation risks are too high and call for action, stimulus should be withdrawn.
- **dovish**: the speaker argues for, or signals, easier policy. Examples: rates should be cut or stay low for longer, more stimulus or asset purchases, downside risks to growth or inflation dominate, inflation is too low.
- **neutral**: no clear direction. The speech is balanced, describes past decisions without a view on the next step, or is about something other than the policy stance (financial stability, payments, supervision, the institution, history, education).

Judge the direction of policy the speaker leans towards at the time of the speech, not the level of interest rates. A speech that defends a past rate cut without saying more is neutral. Use only the excerpt; do not use what you know about later events.

## Output

One CSV row per speech, in the order of the batch file:

```
speech_id,label,confidence,reason
```

- `label`: hawkish, neutral or dovish.
- `confidence`: high, medium or low.
- `reason`: at most 15 words, in your own words. Do not quote the speech.

## Human labels

All labels used in the report were made by Claude. `data/scores/human_labels_template.csv` has room for a person's labels of 100 of the speeches, those that Claude labelled twice. Once the column is filled in,

```bash
python -m src.text.agreement
```

compares them with the Claude labels. Six of the 100 are by speakers from other central banks, left the corpus on 22 December 2026 and need no label: r120905d, r160811b, r170630e, r180529c, r210720a, r980327a. The report does not depend on this file.
