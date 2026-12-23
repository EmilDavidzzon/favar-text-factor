"""One-step FAVAR (src/models/gibbs_favar.py) and the runs of it that are reported (src/models/run_gibbs.py)."""

import json
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from src.models import run_gibbs
from src.models.gibbs_favar import _carter_kohn, _draw_normal, gibbs_favar
from src.models.var import VarResult


def small_panel(T=128, N=12, K=2):
    rng = np.random.default_rng(1)
    f = np.zeros((T, K))
    y = np.zeros(T)
    for t in range(1, T):
        f[t] = 0.7 * f[t - 1] + rng.standard_normal(K)
        y[t] = 0.8 * y[t - 1] + 0.3 * f[t - 1, 0] + 0.5 * rng.standard_normal()
    y = np.round(y * 1024) / 1024     # binary fractions and T a power of two: taking the mean out is exact
    X = f @ rng.standard_normal((K, N)) + 0.3 * y[:, None] + rng.standard_normal((T, N))
    return (X - X.mean(0)) / X.std(0), y


def test_adding_a_constant_to_the_rate_leaves_the_responses_unchanged():
    """B1: the panel has mean zero and the rate does not, and without a constant in the measurement equation the
    factors had to absorb the mean of the rate."""
    Z, y = small_panel()
    run = lambda rate: gibbs_favar(Z, np.ones(Z.shape[1], bool), rate, Z[:, :3], K=2, p=2, n_iter=60, burn=20, thin=2, horizon=12, seed=5)
    a, b = run(y), run(y + 4.0)
    np.testing.assert_allclose(b.irf_draws, a.irf_draws, atol=1e-8)
    np.testing.assert_allclose(b.policy_draws, a.policy_draws, atol=1e-8)


# ------------------------------------------------------------------ the draw of the factors given everything else
class TakeTheMean:
    """Stands in for the random generator: returns the mean (plus a given shift in the first call) and adds up the
    log determinants of the covariance matrices it was asked to draw from."""

    def __init__(self, first_shift=None):
        self.first_shift, self.logdet, self.calls = first_shift, 0.0, 0

    def multivariate_normal(self, mean, cov):
        self.logdet += np.linalg.slogdet(cov)[1]
        self.calls += 1
        if self.calls == 1 and self.first_shift is not None:
            return mean + self.first_shift
        return mean


def small_state_space(p, T=10, K=2, N=5):
    """A VAR(p) in two factors and one observed series, with the exact posterior of all states written out."""
    rng = np.random.default_rng(7)
    n = K + 1
    A = np.stack([0.5 * np.eye(n) + 0.1 * rng.standard_normal((n, n))] + [0.15 * rng.standard_normal((n, n)) for _ in range(p - 1)])
    Q = np.array([[1.0, 0.3, 0.2], [0.3, 1.0, 0.1], [0.2, 0.1, 0.5]])
    c = np.array([0.1, -0.2, 0.3])
    L = np.vstack([np.eye(n)[:K], rng.standard_normal((N - K, n))])
    r = 0.3 + 0.1 * np.arange(N)
    X, Y = rng.standard_normal((T, N)), rng.standard_normal((T, 1))
    # prior: p pre-sample states N(0, 10 I), then the VAR
    D, Om, m = np.eye((T + p) * n), np.kron(np.eye(T + p), Q), np.tile(c, T + p)
    Om[:p * n, :p * n], m[:p * n] = 10 * np.eye(p * n), 0.0
    for t in range(p, T + p):
        for j in range(1, p + 1):
            D[t * n:(t + 1) * n, (t - j) * n:(t - j + 1) * n] = -A[j - 1]
    Di = np.linalg.inv(D)
    mu, V = (Di @ m)[p * n:], (Di @ Om @ Di.T)[p * n:, p * n:]
    H = np.kron(np.eye(T), np.vstack([L, np.eye(n)[K:]]))
    R = np.diag(np.tile(np.r_[r, 1e-6], T))
    G = V @ H.T @ np.linalg.inv(H @ V @ H.T + R)
    post_mean = mu + G @ (np.column_stack([X, Y]).ravel() - H @ mu)
    post_cov = V - G @ H @ V
    var = VarResult(p=p, const=c, A=A, resid=np.zeros((1, n)), sigma=Q)
    return (np.column_stack([X, Y]), L, r, var), post_mean, (post_cov + post_cov.T) / 2, K, n


