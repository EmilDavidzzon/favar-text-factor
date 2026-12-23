"""Which rows the live ledger takes and scores (audit findings A1, A9, G3, G4)."""
import json
import re
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
import yaml

from src.eval import live
from src.eval import run_forecasts as R
from src.fetch import fred_api

REPO = Path(__file__).resolve().parents[1]
SERIES = {"ip": "INDPRO", "inflation": "CPIAUCSL", "unemployment": "UNRATE"}
HORIZONS = (1, 3, 6, 12)
US_PANELS = json.loads((REPO / "reports" / "results" / "us_bbe_meta.json").read_text())["panels"].values()
US_COLUMNS = sorted({s for p in US_PANELS for k in ("slow_series", "fast_series", "dropped") for s in p[k]})


class Toy:
    """One country with the backtest's monthly origins. The data never show an outcome, as in a monthly file that is older than the release."""
    targets = SERIES
    country = ""
    last, outcomes = {}, {}
    fred_md = SimpleNamespace(load_vintage=lambda v: (pd.DataFrame(columns=US_COLUMNS), None))

    def __init__(self, prereg):
        s = prereg["samples"][self.country]
        self.first, self.end = s["evaluation_from" if self.country == "sweden" else "first_origin_vintage"], self.last[self.country]

    def _key(self, origin):
        return pd.Timestamp(origin) if self.country == "sweden" else origin

    def origins(self):
        return [self._key(d.strftime("%Y-%m")) for d in pd.date_range(self.first, self.end, freq="MS")]

    def at(self, origin, window_start=None):
        o = pd.Timestamp(origin)
        return {"date": o if self.country == "sweden" else o - pd.DateOffset(months=1), "origin": o.strftime("%Y-%m"), "idx": [0]}

    def truth(self, t, target, h):
        return self.outcomes.get((self.country, t.strftime("%Y-%m"), target, h), np.nan)


@pytest.fixture
def toy(tmp_path, monkeypatch):
    """The ledger step in an empty folder, on toy data. `released` is what FRED knows, `asked` what it was asked."""
    s = SimpleNamespace(last={"sweden": "2026-11", "us": "2026-11"}, outcomes={}, released={}, asked=[], selected=[], forecast={}, down=None)
    for c, name in (("sweden", "SwedenData"), ("us", "UsData")):
        monkeypatch.setattr(R, name, type(name, (Toy,), {"country": c, "last": s.last, "outcomes": s.outcomes}))

    def select_hp(d, tg, h):
        s.selected.append((d["origin"], tg, h))
        return {}

    def first_releases(series, start):
        s.asked.append(series)
        if s.down:
            raise fred_api.FredApiError(s.down)
        return {m: d for m, d in s.released.get(series, {}).items() if m >= start}
    monkeypatch.setattr(R, "select_hp", select_hp)
    monkeypatch.setattr(R, "forecasts", lambda d, tg, h, hp, models, rolling=None: {m: s.forecast.get(m, 1.0) for m in models})
    monkeypatch.setattr(fred_api, "first_releases", first_releases, raising=False)
    monkeypatch.setattr(live, "latest_origin", lambda country, D: s.last[country])
    monkeypatch.setattr(live, "input_hash", lambda country, origin: "0" * 64)
    monkeypatch.setattr(live, "LIVE", tmp_path)
    for name, f in (("FCST", "forecasts.csv"), ("HASH", "forecasts.sha256"), ("SCORES", "scores.csv"), ("RELEASES", "first_releases.csv")):
        monkeypatch.setattr(live, name, tmp_path / f, raising=False)
    return s


def pairs(led, country):
    g = led[led.country == country]
    return set(zip(g.target, g.h.astype(int)))


EVERY = {(t, h) for t in SERIES for h in HORIZONS}


# --------------------------------------------------------------------------------- A1: before the outcome
def test_a_us_row_is_not_written_once_fred_has_the_outcome(toy):
    """The FRED-MD file ends in October and cannot show that November's unemployment rate came out on 4 December."""
    toy.released["UNRATE"] = {"2026-10": "2026-11-06", "2026-11": "2026-12-04"}
    live.forecast_now("us")
    assert pairs(live.read_ledger(), "us") == EVERY - {("unemployment", 1)}


def test_without_an_answer_from_fred_no_us_row_is_written(toy):
    toy.down = "FRED series/observations {'series_id': 'INDPRO'} failed: HTTP 503"
    with pytest.raises(RuntimeError, match="us.*HTTP 503"):
        live.main()
    led = live.read_ledger()
    assert set(led.country) == {"sweden"}          # Sweden does not wait
    toy.down = None
    live.main()
    assert pairs(live.read_ledger(), "us") == EVERY


