"""Reduced-form VAR by OLS, BIC lag choice and recursive (Cholesky) impulse responses."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


def lag_matrix(S: np.ndarray, p: int) -> tuple[np.ndarray, np.ndarray]:
    """Return (Y, Z): Y = S[p:], Z = [1, S_{t-1}, ..., S_{t-p}] for t = p..T-1."""
    S = np.asarray(S, dtype=float)
    T = S.shape[0]
    Y = S[p:]
    Z = np.hstack([np.ones((T - p, 1))] + [S[p - j : T - j] for j in range(1, p + 1)])
    return Y, Z


@dataclass
class VarResult:
    p: int
    const: np.ndarray  # n
    A: np.ndarray  # p x n x n, S_t = const + sum_j A[j-1] S_{t-j} + u_t
    resid: np.ndarray  # (T - p) x n
    sigma: np.ndarray  # n x n, resid'resid / (T - p - n p - 1)

    @property
    def n(self) -> int:
        return self.A.shape[1]

    def companion_max_root(self) -> float:
        n, p = self.n, self.p
        top = np.hstack(list(self.A))
        bottom = np.eye(n * (p - 1), n * p) if p > 1 else np.zeros((0, n))
        comp = np.vstack([top, bottom])
        return float(np.abs(np.linalg.eigvals(comp)).max())

    def ma_coefficients(self, horizon: int) -> np.ndarray:
        """Phi_h for h = 0..horizon (horizon+1 x n x n), Phi_0 = I."""
        n, p = self.n, self.p
        Phi = np.zeros((horizon + 1, n, n))
        Phi[0] = np.eye(n)
        for h in range(1, horizon + 1):
            for j in range(1, min(h, p) + 1):
                Phi[h] += self.A[j - 1] @ Phi[h - j]
        return Phi

    def cholesky_irf(self, horizon: int, shock: int = -1, impact: float | None = None) -> np.ndarray:
        """Responses (horizon+1 x n) to the recursive shock in position `shock`.

        By default the shock is one standard deviation. If `impact` is given,
        the shock is scaled so the shocked variable moves by `impact` on impact.
        """
        P = np.linalg.cholesky(self.sigma)
        b = P[:, shock]
        if impact is not None:
            b = b * impact / b[shock]
        return self.ma_coefficients(horizon) @ b


def fit_var(S: np.ndarray, p: int) -> VarResult:
    S = np.asarray(S, dtype=float)
    if p < 1:
        raise ValueError("p must be at least 1")
    Y, Z = lag_matrix(S, p)
    B, *_ = np.linalg.lstsq(Z, Y, rcond=None)  # (1 + n p) x n
    resid = Y - Z @ B
    n = S.shape[1]
    dof = Y.shape[0] - Z.shape[1]
    if dof <= 0:
        raise ValueError(f"Not enough observations for a VAR({p}) in {n} variables")
    sigma = resid.T @ resid / dof
    A = B[1:].reshape(p, n, n).transpose(0, 2, 1)
    return VarResult(p=p, const=B[0], A=A, resid=resid, sigma=sigma)


def select_lag_bic(S: np.ndarray, max_lags: int) -> tuple[int, np.ndarray]:
    """BIC lag choice over p = 1..max_lags on a common sample (first max_lags rows dropped).

    BIC(p) = ln det(Sigma_ML) + ln(T_eff) / T_eff * n (n p + 1). Returns (p, bic values).
    """
    S = np.asarray(S, dtype=float)
    n = S.shape[1]
    T_eff = S.shape[0] - max_lags
    bic = np.full(max_lags, np.nan)
    for p in range(1, max_lags + 1):
        Y, Z = lag_matrix(S[max_lags - p :], p)
        B, *_ = np.linalg.lstsq(Z, Y, rcond=None)
        u = Y - Z @ B
        _, logdet = np.linalg.slogdet(u.T @ u / T_eff)
        bic[p - 1] = logdet + np.log(T_eff) / T_eff * n * (n * p + 1)
    return int(np.nanargmin(bic) + 1), bic


def simulate_var(res: VarResult, init: np.ndarray, shocks: np.ndarray) -> np.ndarray:
    """Simulate S_t recursively from p initial rows and a (T - p) x n matrix of residuals."""
    p, n = res.p, res.n
    T = p + shocks.shape[0]
    S = np.empty((T, n))
    S[:p] = init
    for t in range(p, T):
        s = res.const + shocks[t - p]
        for j in range(1, p + 1):
            s = s + res.A[j - 1] @ S[t - j]
        S[t] = s
    return S
