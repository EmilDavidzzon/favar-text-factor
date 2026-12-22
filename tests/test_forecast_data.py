"""What each forecast is allowed to know (src/eval/run_forecasts.py), checked on made-up countries."""

import numpy as np
import pandas as pd
import pytest

from src.eval import run_forecasts as R
from tests.toy_data import SWEDEN, SWEDEN_PREREG, US_PREREG, make_sweden, make_us, sweden_levels, us_levels

SLOW = [k for k, (_, speed, _) in SWEDEN.items() if speed == "slow"]
FAST = [k for k, (_, speed, _) in SWEDEN.items() if speed == "fast"]


def arrays(d):
    return {**{k: d[k] for k in ("X", "R", "txt", "bvar")}, **{f"x_{k}": v for k, v in d["x"].items()}}


def largest_difference(a, b):
    a, b = arrays(a), arrays(b)
    return max(float(np.nanmax(np.abs(np.asarray(a[k], float) - np.asarray(b[k], float)))) for k in a)


@pytest.mark.parametrize("origin", ["2010-01", "2011-06"])
def test_a_slow_series_value_of_the_origin_month_is_never_used(tmp_path, monkeypatch, origin):
    """A2: at origin t the slow series are known through t-1. Their value for t is the outcome one month
    ahead, so changing it must not change anything the models see, not even through the seasonal adjustment."""
    t = pd.Timestamp(origin)
    lv = sweden_levels()
    before = make_sweden(tmp_path / "a", monkeypatch, lv).at(t)
    changed = lv.copy()
    changed.loc[t, SLOW] *= 1.05
    after = make_sweden(tmp_path / "b", monkeypatch, changed).at(t)
    moved = largest_difference(before, after)
    assert moved == 0


# ------------------------------------------------------------------------------------- Bayesian VAR
def record_bvar(monkeypatch, path=None):
    """Replace the BVAR by one that notes the data it was given and returns a known path: column j is 10 j + step."""
    seen = []

    def fake(S, p, lam, h):
        seen.append(np.array(S))
        return np.array([[10.0 * j + k for j in range(S.shape[1])] for k in range(1, h + 1)])

    monkeypatch.setattr(R.M, "bvar_minnesota", fake)
    return seen


def test_bvar_holds_the_preregistered_series_and_nothing_else(tmp_path, monkeypatch):
    """A5: the target used to be put in front of a list that already contains it."""
    d = make_sweden(tmp_path, monkeypatch).at(pd.Timestamp("2011-06"))
    seen = record_bvar(monkeypatch)
    names = SWEDEN_PREREG["models"]["BVAR"]["variables"]["sweden"]
    for target in ("ip", "inflation", "unemployment"):
        R.forecasts(d, target, 3, {"BVAR": 0.2}, ["BVAR"])
        assert seen[-1].shape[1] == len(names)
        np.testing.assert_array_equal(seen[-1], seen[0])


def test_bvar_forecast_is_read_from_the_targets_own_column(tmp_path, monkeypatch):
    """Growth targets: 1200 times the mean forecast log change. Unemployment is in the list as a level: forecast
    level minus last known level."""
    d = make_sweden(tmp_path, monkeypatch).at(pd.Timestamp("2011-06"))
    seen = record_bvar(monkeypatch)
    f = {tg: R.forecasts(d, tg, 3, {"BVAR": 0.2}, ["BVAR"])["BVAR"] for tg in ("ip", "inflation", "unemployment")}
    last = seen[-1][-1]
    assert f["ip"] == pytest.approx(1200 * (0 + 2))          # column 0, mean of steps 1 to 3
    assert f["inflation"] == pytest.approx(1200 * (20 + 2))  # column 2
    assert f["unemployment"] == pytest.approx(10 + 3 - last[1])


def test_bvar_finds_the_producer_price_index_under_its_old_name(tmp_path, monkeypatch):
    """FRED-MD vintages up to 2016-02 call WPSFD49207 PPIFGS, which has no group in the current appendix."""
    lv = us_levels()
    old = lv.loc[:"2010-05"].rename(columns={"WPSFD49207": "PPIFGS"})
    D = make_us(tmp_path, monkeypatch, {"2010-06": old, "2010-07": lv.loc[:"2010-05"]}, lv)
    a, b = D.at("2010-06"), D.at("2010-07")
    assert a["bvar"].shape[1] == b["bvar"].shape[1] == len(US_PREREG["models"]["BVAR"]["variables"]["us"])
    # same data under another name: only the panel differs (the old name is not in it), so the other columns may move
    # through the filling step, but there is nothing to fill here
    np.testing.assert_allclose(a["bvar"], b["bvar"], atol=1e-12)
    assert a["X"].shape[1] == b["X"].shape[1] - 1


def test_a_missing_listed_series_stops_the_run(tmp_path, monkeypatch):
    lv = us_levels()
    D = make_us(tmp_path, monkeypatch, {"2010-06": lv.loc[:"2010-05"].drop(columns="HOUST")}, lv)
    with pytest.raises(ValueError, match="HOUST"):
        D.at("2010-06")
