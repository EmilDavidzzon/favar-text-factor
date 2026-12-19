import numpy as np
import pandas as pd

from src.eval import models as M
from src.eval import stats as S


def test_direct_target_and_ar():
    rng = np.random.default_rng(0)
    x = np.zeros(400)
    for t in range(1, 400):
        x[t] = 0.7 * x[t - 1] + rng.standard_normal()
    y = M.direct_target(x, 3, "growth")
    assert np.isclose(y[10], x[11:14].mean()) and np.isnan(y[-1])
    f = M.ar_direct(x, 1, "growth")
    assert abs(f - 0.7 * x[-1]) < 0.3


def test_bvar_shrinks_to_zero():
    rng = np.random.default_rng(1)
    S_ = rng.standard_normal((200, 3))
    tight = M.bvar_minnesota(S_, 2, 1e-4, 3)
    assert np.abs(tight - S_.mean(0)).max() < 0.02   # slopes shrunk to zero: forecast is the sample mean


def test_tests_behave():
    rng = np.random.default_rng(2)
    y = rng.standard_normal(300)
    f_good = y + 0.3 * rng.standard_normal(300)
    f_bad = y + 1.0 * rng.standard_normal(300)
    dm = S.dm_hln(y - f_bad, y - f_good, 1)
    assert dm["stat"] > 0 and dm["p"] < 0.01
    cw = S.clark_west(y, np.zeros(300), f_good, 1)
    assert cw["p"] < 0.01
    gw = S.gw_unconditional(y - f_bad, y - f_good, 1)
    assert gw["p"] < 0.01
    L = pd.DataFrame({"good": (y - f_good) ** 2, "bad": (y - f_bad) ** 2})
    m = S.mcs(L, 1, reps=500)
    assert bool(m.set_index("model").loc["good", "in_mcs"]) and not bool(m.set_index("model").loc["bad", "in_mcs"])
