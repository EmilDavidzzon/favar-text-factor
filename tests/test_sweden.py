"""Offline tests for the Swedish fetchers, seasonal adjustment and panel builder."""

import datetime as dt

import numpy as np
import pandas as pd
import pytest
import yaml

from src.fetch import riksbank, scb
from src.fetch.sweden import CONFIG, extract, splice
from src.panel.seasonal import residual_seasonality, seasonal_strength, stable_seasonality_test, stl_adjust
from src.panel.sweden_panel import build_sweden_panel

JS = {
    "version": "2.0", "class": "dataset", "id": ["Region", "ContentsCode", "Tid"], "size": [2, 1, 3],
    "dimension": {
        "Region": {"category": {"index": {"00": 0, "01": 1}}},
        "ContentsCode": {"category": {"index": {"X1": 0}}},
        "Tid": {"category": {"index": {"2020M01": 0, "2020M02": 1, "2020M03": 2}}},
    },
    "value": [1.0, 2.0, 3.0, 10.0, None, 30.0],
}


def test_parse_jsonstat2_dense_row_major():
    df = scb.parse_jsonstat2(JS)
    assert list(df.columns) == ["Region", "ContentsCode", "Tid", "value"]
    assert df.loc[(df.Region == "01") & (df.Tid == "2020M03"), "value"].item() == 30.0
    assert np.isnan(df.loc[(df.Region == "01") & (df.Tid == "2020M02"), "value"].item())


def test_parse_jsonstat2_sparse_values():
    js = dict(JS, value={"0": 1.0, "5": 30.0})
    df = scb.parse_jsonstat2(js)
    assert df["value"].notna().sum() == 2 and df["value"].iloc[5] == 30.0


def test_parse_jsonstat2_rejects_size_mismatch():
    with pytest.raises(scb.ScbError):
        scb.parse_jsonstat2(dict(JS, value=[1.0, 2.0]))


def test_monthly_index():
    idx = scb.monthly_index(pd.Series(["2001M01", "2026M12"]))
    assert list(idx) == [pd.Timestamp("2001-01-01"), pd.Timestamp("2026-12-01")]
    with pytest.raises(scb.ScbError):
        scb.monthly_index(pd.Series(["2001K1"]))


def test_extract_with_fallback_fills_only_gaps():
    frame = pd.DataFrame({
        "ContentsCode": ["DEF"] * 3 + ["PREL"] * 3,
        "Tid": ["2020M01", "2020M02", "2020M03"] * 2,
        "value": [1.0, 2.0, np.nan, 9.0, 9.0, 3.5],
    })
    s = extract(frame, {"ContentsCode": "DEF"}, {"ContentsCode": "PREL"})
    assert s.tolist() == [1.0, 2.0, 3.5]


def test_splice_rescales_old_to_new_over_overlap():
    idx_old = pd.date_range("2000-01-01", periods=24, freq="MS")
    idx_new = pd.date_range("2001-01-01", periods=24, freq="MS")
    old = pd.Series(np.arange(24, dtype=float) + 50, index=idx_old)
    new = pd.Series((np.arange(12, 36, dtype=float) + 50) * 2.0, index=idx_new)
    out, info = splice(old, new)
    assert info["months"] == 12 and info["ratio"] == pytest.approx(2.0)
    assert out.loc["2000-06-01"] == pytest.approx(old.loc["2000-06-01"] * 2.0)
    pd.testing.assert_series_equal(out.loc["2001-01-01":], new, check_names=False, check_freq=False)


def test_splice_without_overlap_fails():
    a = pd.Series([1.0], index=[pd.Timestamp("2000-01-01")])
    b = pd.Series([1.0], index=[pd.Timestamp("2001-01-01")])
    with pytest.raises(ValueError):
        splice(a, b)


def test_riksbank_monthly_mean_drops_current_month():
    obs = [{"date": "2026-10-01", "value": 1.0}, {"date": "2026-10-31", "value": 3.0},
           {"date": "2026-11-15", "value": 5.0}, {"date": "2026-12-01", "value": 7.0}]
    daily = riksbank.parse_observations(obs)
    m = riksbank.to_monthly_mean(daily, dt.date(2026, 12, 18))
    assert m.to_dict() == {pd.Timestamp("2026-10-01"): 2.0, pd.Timestamp("2026-11-01"): 5.0}


def _seasonal_series(n=180, amp=0.05, seed=0):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2005-01-01", periods=n, freq="MS")
    season = amp * np.sin(2 * np.pi * np.arange(n) / 12)
    trend = 0.002 * np.arange(n)
    return pd.Series(np.exp(4 + trend + season + 0.005 * rng.standard_normal(n)), index=idx, name="x"), season


def test_stl_removes_known_seasonal_pattern():
    x, season = _seasonal_series()
    adj, strength = stl_adjust(x)
    assert strength > 0.9
    # Month-of-year means of the adjusted log growth are flat once the season is gone.
    g = np.log(adj).diff().dropna()
    assert g.groupby(g.index.month).mean().std() < 0.1 * pd.Series(np.diff(season)).std()