def row(model, written_at, forecast="1", country="us", target="unemployment", h=1):
    return {"country": country, "origin": "2026-11", "data_end": "2026-10", "target": target, "h": h, "model": model, "forecast": forecast,
            "input_sha256": "0" * 64, "written_at": written_at}


def test_only_us_rows_from_before_the_day_of_the_first_release_are_scored(toy):
    toy.outcomes[("us", "2026-10", "unemployment", 1)] = 0.1
    toy.released["UNRATE"] = {"2026-11": "2026-12-04"}
    live.append([row("AR", "2026-12-03T23:59:59Z"), row("DI", "2026-12-04T05:00:00Z"), row("FAVAR", "2026-12-19T00:24:31Z")])
    assert live.score() == 1
    assert pd.read_csv(live.SCORES).model.tolist() == ["AR"]


def test_a_release_date_is_looked_up_once_and_kept(toy):
    toy.outcomes[("us", "2026-10", "unemployment", 1)] = 0.1
    toy.released["UNRATE"] = {"2026-11": "2026-12-04", "2026-12": "2027-01-08"}
    live.append([row("FAVAR", "2026-12-19T00:24:31Z")])
    assert live.score() == 0 and toy.asked == ["UNRATE"]
    assert live.score() == 0 and toy.asked == ["UNRATE"]
    kept = pd.read_csv(live.RELEASES, dtype=str)
    assert kept.values.tolist() == [["UNRATE", "2026-11", "2026-12-04"]]


def test_swedish_rows_are_scored_when_fred_does_not_answer(toy):
    toy.outcomes.update({("us", "2026-10", "unemployment", 1): 0.1, ("sweden", "2026-11", "unemployment", 1): 0.2})
    toy.down = "FRED series/observations {} failed: ConnectTimeout"
    live.append([row("AR", "2026-12-01T00:00:00Z"), row("AR", "2026-12-01T00:00:00Z", country="sweden")])
    with pytest.raises(RuntimeError, match="ConnectTimeout"):
        live.score()
    assert pd.read_csv(live.SCORES).country.tolist() == ["sweden"]
    toy.down, toy.released["UNRATE"] = None, {"2026-11": "2026-12-04"}
    assert live.score() == 1 and pd.read_csv(live.SCORES).country.tolist() == ["sweden", "us"]


def test_the_first_day_with_a_value_counts_as_the_first_release(monkeypatch):
    """FRED's answer in the shape of 23 December 2026: a month without a value (October 2025), a revision, a month not out yet."""
    asked = {}

    def get(endpoint, params):
        asked.update(params)
        return {"observations": [
            {"date": "2025-10-01", "realtime_start": "2025-12-16", "realtime_end": "9999-12-31", "value": "."},
            {"date": "2025-11-01", "realtime_start": "2026-02-11", "realtime_end": "9999-12-31", "value": "4.5"},
            {"date": "2025-11-01", "realtime_start": "2025-12-16", "realtime_end": "2026-02-10", "value": "4.6"}]}
    monkeypatch.setattr(fred_api, "_get", get)
    assert fred_api.first_releases("UNRATE", "2025-10") == {"2025-11": "2025-12-16"}
    # FRED answers HTTP 400 when the period starts in the future, so it starts a month before the first month asked for
    assert asked["observation_start"] == "2025-10-01" and asked["realtime_start"] == "2025-09-01" and asked["realtime_end"] == "9999-12-31"


# --------------------------------------------------------------------------------- the first 164 rows
def first_rows():
    led = pd.read_csv(REPO / "live" / "forecasts.csv", dtype=str).head(164)
    rel = pd.read_csv(REPO / "live" / "first_releases.csv", dtype=str)
    days = dict(zip(zip(rel.series, rel.month), rel.first_release))
    us = led.country == "us"
    month = [(pd.Timestamp(e) + pd.DateOffset(months=int(h))).strftime("%Y-%m") for e, h in zip(led.data_end, led.h)]
    out = pd.Series([days.get((SERIES[t], m), "9999") for t, m in zip(led.target, month)], index=led.index)
    return led, us & (led.written_at.str[:10] >= out)


