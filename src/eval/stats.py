"""Forecast comparison tests: Diebold-Mariano with the HLN correction, Clark-West, Giacomini-White
(unconditional), and the model confidence set (via the arch package)."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats


def _nw_var(d: np.ndarray, lags: int) -> float:
    d = d - d.mean()
    n = len(d)
    v = d @ d / n
    for k in range(1, lags + 1):
        w = 1 - k / (lags + 1)
        v += 2 * w * (d[k:] @ d[:-k]) / n
    return v


def dm_hln(e1: np.ndarray, e2: np.ndarray, h: int) -> dict:
    """H0: equal MSE. d = e1^2 - e2^2 (positive mean: model 2 more accurate). Two-sided p-value from t(n-1)."""
    d = e1 ** 2 - e2 ** 2
    n = len(d)
    v = _nw_var(d, max(h - 1, 0))
    dm = d.mean() / np.sqrt(v / n) if v > 0 else np.nan
    k = np.sqrt((n + 1 - 2 * h + h * (h - 1) / n) / n)
    stat = dm * k
    return {"stat": float(stat), "p": float(2 * stats.t.sf(abs(stat), df=n - 1)), "n": n}


def clark_west(y: np.ndarray, f_small: np.ndarray, f_big: np.ndarray, h: int) -> dict:
    """H0: equal MSPE of nested models; one-sided, H1: the larger model is more accurate."""
    e1, e2 = y - f_small, y - f_big
    adj = e1 ** 2 - (e2 ** 2 - (f_small - f_big) ** 2)
    n = len(adj)
    v = _nw_var(adj, max(h - 1, 0))
    stat = adj.mean() / np.sqrt(v / n) if v > 0 else np.nan
    return {"stat": float(stat), "p": float(stats.norm.sf(stat)), "n": n}


def gw_unconditional(e1: np.ndarray, e2: np.ndarray, h: int) -> dict:
    """Giacomini-White test with the constant as the only instrument (Wald form, chi2(1))."""
    d = e1 ** 2 - e2 ** 2
    n = len(d)
    v = _nw_var(d, max(h - 1, 0))
    w = n * d.mean() ** 2 / v if v > 0 else np.nan
    return {"stat": float(w), "p": float(stats.chi2.sf(w, 1)), "n": n}


def mcs(losses: pd.DataFrame, h: int, size: float = 0.10, reps: int = 10000, seed: int = 20261218,
        bootstrap: str = "circular") -> pd.DataFrame:
    """Model confidence set with the range statistic. "circular": blocks of exactly h months that wrap around the end of
    the sample, as Hansen, Lunde and Nason describe and the preregistration asks for ("block length h"). "stationary":
    blocks of random length with mean h, used until 22 December 2026 and kept for comparison."""
    from arch.bootstrap import MCS
    m = MCS(losses.to_numpy(), size=size, reps=reps, block_size=max(h, 1), method="R", bootstrap=bootstrap, seed=seed)
    m.compute()
    p = m.pvalues.copy()
    p.index = [losses.columns[i] for i in p.index]
    out = pd.DataFrame({"model": losses.columns})
    out["mcs_p"] = out.model.map(p["Pvalue"])
    out["in_mcs"] = out.mcs_p > size
    return out
