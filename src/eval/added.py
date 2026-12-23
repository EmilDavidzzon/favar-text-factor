"""Where the forecast gains come from, and how often each test rejects.

    python -m src.eval.added

Added after the results were known (decisions log, 2026-12-22, point 7, A3 and A4). It replaces nothing: the
preregistered evaluation is src.eval.evaluate, and this module reads the same forecasts and the tables it wrote.

A3: the RMSE ratios of the main tables once more, for origins before January 2020 and from January 2020, and for the US
also without the targets that hold a month between March 2020 and June 2021 (a target covers the h months after the last
month of data).
A4: how many horizons have a p-value below 0.05 in the Clark-West test (one-sided, nested pairs only), the
Diebold-Mariano test with the HLN correction and the Giacomini-White test on rolling windows (both two-sided), by
country, model and target. For the two-sided tests the count is split by which forecast was more accurate.

The US speech pair (windows from 1997): at the origins May and June 2020 some of their forecasts explode, in May those
without speeches for every target and those with speeches for inflation, in June both for unemployment. Their ratios and
Clark-West p-values are given for all origins, without the first, without the second and without both, before 2020 and
without the pandemic targets, and the US confidence sets are counted once more without the first and without both
(decisions log, 2026-12-22, the entries on the origin that dominates the comparison and on the blind checks). With
origins left out, the variance in the test treats the months on either side as neighbours.

Writes reports/results/added_fc_splits.csv, added_fc_test_counts.csv, added_fc_pair.csv and added_fc_pair_sets.json.
"""

from __future__ import annotations

import json

import pandas as pd

from src.eval import evaluate as E
from src.eval import stats as S

BREAK = "2020-01"
PANDEMIC = (pd.Period("2020-03", "M"), pd.Period("2021-06", "M"))
LEVEL = 0.05
TARGETS = ("ip", "inflation", "unemployment")
PAIR = ("FAVAR_97", "FAVAR_TEXT_97")
EXPLODES = ("2020-05", "2020-06")      # the origins at which the forecasts of the pair explode for some targets


def touches_pandemic(last_month: pd.Series, h: int) -> pd.Series:
    """True where one of the h months after the last month of data lies in the pandemic window."""
    last = pd.PeriodIndex(last_month, freq="M")
    return pd.Series((last + h >= PANDEMIC[0]) & (last + 1 <= PANDEMIC[1]), index=last_month.index)


def ratios(d: pd.DataFrame, country: str) -> pd.DataFrame:
    """RMSE relative to AR by sample, expanding window, for the origins of the main table."""
    rows = []
    for tg in TARGETS:
        for h in sorted(d.h.unique()):
            w = E.wide(d, "expanding", tg, int(h))
            models = [c for c in w.columns if c not in ("truth", "AR")]
            if w.empty:
                continue
            samples = {"all": w, "before 2020": w[w.index < BREAK], "from 2020": w[w.index >= BREAK]}
            if country == "us":
                last = d[(d.target == tg) & (d.h == h)].groupby("origin").data_end.first().reindex(w.index)
                samples["without the pandemic"] = w[~touches_pandemic(last, int(h))]
            for name, x in samples.items():
                if x.empty:
                    continue
                base = E.rmse(x["truth"] - x["AR"])
                rows.append({"country": country, "sample": name, "target": E.TARGET_LABEL[tg], "h": int(h), "origins": len(x), "AR RMSE": round(base, 3),
                             **{m: round(E.rmse(x["truth"] - x[m]) / base, 3) for m in models}})
    return pd.DataFrame(rows)


def pair_window(d: pd.DataFrame, tg: str, h: int) -> pd.DataFrame:
    """Forecasts and outcomes of all US models at the origins of the table from 2005."""
    return E.wide(d[d.origin >= "2005-01"], ["expanding", "expanding_from_1997"], tg, h)


