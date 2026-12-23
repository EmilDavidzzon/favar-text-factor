"""Open-economy FAVAR: a foreign block that is block exogenous, followed by a BBE domestic block.

State vector, in the recursive (Cholesky) order:

    S_t = [F*_t, Y*_t, F_t, Y_t]

F*_t: K* principal components of the standardised foreign (euro area) panel, which excludes the
      foreign observables.
Y*_t: foreign observables, e.g. [ECB text factor, foreign policy indicator].
F_t:  BBE two-step domestic factors: K principal components C_t of the standardised domestic panel,
      purged of the direct effect of the domestic observables with the regression
      C_t = a + b_s F^s_t + b_y Y_t + v_t, F_t = C_t - b_y Y_t, where F^s_t are the first K principal
      components of the slow-moving domestic series (BBE, FEDS 2004-03, equation 3.1).
Y_t:  domestic observables, e.g. [Riksbank text factor, domestic policy indicator].

Block exogeneity (Cushman and Zha 1997): lagged domestic states do not enter the foreign equations,
so the foreign block does not respond to domestic shocks. The foreign equations are estimated by
OLS on their own lags, the domestic equations by OLS on all lags.

The domestic policy shock is the Cholesky shock of the domestic policy indicator. Its position in
S_t is set by `policy_pos` within Y_t (last by default). Responses of observable series come from
their loadings on [1, S_t].

Bootstrap: residual resampling of the VAR (rows, so cross-equation correlation is kept) builds S*_t;
both panels and the target series are rebuilt as c + S*_t L' + e*_t with time-resampled rows of the
observation residuals (one draw of row indices shared by all panels); then all factors, the VAR and
the loadings are re-estimated. Lag length is held at the point estimate's value. Percentile bands.
The loadings L of the foreign series are estimated on all states, the domestic ones included. With
restricted_bootstrap=True the foreign series are rebuilt from the foreign states only, as the model
assumes (decisions log, 2026-12-22, point 7, C4); the draws of rows are the same in both versions.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from src.models.factors import pca
from src.models.favar import observation_loadings, loading_r2, rotate_factors
from src.models.var import VarResult, lag_matrix, simulate_var


def standardize_cols(Z: np.ndarray) -> np.ndarray:
    Z = np.asarray(Z, dtype=float)
    return (Z - Z.mean(0)) / Z.std(0)


def fit_block_var(S: np.ndarray, p: int, n_foreign: int) -> VarResult:
    """VAR(p) with the first n_foreign variables block exogenous."""
    S = np.asarray(S, dtype=float)
    n = S.shape[1]
    Y, Z = lag_matrix(S, p)
    B = np.zeros((1 + n * p, n))
    idx_f = [0] + [1 + (j - 1) * n + i for j in range(1, p + 1) for i in range(n_foreign)]
    if n_foreign:
        bf, *_ = np.linalg.lstsq(Z[:, idx_f], Y[:, :n_foreign], rcond=None)
        B[idx_f, :n_foreign] = bf
    bd, *_ = np.linalg.lstsq(Z, Y[:, n_foreign:], rcond=None)
    B[:, n_foreign:] = bd
    resid = Y - Z @ B
    dof = Y.shape[0] - Z.shape[1]
    if dof <= 0:
        raise ValueError(f"Not enough observations for a VAR({p}) in {n} variables")
    sigma = resid.T @ resid / dof
    A = B[1:].reshape(p, n, n).transpose(0, 2, 1)
    return VarResult(p=p, const=B[0], A=A, resid=resid, sigma=sigma)


def select_lag_block(S: np.ndarray, max_lags: int, n_foreign: int, criterion: str = "aic") -> tuple[int, np.ndarray]:
    """AIC or BIC over p = 1..max_lags on a common sample, counting only free coefficients."""
    S = np.asarray(S, dtype=float)
    n = S.shape[1]
    nd = n - n_foreign
    T_eff = S.shape[0] - max_lags
    vals = np.full(max_lags, np.nan)
    for p in range(1, max_lags + 1):
        res = fit_block_var(S[max_lags - p:], p, n_foreign)
        _, logdet = np.linalg.slogdet(res.resid.T @ res.resid / T_eff)
        k = n_foreign * (1 + n_foreign * p) + nd * (1 + n * p)
        pen = 2.0 / T_eff if criterion == "aic" else np.log(T_eff) / T_eff
        vals[p - 1] = logdet + pen * k
    return int(np.nanargmin(vals) + 1), vals


@dataclass
class States:
    S: np.ndarray            # T x n
    names: list[str]
    n_foreign: int
    shock: int               # column of the domestic policy indicator


def build_states(Zd: np.ndarray, slow: np.ndarray, Yd: np.ndarray, Zf: np.ndarray | None, Yf: np.ndarray | None,
                 K: int, Kf: int, policy_pos: int = -1, yd_names=None, yf_names=None) -> States:
    """Factors and observables in recursive order. Zd, Zf: complete standardised panels."""
    T = Zd.shape[0]
    Yd = np.asarray(Yd, dtype=float).reshape(T, -1)
    blocks, names = [], []
    nf = 0
    if Zf is not None and Kf > 0:
        Ff = pca(Zf, Kf).factors
        blocks.append(Ff)
        names += [f"F*{i + 1}" for i in range(Kf)]
        nf += Kf
    if Yf is not None:
        Yf = np.asarray(Yf, dtype=float).reshape(T, -1)
        blocks.append(Yf)
        names += list(yf_names or [f"Y*{i + 1}" for i in range(Yf.shape[1])])
        nf += Yf.shape[1]
    slow = np.asarray(slow, dtype=bool)
    C = pca(Zd, K).factors
    F_slow = pca(standardize_cols(Zd[:, slow]), K).factors
    F = rotate_factors(C, F_slow, Yd)
    blocks += [F, Yd]
    names += [f"F{i + 1}" for i in range(K)] + list(yd_names or [f"Y{i + 1}" for i in range(Yd.shape[1])])
    S = np.column_stack(blocks)
    shock = nf + K + (policy_pos % Yd.shape[1])
    return States(S=S, names=names, n_foreign=nf, shock=shock)


@dataclass
class OpenIRF:
    names: list[str]
    point: np.ndarray        # (H+1) x m responses of targets (transformed units)
    draws: np.ndarray        # B x (H+1) x m
    state_point: np.ndarray  # (H+1) x n responses of the states
    state_draws: np.ndarray  # B x (H+1) x n
    state_names: list[str]
    p: int
    lag_crit: np.ndarray | None
    target_r2: np.ndarray
    max_roots: np.ndarray
    point_max_root: float
    info: dict = field(default_factory=dict)
    shock_series: np.ndarray | None = None   # point-estimate structural policy shocks, T - p


def rebuild_equations(obs: np.ndarray, S: np.ndarray, foreign: slice, n_foreign: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """observation_loadings() for the bootstrap, with the columns `foreign` explained by the foreign states only."""
    c, L, e = observation_loadings(obs, S)
    c[foreign], Lf, e[:, foreign] = observation_loadings(obs[:, foreign], S[:, :n_foreign])
    L[foreign] = 0.0
    L[foreign, :n_foreign] = Lf
    return c, L, e


def proxy_impact(resid: np.ndarray, z: np.ndarray, shock: int, impact: float) -> tuple[np.ndarray, dict]:
    """External-instrument identification: the policy shock's impact vector is proportional to
    Cov(u_t, z_t), scaled so the indicator (column `shock`) moves by `impact`. z may contain NaN.
    Returns (impact vector, first-stage statistics of the indicator's residual on the instrument)."""
    ok = ~np.isnan(z)
    u, zz = resid[ok], z[ok]
    zc = zz - zz.mean()
    cov = (u - u.mean(0)).T @ zc / len(zc)
    b = cov / cov[shock] * impact
    y = u[:, shock]
    X = np.column_stack([np.ones(len(zz)), zz])
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    e = y - X @ beta
    XtXi = np.linalg.inv(X.T @ X)
    se = np.sqrt(e @ e / (len(y) - 2) * XtXi[1, 1])
    S = (X * e[:, None]).T @ (X * e[:, None])
    se_r = np.sqrt((XtXi @ S @ XtXi)[1, 1])
    return b, {"first_stage_F": float((beta[1] / se) ** 2), "first_stage_F_robust": float((beta[1] / se_r) ** 2),
               "instrument_months": int(ok.sum())}


def open_favar_irf(Zd: np.ndarray, slow: np.ndarray, Yd: np.ndarray, Zf: np.ndarray | None, Yf: np.ndarray | None,
                   targets: pd.DataFrame, K: int = 3, Kf: int = 2, p: int | None = 6, max_lags: int = 6,
                   lag_criterion: str = "aic", horizon: int = 48, impact: float = 0.25, n_boot: int = 500,
                   seed: int = 0, policy_pos: int = -1, yd_names=None, yf_names=None,
                   instrument: np.ndarray | None = None, restricted_bootstrap: bool = False) -> OpenIRF:
    """Recursive identification by default; with `instrument` (length T, NaN where missing), the
    policy shock is identified by the external instrument instead. In the bootstrap the instrument
    is resampled together with the VAR residual of the same month. restricted_bootstrap: see the
    module's description; it changes the bands, not the point estimate."""
    Zd = np.asarray(Zd, dtype=float)
    T, Nd = Zd.shape
    Zf_ = None if Zf is None else np.asarray(Zf, dtype=float)
    Nf = 0 if Zf_ is None else Zf_.shape[1]
    tgt = targets.to_numpy(dtype=float)

    st = build_states(Zd, slow, Yd, Zf_, Yf, K, Kf, policy_pos, yd_names, yf_names)
    crit = None
    if p is None:
        p, crit = select_lag_block(st.S, max_lags, st.n_foreign, lag_criterion)
    var = fit_block_var(st.S, p, st.n_foreign)
    proxy_info = {}
    z_res = None if instrument is None else np.asarray(instrument, float)[p:]
    if z_res is None:
        irf_S = var.cholesky_irf(horizon, shock=st.shock, impact=impact)
    else:
        b0, proxy_info = proxy_impact(var.resid, z_res, st.shock, impact)
        irf_S = var.ma_coefficients(horizon) @ b0
    _, Lt, e_t = observation_loadings(tgt, st.S)
    point = irf_S @ Lt.T
    r2, _ = loading_r2(tgt, e_t)

    panels = [Zd] + ([Zf_] if Zf_ is not None else []) + [tgt]
    obs = np.hstack(panels)
    if restricted_bootstrap and Nf:
        c_obs, L_obs, e_obs = rebuild_equations(obs, st.S, slice(Nd, Nd + Nf), st.n_foreign)
    else:
        c_obs, L_obs, e_obs = observation_loadings(obs, st.S)
    nyd = np.asarray(Yd).reshape(T, -1).shape[1]
    nyf = 0 if Yf is None else np.asarray(Yf).reshape(T, -1).shape[1]
    yf_cols = list(range(Kf if Zf_ is not None else 0, st.n_foreign))
    yd_cols = list(range(st.n_foreign + K, st.n_foreign + K + nyd))

    rng = np.random.default_rng(seed)
    n = st.S.shape[1]
    draws = np.empty((n_boot, horizon + 1, tgt.shape[1]))
    sdraws = np.empty((n_boot, horizon + 1, n))
    roots = np.empty(n_boot)
    u = var.resid
    for b in range(n_boot):
        draw = rng.integers(0, len(u), size=T - p)
        S_star = simulate_var(var, st.S[:p], u[draw])
        rows = rng.integers(0, T, size=T)
        e_star = np.where(np.isnan(e_obs[rows]), 0.0, e_obs[rows])
        obs_star = c_obs + S_star @ L_obs.T + e_star
        Zd_b = standardize_cols(obs_star[:, :Nd])
        Zf_b = standardize_cols(obs_star[:, Nd:Nd + Nf]) if Nf else None
        st_b = build_states(Zd_b, slow, S_star[:, yd_cols], Zf_b, S_star[:, yf_cols] if nyf else None, K, Kf, policy_pos)
        var_b = fit_block_var(st_b.S, p, st_b.n_foreign)
        if z_res is None:
            irf_b = var_b.cholesky_irf(horizon, shock=st_b.shock, impact=impact)
        else:
            irf_b = var_b.ma_coefficients(horizon) @ proxy_impact(var_b.resid, z_res[draw], st_b.shock, impact)[0]
        _, Lt_b, _ = observation_loadings(obs_star[:, Nd + Nf:], st_b.S)
        draws[b] = irf_b @ Lt_b.T
        sdraws[b] = irf_b
        roots[b] = var_b.companion_max_root()

    shock_share = policy_shock_share(var, st.shock)
    eps = np.linalg.solve(np.linalg.cholesky(var.sigma), var.resid.T).T[:, st.shock]
    return OpenIRF(names=list(targets.columns), point=point, draws=draws, state_point=irf_S, state_draws=sdraws,
                   state_names=st.names, p=p, lag_crit=crit, target_r2=r2, max_roots=roots,
                   point_max_root=var.companion_max_root(),
                   info={"T": T, "N_domestic": Nd, "N_foreign": Nf, "n_slow": int(np.sum(slow)), "K": K, "Kf": Kf,
                         "n_foreign_states": st.n_foreign, "shock_index": st.shock, "policy_shock_share": shock_share,
                         "foreign_response_max_abs": float(np.abs(irf_S[:, :st.n_foreign]).max()) if st.n_foreign else 0.0,
                         "identification": "external instrument" if instrument is not None else "recursive", **proxy_info},
                   shock_series=eps)


def policy_shock_share(var: VarResult, shock: int) -> float:
    """Share of the policy indicator's innovation variance that is its own Cholesky shock."""
    P = np.linalg.cholesky(var.sigma)
    row = P[shock, : shock + 1]
    return float(row[-1] ** 2 / (row**2).sum())
