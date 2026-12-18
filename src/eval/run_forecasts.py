"""Preregistered pseudo out-of-sample forecast evaluation (RUNBOOK task T6).

    python -m src.eval.run_forecasts --country sweden|us [--dev] [--max-origins N]

One file per origin under reports/results/forecasts/<country>/<origin>.csv, so a run can stop and
resume. --dev runs only origins whose forecast targets lie inside the first training window
(development and debugging, RUNBOOK section 5); dev output goes to a separate folder that is not
used in the evaluation.
"""

from __future__ import annotations

import argparse
import copy
import os
import json
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from src.eval import models as M
from src.models.open_favar import standardize_cols

REPO = Path(__file__).resolve().parents[2]
PREREG = REPO / "config" / "preregistration.yaml"
OUTDIR = REPO / "reports" / "results" / "forecasts"
SEED = 20261218
N_JOBS = int(os.environ.get("FC_JOBS", "4"))   # execution only; results do not depend on it
KIND = {"ip": "growth", "inflation": "growth", "unemployment": "change"}
LINEAR = ["AR", "DI", "FAVAR", "FAVAR_TEXT", "BVAR", "ENET"]
ALL = ["AR", "DI", "FAVAR", "FAVAR_TEXT", "BVAR", "ENET", "RF", "LGBM"]


# ----------------------------------------------------------------------------------------- data
def fill_inside(level: pd.Series, kind: str) -> pd.Series:
    """Interpolate gaps between observed months (log-linear for growth targets); leave the ends alone."""
    if kind == "growth":
        return np.exp(np.log(level).interpolate(limit_area="inside"))
    return level.interpolate(limit_area="inside")


def monthly_x(level: pd.Series, kind: str) -> pd.Series:
    return 1200 * np.log(level).diff() if kind == "growth" else level.diff()


class SwedenData:
    def __init__(self, prereg: dict):
        from src.panel.sweden_panel import build_sweden_panel
        self.build = build_sweden_panel
        self.cfg = yaml.safe_load((REPO / "config" / "series_sweden.yaml").read_text())
        self.lv = pd.read_csv(REPO / "data" / "processed" / "sweden_levels.csv", index_col=0, parse_dates=True)
        self.targets = prereg["targets"]["sweden"]
        self.ind = prereg["policy_indicator"]["sweden"]
        self.speed = {s["id"]: s["speed"] for s in self.cfg["series"]}
        s = prereg["samples"]["sweden"]
        self.start, self.end = s["first_window"][0], s["end"]
        self.eval_from = pd.Timestamp(s["evaluation_from"])
        self.first_end = pd.Timestamp(s["first_window"][1])
        tf = pd.read_csv(REPO / "data" / "scores" / "monthly_factors.csv", parse_dates=["month"])
        self.txt = tf[tf.institution == "riksbank"].set_index("month")["hawk"]
        # truth: final-vintage adjusted levels over the full sample
        full = self.build(self.lv, self.cfg)
        self.truth_x = {k: monthly_x(full.adjusted_levels[v], KIND[k]) for k, v in self.targets.items()}
        self.bvar_vars = prereg["models"]["BVAR"]["variables"]["sweden"]

    def origins(self) -> list[pd.Timestamp]:
        return list(pd.date_range(self.eval_from, self.end, freq="MS"))

    def at(self, t: pd.Timestamp) -> dict:
        """Data available at origin t. Row s holds slow series of s-1 and fast series of s."""
        cfg = copy.deepcopy(self.cfg)
        cfg["sample"].update({"start": self.start, "end": t.strftime("%Y-%m")})
        cfg.setdefault("policy", {})["exclude_from_panel"] = [self.ind]
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            P = self.build(self.lv.loc[:t], cfg)
        X = P.X.copy()
        slow = [c for c in X.columns if self.speed[c] == "slow"]
        X[slow] = X[slow].shift(1)
        X = X.iloc[1:]
        idx = X.index
        xs = {}
        for k, v in self.targets.items():
            x = monthly_x(P.adjusted_levels[v].loc[:t], KIND[k]).shift(1)  # slow: known through t-1
            xs[k] = x.reindex(idx).to_numpy()
        R = self.lv[self.ind].reindex(idx).to_numpy()
        T = transformed_bvar(P, self.bvar_vars, self.speed, idx)
        return {"date": t, "idx": idx, "X": standardize_cols(X.to_numpy()), "x": xs, "R": R,
                "txt": self.txt.reindex(idx).to_numpy(), "bvar": T}

    def truth(self, t: pd.Timestamp, target: str, h: int) -> float:
        x = self.truth_x[target]
        # aligned: row t's target is x_{t-1}; the h-step target uses x_t .. x_{t+h-1}
        w = x.loc[t: t + pd.DateOffset(months=h - 1)]
        if len(w) < h or w.isna().any():
            return np.nan
        return M.cumulate(w.to_numpy(), KIND[target])


