import numpy as np

from src.models.local_projections import local_projection


def test_lp_recovers_ar1_response():
    rng = np.random.default_rng(0)
    T = 3000
    r = np.zeros(T)
    y = np.zeros(T)
    eps = rng.standard_normal(T)
    for t in range(1, T):
        r[t] = 0.5 * r[t - 1] + eps[t]
        y[t] = 0.8 * y[t - 1] + 1.0 * r[t] + 0.1 * rng.standard_normal()
    out = local_projection(y, np.r_[np.nan, np.diff(y)], r[:, None], 0, p=2, horizon=4, impact=1.0)
    # y(t-1) is predetermined, so y(t+h) - y(t-1) responds like y(t+h): 1 at h = 0, 0.8 + 0.5 = 1.3 at h = 1
    assert abs(out["point"][0] - 1.0) < 0.05
    assert abs(out["point"][1] - 1.3) < 0.08
    assert np.all(out["lower"] <= out["point"]) and np.all(out["point"] <= out["upper"])


def test_lp_iv_matches_ols_when_instrument_is_the_shock():
    rng = np.random.default_rng(1)
    T = 2000
    r = rng.standard_normal(T)
    y = np.cumsum(0.5 * r + 0.1 * rng.standard_normal(T))
    a = local_projection(y, np.r_[np.nan, np.diff(y)], r[:, None], 0, p=1, horizon=3, impact=1.0)
    b = local_projection(y, np.r_[np.nan, np.diff(y)], r[:, None], 0, p=1, horizon=3, impact=1.0, instrument=r.copy())
    assert np.allclose(a["point"], b["point"], atol=1e-8)