def test_stable_seasonality_test_separates_seasonal_from_noise():
    x, _ = _seasonal_series()
    assert stable_seasonality_test(x)[1] < 1e-6
    pvals = [stable_seasonality_test(_seasonal_series(amp=0.0, seed=s)[0])[1] for s in range(10)]
    assert sum(p < 0.001 for p in pvals) <= 1  # about 0.1% false rejections expected
    adj, _ = stl_adjust(x)
    assert stable_seasonality_test(adj)[1] > 0.01  # nothing left after STL


def test_seasonal_strength_is_not_zero_on_noise():
    # Why the decision uses the F-test: STL "finds" seasonality in pure noise.
    x, _ = _seasonal_series(amp=0.0, seed=3)
    assert residual_seasonality(x) > 0.1
    assert seasonal_strength(np.zeros(10), np.ones(10)) == 0.0


def test_stl_refuses_gaps_and_nonpositive_values():
    x, _ = _seasonal_series()
    with pytest.raises(ValueError):
        stl_adjust(x.drop(x.index[50]))
    with pytest.raises(ValueError):
        stl_adjust(x.where(x.index != x.index[10], -1.0))


def test_build_panel_threshold_and_missing_rule():
    x, _ = _seasonal_series(n=200)
    flat, _ = _seasonal_series(n=200, amp=0.0, seed=5)
    short = flat.copy()
    short.iloc[:100] = np.nan
    rng = np.random.default_rng(1)
    noise = pd.Series(np.exp(4 + np.cumsum(0.01 * rng.standard_normal(200))), index=x.index)
    levels = pd.DataFrame({"S": x, "F": flat, "SHORT": short, "N": noise})
    cfg = {
        "sample": {"start": "2006-01", "end": "2020-12"},
        "panel": {"max_missing_share": 0.05, "outlier_n_iqr": 10, "em_factors": 1,
                  "stl": {"period": 12, "robust": True, "seasonality_test_alpha": 0.001}},
        "series": [
            {"id": "S", "label": "seasonal", "group": 1, "source": "scb", "sa": "stl", "tcode": 5, "speed": "slow", "reason": "r"},
            {"id": "F", "label": "flat", "group": 1, "source": "scb", "sa": "stl", "tcode": 5, "speed": "slow", "reason": "r"},
            {"id": "SHORT", "label": "short", "group": 1, "source": "scb", "sa": "source", "tcode": 5, "speed": "slow", "reason": "r"},
            {"id": "N", "label": "noise", "group": 6, "source": "riksbank", "sa": "none", "tcode": 5, "speed": "fast", "reason": "r"},
        ],
    }
    P = build_sweden_panel(levels, cfg)
    assert bool(P.meta.loc["S", "stl_applied"]) is True
    assert bool(P.meta.loc["F", "stl_applied"]) is False  # no seasonality: left as is
    assert "SHORT" in P.dropped.index and "SHORT" not in P.X.columns
    assert list(P.X.columns) == ["S", "F", "N"] and not P.X.isna().any().any()


# ---------------------------------------------------------------- the config itself

CFG = yaml.safe_load(CONFIG.read_text())


def test_config_series_fields_and_ids():
    ids = [s["id"] for s in CFG["series"]]
    assert len(ids) == len(set(ids))
    for s in CFG["series"]:
        assert s["source"] in {"scb", "riksbank", "eurostat", "fred", "splice", "derived"}, s["id"]
        assert s["sa"] in {"source", "stl", "none"}, s["id"]
        assert s["tcode"] in {1, 2, 4, 5, 6}, s["id"]
        assert s["speed"] in {"slow", "fast"}, s["id"]
        assert s["group"] in range(1, 10), s["id"]
        assert s.get("reason"), s["id"]
        if s["source"] == "derived":
            assert all(x in ids for x in s["diff"]), s["id"]


def test_config_conventions_match_us_main_spec():
    for s in CFG["series"]:
        if s["source"] == "riksbank" and not s["id"].startswith(("FX_", "KIX")):
            assert s["tcode"] == 1 and s["sa"] == "none", s["id"]  # rates and yields in levels, unadjusted
        if s["group"] == 7:
            assert s["tcode"] == 5, s["id"]  # prices in log first differences
        if s["group"] in (5, 6):
            assert s["speed"] == "fast", s["id"]


def test_eurostat_monthly_index():
    from src.fetch import eurostat

    idx = eurostat.monthly_index(pd.Series(["2001-01", "2026-11"]))
    assert list(idx) == [pd.Timestamp("2001-01-01"), pd.Timestamp("2026-11-01")]
    with pytest.raises(eurostat.EurostatError):
        eurostat.monthly_index(pd.Series(["2001M01"]))