def transformed_bvar(P, names, speed, idx) -> np.ndarray:
    cols = []
    for v in names:
        s = P.transformed[v] if v in P.transformed else None
        if v in P.X.columns:
            s = P.X[v]
        s = s.copy()
        if speed.get(v) == "slow":
            s = s.shift(1)
        cols.append(s.reindex(idx))
    B = pd.concat(cols, axis=1).ffill().bfill()
    return B.to_numpy()


class UsData:
    def __init__(self, prereg: dict):
        from src.fetch import fred_md
        from src.models.run_us_bbe import apply_transform_variant
        from src.panel.us_panel import build_us_panel
        self.fred_md, self.build, self.atv = fred_md, build_us_panel, apply_transform_variant
        self.ucfg = yaml.safe_load((REPO / "config" / "us_bbe.yaml").read_text())
        self.ref = yaml.safe_load((REPO / "config" / "bbe_reference.yaml").read_text())
        self.targets = prereg["targets"]["us"]
        self.ind = prereg["policy_indicator"]["us"]
        s = prereg["samples"]["us"]
        self.window_start = s["window_start"]
        self.first_v = s["first_origin_vintage"]
        self.vintages = sorted(v for v in fred_md.list_vintages() if v >= self.first_v)
        latest, _ = fred_md.load_current()
        self.truth_x = {k: monthly_x(latest[v], KIND[k]) for k, v in self.targets.items()}
        self.truth_level = {k: latest[v] for k, v in self.targets.items()}
        self.appendix_all = fred_md.load_appendix()
        tf = pd.read_csv(REPO / "data" / "scores" / "monthly_factors.csv", parse_dates=["month"])
        self.txt = tf[tf.institution == "fed"].set_index("month")["hawk"]
        self.bvar_vars = prereg["models"]["BVAR"]["variables"]["us"]

    def origins(self) -> list[str]:
        return self.vintages

    def at(self, v: str, window_start: str | None = None) -> dict:
        data, tcodes = self.fred_md.load_vintage(v)
        appendix = self.fred_md.match_appendix(data.columns, self.appendix_all)
        # series of old vintages without a FRED-MD group in the current appendix cannot be classified
        # slow or fast; they are left out of that vintage's panel
        keep = [c for c in data.columns if c in appendix.index and pd.notna(appendix.loc[c, "group"])]
        data, tcodes = data[keep], tcodes.reindex(keep)
        tc, _ = self.atv(tcodes, appendix, self.ucfg["transforms"]["bbe_appendix"], self.ref["series_map"])
        need = list(self.targets.values()) + [self.ind]
        last = min(data[c].last_valid_index() for c in need)
        u = copy.deepcopy(self.ucfg)
        u["samples"]["fc"] = {"start": window_start or self.window_start, "end": last.strftime("%Y-%m")}
        u["policy"] = {"series": self.ind, "in_panel": False}
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            P = self.build(data.loc[:last], tc, appendix, u, "fc")
        idx = P.X.index
        # A month missing inside a vintage (October 2025 CPI and unemployment were never published after
        # the 2025 shutdown) is interpolated in the level (log level for growth targets), so models that
        # need complete data can run; the vintage's own neighbouring months are used, nothing later.
        xs = {k: monthly_x(fill_inside(data[c], KIND[k]), KIND[k]).reindex(idx).to_numpy() for k, c in self.targets.items()}
        bv = pd.concat([P.X[c] if c in P.X.columns else P.transformed[c] for c in self.bvar_vars if c in P.transformed.columns],
                       axis=1).reindex(idx).ffill().bfill().to_numpy()
        return {"date": last, "idx": idx, "X": standardize_cols(P.X.to_numpy()), "x": xs, "R": P.policy.to_numpy(),
                "txt": self.txt.reindex(idx).to_numpy(), "bvar": bv}

    def truth(self, t: pd.Timestamp, target: str, h: int) -> float:
        """Outcome from the end points in the latest vintage: identical to cumulating the monthly
        changes when no month is missing, and still defined when a month inside the window is."""
        lv = self.truth_level[target]
        a, b = lv.get(t), lv.get(t + pd.DateOffset(months=h))
        if a is None or b is None or pd.isna(a) or pd.isna(b):
            return np.nan
        return 1200 * (np.log(b) - np.log(a)) / h if KIND[target] == "growth" else float(b - a)


