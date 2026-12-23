"""The turn of the year in the speech update and the ledger (audit finding G1).

On 1 January the BIS has no file for the new year yet; the first one can come weeks later. A made-up BIS server
stands in for the yearly files and the website: no network and no real speech text.
"""

import datetime as dt
import io
import zipfile

import numpy as np
import pandas as pd
import pytest

from src.eval import live
from src.text import bis, bis_listing as L
from tests.test_bis_listing import FILLER, card, listing_html, speech_html

SPEAKER = {"fed": "Remarks by Ms D, Member of the Board of Governors of the Federal Reserve System",
           "ecb": "Speech by Ms B, Member of the Executive Board of the European Central Bank",
           "riks": "Speech by Mr A, Governor of the Sveriges Riksbank",
           "boe": "Speech by Mr C, Governor of the Bank of England"}
# every speech is on the website; the slug starts with the day of publication. given = day of the speech
SITE = {"20260929-fed-a": "2026-09-25", "20261130-ecb-b": "2026-11-27", "20261215-boe-x": "2026-12-14", "20261229-riks-c": "2026-12-18",
        "20270104-fed-d": "2027-01-04", "20270120-ecb-g": "2026-12-15", "20270201-ecb-e": "2027-01-29", "20270209-riks-f": "2027-02-08"}
WEBSITE_ONLY_2026 = ["20261130-ecb-b", "20261229-riks-c"]


def published(slug):
    return dt.datetime.strptime(slug[:8], "%Y%m%d").date()


def description(slug):
    given = dt.date.fromisoformat(SITE[slug])
    return f"{SPEAKER[slug.split('-')[1]]}, {given.day} {given:%B %Y}."


class Reply:
    def __init__(self, status, content=b"", url=""):
        self.status_code, self.content, self.url = status, content, url


class Bis:
    """The yearly files (year: slugs, or an HTTP status) and the website as it looks on one day."""

    def __init__(self, files, today):
        self.files, self.today, self.listing_requests = files, today, []

    def get(self, url, params=None, **kwargs):
        if url.startswith(bis.BASE):
            f = self.files.get(int(url[-8:-4]), 404)
            return Reply(f, url=url) if isinstance(f, int) else Reply(200, self.zip(f), url)
        if url == L.LISTING:
            start, end = params["start_date"], params.get("end_date") or self.today.isoformat()
            if not params["page"]:
                self.listing_requests.append((start, params.get("end_date")))
            on = [s for s in sorted(SITE, reverse=True) if start <= published(s).isoformat() <= min(end, self.today.isoformat())]
            page = on[10 * params["page"]:10 * params["page"] + 10]
            return Reply(200, listing_html([card(s, f"{published(s):%d %b %Y}", s, description(s)) for s in page], len(on)).encode(), url)
        slug = url.rsplit("/", 1)[-1]
        return Reply(200, speech_html(slug, slug, description(slug), [slug + ". " + FILLER], pdf=False).encode(), url)

    @staticmethod
    def zip(slugs):
        rows = [{"url": f"https://www.bis.org/speeches/{s}", "title": s, "description": description(s), "date": f"{SITE[s]} 00:00:00",
                 "text": f"{s}. {FILLER}", "author": "Ann Author"} for s in slugs if not s.startswith("old:")]
        for s in (s[4:] for s in slugs if s.startswith("old:")):   # as in the 2026 file up to August
            day = published(s) - dt.timedelta(days=1)
            rows.append({"url": f"https://www.bis.org/review/r{day:%y%m%d}a.htm", "title": f"Ann Author: {s}", "description": description(s),
                         "date": f"{SITE[s]} 00:00:00", "text": f"The file's own version of {s}. {FILLER}", "author": "Ann Author"})
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("speeches.csv", pd.DataFrame(rows).to_csv(index=False))
        return buf.getvalue()


@pytest.fixture
def corpus(tmp_path, monkeypatch):
    monkeypatch.setattr(bis.time, "sleep", lambda s: None)

    def run(files, today, years=(2026, 2027)):
        server = Bis(files, today)
        monkeypatch.setattr(bis.requests, "get", server.get)
        c = bis.load_corpus(years=years, today=today, listing=True, raw_root=tmp_path)
        return c.set_index("speech_id"), server
    return run


# ------------------------------------------------------------------------------------ no file for the new year yet
def test_on_1_january_the_update_goes_on_without_a_file_for_the_new_year(corpus):
    c, _ = corpus({2026: ["20260929-fed-a"]}, dt.date(2027, 1, 1))
    assert sorted(c.index) == ["20260929-fed-a", *WEBSITE_ONLY_2026]