@pytest.mark.parametrize("p", [1, 2, 3])
def test_exact_backward_draw_has_the_exact_mean_and_determinant(p):
    args, mean, cov, K, n = small_state_space(p)
    rng = TakeTheMean()
    S = _carter_kohn(*args, rng, K, 1, backward="exact")
    np.testing.assert_allclose(S.ravel(), mean, atol=1e-6)
    assert rng.logdet == pytest.approx(np.linalg.slogdet(cov)[1], abs=0.01)


@pytest.mark.parametrize("p", [1, 2, 3])
def test_exact_backward_draw_conditions_on_all_later_states(p):
    """Move the last p states: the earlier ones must follow by the exact conditional mean."""
    args, mean, cov, K, n = small_state_space(p)
    shift = np.random.default_rng(8).standard_normal(p * n) * 0.3
    S = _carter_kohn(*args, TakeTheMean(shift), K, 1, backward="exact")
    late = np.arange(len(mean) - p * n, len(mean))
    early = np.arange(len(mean) - p * n)
    by_time = shift.reshape(p, n)[::-1].ravel()      # the state holds the newest period first
    expected = mean[early] + cov[np.ix_(early, late)] @ np.linalg.solve(cov[np.ix_(late, late)], by_time)
    np.testing.assert_allclose(S.ravel()[late], mean[late] + by_time, atol=1e-6)
    np.testing.assert_allclose(S.ravel()[early], expected, atol=1e-5)


def test_the_two_backward_draws_agree_with_one_lag_only():
    for p, same in ((1, True), (3, False)):
        args, *_ , K, n = small_state_space(p)
        a = _carter_kohn(*args, np.random.default_rng(0), K, 1, backward="bbe")
        b = _carter_kohn(*args, TakeTheMean(), K, 1, backward="exact")
        c = _carter_kohn(*args, TakeTheMean(), K, 1, backward="bbe")
        assert np.isfinite(a).all()
        assert bool(np.abs(b - c).max() < 1e-6) == same


def svd_that_fails(every, first=0):
    """numpy's normal draws call np.linalg.svd. On some processors LAPACK does not converge for a sound matrix, about
    once in a few million draws; here it fails at every `every`-th call after the first `first`."""
    real, calls = np.linalg.svd, [0]

    def svd(*args, **kwargs):
        calls[0] += 1
        if calls[0] > first and calls[0] % every == 0:
            raise np.linalg.LinAlgError("SVD did not converge")
        return real(*args, **kwargs)
    return svd, calls


def test_a_draw_whose_decomposition_fails_still_has_the_right_distribution(monkeypatch):
    mean, cov, rng = np.array([1.0, -1.0]), np.array([[2.0, 0.6], [0.6, 1.0]]), np.random.default_rng(3)
    monkeypatch.setattr(np.linalg, "svd", svd_that_fails(1)[0])
    x = np.array([_draw_normal(mean, cov, rng) for _ in range(20000)])
    np.testing.assert_allclose(x.mean(axis=0), mean, atol=0.05)
    np.testing.assert_allclose(np.cov(x.T), cov, atol=0.08)
    with pytest.raises(np.linalg.LinAlgError):      # a matrix with a hole in it is an error and stays one
        _draw_normal(mean, np.full((2, 2), np.nan), rng)


