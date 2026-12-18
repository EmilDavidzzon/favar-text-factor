"""Agreement between the 150 validation labels and the automatic scores.

Labels (data/scores/validation_labels.csv) were made by Claude in the build session from text
excerpts, before any score was looked at; they are not human labels. No threshold is tuned on them:
the confusion table uses the terciles of each score over the whole English corpus.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "reports" / "results"


def auc(pos: np.ndarray, neg: np.ndarray) -> float:
    if len(pos) == 0 or len(neg) == 0:
        return float("nan")
    return float(np.mean([(p > n) + 0.5 * (p == n) for p in pos for n in neg]))


def main() -> None:
    lab = pd.read_csv(REPO / "data" / "scores" / "validation_labels.csv")
    sc = pd.read_csv(REPO / "data" / "scores" / "speech_scores.csv")
    m = lab.merge(sc[["speech_id", "hawk", "tone", "uncert", "no_signal"]], on="speech_id", how="left")
    code = m.label.map({"dovish": -1, "neutral": 0, "hawkish": 1})
    eng = sc[sc.english]
    res, conf = {}, []
    for score in ("hawk", "tone"):
        s = m[score]
        ok = s.notna()
        if ok.sum() < 10:
            continue
        rho, p = stats.spearmanr(code[ok], s[ok])
        lo, hi = eng[score].quantile([1 / 3, 2 / 3])
        pred = np.where(s > hi, "hawkish", np.where(s < lo, "dovish", "neutral"))
        ct = pd.crosstab(m.loc[ok, "label"], pd.Series(pred, index=m.index)[ok], rownames=["label"], colnames=["score tercile"])
        res[score] = {"n": int(ok.sum()), "spearman": round(float(rho), 3), "spearman_p": round(float(p), 4),
                      "mean_by_label": {k: round(float(v), 3) for k, v in s[ok].groupby(m.label[ok]).mean().items()},
                      "auc_hawkish_vs_dovish": round(auc(s[ok & (m.label == "hawkish")].to_numpy(), s[ok & (m.label == "dovish")].to_numpy()), 3),
                      "exact_agreement_terciles": round(float((pred[ok] == m.label[ok]).mean()), 3),
                      "tercile_cut_points": [round(float(lo), 4), round(float(hi), 4)],
                      "by_institution_spearman": {i: round(float(stats.spearmanr(code[ok & (m.institution == i)], s[ok & (m.institution == i)])[0]), 3)
                                                  for i in sorted(m.institution.unique())}}
        ct = ct.reset_index().assign(score=score)
        conf.append(ct)
    res["labels"] = m.label.value_counts().to_dict()
    res["labeller"] = "Claude in the build session, from text excerpts; not human labels"
    (OUT / "text_validation.json").write_text(json.dumps(res, indent=2) + "\n")
    if conf:
        pd.concat(conf, ignore_index=True).to_csv(OUT / "text_validation_confusion.csv", index=False)
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
