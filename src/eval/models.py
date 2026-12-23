"""Forecasting models for the preregistered evaluation (config/preregistration.yaml).

All functions take data that end at the forecast origin and return the forecast of
y^h = cumulated target over the next h months (average for growth targets, sum for the
unemployment change), so no function sees data after the origin.

Notation: x is the monthly target series (aligned for publication lags), length T, last entry at
the origin; X is the T x N standardised predictor panel; R the policy indicator; txt the text factor.
"""

from __future__ import annotations

import warnings

import numpy as np

from src.models.factors import pca
from src.models.var import fit_var, lag_matrix


def cumulate(path: np.ndarray, kind: str) -> float:
    return float(path.mean() if kind == "growth" else path.sum())


def direct_target(x: np.ndarray, h: int, kind: str) -> np.ndarray:
    """y^h_t built from x_{t+1..t+h}; NaN for the last h entries."""
    T = len(x)
    y = np.full(T, np.nan)
    for t in range(T - h):
        y[t] = cumulate(x[t + 1:t + h + 1], kind)
    return y


def lags(x: np.ndarray, m: int) -> np.ndarray:
    """T x m matrix with columns x_t, x_{t-1}, ..., x_{t-m+1} (NaN where not available)."""
    T = len(x)
    out = np.full((T, m), np.nan)
    for j in range(m):
        out[j:, j] = x[:T - j]
    return out


def _ols_bic(Y: np.ndarray, Z: np.ndarray) -> tuple[np.ndarray, float]:
    b, *_ = np.linalg.lstsq(Z, Y, rcond=None)
    e = Y - Z @ b
    n = len(Y)
    return b, n * np.log(e @ e / n) + Z.shape[1] * np.log(n)


def _bic_fit(y: np.ndarray, blocks: list[np.ndarray], max_cols: int) -> tuple[np.ndarray, np.ndarray]:
    """OLS of y on [1, blocks]; rows where y or any regressor is missing are dropped. Returns (b, row of regressors at T-1)."""
    Z = np.column_stack([np.ones(len(y))] + blocks)
    ok = ~np.isnan(y) & ~np.isnan(Z).any(axis=1)
    b, bic = _ols_bic(y[ok], Z[ok])
    return b, Z[-1], bic


def ar_direct(x: np.ndarray, h: int, kind: str, max_lags: int = 12) -> float:
    y = direct_target(x, h, kind)
    best = None
    for m in range(1, max_lags + 1):
        L = lags(x, m)
        # common sample for BIC comparison: drop the first max_lags rows
        yy = y.copy()
        yy[:max_lags - 1] = np.nan
        b, zlast, bic = _bic_fit(yy, [L], 0)
        if best is None or bic < best[0]:
            best = (bic, b, zlast)
    return float(best[2] @ best[1])


def di_direct(x: np.ndarray, X: np.ndarray, h: int, kind: str, max_k: int = 6, max_m: int = 6) -> float:
    y = direct_target(x, h, kind)
    F = pca(X, max_k).factors
    best = None
    for k in range(1, max_k + 1):
        for m in range(0, max_m + 1):
            yy = y.copy()
            yy[:max_m] = np.nan
            blocks = [F[:, :k]] + ([lags(x, m)] if m else [])
            b, zlast, bic = _bic_fit(yy, blocks, 0)
            if best is None or bic < best[0]:
                best = (bic, b, zlast)
    return float(best[2] @ best[1])


def var_forecast(S: np.ndarray, p: int, h: int) -> np.ndarray:
    """Iterated h-step forecasts (h x n) from an OLS VAR(p)."""
    res = fit_var(S, p)
    hist = list(S[-p:])
    out = []
    for _ in range(h):
        s = res.const.copy()
        for j in range(1, p + 1):
            s = s + res.A[j - 1] @ hist[-j]
        out.append(s)
        hist.append(s)
    return np.array(out)


def _bic_lag(S: np.ndarray, max_lags: int) -> int:
    from src.models.var import select_lag_bic
    p, _ = select_lag_bic(S, max_lags)
    return p


def favar_states(x: np.ndarray, X: np.ndarray, R: np.ndarray, K: int = 3, max_lags: int = 6, txt: np.ndarray | None = None) -> tuple[np.ndarray, int]:
    """The states of the forecasting VAR (factors, target, speech factor if there is one, policy indicator) and its lags by BIC."""
    F = pca(X, K).factors
    cols = [F, x[:, None]] + ([txt[:, None]] if txt is not None else []) + [R[:, None]]
    S = np.column_stack(cols)
    return S, _bic_lag(S, max_lags)


def favar_iterated(x: np.ndarray, X: np.ndarray, R: np.ndarray, h: int, kind: str, K: int = 3, max_lags: int = 6,
                   txt: np.ndarray | None = None) -> float:
    S, p = favar_states(x, X, R, K, max_lags, txt)
    path = var_forecast(S, p, h)[:, K]
    return cumulate(path, kind)


