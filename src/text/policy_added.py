"""The policy test next to a rule that needs no speeches, and intervals for its AUCs.

    python -m src.text.policy_added

Added after the results were known (decisions log, 2026-12-22, point 7, D6 and D7). It replaces nothing.

D6, "the next change has the same sign as the last one": the sign of the latest change of at least 0.05 points up to
and including month t. Its AUC stands next to the scores' AUCs, and the ordered logit of 19 December is run again
with this sign as one more regressor.

D7, 95% percentile intervals for every AUC from a circular block bootstrap over calendar months: blocks of 24 months,
5,000 draws. Months without a speech stay in the calendar. For the pooled test the same months are drawn for all three
banks. For the test before Riksbank announcements a drawn month brings all its speeches.

Writes reports/results/text_policy_added.json. Reads the same inputs as src.text.validity; run it after that one.
"""

from __future__ import annotations

import json

import numpy as np
import pandas as pd

from src.text import validity as V

SEED, DRAWS, BLOCK = 20261218, 5000, 24
GROUPS = {"hike_vs_cut": (lambda y: y == 1, lambda y: y == -1, 1),
          "hike_vs_rest": (lambda y: y == 1, lambda y: y != 1, 1),
          "cut_vs_rest": (lambda y: y == -1, lambda y: y != -1, -1)}


def last_change_sign(month_end: pd.Series) -> pd.Series:
    """Sign of the latest change of at least 0.05 points up to and including each month; 0 before the first one."""
    d = V.direction(month_end - month_end.shift(1))
    return d.where(d != 0).ffill().fillna(0).astype(int)


def month_counts(T: int, block: int = BLOCK, draws: int = DRAWS, seed: int = SEED) -> np.ndarray:
    """How often each of T months appears in each draw of a circular block bootstrap (draws x T)."""
    rng = np.random.default_rng(seed)
    starts = rng.integers(0, T, size=(draws, -(-T // block)))
    months = ((starts[:, :, None] + np.arange(block)) % T).reshape(draws, -1)[:, :T]
    return np.stack([np.bincount(m, minlength=T) for m in months])


def interval(score: np.ndarray, y: np.ndarray, month: np.ndarray, counts: np.ndarray, kind: str) -> dict:
    """AUC with its 95% interval; month: position of each observation in the calendar the counts refer to."""
    pos_rule, neg_rule, sign = GROUPS[kind]
    pos, neg = pos_rule(y), neg_rule(y)
    s = sign * np.asarray(score, float)
    wins = (s[pos][:, None] > s[neg][None, :]) + 0.5 * (s[pos][:, None] == s[neg][None, :])
    wp, wn = counts[:, month[pos]].astype(float), counts[:, month[neg]].astype(float)
    pairs = wp.sum(1) * wn.sum(1)
    ok = pairs > 0                      # a draw without a hike or without a cut has no AUC
    draws = ((wp[ok] @ wins) * wn[ok]).sum(1) / pairs[ok]
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return {"auc": round(float(wins.mean()), 3), "lo": round(float(lo), 3), "hi": round(float(hi), 3),
            "n_pos": int(pos.sum()), "n_neg": int(neg.sum()), "draws_without_auc": int((~ok).sum())}


def positions(period: pd.Series) -> tuple[np.ndarray, int]:
    """Place of each month in the calendar from the first to the last one, and the calendar's length."""
    p = pd.PeriodIndex(period, freq="M")
    first = p.min()
    pos = np.array([(x - first).n for x in p])
    return pos, int(pos.max()) + 1


def added(panel: pd.DataFrame, speeches: pd.DataFrame) -> dict:
    res = {}
    for inst in V.INSTITUTIONS + ("pooled",):
        pooled = inst == "pooled"
        g = panel if pooled else panel[panel.institution == inst]
        month, T = positions(g.period)
        counts = month_counts(T)
        y = g.next.to_numpy()
        r = {"months_in_calendar": T, "months_with_speeches": int(len(g)), "months_before_a_change": int((y != 0).sum()),
             "same_sign_as_last_change": int(((y != 0) & (y == g["last"].to_numpy())).sum()),
             "last_change": {k: interval(g["last"].to_numpy(), y, month, counts, k) for k in GROUPS}}
        for sc in ("hawk", "tone"):
            ok = g[sc].notna().to_numpy()
            s = (g[sc + "_z"] if pooled else g[sc]).to_numpy()
            r[sc] = {k: interval(s[ok], y[ok], month[ok], counts, k) for k in GROUPS}
            r[sc]["logit_with_last_change"] = V.ordered_logit(g[ok], sc, pooled, extra=("last",))
        res[inst] = r
    month, T = positions(speeches.speech_date.dt.to_period("M"))
    counts = month_counts(T)
    res["riksbank_meetings"] = {"months_in_calendar": T, "n_speeches": int(len(speeches))}
    for sc in ("hawk", "tone"):
        ok = speeches[sc].notna().to_numpy()
        res["riksbank_meetings"][sc] = {k: interval(speeches[sc].to_numpy()[ok], speeches.next.to_numpy()[ok], month[ok], counts, k)
                                        for k in GROUPS}
    return res


def main() -> None:
    rates = V.policy_rates()
    panel = V.policy_monthly(pd.read_csv(V.SCORES / "monthly_factors.csv"), rates)[2]
    signs = {inst: last_change_sign(V.month_end(rates[inst])) for inst in V.INSTITUTIONS}
    panel["last"] = [signs[i][p] for i, p in zip(panel.institution, panel.period)]
    speeches, _ = V.meeting_speeches(pd.read_csv(V.SCORES / "speech_scores.csv"), rates["riksbank"])
    res = added(panel, speeches)
    stored = json.loads((V.OUT / "text_policy_validity.json").read_text())
    for inst in V.INSTITUTIONS + ("pooled",):
        for sc in ("hawk", "tone"):
            for k in GROUPS:
                if res[inst][sc][k]["auc"] != stored[inst][sc]["auc"][k]:
                    raise RuntimeError(f"{inst} {sc} {k}: AUC differs from text_policy_validity.json; run src.text.validity first")
    res["definition"] = (f"last_change: sign of the latest change of at least {V.THRESHOLD} points up to and including month t; intervals: circular "
                         f"block bootstrap over calendar months, blocks of {BLOCK} months, {DRAWS} draws, seed {SEED}, 2.5 and 97.5 per cent")
    (V.OUT / "text_policy_added.json").write_text(json.dumps(res, indent=2) + "\n")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
