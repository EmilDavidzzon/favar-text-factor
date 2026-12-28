"""Changes and hiccups at the sources (audit findings G4, G5 and G6): they are tried again, or they stop the step
with a message that says what is missing; a monthly update is published whole or not at all."""
import datetime as dt
import json

import numpy as np
import pandas as pd
import pytest
import requests

from src.automation import daily
from src.fetch import ecb, eurostat, fred_api, fred_md, riksbank, riksbank_events, scb, wu_xia
from src.models import run_us_bbe
from src.panel import us_panel
from src.text import bis, bis_listing, run_text

DAY = dt.date(2027, 1, 20)


# ------------------------------------------------------------------------------ G5: a hiccup is tried again
class Answer:
    def __init__(self, status=200, content=b"x"):
        self.status_code, self.content, self.text, self.url = status, content, content.decode(), "https://example.org/x"
        self.ok = status < 400

    def json(self):
        return {}

    def raise_for_status(self):
        if not self.ok:
            raise requests.HTTPError(f"HTTP {self.status_code}", response=self)

    def iter_content(self, chunk_size):
        yield self.content

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def page(tmp_path):
    return fred_md._download(requests.Session(), fred_md.RemoteFile("monthly", "https://example.org/x.csv", "x.csv", "2027-01"), tmp_path)


FETCHERS = {
    "FRED-MD, a page": lambda tmp: fred_md._get(requests.Session(), "https://example.org"),
    "FRED-MD, a file": page,
    "FRED": lambda tmp: fred_api._get("series", {"series_id": "X"}),
    "Statistics Sweden": lambda tmp: scb._request(requests.Session(), "GET", "https://example.org"),
    "Riksbank": lambda tmp: riksbank._get(requests.Session(), "https://example.org"),
    "Riksbank events": lambda tmp: riksbank_events._workbook(DAY, tmp),
    "Eurostat": lambda tmp: eurostat._get("https://example.org", {}),
    "ECB": lambda tmp: ecb._get("https://example.org", {}),
    "Atlanta Fed": lambda tmp: wu_xia._get(),
    "BIS, a yearly file": lambda tmp: bis.year_file(2026, DAY, tmp),
    "BIS, a page": lambda tmp: bis_listing._get("https://example.org"),
}


@pytest.fixture
def server(monkeypatch):
    """A server that gives the answers in the list, one for each request; an answer can be an exception."""
    answers, asked = [], []

    def reply(*a, **k):
        asked.append(a)
        r = answers.pop(0) if len(answers) > 1 else answers[0]
        if isinstance(r, Exception):
            raise r
        return r
    monkeypatch.setattr(requests, "get", reply)
    monkeypatch.setattr(requests.Session, "request", reply)
    monkeypatch.setattr(requests.Session, "get", reply)
    monkeypatch.setenv("FRED_API_KEY", "k")
    return answers, asked


@pytest.mark.parametrize("hiccup", [requests.ReadTimeout("slow"), requests.ConnectionError("reset"), Answer(503)], ids=["timeout", "reset", "503"])
@pytest.mark.parametrize("source", FETCHERS)
def test_one_hiccup_is_tried_again(source, hiccup, server, tmp_path):
    answers, asked = server
    answers += [hiccup, Answer()]
    FETCHERS[source](tmp_path)
    assert len(asked) == 2


@pytest.mark.parametrize("source", FETCHERS)
def test_a_source_that_stays_down_raises(source, server, tmp_path):
    answers, asked = server
    answers += [requests.ReadTimeout("slow")]
    with pytest.raises((requests.ReadTimeout, fred_api.FredApiError)):
        FETCHERS[source](tmp_path)
    assert 2 <= len(asked) <= 5


@pytest.mark.parametrize("source", FETCHERS)
def test_a_missing_page_is_not_asked_for_again(source, server, tmp_path):
    answers, asked = server
    answers += [Answer(404)]
    with pytest.raises((requests.HTTPError, RuntimeError)):
        FETCHERS[source](tmp_path)
    assert len(asked) == 1


def test_statistics_sweden_is_asked_again_after_a_400(server, tmp_path):
    """SCB refused good requests with a 400 on 28 December 2026. Elsewhere a 400 stays final."""
    answers, asked = server
    answers += [Answer(400), Answer(400), Answer()]
    assert FETCHERS["Statistics Sweden"](tmp_path).ok and len(asked) == 3


def test_a_query_that_statistics_sweden_keeps_refusing_raises(server, tmp_path):
    answers, asked = server
    answers += [Answer(400, b"Bad Request")]
    with pytest.raises(scb.ScbError, match="400 Bad Request"):
        FETCHERS["Statistics Sweden"](tmp_path)
    assert len(asked) == 5


@pytest.mark.parametrize("source", [s for s in FETCHERS if s != "Statistics Sweden"])
def test_a_400_from_another_source_is_final(source, server, tmp_path):
    answers, asked = server
    answers += [Answer(400)]
    with pytest.raises((requests.HTTPError, RuntimeError)):
        FETCHERS[source](tmp_path)
    assert len(asked) == 1