def test_143_of_the_first_164_rows_came_before_their_outcome():
    led, late = first_rows()
    assert len(led) == 164 and (~late).sum() == 143
    g = led[late]
    assert set(zip(g.country, g.origin, g.h)) == {("us", "2026-11", "1")} and set(g.written_at.str[:10]) == {"2026-12-19"}
    assert len(g) == len(SERIES) * len(live.MODELS["us"]) == 21


@pytest.mark.parametrize("path", ["README.md", "live/README.md", "site/index.html"])
def test_the_public_texts_say_143_of_164_and_why(path):
    text = re.sub(r"\s+", " ", (REPO / path).read_text())
    assert "143" in text and "164" in text and "21" in text
    for day in ("4 December", "10 December", "16 December", "19 December 2026"):
        assert day in text, f"{path} does not give {day}"
    assert "forecasts written before their outcomes," not in text


# --------------------------------------------------------------------------------- A9: hyperparameters every 12 origins
@pytest.mark.parametrize("country", ["sweden", "us"])
@pytest.mark.parametrize("origin, chosen_at", [("2026-11", "2026-01"), ("2026-12", "2026-01"), ("2027-01", "2027-01"), ("2027-02", "2027-01")])
def test_the_settings_come_from_the_first_origin_of_the_cycle(toy, country, origin, chosen_at):
    toy.last[country] = origin
    live.forecast_now(country)
    assert {o for o, _, _ in toy.selected} == {chosen_at}
    assert {(t, h) for _, t, h in toy.selected} == EVERY


@pytest.mark.parametrize("country, origin", [("sweden", "2014-08"), ("us", "2001-08")])
def test_ledger_and_backtest_choose_their_settings_at_the_same_origin(toy, tmp_path, monkeypatch, country, origin):
    """The backtest's own loop on the same toy data, for an origin in the middle of its second cycle."""
    toy.last[country] = origin
    live.forecast_now(country)
    ledger, toy.selected[:] = set(toy.selected), []
    monkeypatch.setattr(R, "OUTDIR", tmp_path / "forecasts")
    R.run(country, dev=False, max_origins=None)
    assert ledger == set(toy.selected[-len(EVERY):]) and len(toy.selected) == 2 * len(EVERY)


def test_without_the_first_vintage_of_the_cycle_no_us_row_is_written(toy, monkeypatch):
    at = R.UsData.at

    def missing(self, origin, window_start=None):
        if origin == "2026-01":
            raise RuntimeError("Vintage 2026-01 not cached")
        return at(self, origin)
    monkeypatch.setattr(R.UsData, "at", missing)
    with pytest.raises(RuntimeError, match="us.*2026-01"):
        live.main()
    assert set(live.read_ledger().country) == {"sweden"}


# --------------------------------------------------------------------------------- G4: a series that is gone
def test_no_us_row_is_written_when_the_file_has_lost_a_series(toy, monkeypatch):
    """The monthly run stops in that case. But the ledger comes before it, and it left the series out without a word."""
    live.main()
    n = len(live.read_ledger())
    toy.last.update(us="2026-12", sweden="2026-12")
    monkeypatch.setattr(R.UsData, "fred_md", SimpleNamespace(load_vintage=lambda v: (pd.DataFrame(columns=[c for c in US_COLUMNS if c != "HOUST"]), None)))
    with pytest.raises(RuntimeError, match="us: .*HOUST"):
        live.main()
    new = live.read_ledger().iloc[n:]
    assert len(new) and set(new.country) == {"sweden"}


# --------------------------------------------------------------------------------- G3: rows that must not get in
def test_an_origin_before_the_last_one_is_not_written(toy):
    live.forecast_now("sweden")
    n = len(live.read_ledger())
    assert live.forecast_now("sweden") == 0                    # the same origin again: nothing new
    toy.last["sweden"] = "2026-10"                             # the source steps back a month
    with pytest.raises(RuntimeError, match="2026-10.*2026-11"):
        live.forecast_now("sweden")
    assert len(live.read_ledger()) == n
    toy.last["sweden"] = "2026-12"
    assert live.forecast_now("sweden") > 0


def test_an_empty_forecast_gets_no_score(toy):
    toy.outcomes[("sweden", "2026-11", "unemployment", 1)] = 0.1
    live.append([row("AR", "2026-12-01T00:00:00Z", country="sweden"), row("BVAR", "2026-12-01T00:00:00Z", forecast="", country="sweden")])
    assert live.score() == 1
    assert pd.read_csv(live.SCORES).model.tolist() == ["AR"]


def test_the_preregistered_horizons_are_the_ones_used_here():
    assert tuple(yaml.safe_load(R.PREREG.read_text())["horizons"]) == HORIZONS
