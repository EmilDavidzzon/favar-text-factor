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

Writes reports/results/added_fc_splits.csv and added_fc_test_counts.csv.
"""

from __future__ import annotations

import pandas as pd

from src.eval import evaluate as E

BREAK = "2020-01"
PANDEMIC = (pd.Period("2020-03", "M"), pd.Period("2021-06", "M"))
LEVEL = 0.05
TARGETS = ("ip", "inflation", "unemployment")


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
        s = ratios(E.load(country), country)
        stored = pd.read_csv(E.RES / f"tab_fc_rmse_{country}.csv")
        same = s[s["sample"] == "all"].drop(columns=["country", "sample"]).reset_index(drop=True)
        pd.testing.assert_frame_equal(same[stored.columns], stored, check_dtype=False)      # the forecasts of the main table
        splits.append(s)
        counts.append(test_counts(country))
    pd.concat(splits, ignore_index=True).to_csv(E.RES / "added_fc_splits.csv", index=False)
    c = pd.concat(counts, ignore_index=True)
    c.to_csv(E.RES / "added_fc_test_counts.csv", index=False)
    print(c.to_string(index=False))


if __name__ == "__main__":
    main()
