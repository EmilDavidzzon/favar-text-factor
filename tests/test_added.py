"""The checks added after the results: forecast splits (A3) and test counts (A4)."""

import numpy as np
import pandas as pd

from src.eval import added as A
from src.eval import evaluate as E
from src.eval import stats as S


def forecasts(country, origins, ratio_before, ratio_after, break_at="2020-01", h=1):
    """Outcomes and forecasts whose DI errors are a known multiple of the AR errors before and after a date."""
    rows = []
    for i, o in enumerate(origins):
        e = 2.0 if i % 2 else -2.0
        k = ratio_before if o < pd.Period(break_at, "M") else ratio_after
        for m, err in (("AR", e), ("DI", k * e)):
            rows.append({"country": country, "origin": str(o), "data_end": str(o - 1 if country == "us" else o), "target": "ip", "h": h,
                         "model": m, "window": "expanding", "forecast": 1.0 - err, "truth": 1.0})
    return pd.DataFrame(rows)


def test_ratios_before_and_from_2020():
    d = forecasts("sweden", pd.period_range("2019-01", "2020-12", freq="M"), 0.5, 2.0)
    r = A.ratios(d, "sweden").set_index("sample")
    assert r.origins.to_dict() == {"all": 24, "before 2020": 12, "from 2020": 12}      # January 2020 belongs to the second half
    assert r.DI["before 2020"] == 0.5 and r.DI["from 2020"] == 2.0
    assert r.DI["all"] == round(float(np.sqrt((0.25 + 4) / 2)), 3)


def test_targets_that_touch_the_pandemic():
    last = pd.Series(pd.period_range("2018-01", "2022-12", freq="M").astype(str))
    for h in (1, 3, 6, 12):
        out = last[A.touches_pandemic(last, h)]
        # the first target that holds March 2020 ends there, the last one that holds June 2021 starts there
        assert out.iloc[0] == str(pd.Period("2020-03", "M") - h) and out.iloc[-1] == "2021-05"
        assert len(out) == 16 + h - 1


def test_us_ratio_without_the_pandemic():
    d = forecasts("us", pd.period_range("2019-01", "2022-12", freq="M"), 1.0, 1.0)
    hit = A.touches_pandemic(d.data_end, 1).to_numpy() & (d.model == "DI").to_numpy()
    d.loc[hit, "forecast"] = 1.0 - 20.0
    r = A.ratios(d, "us").set_index("sample")
    assert r.origins["without the pandemic"] == 48 - 16
    assert r.DI["without the pandemic"] == 1.0 and r.DI["all"] > 5


def test_speech_pair_with_and_without_the_origins_that_explode():
    rows = []
    for i, o in enumerate(pd.period_range("2004-06", "2021-12", freq="M")):
        e = 2.0 if i % 2 else -2.0
        for m, w, err in (("AR", "expanding", e), ("FAVAR_97", "expanding_from_1997", 2 * e), ("FAVAR_TEXT_97", "expanding_from_1997", e)):
            if m == "FAVAR_97" and str(o) in ("2020-05", "2020-06"):
                err = {"2020-05": 3000.0, "2020-06": 300.0}[str(o)]
            rows.append({"origin": str(o), "data_end": str(o - 1), "target": "ip", "h": 1, "model": m, "window": w, "forecast": 1.0 - err, "truth": 1.0})
    r = A.speech_pair(pd.DataFrame(rows)).set_index("sample")
    n = 12 * 17      # origins from 2005 to 2021
    assert r.origins.to_dict() == {"all": n, "without 2020-05": n - 1, "without 2020-05 and 2020-06": n - 2, "without 2020-06": n - 1, "before 2020": 12 * 15, "without the pandemic": n - 16}
    assert r.FAVAR_97["all"] > 30 and r.FAVAR_97["without 2020-05"] > 3
    assert r["2020-05 in FAVAR_97"]["without 2020-06"] > 0.99 and r["2020-06 in FAVAR_97"]["without 2020-06"] == 0
    assert r["2020-05 in FAVAR_97"]["all"] > 0.98 and r["2020-06 in FAVAR_97"]["without 2020-05"] > 0.9 and r["2020-05 in FAVAR_TEXT_97"]["all"] < 0.01
    for s in ("without 2020-05 and 2020-06", "before 2020", "without the pandemic"):
        assert r.FAVAR_97[s] == 2.0 and r.FAVAR_TEXT_97[s] == 1.0 and r["with over without"][s] == 0.5


