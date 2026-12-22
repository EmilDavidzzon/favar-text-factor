"""Which month is which in the forecast comparison: the data at an origin, the outcomes, the evaluation, the preregistration.

The made-up targets have no seasonal pattern, so the seasonal adjustment leaves them alone and every
number can be worked out from the levels themselves.
"""

import hashlib
import json

import numpy as np
import pandas as pd
import pytest
import yaml

from src.eval import evaluate as E
from src.eval import models as M
from src.eval import run_forecasts as R
from tests.toy_data import SWEDEN, SWEDEN_PREREG, US_PREREG, make_sweden, make_us, sweden_levels, us_levels

PREREG_SHA256 = "60f32459f89107c8d03e52ddf084d557bd51d6f767169335ecda4ed090b73673"
HORIZONS = (1, 3, 6, 12)


def month(s, k=0):
    return pd.Timestamp(s) + pd.DateOffset(months=k)


def plain_sweden():
    """The made-up Sweden with targets that are random walks without a season."""
    lv = sweden_levels()
    rng = np.random.default_rng(7)
    T = len(lv)
    lv["IP"] = 100 * np.exp(np.cumsum(0.002 + 0.01 * rng.standard_normal(T)))
    lv["CPI"] = 100 * np.exp(np.cumsum(0.001 + 0.003 * rng.standard_normal(T)))
    lv["UN"] = 7 + np.cumsum(0.1 * rng.standard_normal(T))
    return lv


# ------------------------------------------------------------------------------------------- Sweden
@pytest.mark.parametrize("h", HORIZONS)
def test_swedish_outcome_runs_from_the_last_known_month_to_h_months_later(tmp_path, monkeypatch, h):
    """Origin t knows the targets through t-1, so the outcome is the change from t-1 to t-1+h."""
    lv = plain_sweden()
    D = make_sweden(tmp_path, monkeypatch, lv)
    for t in ("2010-01", "2011-07"):
        a, b = month(t, -1), month(t, h - 1)
        assert D.truth(month(t), "ip", h) == pytest.approx(1200 * np.log(lv.IP[b] / lv.IP[a]) / h, rel=1e-9)
        assert D.truth(month(t), "inflation", h) == pytest.approx(1200 * np.log(lv.CPI[b] / lv.CPI[a]) / h, rel=1e-9)
        assert D.truth(month(t), "unemployment", h) == pytest.approx(lv.UN[b] - lv.UN[a], abs=1e-9)
    end = lv.index[-1]
    assert np.isfinite(D.truth(end - pd.DateOffset(months=h - 1), "ip", h))
    assert np.isnan(D.truth(end - pd.DateOffset(months=h - 2), "ip", h))      # the last month needed is not out yet


def test_swedish_rows_hold_slow_series_of_the_month_before_and_fast_series_of_the_month(tmp_path, monkeypatch):
    lv = plain_sweden()
    D = make_sweden(tmp_path, monkeypatch, lv)
    t = month("2011-06")
    d = D.at(t)
    assert d["date"] == t and d["idx"][-1] == t and len({len(d[k]) for k in ("idx", "X", "R", "txt", "bvar")}) == 1
    last = d["idx"][-1]
    assert d["x"]["ip"][-1] == pytest.approx(1200 * np.log(lv.IP[month(last, -1)] / lv.IP[month(last, -2)]))
    assert d["x"]["unemployment"][-1] == pytest.approx(lv.UN[month(last, -1)] - lv.UN[month(last, -2)])
    assert d["R"][-1] == lv.YIELD[last]
    names = SWEDEN_PREREG["models"]["BVAR"]["variables"]["sweden"]
    assert d["bvar"][-1, names.index("IP")] == pytest.approx(np.log(lv.IP[month(last, -1)] / lv.IP[month(last, -2)]))
    assert d["bvar"][-1, names.index("UN")] == pytest.approx(lv.UN[month(last, -1)])
    assert d["bvar"][-1, names.index("RATE")] == pytest.approx(lv.RATE[last])
    # the predictors, which are standardised over the rows: industrial production lagged, the krona not
    panel = [k for k in SWEDEN if k != "YIELD"]
    assert d["X"].shape[1] == len(panel)
    for name, lag in (("IP", 1), ("KIX", 0)):
        want = np.log(lv[name]).diff().shift(lag).reindex(d["idx"])
        np.testing.assert_allclose(d["X"][:, panel.index(name)], (want - want.mean()) / want.std(ddof=0), atol=1e-9)
    # the training target of an earlier row is the outcome of the origin in that month
    for h in HORIZONS:
        for k in ("ip", "unemployment"):
            y = M.direct_target(d["x"][k], h, R.KIND[k])
            row = 40
            assert y[row] == pytest.approx(D.truth(d["idx"][row], k, h))
            assert np.isnan(y[len(y) - h:]).all() and np.isfinite(y[len(y) - h - 1])


def test_swedish_origin_sees_nothing_from_later_months(tmp_path, monkeypatch):
    lv = plain_sweden()
    t = month("2010-08")
    before = make_sweden(tmp_path / "a", monkeypatch, lv).at(t)
    later = lv.copy()
    later.loc[month(t, 1):] *= 1.5
    after = make_sweden(tmp_path / "b", monkeypatch, later).at(t)
    for k in ("X", "R", "bvar"):
        np.testing.assert_array_equal(before[k], after[k])
    for k in before["x"]:
        np.testing.assert_array_equal(before["x"][k], after["x"][k])
    now = lv.copy()
    now.loc[t, "YIELD"] += 1.0        # but the interest rate of the month itself is known
    assert make_sweden(tmp_path / "c", monkeypatch, now).at(t)["R"][-1] == before["R"][-1] + 1.0


