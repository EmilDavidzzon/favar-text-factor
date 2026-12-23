"""What each forecast is allowed to know (src/eval/run_forecasts.py), checked on made-up countries."""

import numpy as np
import pandas as pd
import pytest
import yaml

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


def test_only_outliers_are_filled_at_an_origin(tmp_path, monkeypatch):
    """Cut at t-1, the slow series are empty in month t. They are lagged before the gaps are filled, so the filling
    step never sees a month that is mostly empty (it does not settle on one)."""
    from src.panel import sweden_panel
    seen = []
    real = sweden_panel.em_impute

    def record(X, **kwargs):
        seen.append(np.array(X))
        return real(X, **kwargs)

    D = make_sweden(tmp_path, monkeypatch)
    monkeypatch.setattr(sweden_panel, "em_impute", record)
    d = D.at(pd.Timestamp("2011-06"))
    empty = pd.DataFrame(np.isnan(seen[-1]), index=d["idx"]).sum(axis=1)
    # the made-up outlier in new orders, up in October 2008 and down again in November, one month later in the panel
    assert empty[empty > 0].to_dict() == {pd.Timestamp("2008-11-01"): 1, pd.Timestamp("2008-12-01"): 1}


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


def test_a_listed_series_without_data_stops_the_run(tmp_path, monkeypatch):
    """The column is there and holds nothing."""
    lv = us_levels().assign(HOUST=np.nan)
    D = make_us(tmp_path, monkeypatch, {"2010-06": lv.loc[:"2010-05"]}, lv)
    with pytest.raises(ValueError, match="without data.*HOUST"):
        D.at("2010-06")


@pytest.mark.parametrize("where", ["start", "middle", "end"])
@pytest.mark.parametrize("months,runs", [(1, True), (3, True), (4, False), (24, False)])
def test_a_gap_in_a_listed_series_is_bridged_for_three_months_at_most(where, months, runs):
    """A series that had ended years ago used to repeat its last value without a message."""
    idx = pd.date_range("2001-02", periods=60, freq="MS")
    names = ["IP", "UN", "CPI"]
    cols = [pd.Series(np.arange(60.0) + 100 * j, index=idx, name=n) for j, n in enumerate(names)]
    first = {"start": 0, "middle": 20, "end": 60 - months}[where]
    nearest = cols[1].iloc[months] if where == "start" else cols[1].iloc[first - 1]
    cols[1].iloc[first:first + months] = np.nan
    if runs:
        B = R.bvar_block(cols, names, {"ip": "IP"}, {"IP": 5})["bvar"]
        assert (B[first:first + months, 1] == nearest).all() and not np.isnan(B).any()
    else:
        with pytest.raises(ValueError, match=rf"UN \({months} months\)"):
            R.bvar_block(cols, names, {"ip": "IP"}, {"IP": 5})


def test_lambda_is_chosen_on_the_preregistered_matrix(tmp_path, monkeypatch):
    """The rule that picks lambda has to see the same matrix as the forecast, and the target in its own column."""
    d = make_sweden(tmp_path, monkeypatch).at(pd.Timestamp("2011-06"))
    seen = []
    monkeypatch.setattr(R.M, "bvar_cv_lambda", lambda B, col, h, tcode, grid: seen.append((np.array(B), col, h, tcode, list(grid))) or 0.2)
    monkeypatch.setattr(R.M, "enet_select", lambda *a: (0.1, 0.5))       # the other models are not the point here
    monkeypatch.setattr(R.M, "ts_cv_score", lambda *a: 0.0)
    for target, col, tcode in (("ip", 0, 5), ("unemployment", 1, 1), ("inflation", 2, 5)):
        assert R.select_hp(d, target, 3)["BVAR"] == 0.2
        B, *rest = seen[-1]
        np.testing.assert_array_equal(B, d["bvar"])
        assert rest == [col, 3, tcode, R.LAMBDAS]


# ------------------------------------------------------------------------------------------ checkpoints
def fake_models(monkeypatch):
    """Hyperparameters that name the origin they were chosen at, and forecasts that repeat them."""
    monkeypatch.setattr(R, "select_hp", lambda d, tg, h: {m: d["date"].strftime("%Y-%m") for m in ("BVAR", "ENET", "RF", "LGBM")})
    monkeypatch.setattr(R, "forecasts", lambda d, tg, h, hp, models, rolling=None: {m: h + len(d["idx"]) / 1000 for m in models})


def test_an_interrupted_run_goes_on_where_it_stopped(tmp_path, monkeypatch):
    prereg = tmp_path / "prereg.yaml"
    monkeypatch.setattr(R, "PREREG", prereg)
    fake_models(monkeypatch)
    out = {}
    for how in ("in one go", "interrupted"):
        root = tmp_path / how
        make_sweden(root, monkeypatch, prereg=SWEDEN_PREREG)
        short = {**SWEDEN_PREREG, "samples": {"sweden": {**SWEDEN_PREREG["samples"]["sweden"], "end": "2011-03"}}}
        prereg.write_text(yaml.safe_dump(short))
        monkeypatch.setattr(R, "OUTDIR", root / "forecasts")
        if how == "interrupted":
            real, written = pd.DataFrame.to_csv, []

            def killed(self, path, *a, **k):        # the fourteenth file is cut off half way
                if str(path).endswith((".csv", ".part")) and "forecasts" in str(path):
                    written.append(path)
                    if len(written) == 14:
                        path.write_text("country,origin\nswe")
                        raise KeyboardInterrupt
                return real(self, path, *a, **k)

            with monkeypatch.context() as m, pytest.raises(KeyboardInterrupt):
                m.setattr(pd.DataFrame, "to_csv", killed)
                R.run("sweden", dev=False, max_origins=None)
        R.run("sweden", dev=False, max_origins=None)
        out[how] = {p.name: p.read_text() for p in sorted((root / "forecasts" / "sweden").glob("*.csv"))}
    assert len(out["in one go"]) == 15 and out["interrupted"] == out["in one go"]
    assert '"2011-01"' in out["interrupted"]["2011-02.csv"].replace('""', '"')      # chosen at the start of the cycle
