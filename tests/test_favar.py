import numpy as np
import pandas as pd
import pytest
from statsmodels.tsa.api import VAR

from src.models import favar as fv
from src.models import var as vr


def simulate_var1(T=600, seed=0):
    rng = np.random.default_rng(seed)
    A = np.array([[0.5, 0.1, 0.0], [0.0, 0.4, 0.2], [0.1, 0.0, 0.6]])
    S = np.zeros((T, 3))
    for t in range(1, T):
        S[t] = A @ S[t - 1] + rng.standard_normal(3)
    return S


def test_fit_var_matches_statsmodels():
    S = simulate_var1()
    ours = vr.fit_var(S, 2)
    sm = VAR(S).fit(2, trend="c")
    np.testing.assert_allclose(ours.const, sm.params[0], atol=1e-10)
    np.testing.assert_allclose(ours.A, sm.coefs, atol=1e-10)
    np.testing.assert_allclose(ours.sigma, sm.sigma_u, atol=1e-10)
    np.testing.assert_allclose(ours.cholesky_irf(12, shock=2), sm.irf(12).orth_irfs[:, :, 2], atol=1e-10)


def test_select_lag_bic_matches_statsmodels():
    S = simulate_var1(seed=3)
    p, bic = vr.select_lag_bic(S, 8)
    sm = VAR(S).select_order(8, trend="c")
    sm_bic = np.asarray(sm.ics["bic"])[1:]  # statsmodels also reports p = 0
    np.testing.assert_allclose(bic - bic[0], sm_bic - sm_bic[0], atol=1e-8)
    assert p == int(np.argmin(sm_bic) + 1) == 1


def test_impact_normalisation():
    res = vr.fit_var(simulate_var1(), 1)
    irf = res.cholesky_irf(5, shock=-1, impact=0.25)
    assert irf[0, -1] == pytest.approx(0.25)
    # Recursive ordering: variables ordered before the shock do not move on impact.
    np.testing.assert_allclose(irf[0, :2], 0, atol=1e-12)


def test_simulate_var_reproduces_data_with_own_residuals():
    S = simulate_var1(T=200)
    res = vr.fit_var(S, 2)
    np.testing.assert_allclose(vr.simulate_var(res, S[:2], res.resid), S, atol=1e-9)


def test_rotate_factors_removes_policy_rate_from_span():
    rng = np.random.default_rng(0)
    T = 500
    F = rng.standard_normal((T, 2))
    Y = 0.5 * F[:, 0] + rng.standard_normal(T)
    C = np.column_stack([F[:, 0] + 0.8 * Y, F[:, 1] - 0.3 * Y])  # "PCs" contaminated by Y
    Fr = fv.rotate_factors(C, F, Y)
    # With the true slow factors as controls, the rotation recovers F exactly.
    np.testing.assert_allclose(Fr - Fr.mean(0), F - F.mean(0), atol=1e-10)


def simulate_favar(T=600, N=120, K=2, seed=0):
    """DGP with K latent factors and a policy rate Y ordered last.

    Slow series load only on F (which does not move on impact after a policy
    shock); fast series also load on Y.
    """
    rng = np.random.default_rng(seed)
    n = K + 1
    A = np.diag([0.7, 0.5, 0.8])
    A[2, 0], A[0, 2] = 0.3, -0.2
    B = np.array([[1.0, 0, 0], [0.3, 0.8, 0], [0.4, 0.2, 0.5]])  # lower triangular, Y last
    S = np.zeros((T, n))
    for t in range(1, T):
        S[t] = A @ S[t - 1] + B @ rng.standard_normal(n)
    n_slow = N // 2
    L = rng.standard_normal((N, n))
    L[:n_slow, -1] = 0.0  # slow series: no direct effect of Y
    X = S @ L.T + 0.7 * rng.standard_normal((T, N))
    slow = np.zeros(N, dtype=bool)
    slow[:n_slow] = True
    return X, S, L, A, B, slow


def true_irf(L, A, B, horizon, impact):
    b = B[:, -1] * impact / B[-1, -1]
    out, Phi = [], np.eye(A.shape[0])
    for _ in range(horizon + 1):
        out.append(L @ Phi @ b)
        Phi = A @ Phi
    return np.array(out)