def test_the_sampler_does_not_stop_when_a_decomposition_fails(monkeypatch):
    Z, y = small_panel()
    svd, calls = svd_that_fails(97, first=50)
    monkeypatch.setattr(np.linalg, "svd", svd)
    r = gibbs_favar(Z, np.ones(Z.shape[1], bool), y, Z[:, :3], K=2, p=2, n_iter=30, burn=10, thin=2, horizon=12, seed=5)
    assert calls[0] > 1000 and r.n_draws == 10 and np.isfinite(r.irf_draws).all()


def test_split_rhat_sees_chains_that_disagree_and_chains_that_drift():
    from src.models.run_gibbs import split_rhat
    x = np.random.default_rng(0).standard_normal((4, 500))
    assert split_rhat(x) == pytest.approx(1, abs=0.01)
    apart = x + np.array([0, 0, 0, 3.0])[:, None]
    drift = x + np.linspace(0, 3, 500)[None, :]
    # by hand: half-chain means 0 (six) and 3 (two), variance 1.93 against 1 within; means 0.75 and 2.25 against 1.19
    assert split_rhat(apart) == pytest.approx(np.sqrt(1 + 1.93), abs=0.05)
    assert split_rhat(drift) == pytest.approx(np.sqrt(1 + 0.64 / 1.19), abs=0.05)
    both = split_rhat(np.stack([x, apart], axis=2))       # further axes are kept: one value per series and month
    np.testing.assert_allclose(both, [split_rhat(x), split_rhat(apart)])


# --------------------------------------------------------------------------------------------- the reported runs
class InThisProcess:
    """Stands in for the process pool."""

    def __init__(self, jobs):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *error):
        return False

    def submit(self, f, *args):
        out = f(*args)
        return SimpleNamespace(result=lambda: out)


def test_the_main_runs_use_bbes_draw_and_every_run_has_four_chains(tmp_path, monkeypatch):
    """The decisions log fixes the draw of the main runs, the exact draw as a check, the seeds and the length of the main
    chains. The made-up chains hold 1 under BBE's draw and 2 under the exact one, so a swap shows in the result file."""
    calls = []

    def chain(d, seed, backward, n_iter, burn, thin):
        calls.append((d["indicator"], backward, seed, n_iter, burn, thin))
        level = {"bbe": 1.0, "exact": 2.0}[backward]
        noise = 0.01 * np.random.default_rng(seed).standard_normal((40, 5))
        return level + noise[:, :, None], level + noise, 0

    data = lambda rate: lambda vintage=None: {"Z": np.zeros((30, 4)), "names": ["GDP"], "indicator": rate}      # noqa: E731
    monkeypatch.setattr(run_gibbs, "ProcessPoolExecutor", InThisProcess)
    monkeypatch.setattr(run_gibbs, "one_chain", chain)
    monkeypatch.setattr(run_gibbs, "sweden_data", data("POLICY_RATE"))
    monkeypatch.setattr(run_gibbs, "us_data", data("FEDFUNDS"))
    monkeypatch.setattr(run_gibbs, "figure", lambda: None)
    monkeypatch.setattr(run_gibbs.sw, "RESULTS", tmp_path)
    run_gibbs.main([])
    seeds = [20261218, 20261219, 20261220, 20261221]
    for rate in ("POLICY_RATE", "FEDFUNDS"):
        assert [c[2:] for c in calls if c[:2] == (rate, "bbe")] == [(s, 2000, 1000, 2) for s in seeds]
        assert [c[2] for c in calls if c[:2] == (rate, "exact")] == seeds
    g = pd.read_csv(tmp_path / "gibbs_irf.csv").groupby("run")["median"].mean().round()
    assert g.to_dict() == {"us_gibbs": 1, "se_gibbs_closed": 1, "us_gibbs_exact": 2, "se_gibbs_closed_exact": 2}
    meta = json.loads((tmp_path / "gibbs_meta.json").read_text())
    assert {k: (v["backward_draw"], v["chains"]) for k, v in meta.items()} == {
        "us_gibbs": ("bbe", 4), "se_gibbs_closed": ("bbe", 4), "us_gibbs_exact": ("exact", 4), "se_gibbs_closed_exact": ("exact", 4)}
