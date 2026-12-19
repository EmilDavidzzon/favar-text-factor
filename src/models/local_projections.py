"""Local projections (Jordà 2005): one regression per horizon, no VAR to iterate.

For horizon h:  y(t+h) - y(t-1) = a_h + b_h * R(t) + c_h' W(t) + e(t+h),
where W(t) holds the current values of the variables ordered before the indicator R (recursive
identification) and p lags of all states and of the target's own transformed series. With an
instrument z(t), R(t) is instrumented by z(t) (two-stage least squares) with the same controls.
Standard errors: Newey-West with h + 1 lags. The response to a shock of size `impact` is impact * b_h.
"""

from __future__ import annotations

import numpy as np


def _lags(A: np.ndarray, p: int) -> np.ndarray:
    T = A.shape[0]
    out = np.full((T, A.shape[1] * p), np.nan)
    for j in range(1, p + 1):
        out[j:, (j - 1) * A.shape[1]: j * A.shape[1]] = A[:-j]
    return out


def _nw(Xe: np.ndarray, lags: int) -> np.ndarray:
    n = Xe.shape[0]
    S = Xe.T @ Xe / n
    for k in range(1, lags + 1):
        w = 1 - k / (lags + 1)
        G = Xe[k:].T @ Xe[:-k] / n
        S += w * (G + G.T)
    return S


def local_projection(level: np.ndarray, own_x: np.ndarray, states: np.ndarray, shock: int, p: int = 6,
                     horizon: int = 48, impact: float = 0.25, instrument: np.ndarray | None = None,
                     z_crit: float = 1.645) -> dict:
    """level: T series in reporting units (y); own_x: T transformed target; states: T x n with the
    indicator in column `shock`. Returns point, lower, upper (horizon + 1) and n per horizon."""
    level = np.asarray(level, float)
    S = np.asarray(states, float)
    T = len(level)
    R = S[:, shock]
    W = np.column_stack([np.ones(T), S[:, :shock], _lags(S, p), _lags(np.asarray(own_x, float)[:, None], p)])
    point, lo, hi, nobs = (np.full(horizon + 1, np.nan) for _ in range(4))
    for h in range(horizon + 1):
        y = np.full(T, np.nan)
        y[1:T - h] = level[1 + h:] - level[:T - 1 - h]
        X = np.column_stack([R, W])
        cols = [y, *X.T] + ([instrument] if instrument is not None else [])
        ok = ~np.isnan(np.column_stack(cols)).any(axis=1)
        if ok.sum() < X.shape[1] + 10:
            continue
        yy, XX = y[ok], X[ok]
        if instrument is None:
            Xh = XX
        else:
            Zm = np.column_stack([np.asarray(instrument, float)[ok], XX[:, 1:]])
            g, *_ = np.linalg.lstsq(Zm, XX[:, 0], rcond=None)
            Xh = np.column_stack([Zm @ g, XX[:, 1:]])
        b, *_ = np.linalg.lstsq(Xh, yy, rcond=None)
        e = yy - XX @ b
        Q = Xh.T @ Xh / len(yy)
        Qi = np.linalg.pinv(Q)
        V = Qi @ _nw(Xh * e[:, None], h + 1) @ Qi / len(yy)
        se = np.sqrt(max(V[0, 0], 0.0))
        point[h], lo[h], hi[h], nobs[h] = impact * b[0], impact * (b[0] - z_crit * se), impact * (b[0] + z_crit * se), len(yy)
    return {"point": point, "lower": lo, "upper": hi, "nobs": nobs}