def test_two_step_favar_recovers_observable_responses():
    X, S, L, A, B, slow = simulate_favar()
    mu, sd = X.mean(0), X.std(0)
    Z = (X - mu) / sd
    targets = pd.DataFrame(X[:, [0, 5, 70, 100]], columns=["s0", "s5", "f70", "f100"])
    res = fv.favar_irf(Z, slow, S[:, -1], targets, K=2, p=1, horizon=12, impact=0.25, n_boot=0)
    truth = true_irf(L[[0, 5, 70, 100]], A, B, 12, 0.25)
    scale = np.abs(truth).max()
    assert np.abs(res.point - truth).max() < 0.15 * scale
    # Slow series do not respond on impact. The two-step imposes this only through the
    # factor rotation, so it holds up to estimation error that shrinks with T and N
    # (about 2% of the response scale at T = 600, N = 120, 1% at T = 2400, N = 480).
    np.testing.assert_allclose(res.point[0, :2], 0, atol=0.06 * scale)
    assert res.policy_point[0] == pytest.approx(0.25)


def test_bootstrap_bands_cover_point_estimate_and_are_reproducible():
    X, S, L, A, B, slow = simulate_favar(T=300, N=60, seed=1)
    Z = (X - X.mean(0)) / X.std(0)
    targets = pd.DataFrame(X[:, [0, 40]], columns=["s", "f"])
    args = dict(K=2, p=1, horizon=8, impact=0.25, n_boot=60, seed=7)
    r1 = fv.favar_irf(Z, slow, S[:, -1], targets, **args)
    r2 = fv.favar_irf(Z, slow, S[:, -1], targets, **args)
    np.testing.assert_array_equal(r1.draws, r2.draws)
    lo, hi = np.percentile(r1.draws, [5, 95], axis=0)
    inside = (r1.point >= lo) & (r1.point <= hi)
    assert inside[1:].mean() > 0.9
    assert np.allclose(r1.policy_draws[:, 0], 0.25)


def test_targets_with_missing_values_get_loadings_from_available_rows():
    X, S, *_ = simulate_favar(T=300, N=40, seed=2)
    obs = X[:, :2].copy()
    obs[:100, 1] = np.nan
    c, L, e = fv.observation_loadings(obs, S)
    assert np.isnan(e[:100, 1]).all() and not np.isnan(e[100:, 1]).any()
    b, *_ = np.linalg.lstsq(np.column_stack([np.ones(200), S[100:]]), obs[100:, 1], rcond=None)
    np.testing.assert_allclose(np.r_[c[1], L[1]], b, atol=1e-10)


def test_loading_r2_matches_ols_r2_and_uses_available_rows():
    rng = np.random.default_rng(5)
    S = rng.standard_normal((200, 3))
    y = S @ np.array([1.0, -0.5, 0.2]) + rng.standard_normal(200)
    obs = np.column_stack([y, y.copy()])
    obs[:50, 1] = np.nan
    _, _, e = fv.observation_loadings(obs, S)
    r2, nobs = fv.loading_r2(obs, e)
    R = np.column_stack([np.ones(200), S])
    b, *_ = np.linalg.lstsq(R, y, rcond=None)
    expected = 1 - ((y - R @ b) ** 2).sum() / ((y - y.mean()) ** 2).sum()
    assert r2[0] == pytest.approx(expected)
    assert list(nobs) == [200, 150]
    assert 0 < r2[1] < 1


def test_reduce_to_k_keeps_the_dominant_subspace():
    rng = np.random.default_rng(3)
    F = rng.standard_normal((400, 2))
    F_tilde = np.column_stack([F, F @ np.array([0.5, -0.3]) + 0.01 * rng.standard_normal(400)])
    Fk, dropped = fv.reduce_to_k(F_tilde, 2)
    np.testing.assert_allclose(Fk.T @ Fk / 400, np.eye(2), atol=1e-10)
    assert dropped < 1e-3
    beta, *_ = np.linalg.lstsq(np.column_stack([np.ones(400), Fk]), F, rcond=None)
    resid = F - np.column_stack([np.ones(400), Fk]) @ beta
    assert (1 - resid.var(0) / F.var(0)).min() > 0.999


@pytest.mark.parametrize("first_step", ["K+M", "K", "K+M_full"])
def test_first_step_variants_recover_observable_responses(first_step):
    X, S, L, A, B, slow = simulate_favar()
    Z = (X - X.mean(0)) / X.std(0)
    cols = [0, 5, 70, 100]
    res = fv.favar_irf(Z, slow, S[:, -1], pd.DataFrame(X[:, cols]), K=2, p=1, horizon=12,
                       n_boot=0, first_step=first_step)
    truth = true_irf(L[cols], A, B, 12, 0.25)
    assert np.abs(res.point - truth).max() < 0.15 * np.abs(truth).max()
    if first_step == "K+M":
        # X spans exactly K + M dimensions here, so once Y is purged almost nothing is dropped.
        assert res.info["dropped_share"] < 0.02


def test_first_step_rejects_unknown_option():
    X, S, L, A, B, slow = simulate_favar(T=100, N=20)
    with pytest.raises(ValueError):
        fv.two_step((X - X.mean(0)) / X.std(0), slow, S[:, -1], 2, 1, first_step="K+2")