def test_a_download_that_breaks_off_starts_again(server, tmp_path):
    class Broken(Answer):
        def iter_content(self, chunk_size):
            yield b"half of "
            raise requests.exceptions.ChunkedEncodingError("cut off")
    answers, asked = server
    answers += [Broken(), Answer(content=b"whole")]
    path, _, n = page(tmp_path)
    assert path.read_bytes() == b"whole" and n == 5 and len(asked) == 2


def test_each_source_is_a_step_of_its_own(monkeypatch, tmp_path):
    from src.fetch import euro_area, sweden
    done = []
    monkeypatch.setattr(fred_md, "main", lambda argv: done.append("us"))

    def down():
        raise requests.ReadTimeout("Statistics Sweden")
    monkeypatch.setattr(sweden, "main", down)
    monkeypatch.setattr(euro_area, "main", lambda: done.append("euro area"))
    for name in ("text", "ledger", "monthly", "report", "pdf"):
        monkeypatch.setattr(daily, name, lambda: None)
    monkeypatch.setattr(daily, "STATUS", tmp_path / "status.json")
    monkeypatch.setattr(daily, "LOG", tmp_path / "log.md")
    daily.main([])
    assert done == ["us", "euro area"]
    assert [k for k, v in json.loads(daily.STATUS.read_text())["steps"].items() if not v["ok"]] == ["fetch_sweden"]


# ------------------------------------------------------------------------------ G4: what is missing is named
def scores(ids, **more):
    n = len(ids)
    return pd.DataFrame({"speech_id": ids, "institution": ["ecb"] * n, "speech_date": pd.to_datetime(["2026-10-05"] * n),
                         "title": [f"Speech {i}" for i in ids], **more})


def test_a_speech_that_was_scored_and_is_gone_stops_the_step(tmp_path):
    f = tmp_path / "speech_scores.csv"
    scores(["a", "b", "c"]).to_csv(f, index=False)
    assert run_text.lost(scores(["a", "b", "c", "d"]), f) == []
    assert run_text.lost(scores(["a", "c", "d", "e"]), f) == ["b"]        # more speeches than before, and one is missing
    assert run_text.lost(scores(["a"]), tmp_path / "none.csv") == []


def test_a_speech_under_another_address_is_not_lost(tmp_path):
    f = tmp_path / "speech_scores.csv"
    old = scores(["20261005-money", "b"])
    old["title"] = ["Money in the digital age", "Speech b"]
    old.to_csv(f, index=False)
    new = scores(["r261006a", "b"])
    new["title"] = ["Philip R Lane: Money in the digital age", "Speech b"]
    new["speech_date"] = pd.to_datetime(["2026-10-06", "2026-10-05"])
    assert run_text.lost(new, f) == []
    new.loc[0, "institution"] = "fed"
    assert run_text.lost(new, f) == ["20261005-money"]


def test_the_scores_are_kept_when_speeches_are_lost(tmp_path, monkeypatch):
    f = tmp_path / "speech_scores.csv"
    scores(["a", "b"]).to_csv(f, index=False)
    before = f.read_bytes()
    monkeypatch.setattr(run_text, "OUT", tmp_path)
    monkeypatch.setattr(run_text, "FB", tmp_path / "finbert")
    monkeypatch.setattr(run_text, "corpus", lambda listing=True: scores(["a"], text=["x"], english=[True], file_year=[2026], source=["bulk"],
                                                                         url=["u"], date_source=["x"]))
    monkeypatch.setattr(run_text, "finbert_year", lambda *a: pytest.fail("scored although speeches are missing"))
    with pytest.raises(RuntimeError, match="b"):
        run_text.main([])
    assert f.read_bytes() == before and [p.name for p in tmp_path.iterdir()] == ["speech_scores.csv"]


def card(i, cls="card-description", href=None):
    return (f'<div class="card-wrapper"><a href="{href or f"/speeches/202701{i:02d}-s{i}"}"></a><span class="card-date">{i} January 2027</span>'
            f'<h3 class="card-heading">Title {i}</h3><p class="{cls}">Speech by Ms A B, Member of the Executive Board of the '
            f'European Central Bank, Frankfurt, {i} January 2027.</p><div class="card-author"><a>A B</a></div></div>')


def show(cards):
    return "Displaying 1 - 9 of " + str(len(cards)) + "".join(cards)


def test_a_new_page_layout_stops_the_listing(monkeypatch):
    """The audit renamed one class of the BIS page: the step reported success and dropped 57 speeches."""
    monkeypatch.setattr(bis_listing, "listing_page", lambda *a: show([card(i) for i in range(1, 10)]))
    assert len(bis_listing.listing(dt.date(2027, 1, 1), DAY)) == 9
    monkeypatch.setattr(bis_listing, "listing_page", lambda *a: show([card(i, "card-text") for i in range(1, 10)]))
    with pytest.raises(RuntimeError, match="9 of 9.*description"):
        bis_listing.listing(dt.date(2027, 1, 1), DAY)


