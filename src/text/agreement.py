"""Agreement between Emil's own labels and the Claude labels and the scores.

    python -m src.text.agreement [path/to/human_labels.csv]

Fill the `label` column of data/scores/human_labels_template.csv with hawkish, neutral or dovish
(docs/labelling_instructions.md gives the definitions; read each speech from its BIS link), save it,
and run this script. It prints and writes reports/results/text_human_agreement.json: Cohen's kappa
against both Claude passes, and the score statistics against the human labels.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

from src.text.validate import kappa, score_stats

REPO = Path(__file__).resolve().parents[2]
SCORES = REPO / "data" / "scores"
OUT = REPO / "reports" / "results"


def main(argv=None) -> None:
    argv = argv if argv is not None else sys.argv[1:]
    path = Path(argv[0]) if argv else SCORES / "human_labels_template.csv"
    h = pd.read_csv(path)
    h["label"] = h["label"].astype(str).str.strip().str.lower()
    h = h[h.label.isin(["hawkish", "neutral", "dovish"])]
    if h.empty:
        print(f"No labels in {path}: fill the label column with hawkish, neutral or dovish first.")
        return
    res = {"n_human": int(len(h))}
    for name, f in (("claude_pass1", "validation_labels.csv"), ("claude_pass2", "validation_labels_pass2.csv")):
        c = pd.read_csv(SCORES / f)[["speech_id", "label"]]
        j = h[["speech_id", "label"]].merge(c, on="speech_id", suffixes=("_human", "_claude"))
        if len(j):
            res[name] = {"n": int(len(j)), "agreement": round(float((j.label_human == j.label_claude).mean()), 3),
                         "kappa": round(kappa(j.label_human, j.label_claude), 3),
                         "kappa_linear": round(kappa(j.label_human, j.label_claude, weighted=True), 3)}
    sc = pd.read_csv(SCORES / "speech_scores.csv")
    m = h.merge(sc[["speech_id", "hawk", "tone"]], on="speech_id", how="left")
    eng = sc[sc.english]
    for score in ("hawk", "tone"):
        r, _ = score_stats(m, eng, score)
        if r is not None:
            res[score] = {k: r[k] for k in ("n", "spearman", "spearman_p", "auc_hawkish_vs_dovish", "exact_agreement_terciles")}
    (OUT / "text_human_agreement.json").write_text(json.dumps(res, indent=2) + "\n")
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