def test_a_speech_of_4_january_is_found_before_the_new_file_exists(corpus):
    c, _ = corpus({2026: ["20260929-fed-a"]}, dt.date(2027, 1, 5))
    assert sorted(c.index) == ["20260929-fed-a", *WEBSITE_ONLY_2026, "20270104-fed-d"]
    assert c.loc["20270104-fed-d", ["source", "file_year", "institution"]].tolist() == ["listing", 2027, "fed"]


def test_an_old_years_speech_published_in_january_does_not_hide_the_new_years_speeches(corpus):
    """A yearly file holds the speeches given in its year, so late ones are published in the next: g was given in December."""
    files = {2026: ["20260929-fed-a", "20261130-ecb-b", "20261229-riks-c", "20270120-ecb-g"]}
    c, _ = corpus(files, dt.date(2027, 1, 25))
    assert c.loc["20270104-fed-d", "source"] == "listing"
    assert len(c) == 5 and (c.source == "bulk").sum() == 4


# ------------------------------------------------------------------------------------- the day the new file appears
def test_no_speech_is_lost_or_counted_twice_when_the_new_file_appears(corpus):
    """The 2026 file still ends in September. What it lacks comes from the website: October to December and g, given in
    December and published on 20 January, which the 2027 file will never have."""
    today = dt.date(2027, 2, 10)
    before, _ = corpus({2026: ["20260929-fed-a"]}, today - dt.timedelta(days=1))
    after, server = corpus({2026: ["20260929-fed-a"], 2027: ["20270104-fed-d", "20270201-ecb-e"]}, today)
    want = sorted(s for s in SITE if "boe" not in s)
    assert sorted(before.index) == want and sorted(after.index) == want
    assert sorted(after.index[after.source == "bulk"]) == ["20260929-fed-a", "20270104-fed-d", "20270201-ecb-e"]
    assert server.listing_requests == [("2026-09-22", None)]


@pytest.mark.parametrize("new_file, read", [
    (["20270104-fed-d", "20270201-ecb-e"], [("2026-12-22", "2027-01-11"), ("2027-01-25", None)]),
    (["20270201-ecb-e"], [("2026-12-22", None)])])
def test_a_refreshed_old_file_leaves_the_turn_of_the_year_and_the_newest_days_to_read(corpus, new_file, read):
    """In the second case the new file starts late, as the one for 2026 did (17 February): d is from before its start."""
    files = {2026: ["20260929-fed-a", *WEBSITE_ONLY_2026, "20270120-ecb-g"], 2027: new_file}
    c, server = corpus(files, dt.date(2027, 2, 10))
    assert sorted(c.index) == sorted(s for s in SITE if "boe" not in s)
    assert (c.source == "listing").sum() == len(c) - 4 - len(new_file)
    assert server.listing_requests == read


def test_a_speech_that_a_file_has_under_an_old_address_is_not_read_again(corpus):
    """The 2026 file gives speeches the addresses that the BIS used before (review/r260217a.htm), the website the new ones
    (speeches/20260217-...). Text and publication day can differ a little between the two."""
    files = {2026: ["20260929-fed-a", *WEBSITE_ONLY_2026, "20270120-ecb-g"], 2027: ["20270104-fed-d", "old:20270201-ecb-e"]}
    c, _ = corpus(files, dt.date(2027, 2, 10))
    assert "20270201-ecb-e" not in c.index and c.loc["r270131a", "source"] == "bulk"
    assert (c.institution == "ecb").sum() == 3


def test_an_old_address_counts_only_for_the_same_speaker_and_the_same_days():
    """On 4 and 5 February 2026 two members of the Fed's board gave speeches with one title."""
    bulk = pd.DataFrame({"url": ["https://www.bis.org/review/r260204a.htm"], "title": ["Ann Author: The outlook, in brief"]})
    def one(slug, author, title="The outlook - in brief"):
        return {"url": f"https://www.bis.org/speeches/{slug}", "author": author, "title": title}
    cards = [one("20260205-same", "Ann Author"), one("20260205-other-speaker", "Bob Author"),
             one("20260505-same-title-later", "Ann Author"), one("20260205-other-title", "Ann Author", "Another outlook")]
    assert L.under_old_address(cards, bulk) == {cards[0]["url"]}


