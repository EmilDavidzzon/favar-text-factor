"""Evaluate the preregistered forecasts: relative RMSE, Clark-West, DM-HLN, Giacomini-White, MCS.

    python -m src.eval.evaluate

Reads reports/results/forecasts/<country>/*.csv and writes reports/results/tab_fc_*.csv,
forecast_evaluation_long.csv and forecast_summary.json (captions and macros for the report).
Every model, target and horizon in the preregistration is reported; nothing is dropped.
"""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import numpy as np
import pandas as pd

from src.eval import stats as S

REPO = Path(__file__).resolve().parents[2]
FC = REPO / "reports" / "results" / "forecasts"
RES = REPO / "reports" / "results"
TARGET_LABEL = {"ip": "IP", "inflation": "inflation", "unemployment": "unemployment"}
NESTED = [("AR", "DI"), ("AR", "FAVAR"), ("AR", "BVAR"), ("AR", "ENET"), ("FAVAR", "FAVAR_TEXT"), ("FAVAR_97", "FAVAR_TEXT_97")]


def load(country: str) -> pd.DataFrame:
    files = sorted((FC / country).glob("*.csv"))
    if not files:
        return pd.DataFrame()
    d = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
    # outcomes are recomputed with the current truth function (end points of the window in the
    # latest data), so every row uses the same definition
    import yaml
    from src.eval import run_forecasts as R
    prereg = yaml.safe_load(R.PREREG.read_text())
    D = R.SwedenData(prereg) if country == "sweden" else R.UsData(prereg)
    keys = d[["origin", "data_end", "target", "h"]].drop_duplicates()
    tr = {}
    for r in keys.itertuples(index=False):
        t = pd.Timestamp(r.origin) if country == "sweden" else pd.Timestamp(r.data_end)
        tr[(r.origin, r.data_end, r.target, r.h)] = D.truth(t, r.target, int(r.h))
    d["truth"] = [tr[k] for k in zip(d.origin, d.data_end, d.target, d.h)]
    return d[d.truth.notna()]


def wide(d: pd.DataFrame, window: str, target: str, h: int, models=None) -> pd.DataFrame:
    x = d[(d.window.isin([window] if isinstance(window, str) else window)) & (d.target == target) & (d.h == h)]
    w = x.pivot_table(index="origin", columns="model", values="forecast", aggfunc="first")
    w["truth"] = x.groupby("origin").truth.first()
    if models:
        w = w[[m for m in models if m in w.columns] + ["truth"]]
    return w.dropna()


def rmse(e) -> float:
    return float(np.sqrt(np.mean(np.square(e))))


def evaluate_country(d: pd.DataFrame, country: str, windows=("expanding",)) -> dict:
    out = {"rmse": [], "tests": [], "mcs": [], "rolling": [], "pair": []}
    for tg in ("ip", "inflation", "unemployment"):
        for h in sorted(d.h.unique()):
            w = wide(d, list(windows), tg, int(h))
            models = [c for c in w.columns if c != "truth"]
            if "AR" not in models or w.empty:
                continue
            e = {m: w["truth"] - w[m] for m in models}
            base = rmse(e["AR"])
            row = {"target": TARGET_LABEL[tg], "h": int(h), "origins": len(w), "AR RMSE": round(base, 3)}
            row.update({m: round(rmse(e[m]) / base, 3) for m in models if m != "AR"})
            out["rmse"].append(row)
            for m in models:
                if m == "AR":
                    continue
                r = S.dm_hln(e["AR"].to_numpy(), e[m].to_numpy(), int(h))
                out["tests"].append({"target": TARGET_LABEL[tg], "h": int(h), "model": m, "test": "DM-HLN vs AR", "stat": round(r["stat"], 3), "p": round(r["p"], 4), "n": r["n"]})
            for small, big in NESTED:
                if small in w and big in w:
                    r = S.clark_west(w["truth"].to_numpy(), w[small].to_numpy(), w[big].to_numpy(), int(h))
                    out["tests"].append({"target": TARGET_LABEL[tg], "h": int(h), "model": f"{big} vs {small}", "test": "Clark-West", "stat": round(r["stat"], 3), "p": round(r["p"], 4), "n": r["n"]})
            losses = pd.DataFrame({m: e[m] ** 2 for m in models})
            mc = S.mcs(losses, int(h))
            old = S.mcs(losses, int(h), bootstrap="stationary").set_index("model")      # the bootstrap used until 22 December 2026
            for _, r in mc.iterrows():
                out["mcs"].append({"target": TARGET_LABEL[tg], "h": int(h), "model": r.model, "mcs_p": round(float(r.mcs_p), 3), "in_mcs": bool(r.in_mcs), "origins": len(w),
                                   "mcs_p_stationary": round(float(old.mcs_p[r.model]), 3), "in_mcs_stationary": bool(old.in_mcs[r.model])})
            # rolling window, linear models
            wr = wide(d, "rolling", tg, int(h))
            if "AR" in wr:
                er = {m: wr["truth"] - wr[m] for m in wr.columns if m != "truth"}
                b = rmse(er["AR"])
                for m in er:
                    if m == "AR":
                        continue
                    g = S.gw_unconditional(er["AR"].to_numpy(), er[m].to_numpy(), int(h))
                    out["rolling"].append({"target": TARGET_LABEL[tg], "h": int(h), "model": m, "rel RMSE": round(rmse(er[m]) / b, 3), "GW p": round(g["p"], 4), "origins": len(wr)})
            # text pair
            for a, b in (("FAVAR", "FAVAR_TEXT"), ("FAVAR_97", "FAVAR_TEXT_97")):
                if a in w and b in w:
                    cw = S.clark_west(w["truth"].to_numpy(), w[a].to_numpy(), w[b].to_numpy(), int(h))
                    out["pair"].append({"country": country, "target": TARGET_LABEL[tg], "h": int(h), "pair": f"{b} / {a}",
                                        "rel RMSE": round(rmse(e[b]) / rmse(e[a]), 3), "CW p": round(cw["p"], 4), "origins": len(w)})
    return out


