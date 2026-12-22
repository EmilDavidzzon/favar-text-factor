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


def _panel_with_an_emptied_month(seed=0):
    """Monthly rates of change of a few per cent and one survey index around 100; one month has lost 14 series."""
    X, *_ = simulate_panel(T=150, N=30, r=4, noise=0.7, seed=seed)
    X = 0.01 * X
    X[:, 0] = 100 + 1000 * X[:, 0]
    X[100, 1:15] = np.nan
    return X


def test_em_impute_does_not_depend_on_the_units():
    """C2: one index around 100 used to decide when the filling of all other series stopped."""
    X = _panel_with_an_emptied_month()
    unit = np.ones(X.shape[1])
    unit[0] = 0.001
    a, b = fa.em_impute(X, r=4), fa.em_impute(X * unit, r=4)
    np.testing.assert_allclose(b.filled / unit / np.nanstd(X, axis=0), a.filled / np.nanstd(X, axis=0), atol=1e-4)


@pytest.mark.parametrize("seed", [0, 1, 2])
def test_em_impute_stops_only_when_another_round_changes_nothing(seed):
    """C2: the filled cells are the common component of the filled panel itself."""
    X = _panel_with_an_emptied_month(seed)
    miss = np.isnan(X)
    Y = fa.em_impute(X, r=4).filled
    Z, mu, sd = fa.standardize(Y)
    again = fa.pca(Z, 4).common_component() * sd + mu
    moved = np.abs((again - Y) / np.nanstd(X, axis=0))[miss].max()
    assert moved < 1e-5


def test_em_impute_raises_if_it_does_not_converge():
    with pytest.raises(RuntimeError, match="converge"):
        fa.em_impute(_panel_with_an_emptied_month(), r=4, max_iter=5)


def test_em_can_end_in_another_solution_from_another_start():
    """A month in which most series are empty and the others are far out: the filling step then has more than one solution."""
    rng = np.random.default_rng(8)
    X = rng.standard_normal((80, 2)) @ rng.standard_normal((2, 20)) + rng.standard_normal((80, 20))
    X[40, :6] = 8 * rng.standard_normal(6)
    X[40, 6:] = np.nan
    empty, mean, sd = np.isnan(X), np.nanmean(X, axis=0), np.nanstd(X, axis=0)
    own = fa.em_impute(X, r=3)
    from_means = fa.em_impute(X, r=3, start=np.broadcast_to(mean, X.shape))
    np.testing.assert_array_equal(from_means.filled, own.filled)      # the default start
    draw = np.random.default_rng(0)
    other = fa.em_impute(X, r=3, start=mean + 3 * sd * draw.standard_normal(X.shape))
    assert np.max(np.abs(other.filled - own.filled) / sd) > 5
    np.testing.assert_array_equal(other.filled[~empty], X[~empty])
    assert fa.em_impute(X, r=3, start=other.filled).n_iter <= 2      # a fixed point too, not a run that stopped early