def test_a_new_kind_of_address_stops_the_listing(monkeypatch):
    bulk = pd.DataFrame({"url": ["https://www.bis.org/speeches/20270102-x"], "title": ["x"], "file_year": [2027]})
    monkeypatch.setattr(bis_listing, "listing_page", lambda *a: show([card(i, href=f"/speeches/s{i}") for i in range(3, 6)]))
    with pytest.raises(RuntimeError, match="address"):
        bis_listing.load_new(bulk, DAY)


def test_a_renamed_us_column_is_named():
    idx = pd.date_range("2000-01", periods=60, freq="MS")
    data = pd.DataFrame(np.random.default_rng(0).normal(size=(60, 4)), index=idx, columns=["A", "B", "NEWNAME", "FEDFUNDS"])
    tc = pd.Series(1, index=data.columns)
    app = pd.DataFrame({"group": [1.0, 2.0, np.nan, 6.0]}, index=data.columns)
    cfg = {"samples": {"w": {"start": "2000-01", "end": "2004-12"}}, "policy": {"series": "FEDFUNDS", "in_panel": False},
           "panel": {"max_missing_share": 0.1, "outlier_n_iqr": 10, "em_factors": 1}, "speed": {"slow_groups": [1, 2]}}
    with pytest.raises(ValueError, match="NEWNAME"):
        us_panel.build_us_panel(data, tc, app, cfg, "w")


def test_a_us_series_that_the_last_run_had_must_still_be_there(tmp_path):
    f = tmp_path / "meta.json"
    f.write_text(json.dumps({"panels": {"bbe/x": {"slow_series": ["A"], "fast_series": ["B"], "dropped": ["C"]}}}))
    run_us_bbe.check_series(["A", "B", "C", "D"], f)
    run_us_bbe.check_series(["A"], tmp_path / "none.json")
    with pytest.raises(ValueError, match="B, C"):
        run_us_bbe.check_series(["A", "D"], f)


# ------------------------------------------------------------------------------ G6: whole or not at all
@pytest.fixture
def month(tmp_path, monkeypatch):
    """A repository with last month's results, and models that write new ones; the test says which one fails."""
    from src.models import run_lp, run_sweden_favar, run_text_favar
    from src.panel import run_sweden_panel
    results = tmp_path / "reports" / "results"
    results.mkdir(parents=True)
    for name in ("us", "sweden"):
        (results / f"{name}.csv").write_text("old")
    state = tmp_path / "live" / "state.json"
    state.parent.mkdir()
    state.write_text(json.dumps({"marks": {"m": 1}, "updated": "2026-12-19"}))
    failing = set()

    def model(name, *files):
        def run(argv=None):
            for f in files:
                (results / f).write_text("new")
            if name in failing:
                raise RuntimeError(f"{name} is down")
        return run
    monkeypatch.setattr(run_sweden_panel, "main", model("panel", "new_file.json"))
    monkeypatch.setattr(run_us_bbe, "main", model("us", "us.csv"))
    monkeypatch.setattr(run_sweden_favar, "main", model("sweden", "sweden.csv"))
    monkeypatch.setattr(run_lp, "main", model("lp"))
    monkeypatch.setattr(run_text_favar, "main", model("text"))
    monkeypatch.setattr(daily, "REPO", tmp_path)
    monkeypatch.setattr(daily, "STATE", state)
    monkeypatch.setattr(daily, "data_marks", lambda: {"m": 2})

    def content():
        return {p.relative_to(tmp_path).as_posix(): p.read_text() for p in tmp_path.rglob("*") if p.is_file()}
    return failing, content


@pytest.mark.parametrize("fails", ["panel", "us", "sweden", "lp", "text"])
def test_a_monthly_update_that_fails_leaves_everything_as_it_was(month, fails):
    failing, content = month
    before = content()
    failing.add(fails)
    with pytest.raises(RuntimeError, match=f"{fails} is down"):
        daily.monthly()
    assert content() == before


def test_a_monthly_update_that_works_is_kept_whole(month):
    _, content = month
    daily.monthly()
    now = content()
    state = json.loads(now.pop("live/state.json"))
    assert state["marks"] == {"m": 2} and set(now.values()) == {"new"} and "reports/results/new_file.json" in now


def test_a_report_step_that_fails_leaves_the_tables_and_the_page_data_as_they_were(tmp_path, monkeypatch):
    """Otherwise the next step would build a PDF from new and old tables."""
    from src.report import generate, site_data
    for f in ("report/generated/a.tex", "site/data/irf.json"):
        (tmp_path / f).parent.mkdir(parents=True)
        (tmp_path / f).write_text("old")

    def half():
        (tmp_path / "report/generated/a.tex").write_text("new")

    def down():
        (tmp_path / "site/data/irf.json").write_text("new")
        raise RuntimeError("down")
    monkeypatch.setattr(daily, "REPO", tmp_path)
    monkeypatch.setattr(generate, "main", half)
    monkeypatch.setattr(site_data, "main", down)
    with pytest.raises(RuntimeError):
        daily.report()
    assert (tmp_path / "report/generated/a.tex").read_text() == (tmp_path / "site/data/irf.json").read_text() == "old"