def main() -> None:
    summary = {"evaluated": dt.date.today().isoformat(), "captions": {}, "macros": {}}
    pairs, mcs_all = [], []
    for country in ("sweden", "us"):
        d = load(country)
        if d.empty:
            continue
        if country == "us":
            # the 1997-window pair starts in 2005: evaluate it, and the MCS over all models, on the common sample
            r_all = evaluate_country(d, country)
            d05 = d[d.origin >= "2005-01"]
            r05 = evaluate_country(d05, country, windows=("expanding", "expanding_from_1997"))
            r = {**r_all, "mcs": r05["mcs"], "pair": r05["pair"]}
            # all US models, including the 1997-window pair, against AR on the common 2005+ sample
            pd.DataFrame(r05["rmse"]).to_csv(RES / "tab_fc_rmse_us_2005.csv", index=False)
            pd.DataFrame(r05["tests"]).to_csv(RES / "tab_fc_tests_us_2005.csv", index=False)
            summary["captions"]["tab_fc_rmse_us_2005"] = ("US, origins from 2005-01: root mean squared error relative to AR for every model, "
                                                          "including the FAVAR pair estimated on windows from 1997-01 (FAVAR_97, FAVAR_TEXT_97).")
            summary["captions"]["tab_fc_tests_us_2005"] = ("US, origins from 2005-01: Diebold-Mariano tests with the HLN correction against AR and "
                                                           "Clark-West tests for nested pairs, including FAVAR_TEXT_97 against FAVAR_97.")
        else:
            r = evaluate_country(d, country)
        tag = country
        pd.DataFrame(r["rmse"]).to_csv(RES / f"tab_fc_rmse_{tag}.csv", index=False)
        t = pd.DataFrame(r["tests"])
        t.to_csv(RES / f"tab_fc_tests_{tag}.csv", index=False)
        m = pd.DataFrame(r["mcs"]).assign(country=country)
        mcs_all.append(m)
        pairs.append(pd.DataFrame(r["pair"]))
        if r["rolling"]:
            pd.DataFrame(r["rolling"]).assign(country=country).to_csv(RES / f"tab_fc_rolling_{tag}.csv", index=False)
        orig = sorted(d.origin.unique())
        summary["macros"][f"fc{country.capitalize()}First"] = orig[0]
        summary["macros"][f"fc{country.capitalize()}Last"] = orig[-1]
        summary["macros"][f"fc{country.capitalize()}N"] = len(orig)
        summary["captions"][f"tab_fc_rmse_{tag}"] = (f"{'Sweden' if country == 'sweden' else 'US'}: root mean squared error relative to the autoregression (AR RMSE in the target's units), expanding window, "
                                                       f"origins {orig[0]} to {orig[-1]}. Below 1: more accurate than AR.")
        summary["captions"][f"tab_fc_tests_{tag}"] = f"{'Sweden' if country == 'sweden' else 'US'}: Diebold-Mariano tests with the HLN correction against AR (two-sided) and Clark-West tests for nested pairs (one-sided)."
    if mcs_all:
        mc = pd.concat(mcs_all, ignore_index=True)
        piv = mc.pivot_table(index=["country", "target", "h"], columns="model", values="in_mcs", aggfunc="first")
        piv = piv.map(lambda v: "in" if v is True else ("" if v is False else "")).reset_index()
        piv.to_csv(RES / "tab_fc_mcs.csv", index=False)
        mc.to_csv(RES / "forecast_mcs_long.csv", index=False)
        # sets that exclude no model, under the preregistered fixed blocks and under the random blocks used before
        sets = mc.groupby(["country", "target", "h"])
        summary["macros"]["mcsSets"] = int(sets.ngroups)
        summary["macros"]["mcsAllIn"] = int(sets.in_mcs.all().sum())
        summary["macros"]["mcsAllInStationary"] = int(sets.in_mcs_stationary.all().sum())
        summary["captions"]["tab_fc_mcs"] = ("Models in the 90\\% model confidence set (squared error, range statistic, circular block bootstrap with blocks of h months, 10,000 draws). "
                                             "US: origins from 2005-01, all models including the 1997-window pair.")
    if pairs:
        pd.concat(pairs, ignore_index=True).to_csv(RES / "tab_fc_text_pair.csv", index=False)
        summary["captions"]["tab_fc_text_pair"] = "FAVAR with the speech factor against the same FAVAR without it: RMSE ratio and one-sided Clark-West p-value. US pair on windows from 1997-01, origins from 2005-01."
    roll = [pd.read_csv(f) for f in sorted(RES.glob("tab_fc_rolling_*.csv"))]
    if roll:
        pd.concat(roll, ignore_index=True).to_csv(RES / "tab_fc_rolling.csv", index=False)
        summary["captions"]["tab_fc_rolling"] = "Rolling window (length of the first window), linear models: RMSE relative to AR and Giacomini-White unconditional p-value."
    (RES / "forecast_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary["macros"], indent=1))


if __name__ == "__main__":
    main()
