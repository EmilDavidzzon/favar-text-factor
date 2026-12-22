"""Principal-component factors, Bai-Ng factor selection and EM imputation of gaps.

Conventions: the panel is T x N (rows are months). Factors are normalised so
that F'F / T = I, and loadings are Lambda = Z'F / T, which makes F Lambda' the
rank-r least-squares approximation of the standardised panel Z.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


def standardize(X: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Column-wise demean and scale to unit variance (ddof=0). NaNs are ignored."""
    X = np.asarray(X, dtype=float)
    mu = np.nanmean(X, axis=0)
    sd = np.nanstd(X, axis=0)
    if np.any(sd == 0):
        raise ValueError("Panel has a constant column; cannot standardise")
    return (X - mu) / sd, mu, sd


@dataclass
class PCAResult:
    factors: np.ndarray  # T x r, F'F/T = I
    loadings: np.ndarray  # N x r
    eigenvalues: np.ndarray  # all eigenvalues of Z'Z/(NT), descending

    def common_component(self) -> np.ndarray:
        return self.factors @ self.loadings.T

    def share_explained(self) -> np.ndarray:
        """Share of total variance of Z explained by each component."""
        return self.eigenvalues / self.eigenvalues.sum()


def pca(Z: np.ndarray, r: int) -> PCAResult:
    """First r principal components of a complete (no NaN) T x N panel."""
    Z = np.asarray(Z, dtype=float)
    if np.isnan(Z).any():
        raise ValueError("pca() needs a complete panel; impute missing values first")
    T, N = Z.shape
    if not 0 <= r <= min(T, N):
        raise ValueError(f"r={r} out of range for a {T}x{N} panel")
    U, s, _ = np.linalg.svd(Z, full_matrices=False)
    F = np.sqrt(T) * U[:, :r]
    # Fix signs so results are reproducible: largest absolute loading of each factor positive.
    L = Z.T @ F / T
    signs = np.sign(L[np.abs(L).argmax(axis=0), np.arange(r)]) if r else np.ones(0)
    signs[signs == 0] = 1.0
    F, L = F * signs, L * signs
    return PCAResult(factors=F, loadings=L, eigenvalues=s**2 / (N * T))


@dataclass
class BaiNgResult:
    kmax: int
    V: np.ndarray  # V(k), k = 0..kmax
    ic: pd.DataFrame  # rows k = 0..kmax, columns IC_p1, IC_p2, IC_p3

    @property
    def selected(self) -> dict[str, int]:
        return {c: int(self.ic[c].idxmin()) for c in self.ic.columns}


def bai_ng(Z: np.ndarray, kmax: int = 8) -> BaiNgResult:
    """Bai and Ng (2002) IC_p1, IC_p2 and IC_p3 for k = 0..kmax on a standardised panel."""
    Z = np.asarray(Z, dtype=float)
    T, N = Z.shape
    NT, NT1 = N * T, N + T
    c2 = min(N, T)
    U, s, Vt = np.linalg.svd(Z, full_matrices=False)
    total = (Z**2).sum()
    # Residual sum of squares after k components equals total minus the top-k singular values squared.
    V = np.array([(total - (s[:k] ** 2).sum()) / NT for k in range(kmax + 1)])
    k = np.arange(kmax + 1)
    ic = pd.DataFrame(
        {
            "IC_p1": np.log(V) + k * (NT1 / NT) * np.log(NT / NT1),
            "IC_p2": np.log(V) + k * (NT1 / NT) * np.log(c2),
            "IC_p3": np.log(V) + k * np.log(c2) / c2,
        },
        index=pd.Index(k, name="k"),
    )
    return BaiNgResult(kmax=kmax, V=V, ic=ic)


@dataclass
class EMResult:
    filled: np.ndarray  # T x N, original units, missing cells replaced
    n_iter: int
    converged: bool
    r: int


def em_impute(X: np.ndarray, r: int = 8, tol: float = 1e-6, max_iter: int = 100_000, start: np.ndarray | None = None) -> EMResult:
    """Fill missing values with the factor common component (Stock-Watson / McCracken-Ng EM).

    Start from column means, then repeat: standardise, take r principal
    components, replace the missing cells with the fitted common component in
    original units. Stops when no filled cell moves by more than tol standard
    deviations of its own series between two rounds, so the units of the series
    don't matter. Raises RuntimeError if that takes more than max_iter rounds.
    The result can depend on where the step starts. `start` (T x N, only its values in the missing cells count) replaces the
    column means; src.eval.added_filling uses it to look for other solutions.
    """
    X = np.asarray(X, dtype=float)
    miss = np.isnan(X)
    if (miss.all(axis=0)).any():
        raise ValueError("A column is entirely missing")
    if not miss.any():
        return EMResult(filled=X.copy(), n_iter=0, converged=True, r=r)

    unit = np.broadcast_to(np.nanstd(X, axis=0), X.shape)[miss]
    Y = np.where(miss, np.nanmean(X, axis=0) if start is None else start, X)
    for it in range(1, max_iter + 1):
        mu, sd = Y.mean(axis=0), Y.std(axis=0)
        chat = pca((Y - mu) / sd, r).common_component() * sd + mu
        moved = float(np.max(np.abs(chat[miss] - Y[miss]) / unit))
        Y = np.where(miss, chat, X)
        if moved <= tol:
            return EMResult(filled=Y, n_iter=it, converged=True, r=r)
    raise RuntimeError(f"em_impute did not converge in {max_iter} rounds: a filled cell still moves by "
                       f"{moved:.1e} standard deviations")