def test_the_turn_of_2025_to_2026_is_left_as_it_was(corpus):
    """Its hole (publications of 3 to 17 February 2026) is known and left open: filling it changes scores (bis_listing.FIRST_TURN)."""
    SITE.update({"20251230-fed-old": "2025-12-20", "20260205-fed-hole": "2026-01-30"})
    try:
        files = {2025: ["20251230-fed-old"], 2026: ["20260929-fed-a"]}
        c, server = corpus(files, dt.date(2026, 12, 22), years=(2025, 2026))
    finally:
        del SITE["20251230-fed-old"], SITE["20260205-fed-hole"]
    assert "20260205-fed-hole" not in c.index
    assert server.listing_requests == [("2026-09-22", None)]


# ------------------------------------------------------------------------------------------- what is still an error
@pytest.mark.parametrize("files, message", [
    ({2026: ["20260929-fed-a"], 2027: 500}, "2027.zip: HTTP 500"),
    ({2026: 404, 2027: ["20270104-fed-d"]}, "2026.zip: HTTP 404"),
    ({2026: 404}, "2026.zip: HTTP 404")])
def test_any_other_failure_still_stops_the_update(corpus, files, message):
    with pytest.raises(RuntimeError, match=message):
        corpus(files, dt.date(2027, 1, 5))


def test_a_new_file_that_was_there_and_is_gone_stops_the_update(corpus):
    corpus({2026: ["20260929-fed-a"], 2027: ["20270104-fed-d"]}, dt.date(2027, 2, 9))
    with pytest.raises(RuntimeError, match="2027.zip: HTTP 404"):
        corpus({2026: ["20260929-fed-a"]}, dt.date(2027, 2, 10))


# --------------------------------------------------------------------------------- the ledger never stores a hole
@pytest.fixture
def ledger(tmp_path, monkeypatch):
    """The ledger step in an empty folder, with one target and forecasts that the test sets."""
    fc = {c: {m: 1.0 for m in live.MODELS[c]} for c in live.MODELS}

    class Data:
        targets, country = {"inflation": "x"}, None

        def __init__(self, prereg):
            self.now = self.country

        def at(self, origin):
            return {"date": pd.Timestamp("2026-12-01"), "country": self.country}

        def truth(self, *a):
            return np.nan
    for c, name in (("sweden", "SwedenData"), ("us", "UsData")):
        monkeypatch.setattr(live.R, name, type(name, (Data,), {"country": c}))
    monkeypatch.setattr(live.R, "select_hp", lambda d, tg, h: {})
    monkeypatch.setattr(live.R, "forecasts", lambda d, tg, h, hp, models: {m: fc[d["country"]][m] for m in models})
    monkeypatch.setattr(live.fred_api, "first_releases", lambda series, start: {})      # no outcome is out
    monkeypatch.setattr(live, "latest_origin", lambda country, D: "2027-01")
    monkeypatch.setattr(live, "input_hash", lambda country, origin: "0" * 64)
    monkeypatch.setattr(live, "check_us_series", lambda D, origin: None)
    for name in ("LIVE", "FCST", "HASH", "SCORES", "RELEASES"):
        monkeypatch.setattr(live, name, tmp_path / getattr(live, name).name if name != "LIVE" else tmp_path)
    return fc


@pytest.mark.parametrize("missing", [np.nan, None])
def test_a_missing_speech_forecast_stops_the_step_and_nothing_is_written(ledger, missing):
    ledger["sweden"]["FAVAR_TEXT"] = missing
    with pytest.raises(RuntimeError, match="FAVAR_TEXT"):
        live.forecast_now("sweden")
    assert live.read_ledger().empty and not live.HASH.exists()
    ledger["sweden"]["FAVAR_TEXT"] = 2.5          # the scores have arrived: the next run writes the whole origin
    assert live.forecast_now("sweden") == len(live.MODELS["sweden"]) * 4
    led = live.read_ledger()
    assert (led.forecast != "").all() and set(led[led.model == "FAVAR_TEXT"].forecast) == {"2.5"}


def test_the_other_country_and_the_scores_do_not_wait_for_the_speeches(ledger, monkeypatch):
    ledger["sweden"]["FAVAR_TEXT"] = np.nan
    scored = []
    monkeypatch.setattr(live, "score", lambda: scored.append(1) or 0)
    with pytest.raises(RuntimeError, match="sweden"):
        live.main()
    assert set(live.read_ledger().country) == {"us"} and scored