def without_exploding(w: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """w without the first of the origins EXPLODES and without all of them."""
    return {"without " + " and ".join(EXPLODES[:k]): w[~w.index.isin(EXPLODES[:k])] for k in range(1, len(EXPLODES) + 1)}


def speech_pair(d: pd.DataFrame) -> pd.DataFrame:
    """The US models with and without speeches by sample: RMSE relative to AR and to each other, the one-sided Clark-West
    p-value of the speech factor, and the share of each origin in EXPLODES in the squared error."""
    rows = []
    for tg in TARGETS:
        for h in sorted(d.h.unique()):
            w = pair_window(d, tg, int(h))
            if w.empty:
                continue
            last = d[(d.target == tg) & (d.h == h)].groupby("origin").data_end.first().reindex(w.index)
            samples = {"all": w, **without_exploding(w), f"without {EXPLODES[1]}": w[w.index != EXPLODES[1]], "before 2020": w[w.index < BREAK],
                       "without the pandemic": w[~touches_pandemic(last, int(h))]}
            for name, x in samples.items():
                sq = pd.DataFrame({m: (x["truth"] - x[m]) ** 2 for m in ("AR", *PAIR)})
                mse = sq.mean()
                cw = S.clark_west(*(x[c].to_numpy() for c in ("truth", *PAIR)), int(h))
                rows.append({"target": E.TARGET_LABEL[tg], "h": int(h), "sample": name, "origins": len(x),
                             **{m: round(float((mse[m] / mse["AR"]) ** 0.5), 3) for m in PAIR},
                             "with over without": round(float((mse[PAIR[1]] / mse[PAIR[0]]) ** 0.5), 3), "Clark-West p": round(cw["p"], 4),
                             **{f"{o} in {m}": round(float(sq[m].get(o, 0.0) / sq[m].sum()), 3) for o in EXPLODES for m in PAIR}})
    return pd.DataFrame(rows)


def sets_without_origins(d: pd.DataFrame) -> dict:
    """US 90% model confidence sets without the origins EXPLODES (the first, then all): how many keep every model, and which
    models the others drop."""
    out, n = {}, 0
    for tg in TARGETS:
        for h in sorted(d.h.unique()):
            n += 1
            for name, w in without_exploding(pair_window(d, tg, int(h))).items():
                r = S.mcs(pd.DataFrame({m: (w["truth"] - w[m]) ** 2 for m in w.columns if m != "truth"}), int(h))
                dropped = out.setdefault(name, {})
                if not r.in_mcs.all():
                    dropped[f"{E.TARGET_LABEL[tg]} {int(h)}"] = sorted(r[~r.in_mcs].model)
    return {"sets": n, **{name: {"keep_every_model": n - len(x), "dropped": x} for name, x in out.items()}}


def test_counts(country: str) -> pd.DataFrame:
    """Horizons with p below 0.05, one row per model and target, from the tables of src.eval.evaluate."""
    t = pd.read_csv(E.RES / f"tab_fc_tests_{country}.csv")
    main = pd.read_csv(E.RES / f"tab_fc_rmse_{country}.csv")
    roll = pd.read_csv(E.RES / f"tab_fc_rolling_{country}.csv")
    rows = []
    for m in [c for c in main.columns if c not in ("target", "h", "origins", "AR RMSE")]:
        for tg in main.target.unique():
            dm = t[(t.test == "DM-HLN vs AR") & (t.model == m) & (t.target == tg)]
            cw = t[(t.test == "Clark-West") & (t.model == f"{m} vs AR") & (t.target == tg)]
            gw = roll[(roll.model == m) & (roll.target == tg)]
            low = dm.p < LEVEL
            glow = gw["GW p"] < LEVEL
            rows.append({"country": country, "model": m, "target": tg, "horizons": len(dm),
                         "CW": int((cw.p < LEVEL).sum()) if len(cw) else None,
                         "DM better": int((low & (dm.stat > 0)).sum()), "DM worse": int((low & (dm.stat < 0)).sum()),
                         "GW better": int((glow & (gw["rel RMSE"] < 1)).sum()) if len(gw) else None,
                         "GW worse": int((glow & (gw["rel RMSE"] > 1)).sum()) if len(gw) else None,
                         "lowest DM p": dm.p.min(), "lowest GW p": gw["GW p"].min() if len(gw) else None})
    out = pd.DataFrame(rows)
    return out.astype({c: "Int64" for c in ("CW", "GW better", "GW worse")})


def main() -> None:
    splits, counts = [], []
    for country in ("sweden", "us"):
        d = E.load(country)
        s = ratios(d, country)
        stored = pd.read_csv(E.RES / f"tab_fc_rmse_{country}.csv")
        same = s[s["sample"] == "all"].drop(columns=["country", "sample"]).reset_index(drop=True)
        pd.testing.assert_frame_equal(same[stored.columns], stored, check_dtype=False)      # the forecasts of the main table
        splits.append(s)
        counts.append(test_counts(country))
        if country == "us":
            pair = speech_pair(d)
            stored = pd.read_csv(E.RES / "tab_fc_rmse_us_2005.csv")
            same = pair[pair["sample"] == "all"].reset_index(drop=True)
            pd.testing.assert_frame_equal(same[list(PAIR)], stored[list(PAIR)], check_dtype=False)
            stored = pd.read_csv(E.RES / "tab_fc_text_pair.csv").query("country == 'us'").reset_index(drop=True)
            pd.testing.assert_series_equal(same["Clark-West p"], stored["CW p"], check_names=False)
            pair.to_csv(E.RES / "added_fc_pair.csv", index=False)
            (E.RES / "added_fc_pair_sets.json").write_text(json.dumps(sets_without_origins(d), indent=2) + "\n")
    pd.concat(splits, ignore_index=True).to_csv(E.RES / "added_fc_splits.csv", index=False)
    c = pd.concat(counts, ignore_index=True)
    c.to_csv(E.RES / "added_fc_test_counts.csv", index=False)
    print(c.to_string(index=False))


if __name__ == "__main__":
    main()
