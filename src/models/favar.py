"""Two-step FAVAR of Bernanke, Boivin and Eliasz (2005).

Model: X_t = Lambda^f F_t + Lambda^y Y_t + e_t, and [F_t, Y_t] follows a VAR.
Y_t is the policy rate, observed and ordered last.

Two-step estimation as implemented here (M = number of observed factors in
Y_t, 1 here):

1. C_t: principal components of the full standardised panel X_t. How many
   depends on `first_step`:
     "K"         K components. Reproduces BBE's published results (Table 1
                 R2, Figure 1); the default and the main spec.
     "K+M"       K + M components, as BBE's text describes it (section 2 of
                 the FEDS 2004-03 working paper), reduced to K after step 3.
                 The reduction rule is ours; the paper gives none.
     "K+M_full"  K + M components, all kept in the VAR.
2. F^s_t: first K principal components of the slow-moving variables only
   (those assumed not to respond to the policy shock within the month).
3. Regress each column of C_t on [1, F^s_t, Y_t] and set
   F~_t = C_t - b_y Y_t. This strips the direct effect of the policy rate out
   of the components.
3b. Only for "K+M": F~_t has K + M columns but, once Y_t is removed, should
   span about K dimensions. Demean F~_t, take its singular value
   decomposition and keep the first K left singular vectors (scaled so
   F'F/T = I): the K-dimensional subspace that explains most of the variance
   of F~_t. The share of variance dropped is reported. Every kept column is a
   linear combination of the purged columns, so it is still free of the
   direct effect of Y_t. This rule is only safe if the panel has exactly
   K + M factors, so that the extra column is the policy rate. With more
   factors the extra column is a real factor, and one that co-moves with
   the policy rate loses most of its variance in step 3 and is dropped (on
   FRED-MD 1959-2001 with K = 3, an inflation factor).
4. VAR in S_t = [F_t, Y_t], lag length by BIC (capped) unless fixed.
   The policy shock is the last Cholesky shock, scaled to move Y_t by a given
   amount on impact.
5. Responses of observables: regress each series on [1, S_t] to get its
   loadings and map the VAR responses through them.

Bootstrap (bands): residual resampling of the VAR to build a new S*_t, then a
new panel X*_t = c + S*_t Lambda' + e*_t with time-resampled rows of the
observation residuals (keeping their cross-sectional correlation). Steps 1-5
are rerun on every draw, so the bands include factor estimation uncertainty.
The lag length is held at the point-estimate value. Bands are percentile
intervals.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from src.models.factors import pca
from src.models.var import VarResult, fit_var, select_lag_bic, simulate_var


def rotate_factors(C: np.ndarray, F_slow: np.ndarray, Y: np.ndarray) -> np.ndarray:
    """F = C - b_y Y from the regression C = a + b_s F_slow + b_y Y + v."""
    Y = np.asarray(Y, dtype=float).reshape(len(C), -1)
    R = np.hstack([np.ones((len(C), 1)), Y, F_slow])
    b, *_ = np.linalg.lstsq(R, C, rcond=None)
    b_y = b[1 : 1 + Y.shape[1]]
    return C - Y @ b_y


def observation_loadings(obs: np.ndarray, S: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Regress each column of obs on [1, S] using its non-missing rows.

    Returns (intercepts n_obs, loadings n_obs x k, residuals T x n_obs with NaN where obs is missing).
    """
    obs = np.asarray(obs, dtype=float)
    T, m = obs.shape
    R = np.hstack([np.ones((T, 1)), S])
    avail = ~np.isnan(obs)
    coef = np.empty((m, R.shape[1]))
    complete = avail.all(axis=0)
    if complete.any():
        b, *_ = np.linalg.lstsq(R, obs[:, complete], rcond=None)
        coef[complete] = b.T
    for j in np.where(~complete)[0]:
        rows = avail[:, j]
        if rows.sum() <= R.shape[1] + 5:
            raise ValueError(f"Too few observations ({rows.sum()}) for loadings of column {j}")
        b, *_ = np.linalg.lstsq(R[rows], obs[rows, j], rcond=None)
        coef[j] = b
    resid = obs - R @ coef.T
    return coef[:, 0], coef[:, 1:], resid


