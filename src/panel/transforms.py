"""Stationarity transformations (FRED-MD tcodes), outlier screening and their inverses.

tcode meaning, following McCracken and Ng (2016):

    1  x_t                      no transformation
    2  Δx_t                     first difference
    3  Δ²x_t                    second difference
    4  log x_t                  log level
    5  Δ log x_t                log difference
    6  Δ² log x_t               second log difference
    7  Δ(x_t / x_{t-1} - 1)     change in the growth rate
"""

from __future__ import annotations

import warnings

import numpy as np
import pandas as pd

VALID_TCODES = (1, 2, 3, 4, 5, 6, 7)
LOG_TCODES = (4, 5, 6)


def transform_series(x: pd.Series, tcode: int) -> pd.Series:
    """Apply one FRED-MD transformation code to a series."""
    tcode = int(tcode)
    if tcode not in VALID_TCODES:
        raise ValueError(f"Unknown tcode {tcode} for series {x.name!r}")
    x = x.astype(float)
    if tcode in LOG_TCODES:
        nonpos = x <= 0
        if nonpos.any():
            warnings.warn(
                f"{x.name}: {int(nonpos.sum())} non-positive values set to NaN before taking logs",
                RuntimeWarning,
                stacklevel=2,
            )
            x = x.where(~nonpos)
        x = np.log(x)

    if tcode in (1, 4):
        out = x
    elif tcode in (2, 5):
        out = x.diff()
    elif tcode in (3, 6):
        out = x.diff().diff()
    else:  # 7
        out = (x / x.shift(1) - 1.0).diff()
    out.name = x.name
    return out


def transform_panel(data: pd.DataFrame, tcodes: pd.Series) -> pd.DataFrame:
    """Transform every column of a panel with its own tcode."""
    missing = [c for c in data.columns if c not in tcodes.index]
    if missing:
        raise KeyError(f"No tcode for columns {missing}")
    return pd.concat({c: transform_series(data[c], tcodes[c]) for c in data.columns}, axis=1)


def outlier_mask(panel: pd.DataFrame, n_iqr: float = 10.0) -> pd.DataFrame:
    """True where |x - median| > n_iqr * IQR, the McCracken-Ng (2016) rule.

    Median and interquartile range are computed per column over the rows given.
    """
    med = panel.median()
    iqr = panel.quantile(0.75) - panel.quantile(0.25)
    dev = (panel - med).abs()
    return dev.gt(n_iqr * iqr, axis=1) & panel.notna()


def remove_outliers(panel: pd.DataFrame, n_iqr: float = 10.0) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Set outliers to NaN. Returns (cleaned panel, boolean mask of removed points)."""
    mask = outlier_mask(panel, n_iqr)
    return panel.mask(mask), mask


def n_differences(tcode: int) -> int:
    """How many times a transformed series must be cumulated to get back to (log) levels."""
    tcode = int(tcode)
    if tcode not in VALID_TCODES:
        raise ValueError(f"Unknown tcode {tcode}")
    return {1: 0, 2: 1, 3: 2, 4: 0, 5: 1, 6: 2, 7: 2}[tcode]


def cumulate_to_level(response: np.ndarray, tcode: int, axis: int = 0) -> np.ndarray:
    """Turn an impulse response of a transformed series into a response of its (log) level.

    For tcodes 4 to 6 the result is in log points (multiply by 100 for percent).
    For tcode 7 the double cumulation gives the response of the growth rate's
    level path, which is an approximation to the log level response.
    """
    out = np.asarray(response, dtype=float)
    for _ in range(n_differences(tcode)):
        out = np.cumsum(out, axis=axis)
    return out