# ----------------------------------------------------------------------------------------- models
def make_enet(alpha, l1):
    from sklearn.linear_model import ElasticNet
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    return lambda: make_pipeline(StandardScaler(), ElasticNet(alpha=alpha, l1_ratio=l1, max_iter=5000))


def make_rf(mf, leaf, n_est=300):
    from sklearn.ensemble import RandomForestRegressor
    return lambda: RandomForestRegressor(n_estimators=n_est, max_features=mf, min_samples_leaf=leaf, n_jobs=N_JOBS, random_state=SEED)


def make_lgbm(leaves, n_est):
    from lightgbm import LGBMRegressor
    return lambda: LGBMRegressor(num_leaves=leaves, n_estimators=n_est, learning_rate=0.05, min_child_samples=10, subsample=0.8,
                                 subsample_freq=1, colsample_bytree=0.8, random_state=SEED, verbose=-1, n_jobs=N_JOBS)


GRIDS = {
    "ENET": [(a, l) for a in np.logspace(-2, 0, 8) for l in (0.1, 0.5, 0.9, 1.0)],
    "RF": [(mf, leaf) for mf in (0.33, 1.0) for leaf in (5, 15)],
    "LGBM": [(nl, ne) for nl in (4, 8) for ne in (100, 300)],
}
MAKERS = {"ENET": make_enet, "RF": make_rf, "LGBM": make_lgbm}
LAMBDAS = [0.05, 0.1, 0.2, 0.5, 1.0]


def feats_for(model, d, target):
    return M.enet_features(d["x"][target], d["X"]) if model == "ENET" else M.ml_features(d["x"][target], d["X"], KIND[target])


def select_hp(d: dict, target: str, h: int) -> dict:
    kind = KIND[target]
    y = M.direct_target(d["x"][target], h, kind)
    hp = {}
    f = feats_for("ENET", d, target)
    hp["ENET"] = list(M.enet_select(f, y, h, np.logspace(-2, 0, 8), (0.1, 0.5, 0.9, 1.0)))
    for model in ("RF", "LGBM"):
        grid = GRIDS[model]
        f = feats_for(model, d, target)
        cv_make = (lambda g: make_rf(*g, n_est=100)) if model == "RF" else (lambda g: MAKERS[model](*g))
        scores = [M.ts_cv_score(cv_make(g), f, y, h) for g in grid]
        hp[model] = list(grid[int(np.argmin(scores))])
    B = np.column_stack([d["x"][target], d["bvar"]])
    try:
        hp["BVAR"] = M.bvar_cv_lambda(B, 0, h, kind, LAMBDAS)
    except (np.linalg.LinAlgError, ValueError):   # the BVAR forecast is then recorded as an error, not dropped
        hp["BVAR"] = None
    return hp


def forecasts(d: dict, target: str, h: int, hp: dict, models: list[str], rolling: int | None = None) -> dict:
    kind = KIND[target]
    if rolling:
        d = {**d, **{k: d[k][-rolling:] for k in ("X", "R", "txt", "bvar")}, "x": {k: v[-rolling:] for k, v in d["x"].items()}}
        d["X"] = standardize_cols(d["X"])
    x, X, R = d["x"][target], d["X"], d["R"]
    out = {}
    for m in models:
        try:
            if m == "AR":
                out[m] = M.ar_direct(x, h, kind)
            elif m == "DI":
                out[m] = M.di_direct(x, X, h, kind)
            elif m == "FAVAR":
                out[m] = M.favar_iterated(x, X, R, h, kind)
            elif m == "FAVAR_TEXT":
                out[m] = M.favar_iterated(x, X, R, h, kind, txt=d["txt"])
            elif m == "BVAR":
                B = np.column_stack([x, d["bvar"]])
                out[m] = M.cumulate(M.bvar_minnesota(B, 6, hp["BVAR"], h)[:, 0], kind)
            else:
                y = M.direct_target(x, h, kind)
                out[m] = M.fit_predict_sklearn(MAKERS[m](*hp[m]), feats_for(m, d, target), y)
        except Exception as e:  # recorded, never silently dropped
            out[m] = np.nan
            out[m + "_error"] = f"{type(e).__name__}: {e}"[:120]
    return out


