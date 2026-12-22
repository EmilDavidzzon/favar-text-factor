"""Does the US speech comparison depend on where the gap filling starts?

    python -m src.eval.added_filling [--jobs 3]

Added after the results were known (decisions log, 2026-12-22, the entry on the checks, point 4). It replaces nothing.

The filling step (src.models.factors.em_impute) starts from the means of the series. In the windows from 1997, which only
the two models of the speech comparison use, other starts can lead to other solutions. This module looks for them at every
origin from May 2020, the first one whose window holds April 2020, and forecasts with each.

Starts: the means, as in the comparison, and the two solutions at the origin CARRIED, carried over in standard deviations
of each series. At CARRIED the second solution is the first different one that random starts lead to.
Fit: mean squared distance between the observed cells and the common component, in standard deviations of each series.

Writes reports/results/added_fc_filling.csv, one row per origin and solution (solution 0 is the comparison's own) with its
fit and its forecasts, and added_fc_filling_tests.csv, the comparison with the solution that fits best at each origin and
with the best one that is not the comparison's own. An interrupted run goes on where it stopped; delete the first file to
start again.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed

import numpy as np
import pandas as pd
import yaml

from src.eval import added, evaluate as E, run_forecasts as R
from src.models.factors import em_impute, pca, standardize

WINDOW = "1997-01"
FACTORS = yaml.safe_load((R.REPO / "config" / "us_bbe.yaml").read_text())["panel"]["em_factors"]
CARRIED = "2022-04"
SAME = 0.01          # solutions whose filled cells all lie within this many standard deviations are one solution
OUT, TESTS = E.RES / "added_fc_filling.csv", E.RES / "added_fc_filling_tests.csv"
MODELS = {"FAVAR": "FAVAR_97", "FAVAR_TEXT": "FAVAR_TEXT_97"}


def unfilled(d: dict) -> pd.DataFrame:
    """The panel of an origin in standard deviations of each series, with its empty cells empty again."""
    Z, _, _ = standardize(np.where(d["filled"], np.nan, d["X"]))
    return pd.DataFrame(Z, index=d["idx"], columns=d["filled"].columns)


def fit(Z: np.ndarray, filled: np.ndarray, r: int = FACTORS) -> float:
    mu, sd = filled.mean(axis=0), filled.std(axis=0)
    common = pca((filled - mu) / sd, r).common_component() * sd + mu
    return float(((Z - common)[~np.isnan(Z)] ** 2).mean())


def solutions(Z: pd.DataFrame, starts: dict[str, pd.DataFrame], r: int = FACTORS, enough: int | None = None) -> list[dict]:
    """The different solutions that the means and the given starts lead to, up to `enough` of them; the one from the means
    comes first. A start that doesn't converge is left out."""
    X, found = Z.to_numpy(), []
    empty = np.isnan(X)
    for name, start in {"means": None, **starts}.items():
        if len(found) == enough:
            break
        try:
            em = em_impute(X, r=r, max_iter=30_000 if found else 100_000,
                           start=None if start is None else start.reindex(index=Z.index, columns=Z.columns).fillna(0).to_numpy())
        except RuntimeError:
            if not found:
                raise
            continue
        apart = [float(np.abs(em.filled - f["filled"])[empty].max()) for f in found]
        if min(apart, default=1.0) > SAME:
            found.append({"start": name, "rounds": em.n_iter, "fit": fit(X, em.filled, r), "filled": em.filled,
                          "distance": apart[0] if apart else 0.0, "largest": float(np.abs(em.filled[empty]).max())})
    return found


def carried(D: R.UsData) -> dict[str, pd.DataFrame]:
    """The filled cells of both solutions at the origin CARRIED."""
    Z = unfilled(D.at(CARRIED, WINDOW))
    rng = np.random.default_rng(R.SEED)
    random = {f"random {i}": pd.DataFrame((3, 10)[i % 2] * rng.standard_normal(Z.shape), Z.index, Z.columns) for i in range(40)}
    both = solutions(Z, random, enough=2)
    return {f"{CARRIED} {which}": pd.DataFrame(s["filled"], Z.index, Z.columns).where(Z.isna()) for s, which in zip(both, ("own", "second"))}


def one(v: str, starts: dict[str, pd.DataFrame]) -> pd.DataFrame:
    d = R.UsData(yaml.safe_load(R.PREREG.read_text())).at(v, WINDOW)
    rows = []
    for i, s in enumerate(solutions(unfilled(d), starts)):
        d["X"] = R.standardize_cols(s["filled"])
        fc = {f"{MODELS[m]} {tg} {h}": R.forecasts(d, tg, h, {}, [m])[m] for m in MODELS for tg in added.TARGETS for h in (1, 3, 6, 12)}
        rows.append({"origin": v, "solution": i, **{k: s[k] for k in ("start", "rounds", "fit", "distance", "largest")}, **fc})
    return pd.DataFrame(rows)


def choose(t: pd.DataFrame) -> dict[str, pd.Series]:
    """Which solution each variant takes at each origin."""
    s = t.sort_values(["origin", "fit"])
    return {"the comparison's own": t[t.solution == 0].set_index("origin").solution,
            "the best fit": s.groupby("origin").solution.first(),
            "the best of the others": s[s.solution > 0].groupby("origin").solution.first()}


def replaced(d: pd.DataFrame, t: pd.DataFrame, pick: pd.Series) -> pd.DataFrame:
    """All US forecasts, with the pair's replaced by those of the picked solutions."""
    p = t.merge(pick.rename("solution").reset_index(), on=["origin", "solution"]).set_index("origin")
    d = d.copy()
    for m in added.PAIR:
        for tg in added.TARGETS:
            for h in (1, 3, 6, 12):
                at = (d.model == m) & (d.target == tg) & (d.h == h) & d.origin.isin(p.index)
                d.loc[at, "forecast"] = d.loc[at, "origin"].map(p[f"{m} {tg} {h}"])
    return d


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=1)
    a = ap.parse_args(argv)
    D = R.UsData(yaml.safe_load(R.PREREG.read_text()))
    have = pd.read_csv(OUT, dtype={"origin": str}) if OUT.exists() else pd.DataFrame({"origin": []})
    todo = [v for v in D.origins() if v >= added.EXPLODES[0] and v not in set(have.origin)]
    if todo:
        starts = carried(D)
        with ProcessPoolExecutor(a.jobs) as pool:
            for job in as_completed([pool.submit(one, v, starts) for v in todo]):
                have = pd.concat([have, job.result()] if len(have) else [job.result()], ignore_index=True)
                have = have.sort_values(["origin", "solution"]).astype({"solution": int, "rounds": int})
                have.to_csv(OUT, index=False)
                print(job.result().iloc[:, :7].to_string(header=False, index=False), flush=True)
    d = E.load("us")
    own = have[have.solution == 0]
    stored = replaced(d, have, own.set_index("origin").solution)
    gap = (stored.forecast - d.forecast).abs() / d.forecast.abs().clip(lower=1)
    if gap.max() > 1e-3:
        raise ValueError(f"the forecasts from the means are not those of the comparison (largest relative gap {gap.max():.1e})")
    tests = [added.speech_pair(replaced(d, have, pick)).assign(filling=name) for name, pick in choose(have).items()]
    pd.concat(tests, ignore_index=True).to_csv(TESTS, index=False)


if __name__ == "__main__":
    main()
