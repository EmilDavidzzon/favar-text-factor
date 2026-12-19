# Instructions for labelling speeches

Used for the second run's labels (decisions log, 2026-12-19, tests of the text factor). The labeller sees a batch file with excerpts of central bank speeches and these instructions, nothing else: no scores, no earlier labels, no other files.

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
