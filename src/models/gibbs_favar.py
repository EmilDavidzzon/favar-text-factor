"""One-step Bayesian FAVAR by Gibbs sampling (backlog robustness check on the two-step results).

Model (BBE, FEDS 2004-03, equations 2.1 and 2.2):
    X_t = Lambda^f F_t + Lambda^y Y_t + e_t,  e_t ~ N(0, diag(r))
    S_t = [F_t, Y_t] = Phi_1 S_{t-1} + ... + Phi_p S_{t-p} + v_t,  v_t ~ N(0, Q)
Identification as in BBE: the first K series of X (chosen from the slow-moving ones) load on F with
an identity block and do not load on Y.

Sampler:
  1. loadings and idiosyncratic variances given the factors (conjugate normal / inverse gamma, the
     BBE prior IG(3, 0.001) for r_i and N(0, r_i I) for each loading row);
  2. VAR coefficients and Q given the states (diffuse normal-inverse-Wishart; draws with a companion
     root of 1 or more are redrawn up to 50 times, then kept and counted);
  3. factors given everything else by Carter-Kohn: Kalman filter on the companion form, backward
     sampling of the first n states. Y enters the measurement equation with a tiny variance.
Impulse responses: recursive identification with the policy indicator last, a 25 bp shock; responses
of the target series through OLS loadings on each kept draw's states; bands from the kept draws.
VAR draws with a companion root of 1 or more are redrawn (a stationarity restriction in the prior).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy import stats

from src.models.factors import pca
from src.models.favar import rotate_factors
from src.models.var import VarResult, lag_matrix


@dataclass
class GibbsResult:
    irf_draws: np.ndarray       # D x (H+1) x m responses of the targets (transformed units)
    policy_draws: np.ndarray    # D x (H+1)
    explosive_kept: int
    n_draws: int


def _draw_loadings(X, S, rng, fixed_rows, K, a0=3.0, b0=0.001):
    T, N = X.shape
    k = S.shape[1]
    L = np.zeros((N, k))
    r = np.empty(N)
    for i in range(N):
        y = X[:, i]
        if i < fixed_rows:
            L[i, :K] = 0.0
            L[i, i] = 1.0
            e = y - S @ L[i]
            r[i] = 1.0 / rng.gamma(a0 + T / 2, 1.0 / (b0 + e @ e / 2))
            continue
        V = np.linalg.inv(S.T @ S + np.eye(k))
        m = V @ S.T @ y
        e = y - S @ m
        r[i] = 1.0 / rng.gamma(a0 + T / 2, 1.0 / (b0 + (e @ e + m @ m) / 2))
        L[i] = rng.multivariate_normal(m, r[i] * V)
    return L, r


def _draw_var(S, p, rng, max_tries=50):
    Y, Z = lag_matrix(S, p)
    T, n = Y.shape
    ZZinv = np.linalg.inv(Z.T @ Z)
    B = ZZinv @ Z.T @ Y
    U = Y - Z @ B
    explosive = False
    for _ in range(max_tries):
        Q = stats.invwishart.rvs(df=T - Z.shape[1] + n, scale=U.T @ U, random_state=rng)
        Q = np.atleast_2d(Q)
        Bd = B + np.linalg.cholesky(ZZinv) @ rng.standard_normal(B.shape) @ np.linalg.cholesky(Q).T
        A = Bd[1:].reshape(p, n, n).transpose(0, 2, 1)
        comp = np.vstack([np.hstack(list(A)), np.eye(n * (p - 1), n * p)]) if p > 1 else A[0]
        if np.abs(np.linalg.eigvals(comp)).max() < 1:
            break
    else:
        explosive = True
    return VarResult(p=p, const=Bd[0], A=A, resid=Y - Z @ Bd, sigma=Q), explosive


def _carter_kohn(Xo, L, r, var: VarResult, rng, K, m_obs, y_var=1e-6):
    """Draw S_t (T x n) given the observations Xo = [X, Y] (T x (N + m_obs))."""
    T = Xo.shape[0]
    n, p = var.A.shape[1], var.p
    d = n * p
    Fm = np.vstack([np.hstack(list(var.A)), np.eye(n * (p - 1), d)]) if p > 1 else var.A[0]
    c = np.concatenate([var.const, np.zeros(d - n)])
    Qd = np.zeros((d, d))
    Qd[:n, :n] = var.sigma
    N = L.shape[0]
    H = np.zeros((N + m_obs, d))
    H[:N, :n] = L
    H[N:, K:n] = np.eye(m_obs)
    Rm = np.concatenate([r, np.full(m_obs, y_var)])
    a = np.zeros((T, d))
    P = np.zeros((T, d, d))
    at = np.zeros(d)
    Pt = np.eye(d) * 10.0
    H1 = H[:, :n]
    A_ = H1.T / Rm                      # n x Nobs: H1' R^-1
    B_ = A_ @ H1                        # n x n:    H1' R^-1 H1
    for t in range(T):
        ap = c + Fm @ at
        Pp = Fm @ Pt @ Fm.T + Qd
        # Kalman update through the n-dimensional block (H is zero beyond the first n states):
        # (H1 P11 H1' + R)^-1 by Woodbury, with P11 = Pp[:n, :n] positive definite.
        P11 = Pp[:n, :n]
        M = np.linalg.inv(P11) + B_
        IBM = np.eye(n) - B_ @ np.linalg.inv(M)
        innov = Xo[t] - H1 @ ap[:n]
        at = ap + Pp[:, :n] @ (IBM @ (A_ @ innov))
        Pt = Pp - Pp[:, :n] @ IBM @ B_ @ Pp[:n, :]
        Pt = (Pt + Pt.T) / 2
        a[t], P[t] = at, Pt
    S = np.zeros((T, d))
    Pf = (P[-1] + P[-1].T) / 2
    S[-1] = rng.multivariate_normal(a[-1], Pf + 1e-10 * np.eye(d))
    Fn, cn, Qn = Fm[:n], c[:n], var.sigma
    Qinv = np.linalg.inv(Qn)
    for t in range(T - 2, -1, -1):
        G = P[t] @ Fn.T @ np.linalg.inv(Fn @ P[t] @ Fn.T + Qn)
        mean = a[t] + G @ (S[t + 1, :n] - cn - Fn @ a[t])
        cov = P[t] - G @ Fn @ P[t]
        cov = (cov + cov.T) / 2 + 1e-10 * np.eye(d)
        S[t] = rng.multivariate_normal(mean, cov)
    return S[:, :n]


def gibbs_favar(Z, slow, Y, targets, K=3, p=13, n_iter=2000, burn=1000, thin=2, horizon=48, impact=0.25, seed=0):
    """Z: standardised panel; slow: bool per column; Y: T x m observed (indicator last); targets: T x q."""
    rng = np.random.default_rng(seed)
    Z = np.asarray(Z, float)
    Y = np.asarray(Y, float).reshape(len(Z), -1)
    T, N = Z.shape
    m = Y.shape[1]
    # put K slow series first for the identity block
    order = np.r_[np.where(slow)[0][:K], np.setdiff1d(np.arange(N), np.where(slow)[0][:K])]
    X = Z[:, order]
    C = pca(Z, K).factors
    Zs = Z[:, slow]
    F = rotate_factors(C, pca((Zs - Zs.mean(0)) / Zs.std(0), K).factors, Y)
    F = F / F.std(0)
    tg = np.asarray(targets, float)
    keep_irf, keep_pol, explosive = [], [], 0
    for it in range(n_iter):
        S = np.column_stack([F, Y])
        L, r = _draw_loadings(X, S, rng, K, K)
        var, expl = _draw_var(S, p, rng)
        F = _carter_kohn(np.column_stack([X, Y]), L, r, var, rng, K, m)[:, :K]
        if it >= burn and (it - burn) % thin == 0:
            explosive += int(expl)
            Sn = np.column_stack([F, Y])
            irf = var.cholesky_irf(horizon, shock=-1, impact=impact)
            R = np.column_stack([np.ones(T), Sn])
            ok = ~np.isnan(tg)
            lt = np.empty((tg.shape[1], Sn.shape[1]))
            for j in range(tg.shape[1]):
                b, *_ = np.linalg.lstsq(R[ok[:, j]], tg[ok[:, j], j], rcond=None)
                lt[j] = b[1:]
            keep_irf.append(irf @ lt.T)
            keep_pol.append(irf[:, -1])
    return GibbsResult(irf_draws=np.array(keep_irf), policy_draws=np.array(keep_pol), explosive_kept=explosive, n_draws=len(keep_irf))