# ----------------------------------------------------------------------------------------------- US
def test_us_origin_uses_its_vintage_only_and_the_outcome_comes_from_the_latest_one(tmp_path, monkeypatch):
    latest = us_levels(T=140)
    vintage = latest.loc[:"2009-12"] * 1.01          # an earlier version of the same data, revised since
    D = make_us(tmp_path, monkeypatch, {"2010-01": vintage}, latest)
    d = D.at("2010-01")
    t = month("2009-12")
    assert d["date"] == t and d["idx"][-1] == t
    assert d["x"]["ip"][-1] == pytest.approx(1200 * np.log(vintage.INDPRO[t] / vintage.INDPRO[month(t, -1)]))
    assert d["x"]["unemployment"][-1] == pytest.approx(vintage.UNRATE[t] - vintage.UNRATE[month(t, -1)])
    assert d["R"][-1] == pytest.approx(vintage.GS1[t])
    for h in HORIZONS:
        b = month(t, h)
        assert D.truth(t, "ip", h) == pytest.approx(1200 * np.log(latest.INDPRO[b] / latest.INDPRO[t]) / h)
        assert D.truth(t, "inflation", h) == pytest.approx(1200 * np.log(latest.CPIAUCSL[b] / latest.CPIAUCSL[t]) / h)
        assert D.truth(t, "unemployment", h) == pytest.approx(latest.UNRATE[b] - latest.UNRATE[t])
        row = 60
        y = M.direct_target(d["x"]["inflation"], h, "growth")
        assert y[row] == pytest.approx(1200 * np.log(vintage.CPIAUCSL[month(d["idx"][row], h)] / vintage.CPIAUCSL[d["idx"][row]]) / h)
    assert np.isnan(D.truth(latest.index[-1], "ip", 1))


# --------------------------------------------------------------------------------------- evaluation
def write_origins(folder, D, country, origins, data_end, errors):
    """One file per origin, forecasts = outcome - error, with a wrong outcome column that must not be used."""
    (folder / country).mkdir(parents=True)
    for i, o in enumerate(origins):
        rows = []
        for tg in ("ip", "inflation", "unemployment"):
            for h in (1, 3):
                y = D.truth(data_end(o), tg, h)
                for m, e in errors.items():
                    for window in ("expanding", "rolling"):
                        rows.append({"country": country, "origin": o.strftime("%Y-%m"), "data_end": data_end(o).strftime("%Y-%m"), "target": tg,
                                     "h": h, "model": m, "window": window, "forecast": y - e[i], "truth": 99.0, "hp": "", "error": ""})
        pd.DataFrame(rows).to_csv(folder / country / f"{o.strftime('%Y-%m')}.csv", index=False)


def test_evaluate_gives_the_known_ratios(tmp_path, monkeypatch):
    prereg = {**SWEDEN_PREREG, "targets": {**SWEDEN_PREREG["targets"], **US_PREREG["targets"]}}
    (tmp_path / "prereg.yaml").write_text(yaml.safe_dump(prereg))
    monkeypatch.setattr(R, "PREREG", tmp_path / "prereg.yaml")
    D = make_sweden(tmp_path, monkeypatch, plain_sweden())
    origins = pd.date_range("2010-01", "2012-01", freq="MS")
    n = len(origins)
    sign = np.where(np.arange(n) % 2 == 0, 1.0, -1.0)
    swing = np.where(np.arange(n) % 4 < 2, 1.0, 2.0)
    # errors with known size: AR 2 or 4, DI half of AR, FAVAR a quarter more than AR
    errors = {"AR": 2 * sign * swing, "DI": sign * swing, "FAVAR": 2.5 * sign * swing}
    write_origins(tmp_path / "fc", D, "sweden", origins, lambda o: o, errors)
    res = tmp_path / "res"
    res.mkdir()
    monkeypatch.setattr(E, "FC", tmp_path / "fc")
    monkeypatch.setattr(E, "RES", res)
    E.main()

    r = pd.read_csv(res / "tab_fc_rmse_sweden.csv")
    assert len(r) == 6 and (r.origins == n).all()
    np.testing.assert_allclose(r["AR RMSE"], np.sqrt(np.mean(errors["AR"] ** 2)), atol=1e-3)
    assert (r.DI == 0.5).all() and (r.FAVAR == 1.25).all()          # below 1: more accurate than AR
    t = pd.read_csv(res / "tab_fc_tests_sweden.csv")
    dm = t[t.test == "DM-HLN vs AR"].pivot_table(index=["target", "h"], columns="model", values="stat")
    assert (dm.DI > 0).all() and (dm.FAVAR < 0).all()                # positive: the model beats AR
    assert set(t[t.test == "Clark-West"].model) == {"DI vs AR", "FAVAR vs AR"}
    roll = pd.read_csv(res / "tab_fc_rolling_sweden.csv")
    assert (roll[roll.model == "DI"]["rel RMSE"] == 0.5).all()
    sets = pd.read_csv(res / "forecast_mcs_long.csv")
    assert sets[sets.model == "DI"].in_mcs.all() and not sets[sets.model != "DI"].in_mcs.any()
    macros = json.loads((res / "forecast_summary.json").read_text())["macros"]
    assert macros["mcsSets"] == 6 and macros["mcsAllIn"] == 0 and macros["fcSwedenN"] == n


# --------------------------------------------------------------------------------- preregistration
def test_the_preregistration_file_is_the_one_that_was_registered():
    recorded = (R.REPO / "reports" / "results" / "forecast_preregistration_hash.txt").read_text()
    assert hashlib.sha256(R.PREREG.read_bytes()).hexdigest() == PREREG_SHA256
    assert PREREG_SHA256 in recorded and "e7ffea972921" in recorded