# ----------------------------------------------------------------------------------------- loop
def run(country: str, dev: bool, max_origins: int | None, shard: tuple[int, int] = (0, 1)) -> None:
    prereg = yaml.safe_load(PREREG.read_text())
    D = SwedenData(prereg) if country == "sweden" else UsData(prereg)
    horizons = prereg["horizons"]
    targets = list(D.targets)
    out = OUTDIR / (f"{country}_dev" if dev else country)
    out.mkdir(parents=True, exist_ok=True)
    origins = D.origins()
    if dev:
        if country == "sweden":
            origins = list(pd.date_range("2010-01", "2011-12", freq="MS"))
        else:
            origins = [v for v in sorted(D.fred_md.list_vintages()) if "1999-08" <= v <= "1999-12"]
    roll_len = None
    hp_cache: dict = {}
    t0 = time.time()
    done = 0
    for i, o in enumerate(origins):
        key = o.strftime("%Y-%m") if isinstance(o, pd.Timestamp) else o
        path = out / f"{key}.csv"
        # shards take whole 12-origin hyperparameter cycles, so results do not depend on sharding
        if path.exists() or (i // 12) % shard[1] != shard[0]:
            continue
        d = D.at(o)
        if roll_len is None:
            first = D.at(origins[0])
            roll_len = len(first["idx"])
        cyc = (i // 12) * 12
        rows = []
        for tg in targets:
            for h in horizons:
                if (tg, h, cyc) not in hp_cache:
                    dsel = d if cyc == i else D.at(origins[cyc])
                    hp_cache[(tg, h, cyc)] = select_hp(dsel, tg, h)
                hp = hp_cache[(tg, h, cyc)]
                # dev runs on US vintages before 2000 must not see outcomes from the evaluation period
                truth = np.nan if (dev and country == "us") else D.truth(d["date"], tg, h)
                # the US windows start in 1960, before the Fed speeches; FAVAR_TEXT runs there only in the 1997 pair
                exp_models = [m for m in ALL if not (country == "us" and m == "FAVAR_TEXT")]
                lin_models = [m for m in LINEAR if not (country == "us" and m == "FAVAR_TEXT")]
                fc = forecasts(d, tg, h, hp, exp_models)
                fr = forecasts(d, tg, h, hp, lin_models, rolling=roll_len)
                for m in exp_models:
                    rows.append({"country": country, "origin": key, "data_end": d["date"].strftime("%Y-%m"), "target": tg, "h": h,
                                 "model": m, "window": "expanding", "forecast": fc[m], "truth": truth,
                                 "hp": json.dumps(hp.get(m)) if m in hp else "", "error": fc.get(m + "_error", "")})
                for m in lin_models:
                    rows.append({"country": country, "origin": key, "data_end": d["date"].strftime("%Y-%m"), "target": tg, "h": h,
                                 "model": m, "window": "rolling", "forecast": fr[m], "truth": truth,
                                 "hp": json.dumps(hp.get(m)) if m in hp else "", "error": fr.get(m + "_error", "")})
                if country == "us" and pd.Timestamp(key) >= pd.Timestamp("2005-01"):
                    d97 = d.get("_d97") or D.at(o, window_start="1997-01")
                    d["_d97"] = d97
                    f97 = forecasts(d97, tg, h, hp, ["FAVAR", "FAVAR_TEXT"])
                    for m in ("FAVAR", "FAVAR_TEXT"):
                        rows.append({"country": country, "origin": key, "data_end": d97["date"].strftime("%Y-%m"), "target": tg, "h": h,
                                     "model": m + "_97", "window": "expanding_from_1997", "forecast": f97[m], "truth": truth,
                                     "hp": "", "error": f97.get(m + "_error", "")})
        pd.DataFrame(rows).to_csv(path, index=False, float_format="%.6g")
        done += 1
        print(f"{country} {key} done ({done}, {time.time() - t0:.0f}s)", flush=True)
        if max_origins and done >= max_origins:
            break


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--country", required=True, choices=["sweden", "us"])
    ap.add_argument("--dev", action="store_true")
    ap.add_argument("--max-origins", type=int)
    ap.add_argument("--shard", default="0/1", help="k/n: run only hyperparameter cycles c with c %% n == k")
    a = ap.parse_args(argv)
    k, n = (int(x) for x in a.shard.split("/"))
    run(a.country, a.dev, a.max_origins, (k, n))


if __name__ == "__main__":
    main()