def bvar_minnesota(S: np.ndarray, p: int, lam: float, h: int) -> np.ndarray:
    """Posterior-mean forecasts (h x n) of a Minnesota-prior VAR with prior mean zero."""
    S = np.asarray(S, dtype=float)
    T, n = S.shape
    sig = np.empty(n)
    for i in range(n):
        y, z = S[1:, i], np.column_stack([np.ones(T - 1), S[:-1, i]])
        b, *_ = np.linalg.lstsq(z, y, rcond=None)
        sig[i] = np.std(y - z @ b)
    Y, Z = lag_matrix(S, p)
    k = Z.shape[1]
    B = np.zeros((k, n))
    for i in range(n):
        prior_var = np.empty(k)
        prior_var[0] = 1e6
        for l in range(1, p + 1):
            for j in range(n):
                prior_var[1 + (l - 1) * n + j] = (lam / l) ** 2 * (sig[i] / sig[j]) ** 2
        # posterior mean with error variance sig_i^2: (Z'Z/s2 + V^-1)^-1 Z'y/s2
        A = Z.T @ Z / sig[i] ** 2 + np.diag(1.0 / prior_var)
        B[:, i] = np.linalg.solve(A, Z.T @ Y[:, i] / sig[i] ** 2)
    hist = list(S[-p:])
    out = []
    for _ in range(h):
        z = np.concatenate([[1.0]] + [hist[-j] for j in range(1, p + 1)])
        s = z @ B
        out.append(s)
        hist.append(s)
    return np.array(out)


def ml_features(x: np.ndarray, X: np.ndarray, kind: str) -> np.ndarray:
    """RF and LightGBM features: target lags 0..5 and 8 principal components at t and t-1."""
    F = pca(X, 8).factors
    F1 = np.vstack([np.full((1, F.shape[1]), np.nan), F[:-1]])
    return np.column_stack([lags(x, 6), F, F1])


def enet_features(x: np.ndarray, X: np.ndarray) -> np.ndarray:
    return np.column_stack([lags(x, 6), X])


def fit_predict_sklearn(make, feats: np.ndarray, y: np.ndarray) -> float:
    ok = ~np.isnan(y) & ~np.isnan(feats).any(axis=1)
    last = feats[-1]
    if np.isnan(last).any():
        raise ValueError("missing features at the origin")
    m = make()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        m.fit(feats[ok], y[ok])
    return float(m.predict(last[None, :])[0])


def ts_cv_score(make, feats: np.ndarray, y: np.ndarray, h: int, n_folds: int = 3) -> float:
    """Mean squared error over expanding folds; each fold trains on rows up to its cut and validates
    on the next block, keeping an h-row gap so no training target overlaps the validation period."""
    ok = np.where(~np.isnan(y) & ~np.isnan(feats).any(axis=1))[0]
    n = len(ok)
    block = n // (n_folds + 1)
    errs = []
    for f in range(1, n_folds + 1):
        tr = ok[: f * block - h] if f * block - h > 10 else ok[: f * block]
        va = ok[f * block: (f + 1) * block]
        if len(tr) < 20 or len(va) == 0:
            continue
        m = make()
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            m.fit(feats[tr], y[tr])
        errs.append(np.mean((m.predict(feats[va]) - y[va]) ** 2))
    return float(np.mean(errs)) if errs else np.inf


def bvar_outcome(path: np.ndarray, last: float, tcode: int) -> float:
    """The h-month outcome from h months of the target's own column in the BVAR: average annualised growth for a series
    in log changes (code 5), change since the last known month for a series in levels (code 1)."""
    if tcode == 5:
        return float(1200 * path.mean())
    if tcode == 1:
        return float(path[-1] - last)
    raise ValueError(f"no outcome defined for a BVAR target with transformation code {tcode}")


def bvar_cv_lambda(S: np.ndarray, target_col: int, h: int, tcode: int, grid, p: int = 6) -> float:
    """Choose lambda by pseudo out-of-sample h-step error on the last part of the window."""
    T = len(S)
    start = T // 2
    origins = np.linspace(start, T - h - 1, num=min(12, T - h - 1 - start), dtype=int)
    best, best_l = np.inf, grid[0]
    for lam in grid:
        e = []
        for o in origins:
            path = bvar_minnesota(S[: o + 1], p, lam, h)[:, target_col]
            truth = S[o + 1: o + h + 1, target_col]
            e.append((bvar_outcome(path, S[o, target_col], tcode) - bvar_outcome(truth, S[o, target_col], tcode)) ** 2)
        if np.mean(e) < best:
            best, best_l = np.mean(e), lam
    return best_l


def ts_splits(feats: np.ndarray, y: np.ndarray, h: int, n_folds: int = 3) -> tuple[np.ndarray, list]:
    """Rows usable for fitting and the same expanding folds as ts_cv_score, as index pairs into those rows."""
    ok = np.where(~np.isnan(y) & ~np.isnan(feats).any(axis=1))[0]
    n = len(ok)
    block = n // (n_folds + 1)
    splits = []
    for f in range(1, n_folds + 1):
        tr = np.arange(0, f * block - h if f * block - h > 10 else f * block)
        va = np.arange(f * block, min((f + 1) * block, n))
        if len(tr) >= 20 and len(va):
            splits.append((tr, va))
    return ok, splits


def enet_select(feats: np.ndarray, y: np.ndarray, h: int, alphas, l1_ratios) -> tuple[float, float]:
    """Elastic net (alpha, l1_ratio) by the expanding-fold MSE, computed along the regularisation path."""
    from sklearn.linear_model import ElasticNetCV
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    ok, splits = ts_splits(feats, y, h)
    Z = StandardScaler().fit_transform(feats[ok])
    m = ElasticNetCV(l1_ratio=list(l1_ratios), alphas=sorted(alphas, reverse=True), cv=splits, max_iter=2000, tol=1e-3, n_jobs=1)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        m.fit(Z, y[ok])
    return float(m.alpha_), float(m.l1_ratio_)
