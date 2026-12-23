"""Preregistered pseudo out-of-sample forecast evaluation (config/preregistration.yaml).

    python -m src.eval.run_forecasts --country sweden|us [--dev] [--max-origins N]

One file per origin under reports/results/forecasts/<country>/<origin>.csv, so a run can stop and
resume. The files of the published comparison are in the repository, and an origin that has a file is
skipped: in a fresh clone this command computes nothing and says so. To compute an origin again, delete
its file first; all 488 take hours. --dev runs only origins whose forecast targets lie inside the first
training window (development and debugging); dev output goes to a separate folder that is not used in the
evaluation.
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
from src.panel.transforms import remove_outliers, transform_series

REPO = Path(__file__).resolve().parents[2]
PREREG = REPO / "config" / "preregistration.yaml"
OUTDIR = REPO / "reports" / "results" / "forecasts"
SEED = 20261218
N_JOBS = int(os.environ.get("FC_JOBS", "4"))   # execution only; results do not depend on it
KIND = {"ip": "growth", "inflation": "growth", "unemployment": "change"}
LINEAR = ["AR", "DI", "FAVAR", "FAVAR_TEXT", "BVAR", "ENET"]
ALL = ["AR", "DI", "FAVAR", "FAVAR_TEXT", "BVAR", "ENET", "RF", "LGBM"]
OLD_NAMES = {"WPSFD49207": "PPIFGS"}   # producer prices of finished goods, renamed in FRED-MD in March 2016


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
        """Data available at origin t. Row s holds slow series of s-1 and fast series of s.

        The slow series are cut at t-1 before anything is computed from them: the seasonal adjustment, the outlier
        rule and the gap filling use the last observation too, and the value of month t is not published yet at t."""
        cfg = copy.deepcopy(self.cfg)
        cfg["sample"].update({"start": self.start, "end": t.strftime("%Y-%m")})
        cfg.setdefault("policy", {})["exclude_from_panel"] = [self.ind]
        slow = [c for c, sp in self.speed.items() if sp == "slow"]
        known = self.lv.loc[:t].copy()
        known.loc[t, slow] = np.nan
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            P = self.build(known, cfg, lagged=slow)
        X = P.X
        idx = X.index
        months = pd.date_range(known.index[0], t, freq="MS")
        xs = {}
        for k, v in self.targets.items():
            x = monthly_x(P.adjusted_levels[v].reindex(months), KIND[k]).shift(1)  # slow: known through t-1
            xs[k] = x.reindex(idx).to_numpy()
        R = self.lv[self.ind].reindex(idx).to_numpy()
        return {"date": t, "idx": idx, "X": standardize_cols(X.to_numpy()), "x": xs, "R": R,
                "txt": self.txt.reindex(idx).to_numpy(), **self.bvar_data(P, idx)}

    def bvar_data(self, P, idx) -> dict:
        """The preregistered BVAR series with their panel transformations, slow ones lagged like the panel."""
        cols = []
        for v in self.bvar_vars:
            if v in P.X.columns:
                cols.append(P.X[v])
            else:
                cols.append((P.transformed[v].shift(1) if self.speed[v] == "slow" else P.transformed[v]).reindex(idx))
        return bvar_block(cols, self.bvar_vars, self.targets, {v: int(P.meta.loc[v, "tcode"]) for v in self.targets.values()})

    def truth(self, t: pd.Timestamp, target: str, h: int) -> float:
        x = self.truth_x[target]
        # aligned: row t's target is x_{t-1}; the h-step target uses x_t .. x_{t+h-1}
        w = x.loc[t: t + pd.DateOffset(months=h - 1)]
        if len(w) < h or w.isna().any():
            return np.nan
        return M.cumulate(w.to_numpy(), KIND[target])


MAX_GAP = 3      # months for which a BVAR series may repeat its nearest value; no origin of the comparison needs more than one


def longest_gap(x: pd.Series) -> int:
    """Length of the longest run of missing values."""
    missing = x.isna()
    return int(missing.groupby((~missing).cumsum()).sum().max())


def bvar_block(cols: list[pd.Series], names: list[str], targets: dict, tcodes: dict) -> dict:
    """The BVAR's data: one column per preregistered series, and for each target its own column and transformation code.

    A series that is empty, or that starts late, stops for a while or ends early by more than MAX_GAP months, is an error.
    This is about listed series outside the factor panel. Those in the panel come here with their gaps already filled by
    the filling step, like the rest of the panel; the panel drops a series that lacks more than 5 per cent of its window."""
    empty = [n for n, c in zip(names, cols) if c.isna().all()]
    if empty:
        raise ValueError(f"preregistered BVAR series without data: {empty}")
    gaps = {n: longest_gap(c) for n, c in zip(names, cols)}
    if max(gaps.values()) > MAX_GAP:
        raise ValueError(f"preregistered BVAR series with a gap of more than {MAX_GAP} months: "
                         + ", ".join(f"{n} ({g} months)" for n, g in gaps.items() if g > MAX_GAP))
    B = pd.concat(cols, axis=1).ffill().bfill()
    return {"bvar": B.to_numpy(), "bvar_target": {k: (names.index(v), int(tcodes[v])) for k, v in targets.items()}}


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
        everything = data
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
            # a listed BVAR series under its old name: transformed and cleaned like its successor, for the BVAR only
            renamed = {}
            for new, old in OLD_NAMES.items():
                if new in self.bvar_vars and new not in everything.columns and old in everything.columns:
                    x = transform_series(everything[old].loc[:last], int(self.ref["series_map"][new]["tcode"])).loc[P.X.index[0]:last]
                    renamed[new] = remove_outliers(x.to_frame(new), u["panel"]["outlier_n_iqr"])[0][new]
        idx = P.X.index
        # A month missing inside a vintage (October 2025 CPI and unemployment were never published after
        # the 2025 shutdown) is interpolated in the level (log level for growth targets), so models that
        # need complete data can run; the vintage's own neighbouring months are used, nothing later.
        xs = {k: monthly_x(fill_inside(data[c], KIND[k]), KIND[k]).reindex(idx).to_numpy() for k, c in self.targets.items()}
        return {"date": last, "idx": idx, "X": standardize_cols(P.X.to_numpy()), "x": xs, "R": P.policy.to_numpy(),
                "txt": self.txt.reindex(idx).to_numpy(), "filled": P.transformed[P.X.columns].isna(),
                **self.bvar_data(P, idx, tc, renamed)}

    def bvar_data(self, P, idx, tc: pd.Series, renamed: dict) -> dict:
        """The preregistered BVAR series with their panel transformations. A series missing in the vintage is an error."""
        cols = []
        for v in self.bvar_vars:
            if v in P.X.columns:
                cols.append(P.X[v])
            elif v in P.transformed.columns:
                cols.append(P.transformed[v].reindex(idx))
            elif v in renamed:
                cols.append(renamed[v].reindex(idx))
            else:
                raise ValueError(f"preregistered BVAR series {v} is not in this vintage")
        return bvar_block(cols, self.bvar_vars, self.targets, {v: int(tc[v]) for v in self.targets.values()})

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
    col, tcode = d["bvar_target"][target]
    try:
        hp["BVAR"] = M.bvar_cv_lambda(d["bvar"], col, h, tcode, LAMBDAS)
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
                col, tcode = d["bvar_target"][target]
                out[m] = M.bvar_outcome(M.bvar_minnesota(d["bvar"], 6, hp["BVAR"], h)[:, col], d["bvar"][-1, col], tcode)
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
    d_cycle: dict = {}      # data at the origin that starts the current hyperparameter cycle, for a run that resumes inside one
    t0 = time.time()
    done = skipped = 0
    for i, o in enumerate(origins):
        key = o.strftime("%Y-%m") if isinstance(o, pd.Timestamp) else o
        path = out / f"{key}.csv"
        # shards take whole 12-origin hyperparameter cycles, so results do not depend on sharding
        if (i // 12) % shard[1] != shard[0]:
            continue
        if path.exists():
            skipped += 1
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
                    if cyc not in d_cycle:
                        d_cycle = {cyc: d if cyc == i else D.at(origins[cyc])}
                    hp_cache[(tg, h, cyc)] = select_hp(d_cycle[cyc], tg, h)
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
        # written under another name first: an interrupted run must not leave half a file that the next one skips
        part = path.with_suffix(".part")
        pd.DataFrame(rows).to_csv(part, index=False, float_format="%.6g")
        os.replace(part, path)
        done += 1
        print(f"{country} {key} done ({done}, {time.time() - t0:.0f}s)", flush=True)
        if max_origins and done >= max_origins:
            break
    print(f"{country}: {done} origins computed; {skipped} already had a file in {out} and were not computed again "
          "(delete an origin's file to do that)", flush=True)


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