def test_speech_pair_tests_every_sample_with_clark_west():
    """The p-value is that of the function used for the main tables, on the origins of the sample. Two forecasts that
    explode hide a gain that is there at every other origin."""
    rng = np.random.default_rng(3)
    rows = []
    for o in pd.period_range("2005-01", "2021-12", freq="M"):
        y, signal = rng.standard_normal(2)
        y += signal
        small, big = 0.0, 0.8 * signal
        if str(o) in ("2020-05", "2020-06"):
            small, big = 50.0, -60.0
        rows += [{"origin": str(o), "data_end": str(o - 1), "target": "ip", "h": 3, "model": m, "window": w, "forecast": f, "truth": y}
                 for m, w, f in (("AR", "expanding", 0.1), ("FAVAR_97", "expanding_from_1997", small), ("FAVAR_TEXT_97", "expanding_from_1997", big))]
    d = pd.DataFrame(rows)
    p = A.speech_pair(d).set_index("sample")["Clark-West p"]
    assert p["all"] > 0.1 and p["without 2020-05"] > 0.1 and p["without 2020-05 and 2020-06"] < 0.001
    w = d.pivot(index="origin", columns="model", values="forecast").join(d.groupby("origin").truth.first())
    w = w[w.index < "2020-01"]
    want = S.clark_west(w.truth.to_numpy(), w.FAVAR_97.to_numpy(), w.FAVAR_TEXT_97.to_numpy(), 3)["p"]
    assert p["before 2020"] == round(want, 4)


def test_counts_of_the_three_tests(tmp_path, monkeypatch):
    monkeypatch.setattr(E, "RES", tmp_path)
    hs = [1, 3, 6, 12]
    pd.DataFrame({"target": "inflation", "h": hs, "origins": 100, "AR RMSE": 1.0, "FAVAR": 0.9, "RF": 1.1}).to_csv(tmp_path / "tab_fc_rmse_sweden.csv", index=False)
    rows = [("DM-HLN vs AR", "FAVAR", [2.5, 2.1, 1.0, -2.2], [0.01, 0.04, 0.30, 0.03]), ("DM-HLN vs AR", "RF", [-3] * 4, [0.001] * 4),
            ("Clark-West", "FAVAR vs AR", [3, 3, 2, 1], [0.001, 0.001, 0.02, 0.2])]
    pd.concat([pd.DataFrame({"target": "inflation", "h": hs, "model": m, "test": t, "stat": s, "p": p, "n": 100}) for t, m, s, p in rows]).to_csv(
        tmp_path / "tab_fc_tests_sweden.csv", index=False)
    pd.DataFrame({"target": "inflation", "h": hs, "model": "FAVAR", "rel RMSE": [0.9, 1.1, 0.9, 0.9], "GW p": [0.04, 0.01, 0.5, 0.06], "origins": 100}).to_csv(
        tmp_path / "tab_fc_rolling_sweden.csv", index=False)
    c = A.test_counts("sweden").set_index("model")
    assert c.loc["FAVAR", ["CW", "DM better", "DM worse", "GW better", "GW worse"]].tolist() == [3, 2, 1, 1, 1]
    assert c.loc["RF", ["DM better", "DM worse"]].tolist() == [0, 4] and pd.isna(c.loc["RF", "CW"]) and pd.isna(c.loc["RF", "GW better"])


def test_the_leaderboard_shows_the_date_of_each_of_its_parts(tmp_path, monkeypatch):
    """The tables of the evaluation and the live ledger; it used to show one date for both."""
    import json
    from src.report import site_data
    (tmp_path / "live").mkdir()
    monkeypatch.setattr(site_data, "REPO", tmp_path)
    monkeypatch.setattr(site_data, "RES", tmp_path)
    (tmp_path / "live" / "forecasts.csv").write_text("country,written_at\nsweden,2026-12-19T14:11:08Z\nus,2026-12-18T14:11:08Z\n")
    for evaluated, shown in (("2026-12-22", "22 December 2026"), ("2026-12-01", "1 December 2026"), (None, "an unknown date")):
        (tmp_path / "forecast_summary.json").write_text(json.dumps({"evaluated": evaluated} if evaluated else {}))
        assert site_data.leaderboard_dates() == {"leaderboard": shown, "ledger": "19 December 2026"}