def loading_r2(obs: np.ndarray, resid: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """R2 of each column's regression on [1, S], using the months where the column is observed.

    This is the share of the series' variance explained by the factors and the policy rate,
    the measure in BBE's Table 1 ("R2 of the common component").
    """
    obs = np.asarray(obs, dtype=float)
    avail = ~np.isnan(obs)
    r2 = np.empty(obs.shape[1])
    for j in range(obs.shape[1]):
        x, e = obs[avail[:, j], j], resid[avail[:, j], j]
        r2[j] = 1.0 - (e**2).sum() / ((x - x.mean()) ** 2).sum()
    return r2, avail.sum(axis=0)


FIRST_STEPS = ("K", "K+M", "K+M_full")


@dataclass
class TwoStepFit:
    factors: np.ndarray  # T x K (or K + M for "K+M_full"), purged F_t
    S: np.ndarray  # T x (columns of F + 1), [F_t, Y_t]
    var: VarResult
    p: int
    bic: np.ndarray | None
    dropped_share: float = 0.0  # "K+M" only: share of the purged components' variance not kept


def reduce_to_k(F_tilde: np.ndarray, K: int) -> tuple[np.ndarray, float]:
    """First K principal components of the purged components (step 3b).

    Uses the covariance of F~ (not its correlation), so the kept subspace is the one
    that explains most of F~'s variance. Returns (F, share of variance dropped).
    """
    Fc = F_tilde - F_tilde.mean(0)
    U, s, _ = np.linalg.svd(Fc, full_matrices=False)
    return np.sqrt(len(Fc)) * U[:, :K], float((s[K:] ** 2).sum() / (s**2).sum())


def two_step(Z: np.ndarray, slow: np.ndarray, Y: np.ndarray, K: int, p: int | None, max_lags: int = 13,
             first_step: str = "K") -> TwoStepFit:
    """Steps 1-4 on a complete standardised panel Z (T x N) and policy rate Y (T)."""
    if first_step not in FIRST_STEPS:
        raise ValueError(f"first_step must be one of {FIRST_STEPS}")
    slow = np.asarray(slow, dtype=bool)
    if slow.sum() < K:
        raise ValueError(f"Only {slow.sum()} slow-moving series for K={K} factors")
    M = np.asarray(Y, dtype=float).reshape(len(Z), -1).shape[1]
    C = pca(Z, K if first_step == "K" else K + M).factors
    Zs = Z[:, slow]
    Zs = (Zs - Zs.mean(0)) / Zs.std(0)
    F_slow = pca(Zs, K).factors
    F = rotate_factors(C, F_slow, Y)
    dropped = 0.0
    if first_step == "K+M":
        F, dropped = reduce_to_k(F, K)
    S = np.column_stack([F, Y])
    bic = None
    if p is None:
        p, bic = select_lag_bic(S, max_lags)
    return TwoStepFit(factors=F, S=S, var=fit_var(S, p), p=p, bic=bic, dropped_share=dropped)


@dataclass
class FavarIRF:
    """Impulse responses of transformed series (not yet cumulated) to the policy shock."""

    names: list[str]
    point: np.ndarray  # (H + 1) x m
    draws: np.ndarray  # B x (H + 1) x m
    policy_point: np.ndarray  # H + 1, response of Y
    policy_draws: np.ndarray  # B x (H + 1)
    p: int
    K: int
    bic: np.ndarray | None
    max_roots: np.ndarray  # companion max root per draw
    point_max_root: float
    target_r2: np.ndarray  # m, R2 of each target on [1, F, Y] over its available months
    target_nobs: np.ndarray  # m, months used for each target's loadings
    info: dict = field(default_factory=dict)


def favar_irf(
    Z: np.ndarray,
    slow: np.ndarray,
    Y: np.ndarray,
    targets: pd.DataFrame,
    K: int,
    p: int | None = None,
    max_lags: int = 13,
    horizon: int = 48,
    impact: float = 0.25,
    n_boot: int = 500,
    seed: int = 0,
    first_step: str = "K",
) -> FavarIRF:
    """Point estimates and bootstrap draws of policy-shock responses for `targets`.

    Z: complete standardised panel (T x N) used for the factors.
    targets: T x m frame of series in transformed units (may contain NaN) whose
             responses are wanted. They are linked to S_t through their own loadings.
    """
    Z = np.asarray(Z, dtype=float)
    Y = np.asarray(Y, dtype=float)
    tgt = targets.to_numpy(dtype=float)
    T, N = Z.shape

    fit = two_step(Z, slow, Y, K, p, max_lags, first_step)
    p = fit.p
    irf_S = fit.var.cholesky_irf(horizon, shock=-1, impact=impact)  # (H+1) x (K+1)
    _, Lt, e_t = observation_loadings(tgt, fit.S)
    point = irf_S @ Lt.T
    r2, nobs = loading_r2(tgt, e_t)

    # Bootstrap ingredients from the point estimate.
    obs = np.hstack([Z, tgt])
    c_obs, L_obs, e_obs = observation_loadings(obs, fit.S)
    rng = np.random.default_rng(seed)
    draws = np.empty((n_boot, horizon + 1, tgt.shape[1]))
    pol = np.empty((n_boot, horizon + 1))
    roots = np.empty(n_boot)
    u = fit.var.resid
    for b in range(n_boot):
        shocks = u[rng.integers(0, len(u), size=T - p)]
        S_star = simulate_var(fit.var, fit.S[:p], shocks)
        e_star = e_obs[rng.integers(0, T, size=T)]
        obs_star = c_obs + S_star @ L_obs.T + e_star
        Z_star = obs_star[:, :N]
        Z_star = (Z_star - Z_star.mean(0)) / Z_star.std(0)
        Y_star = S_star[:, -1]
        fit_b = two_step(Z_star, slow, Y_star, K, p, max_lags, first_step)
        irf_b = fit_b.var.cholesky_irf(horizon, shock=-1, impact=impact)
        _, Lt_b, _ = observation_loadings(obs_star[:, N:], fit_b.S)
        draws[b] = irf_b @ Lt_b.T
        pol[b] = irf_b[:, -1]
        roots[b] = fit_b.var.companion_max_root()

    return FavarIRF(
        names=list(targets.columns),
        point=point,
        draws=draws,
        policy_point=irf_S[:, -1],
        policy_draws=pol,
        p=p,
        K=K,
        bic=fit.bic,
        max_roots=roots,
        point_max_root=fit.var.companion_max_root(),
        target_r2=r2,
        target_nobs=nobs,
        info={"T": T, "N": N, "n_slow": int(np.sum(slow)), "first_step": first_step,
              "dropped_share": fit.dropped_share, **identification_diagnostics(fit, Y)},
    )


def identification_diagnostics(fit: TwoStepFit, Y: np.ndarray) -> dict:
    """Two checks on whether the factors absorb the policy rate's own movement.

    policy_shock_share: share of the policy rate's VAR innovation variance left
        for the policy shock after the factor innovations (ordered first) are
        projected out. Low values mean the factors take most of it.
    r2_dY_on_factors: R^2 of the month's change in the policy rate on the
        rotated factors of the same month. High values mean a factor tracks
        the policy rate's change, which the recursive ordering then treats as
        a non-policy innovation.
    """
    sigma = fit.var.sigma
    P = np.linalg.cholesky(sigma)
    dY = np.diff(np.asarray(Y, dtype=float))
    R = np.column_stack([np.ones(len(dY)), fit.factors[1:]])
    b, *_ = np.linalg.lstsq(R, dY, rcond=None)
    r2 = 1 - ((dY - R @ b) ** 2).sum() / ((dY - dY.mean()) ** 2).sum()
    return {"policy_shock_share": float(P[-1, -1] ** 2 / sigma[-1, -1]), "r2_dY_on_factors": float(r2)}


def var_irf(
    S: np.ndarray,
    p: int | None = None,
    max_lags: int = 13,
    horizon: int = 48,
    impact: float = 0.25,
    n_boot: int = 500,
    seed: int = 0,
) -> tuple[np.ndarray, np.ndarray, int]:
    """Plain recursive VAR (policy rate last) with a residual bootstrap. Returns (point, draws, p)."""
    S = np.asarray(S, dtype=float)
    if p is None:
        p, _ = select_lag_bic(S, max_lags)
    res = fit_var(S, p)
    point = res.cholesky_irf(horizon, -1, impact)
    rng = np.random.default_rng(seed)
    draws = np.empty((n_boot,) + point.shape)
    u = res.resid
    for b in range(n_boot):
        S_star = simulate_var(res, S[:p], u[rng.integers(0, len(u), size=len(S) - p)])
        draws[b] = fit_var(S_star, p).cholesky_irf(horizon, -1, impact)
    return point, draws, p
