"""Seasonal adjustment with STL, and a seasonal-strength measure.

X-13ARIMA-SEATS needs the Census Bureau's binary, which cannot be downloaded
from this environment, so series that SCB does not adjust are adjusted with
STL (statsmodels), as the spec allows, and flagged.

STL is applied to the log level of the full available history of each series.
It is a two-sided filter, so the adjusted value for a month uses later data:
fine for in-sample estimation, but a look-ahead for real-time forecasting
(Phase 5 has to re-adjust within each training window).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.tsa.seasonal import STL


def seasonal_strength(seasonal: np.ndarray, resid: np.ndarray) -> float:
    """Wang, Smith and Hyndman (2006) strength of seasonality: max(0, 1 - Var(R) / Var(S + R)).

    Descriptive only: on monthly white noise around a trend STL still reports roughly 0.15-0.30,
    so the decision to adjust uses stable_seasonality_test instead.
    """
    denom = np.var(seasonal + resid)
    return float(max(0.0, 1.0 - np.var(resid) / denom)) if denom > 0 else 0.0


def stl_decompose(x: pd.Series, period: int = 12, robust: bool = True, log: bool = True):
    """STL on a monthly series with no gaps inside its span. Returns (fit, transformed input)."""
    s = x.dropna()
    full = pd.date_range(s.index.min(), s.index.max(), freq="MS")
    if len(full) != len(s):
        raise ValueError(f"{x.name}: gaps inside the series; STL needs a contiguous span")
    if log and (s <= 0).any():
        raise ValueError(f"{x.name}: non-positive values, cannot take logs before STL")
    y = np.log(s) if log else s
    fit = STL(y.to_numpy(), period=period, robust=robust).fit()
    return fit, y


def stl_adjust(x: pd.Series, period: int = 12, robust: bool = True, log: bool = True) -> tuple[pd.Series, float]:
    """Seasonally adjusted series (same index as the non-missing input) and seasonal strength."""
    fit, y = stl_decompose(x, period, robust, log)
    adj = y.to_numpy() - fit.seasonal
    out = pd.Series(np.exp(adj) if log else adj, index=y.index, name=x.name)
    return out, seasonal_strength(fit.seasonal, fit.resid)


def residual_seasonality(x: pd.Series, period: int = 12, log: bool = True) -> float:
    """Seasonal strength left in a series, e.g. one already adjusted by the source."""
    s = x.dropna()
    if len(s) < 3 * period:
        return float("nan")
    fit, _ = stl_decompose(s, period, robust=True, log=log and bool((s > 0).all()))
    return seasonal_strength(fit.seasonal, fit.resid)


def stable_seasonality_test(x: pd.Series, log: bool = True) -> tuple[float, float]:
    """F-test for stable seasonality (as in X-11/X-13): one-way ANOVA of monthly growth rates by month.

    Growth is the first difference of the log level (or of the level if log is False).
    Returns (F statistic, p-value). Small p-values mean the month-of-year means differ.
    """
    s = x.dropna()
    use_log = log and bool((s > 0).all())
    g = (np.log(s) if use_log else s).diff().dropna()
    groups = [g[g.index.month == m].to_numpy() for m in range(1, 13)]
    groups = [v for v in groups if len(v) > 1]
    if len(groups) < 12:
        return float("nan"), float("nan")
    f, p = stats.f_oneway(*groups)
    return float(f), float(p)
