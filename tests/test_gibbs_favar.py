"""One-step FAVAR (src/models/gibbs_favar.py)."""

import numpy as np

from src.models.gibbs_favar import gibbs_favar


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
