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


def score_stats(m: pd.DataFrame, eng: pd.DataFrame, score: str) -> tuple[dict, pd.DataFrame] | tuple[None, None]:
    code = m.label.map({"dovish": -1, "neutral": 0, "hawkish": 1})
    s = m[score]
    ok = s.notna()
    if ok.sum() < 10:
        return None, None
    rho, p = stats.spearmanr(code[ok], s[ok])
    lo, hi = eng[score].quantile([1 / 3, 2 / 3])
    pred = np.where(s > hi, "hawkish", np.where(s < lo, "dovish", "neutral"))
    ct = pd.crosstab(m.loc[ok, "label"], pd.Series(pred, index=m.index)[ok], rownames=["label"], colnames=["score tercile"])
    r = {"n": int(ok.sum()), "spearman": round(float(rho), 3), "spearman_p": round(float(p), 4),
         "mean_by_label": {k: round(float(v), 3) for k, v in s[ok].groupby(m.label[ok]).mean().items()},
         "auc_hawkish_vs_dovish": round(auc(s[ok & (m.label == "hawkish")].to_numpy(), s[ok & (m.label == "dovish")].to_numpy()), 3),
         "exact_agreement_terciles": round(float((pred[ok] == m.label[ok]).mean()), 3),
         "tercile_cut_points": [round(float(lo), 4), round(float(hi), 4)],
         "by_institution_spearman": {i: round(float(stats.spearmanr(code[ok & (m.institution == i)], s[ok & (m.institution == i)])[0]), 3)
                                     for i in sorted(m.institution.unique())}}
    return r, ct


def kappa(a: pd.Series, b: pd.Series, weighted: bool = False) -> float:
    cats = ["dovish", "neutral", "hawkish"]
    t = pd.crosstab(a, b).reindex(index=cats, columns=cats, fill_value=0).to_numpy(float)
    n = t.sum()
    w = np.array([[abs(i - j) / 2 if weighted else float(i != j) for j in range(3)] for i in range(3)])
    exp = np.outer(t.sum(1), t.sum(0)) / n
    return float(1 - (w * t).sum() / (w * exp).sum())


def main() -> None:
    lab = pd.read_csv(REPO / "data" / "scores" / "validation_labels.csv")
    if "sample" not in lab:
        lab["sample"] = "first"
    sc = pd.read_csv(REPO / "data" / "scores" / "speech_scores.csv")
    m = lab.merge(sc[["speech_id", "hawk", "tone", "uncert", "no_signal"]], on="speech_id", how="left")
    eng = sc[sc.english]
    res, conf = {}, []
    # first-run statistics on the first 150 labels (kept as reported), then on 300 and on the new 150
    for key, sub in (("", m[m["sample"] == "first"]), ("_300", m), ("_second150", m[m["sample"] == "second"])):
        for score in ("hawk", "tone"):
            r, ct = score_stats(sub, eng, score)
            if r is None:
                continue
            res[score + key] = r
            conf.append(ct.reset_index().assign(score=score, labels=key.strip("_") or "first150"))
    res["labels"] = m[m["sample"] == "first"].label.value_counts().to_dict()
    res["labels_300"] = m.label.value_counts().to_dict()
    # labelled speeches that are in the corpus; the others were made by speakers of other institutions (decisions log, 2026-12-22, D1)
    res["labels_used"] = m[m.hawk.notna()].label.value_counts().to_dict()
    res["labeller"] = "Claude, from text excerpts (first 150 in the first run, 150 more in the second run); not human labels"
    p2f = REPO / "data" / "scores" / "validation_labels_pass2.csv"
    if p2f.exists():
        p2 = pd.read_csv(p2f)
        j = p2[["speech_id", "label"]].merge(lab[["speech_id", "label"]], on="speech_id", suffixes=("_pass2", "_pass1"))
        ct = pd.crosstab(j.label_pass1, j.label_pass2).reindex(index=["dovish", "neutral", "hawkish"], columns=["dovish", "neutral", "hawkish"], fill_value=0)
        res["second_pass"] = {"n": int(len(j)), "agreement": round(float((j.label_pass1 == j.label_pass2).mean()), 3),
                              "kappa": round(kappa(j.label_pass1, j.label_pass2), 3),
                              "kappa_linear": round(kappa(j.label_pass1, j.label_pass2, weighted=True), 3),
                              "table": {r: {c: int(ct.loc[r, c]) for c in ct.columns} for r in ct.index}}
    (OUT / "text_validation.json").write_text(json.dumps(res, indent=2) + "\n")
    if conf:
        pd.concat(conf, ignore_index=True).to_csv(OUT / "text_validation_confusion.csv", index=False)
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
