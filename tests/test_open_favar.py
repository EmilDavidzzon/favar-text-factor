import numpy as np
import pandas as pd

from src.models.open_favar import build_states, fit_block_var, open_favar_irf, select_lag_block
from src.models.var import simulate_var, VarResult


def _sim_block(T=600, seed=0):
    rng = np.random.default_rng(seed)
    nf, nd = 2, 2
    n = nf + nd
    A = np.zeros((1, n, n))
    A[0, :nf, :nf] = [[0.5, 0.1], [0.0, 0.4]]
    A[0, nf:, :] = [[0.3, 0.0, 0.5, 0.1], [0.0, 0.2, 0.1, 0.6]]
    res = VarResult(p=1, const=np.zeros(n), A=A, resid=np.zeros((1, n)), sigma=np.eye(n))
    S = simulate_var(res, np.zeros((1, n)), rng.standard_normal((T - 1, n)))
    return S, A


def test_block_var_restriction_and_estimates():
    S, A = _sim_block()
    res = fit_block_var(S, 1, 2)
    assert np.all(res.A[:, :2, 2:] == 0)
    assert np.abs(res.A[0] - A[0]).max() < 0.15


def test_domestic_shock_does_not_move_foreign_block():
    S, _ = _sim_block()
    res = fit_block_var(S, 2, 2)
    irf = res.cholesky_irf(24, shock=-1, impact=0.25)
    assert np.abs(irf[:, :2]).max() == 0.0
    assert abs(irf[0, -1] - 0.25) < 1e-12


def test_lag_selection_runs():
    S, _ = _sim_block()
    p, vals = select_lag_block(S, 4, 2)
    assert p == 1 and np.isfinite(vals).all()


def test_open_favar_pipeline_small():
    rng = np.random.default_rng(1)
    T, Nd, Nf = 200, 30, 20
    f = rng.standard_normal((T, 3)).cumsum(0) * 0.1
    ff = rng.standard_normal((T, 2))
    Zd = f @ rng.standard_normal((3, Nd)) + ff @ rng.standard_normal((2, Nd)) + rng.standard_normal((T, Nd))
    Zf = ff @ rng.standard_normal((2, Nf)) + rng.standard_normal((T, Nf))
    Zd = (Zd - Zd.mean(0)) / Zd.std(0)
    Zf = (Zf - Zf.mean(0)) / Zf.std(0)
    R = f[:, 0] + 0.1 * rng.standard_normal(T)
    Rf = ff[:, 0] + 0.1 * rng.standard_normal(T)
    slow = np.arange(Nd) < 20
    tg = pd.DataFrame(Zd[:, :3], columns=["a", "b", "c"])
    out = open_favar_irf(Zd, slow, R, Zf, Rf, tg, K=3, Kf=2, p=2, horizon=12, n_boot=5)
    assert out.point.shape == (13, 3) and out.draws.shape == (5, 13, 3)
    assert out.info["foreign_response_max_abs"] == 0.0
    assert abs(out.state_point[0, out.info["shock_index"]] - 0.25) < 1e-12
    st = build_states(Zd, slow, np.column_stack([R, R * 0.5 + rng.standard_normal(T)]), Zf, Rf, 3, 2, policy_pos=0)
    assert st.shock == 2 + 1 + 3


def test_gibbs_favar_runs_on_simulated_data():
    from src.models.gibbs_favar import gibbs_favar
    rng = np.random.default_rng(3)
    T, N, K = 150, 25, 2
    F = np.zeros((T, K)); y = np.zeros(T)
    for t in range(1, T):
        F[t] = 0.7 * F[t - 1] + rng.standard_normal(K)
        y[t] = 0.8 * y[t - 1] + 0.3 * rng.standard_normal()
    Z = F @ rng.standard_normal((K, N)) + 0.5 * rng.standard_normal((T, N))
    Z = (Z - Z.mean(0)) / Z.std(0)
    res = gibbs_favar(Z, np.ones(N, bool), y, Z[:, :2], K=K, p=2, n_iter=60, burn=20, thin=2, horizon=6)
    assert res.n_draws == 20 and res.irf_draws.shape == (20, 7, 2)
    assert np.allclose(res.policy_draws[:, 0], 0.25)


def test_proxy_identification_recovers_impact():
    from src.models.open_favar import proxy_impact
    rng = np.random.default_rng(5)
    T = 4000
    eps = rng.standard_normal((T, 3))
    B = np.array([[1.0, 0.0, 0.0], [0.5, 1.0, 0.0], [0.3, -0.4, 1.0]])   # u = eps @ B.T, shock 3 is policy
    u = eps @ B.T
    z = 0.8 * eps[:, 2] + rng.standard_normal(T)
    z[:500] = np.nan
    b, info = proxy_impact(u, z, 2, 0.25)
    assert abs(b[2] - 0.25) < 1e-12
    assert np.allclose(b[:2], [0.0, 0.0], atol=0.03)          # the policy shock moves only the last variable on impact
    assert info["first_stage_F"] > 100 and info["instrument_months"] == 3500


def test_restricted_bootstrap_rebuilds_foreign_series_from_foreign_states():
    """C4: the bands of the main runs rebuild the euro area series from all states, the domestic ones included."""
    from src.models.favar import observation_loadings
    from src.models.open_favar import rebuild_equations
    rng = np.random.default_rng(11)
    T = 200
    S = rng.standard_normal((T, 5)).cumsum(axis=0) * 0.1       # two foreign states, three domestic
    obs = 1 + S @ rng.standard_normal((5, 6)) + rng.standard_normal((T, 6))      # four domestic series, two foreign
    c, L, e = rebuild_equations(obs, S, slice(4, 6), 2)
    assert (L[4:, 2:] == 0).all() and (L[4:, :2] != 0).all()
    np.testing.assert_allclose(c + S @ L.T + e, obs)
    R = np.column_stack([np.ones(T), S[:, :2]])
    np.testing.assert_allclose(np.column_stack([c, L[:, :2]])[4:].T, np.linalg.lstsq(R, obs[:, 4:], rcond=None)[0])
    c0, L0, e0 = observation_loadings(obs, S)
    np.testing.assert_array_equal(L[:4], L0[:4])


def test_restricted_bootstrap_changes_the_bands_only():
    rng = np.random.default_rng(12)
    T, Nd, Nf = 160, 20, 10
    f = np.zeros((T, 2)); ff = np.zeros((T, 2))
    for t in range(1, T):
        ff[t] = 0.7 * ff[t - 1] + rng.standard_normal(2)
        f[t] = 0.6 * f[t - 1] + 0.3 * ff[t - 1] + rng.standard_normal(2)
    std = lambda Z: (Z - Z.mean(0)) / Z.std(0)      # noqa: E731
    Zd = std(f @ rng.standard_normal((2, Nd)) + ff @ rng.standard_normal((2, Nd)) + rng.standard_normal((T, Nd)))
    Zf = std(ff @ rng.standard_normal((2, Nf)) + rng.standard_normal((T, Nf)))
    R, Rf = f[:, 0] + 0.1 * rng.standard_normal(T), ff[:, 0] + 0.1 * rng.standard_normal(T)
    tg = pd.DataFrame(Zd[:, :2], columns=["a", "b"])
    a, b = (open_favar_irf(Zd, np.arange(Nd) < 10, R, Zf, Rf, tg, K=2, Kf=2, p=1, horizon=6, n_boot=20, seed=1, restricted_bootstrap=r)
            for r in (False, True))
    np.testing.assert_array_equal(a.point, b.point)
    assert not np.allclose(a.draws, b.draws)
