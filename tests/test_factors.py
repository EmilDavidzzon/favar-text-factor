import numpy as np
import pytest

from src.models import factors as fa


def simulate_panel(T=300, N=100, r=3, noise=1.0, seed=0):
    """X = F Lambda' + e with iid factors, loadings and errors."""
    rng = np.random.default_rng(seed)
    F = rng.standard_normal((T, r))
    L = rng.standard_normal((N, r))
    e = noise * rng.standard_normal((T, N))
    return F @ L.T + e, F, L


def r2_of_span(true, est):
    """R^2 from regressing each true factor on the estimated factors (rotation-invariant)."""
    beta, *_ = np.linalg.lstsq(est, true, rcond=None)
    resid = true - est @ beta
    return 1 - (resid**2).sum(axis=0) / ((true - true.mean(0)) ** 2).sum(axis=0)


def test_standardize():
    X, *_ = simulate_panel()
    Z, mu, sd = fa.standardize(X * 3 + 7)
    np.testing.assert_allclose(Z.mean(axis=0), 0, atol=1e-12)
    np.testing.assert_allclose(Z.std(axis=0), 1, atol=1e-12)
    np.testing.assert_allclose(mu, (X * 3 + 7).mean(axis=0))


def test_standardize_rejects_constant_column():
    X = np.ones((10, 2))
    X[:, 1] = np.arange(10)
    with pytest.raises(ValueError):
        fa.standardize(X)


def test_pca_normalisation_and_loadings():
    X, *_ = simulate_panel()
    Z, *_ = fa.standardize(X)
    res = fa.pca(Z, 3)
    T = Z.shape[0]
    np.testing.assert_allclose(res.factors.T @ res.factors / T, np.eye(3), atol=1e-10)
    np.testing.assert_allclose(res.loadings, Z.T @ res.factors / T, atol=1e-12)
    # Eigenvalues are descending and sum to 1 for a standardised panel.
    assert np.all(np.diff(res.eigenvalues) <= 1e-12)
    np.testing.assert_allclose(res.eigenvalues.sum(), 1.0, atol=1e-10)


def test_pca_recovers_factor_space():
    X, F, _ = simulate_panel(T=400, N=150, r=3)
    Z, *_ = fa.standardize(X)
    res = fa.pca(Z, 3)
    # With N = 150 and unit noise the estimation error is O(1/N), so R^2 sits near 0.97.
    assert r2_of_span(F, res.factors).min() > 0.95


def test_pca_signs_are_deterministic():
    X, *_ = simulate_panel()
    Z, *_ = fa.standardize(X)
    a, b = fa.pca(Z, 3), fa.pca(Z.copy(), 3)
    np.testing.assert_allclose(a.factors, b.factors)
    idx = np.abs(a.loadings).argmax(axis=0)
    assert np.all(a.loadings[idx, np.arange(3)] > 0)


def test_pca_rejects_missing_values():
    Z = np.ones((5, 3))
    Z[0, 0] = np.nan
    with pytest.raises(ValueError):
        fa.pca(Z, 1)


@pytest.mark.parametrize("r_true", [2, 4, 6])
def test_bai_ng_selects_true_number_of_factors(r_true):
    X, *_ = simulate_panel(T=300, N=120, r=r_true, seed=r_true)
    Z, *_ = fa.standardize(X)
    bn = fa.bai_ng(Z, kmax=10)
    assert bn.selected["IC_p2"] == r_true
    assert bn.selected["IC_p1"] == r_true


def test_bai_ng_residual_variance_matches_pca_fit():
    X, *_ = simulate_panel()
    Z, *_ = fa.standardize(X)
    bn = fa.bai_ng(Z, kmax=5)
    for k in range(6):
        resid = Z - fa.pca(Z, k).common_component()
        np.testing.assert_allclose(bn.V[k], (resid**2).mean(), rtol=1e-10)
    assert np.all(np.diff(bn.V) < 0)


def test_em_impute_fills_gaps_better_than_means():
    X, *_ = simulate_panel(T=300, N=100, r=3, noise=0.5, seed=1)
    rng = np.random.default_rng(2)
    miss = rng.random(X.shape) < 0.05
    Xm = np.where(miss, np.nan, X)
    res = fa.em_impute(Xm, r=3)
    assert res.converged
    assert not np.isnan(res.filled).any()
    np.testing.assert_array_equal(res.filled[~miss], X[~miss])  # observed cells untouched
    err_em = ((res.filled[miss] - X[miss]) ** 2).mean()
    err_mean = ((np.nanmean(Xm, axis=0)[np.where(miss)[1]] - X[miss]) ** 2).mean()
    assert err_em < 0.2 * err_mean
    assert np.corrcoef(res.filled[miss], X[miss])[0, 1] > 0.9


def test_em_impute_no_missing_is_identity():
    X, *_ = simulate_panel(T=50, N=20)
    res = fa.em_impute(X, r=2)
    assert res.n_iter == 0
    np.testing.assert_array_equal(res.filled, X)
