"""A made-up Sweden and a made-up US for the forecast tests: small enough to check by hand, no files or network.

Every series is a trend plus one common factor plus noise. The Swedish slow series also have a seasonal
pattern, so that the seasonal adjustment, the step where a value from month t could leak, has work to do.
"""

import copy
import shutil

import numpy as np
import pandas as pd
import yaml

from src.eval import run_forecasts as R

ROOT = R.REPO

# id: (transformation code, speed, seasonal adjustment)
SWEDEN = {"IP": (5, "slow", "stl"), "CPI": (5, "slow", "stl"), "UN": (1, "slow", "stl"), "ORD": (5, "slow", "stl"),
          "PPI": (5, "slow", "stl"), "YIELD": (1, "fast", "none"), "RATE": (1, "fast", "none"), "KIX": (5, "fast", "none"),
          "SHARES": (5, "fast", "none")}
SWEDEN_PREREG = {"targets": {"sweden": {"ip": "IP", "inflation": "CPI", "unemployment": "UN"}},
                 "horizons": [1, 3], "policy_indicator": {"sweden": "YIELD"},
                 "samples": {"sweden": {"first_window": ["2001-02", "2009-12"], "evaluation_from": "2010-01", "end": "2012-10"}},
                 "models": {"BVAR": {"variables": {"sweden": ["IP", "UN", "CPI", "YIELD", "RATE", "KIX"]}}}}


def common_factor(T, seed=0):
    rng = np.random.default_rng(seed)
    f = np.zeros(T)
    for t in range(1, T):
        f[t] = 0.8 * f[t - 1] + rng.standard_normal()
    return f, rng


def sweden_levels(T=144):
    idx = pd.date_range("2001-01", periods=T, freq="MS")
    f, rng = common_factor(T)
    out = {}
    for j, (name, (tcode, speed, _)) in enumerate(SWEDEN.items()):
        season = 0.03 * np.sin(2 * np.pi * (np.arange(T) + j) / 12) if speed == "slow" else 0.0
        if tcode == 5:
            x = np.exp(4.5 + np.cumsum(0.001 + 0.002 * (1 + 0.1 * j) * f + 0.002 * rng.standard_normal(T)) + season)
        else:
            x = (6 - 0.4 * f + 0.1 * rng.standard_normal(T)) * np.exp(season)
        out[name] = x
    lv = pd.DataFrame(out, index=idx)
    lv.index.name = "date"
    lv.loc["2008-10-01", "ORD"] *= 3   # one outlier, so that the filling step has work to do as well
    return lv


def make_sweden(tmp_path, monkeypatch, lv=None, prereg=None):
    """SwedenData on the made-up country, read from files in the layout of the real project."""
    lv = sweden_levels() if lv is None else lv
    cfg = {"sample": {"start": "2001-02", "end": lv.index[-1].strftime("%Y-%m")},
           "panel": {"max_missing_share": 0.05, "outlier_n_iqr": 10, "em_factors": 1,
                     "stl": {"period": 12, "robust": True, "seasonality_test_alpha": 0.001}},
           "series": [{"id": k, "label": k, "group": 1, "source": "scb", "sa": sa, "tcode": tc, "speed": sp, "reason": "made up"}
                      for k, (tc, sp, sa) in SWEDEN.items()]}
    for d in ("config", "data/processed", "data/scores"):
        (tmp_path / d).mkdir(parents=True, exist_ok=True)
    (tmp_path / "config" / "series_sweden.yaml").write_text(yaml.safe_dump(cfg))
    lv.to_csv(tmp_path / "data" / "processed" / "sweden_levels.csv")
    hawk = pd.DataFrame({"month": lv.index.strftime("%Y-%m-%d"), "institution": "riksbank", "hawk": np.linspace(-1, 1, len(lv))})
    hawk.to_csv(tmp_path / "data" / "scores" / "monthly_factors.csv", index=False)
    monkeypatch.setattr(R, "REPO", tmp_path)
    return R.SwedenData(copy.deepcopy(prereg or SWEDEN_PREREG))


# name: (transformation code in the FRED-MD file, FRED-MD group)
US = {"INDPRO": (5, 1), "CUMFNS": (2, 1), "IPFINAL": (5, 1), "UNRATE": (2, 2), "PAYEMS": (5, 2), "CE16OV": (5, 2), "HOUST": (4, 3),
      "DPCERA3M086SBEA": (5, 4), "M2SL": (6, 5), "FEDFUNDS": (2, 6), "GS1": (2, 6), "GS10": (2, 6), "BAA": (2, 6),
      "WPSFD49207": (6, 7), "CPIAUCSL": (6, 7), "S&P 500": (5, 8)}
US_PREREG = {"targets": {"us": {"ip": "INDPRO", "inflation": "CPIAUCSL", "unemployment": "UNRATE"}},
             "horizons": [1, 3], "policy_indicator": {"us": "GS1"},
             "samples": {"us": {"first_origin_vintage": "2010-01", "window_start": "2000-02"}},
             "models": {"BVAR": {"variables": {"us": ["INDPRO", "UNRATE", "CPIAUCSL", "FEDFUNDS", "GS1", "GS10", "S&P 500", "M2SL",
                                                       "PAYEMS", "HOUST", "WPSFD49207"]}}}}


def us_levels(T=140):
    idx = pd.date_range("2000-01", periods=T, freq="MS")
    f, rng = common_factor(T, seed=3)
    out = {}
    for j, (name, (tcode, _)) in enumerate(US.items()):
        if tcode in (5, 6):
            out[name] = np.exp(4.5 + np.cumsum(0.001 + 0.002 * (1 + 0.1 * j) * f + 0.002 * rng.standard_normal(T)))
        else:
            out[name] = 6 - 0.3 * f + 0.1 * rng.standard_normal(T)
    return pd.DataFrame(out, index=idx)


def make_us(tmp_path, monkeypatch, vintages, latest):
    """UsData on made-up vintages: {"YYYY-MM": levels}; latest holds the outcomes."""
    from src.fetch import fred_md
    (tmp_path / "config").mkdir(exist_ok=True)
    for f in ("us_bbe.yaml", "bbe_reference.yaml"):
        shutil.copy(ROOT / "config" / f, tmp_path / "config" / f)
    (tmp_path / "data" / "scores").mkdir(parents=True, exist_ok=True)
    pd.DataFrame({"month": latest.index.strftime("%Y-%m-%d"), "institution": "fed", "hawk": 0.0}).to_csv(
        tmp_path / "data" / "scores" / "monthly_factors.csv", index=False)
    codes = pd.Series({k: tc for k, (tc, _) in US.items()} | {"PPIFGS": 6})
    appendix = pd.DataFrame({"tcode": [tc for tc, _ in US.values()], "group": [g for _, g in US.values()]}, index=list(US))
    monkeypatch.setattr(R, "REPO", tmp_path)
    monkeypatch.setattr(fred_md, "list_vintages", lambda: {v: None for v in vintages})
    monkeypatch.setattr(fred_md, "load_vintage", lambda v: (vintages[v].copy(), codes.reindex(vintages[v].columns)))
    monkeypatch.setattr(fred_md, "load_current", lambda: (latest.copy(), codes.reindex(latest.columns)))
    monkeypatch.setattr(fred_md, "load_appendix", lambda: appendix)
    return R.UsData(copy.deepcopy(US_PREREG))
