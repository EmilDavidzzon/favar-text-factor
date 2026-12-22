"""Speeches from the BIS website (src/text/bis_listing.py) and how they join the bulk corpus.

All pages here are made up in the shape of the BIS pages; no network and no real speech text.
"""

import datetime as dt
import gzip
import io
import zipfile

import pandas as pd
import pytest

from src.fetch import cache
from src.text import bis, bis_listing as L

TODAY = dt.date(2026, 12, 19)
FILLER = ("The economy has grown at a steady pace this year and the labour market remains tight. "
          "We will continue to monitor the data closely and act as needed to keep inflation near target. ") * 4


def card(slug, date, title, desc, authors=("Ann Author",)):
    links = "".join(f'<a class="fs-sm card-author__link" href="/author/x">{a}</a>' for a in authors)
    return f'''<div class="col-12 "><div class="card-wrapper">
      <a href="/speeches/{slug}" class="card-link"><div class="card"><div class="card-body">
      <div class="card-header"><span class="badge">Speech</span>
      <span class="card-date fs-sm">{date}</span></div>
      <h5 class="card-heading">{title}</h5>
      <div class="card-description">{desc}</div>
      <div class="card-author"><span class="fs-sm">Author:</span>
      {links}                  </div>
      </div></div></a></div></div>'''


def listing_html(cards, total, first=1):
    last = first + len(cards) - 1
    return f'''<html><body><nav>Menu <a href="/speeches">Speeches</a></nav>
    <h6>Displaying {first}-{last} of {total}</h6><div class="row g-10">{"".join(cards)}</div>
    <a href="?page=1">2</a></body></html>'''


def speech_html(slug, title, desc, paras, pdf=True, author="Ann Author"):
    body = "".join(f"<p>{p}</p>" for p in paras)
    pdf_link = f'<a class="btn" href="https://www.bis.org/speeches/{slug}.pdf" title="PDF (3 Pages)">PDF</a>' if pdf else ""
    return f'''<html><head>
    <meta name="description" content="{desc}" />
    <meta name="citation_title" content="{title}" />
    <meta name="citation_author" content="{author}" />
    <meta name="citation_publication_date" content="2026-12-10" />
    </head><body>
    <nav><ul><li>Financial stability</li><li>Inflation rises</li></ul></nav>
    <span class="fs-4">{desc}</span><hr class="my-8">
    <div class="text__component">
      <script>var x = "not text";</script>
      {body}
      <div class="inner"><p>Inner paragraph.</p></div>
    </div>
    <div class="alert alert-success mt-8">The views expressed in this speech are those of the speaker.</div>
    <a href="/2026-12/slides.pdf">Slides</a> {pdf_link}
    </body></html>'''


def make_pdf(lines):
    """A one-page PDF with one line of Helvetica text per entry."""
    content = "BT /F1 12 Tf 72 720 Td 14 TL " + " ".join(f"({x}) Tj T*" for x in lines) + " ET"
    objs = ["<< /Type /Catalog /Pages 2 0 R >>", "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
            f"<< /Length {len(content)} >>\nstream\n{content}\nendstream", "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    out, offs = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offs.append(len(out))
        out += f"{i} 0 obj\n{o}\nendobj\n".encode()
    x = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode() + b"".join(f"{o:010d} 00000 n \n".encode() for o in offs)
    return out + f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{x}\n%%EOF\n".encode()


@pytest.fixture
def no_network(monkeypatch):
    """Any request fails the test; a test that needs downloads replaces L._get itself."""
    def refuse(*a, **k):
        raise AssertionError("network access in a test")
    monkeypatch.setattr(L.requests, "get", refuse)
    monkeypatch.setattr(L, "DELAY", 0)


def put_listing(raw, start, pages):
    for i, page in enumerate(pages):
        d = raw / L.LISTING_SOURCE / TODAY.isoformat()
        d.mkdir(parents=True, exist_ok=True)
        (d / f"listing-from-{start.isoformat()}-p{i:03d}.html").write_text(page, encoding="utf-8")


# ----------------------------------------------------------------------------------------- parsing
def test_parse_listing_cards_and_total():
    page = listing_html([card("20261210-a-talk", "10 Dec 2026", "Rates &amp; prices", "Speech by Mr A, Governor of the Sveriges Riksbank, Stockholm, 1 December 2026."),
                         card("20261209-b-talk", "9 Dec 2026", "B", "Remarks by Ms B, of the European Central Bank, 8 December 2026.", ("B One", "B Two"))], 25)
    cards, total = L.parse_listing(page)
    assert total == 25 and len(cards) == 2
    assert cards[0]["url"] == "https://www.bis.org/speeches/20261210-a-talk"
    assert cards[0]["pub_date"] == pd.Timestamp("2026-12-10")
    assert cards[0]["title"] == "Rates & prices"
    assert cards[0]["author"] == "Ann Author" and cards[1]["author"] == "B One, B Two"
    assert bis.institution(cards[0]["description"], cards[0]["author"]) == "riksbank"


def test_parse_speech_takes_the_body_only():
    slug = "20261210-a-talk"
    page = speech_html(slug, "It&#039;s about rates", "Speech by Mr A, Governor of the Sveriges Riksbank, Stockholm, 1 December 2026.",
                       ["First \u2018quoted\u2019 paragraph \u2013 with&nbsp;a dash.", "Second paragraph."])
    r = L.parse_speech(page, "https://www.bis.org/speeches/" + slug)
    assert r["title"] == "It's about rates" and r["author"] == "Ann Author"
    assert r["date"] == "2026-12-01"
    assert r["text"].split("\n\n") == ["## Ann Author: It's about rates", r["description"], "* * *",
                                       "First 'quoted' paragraph - with a dash.", "Second paragraph.", "Inner paragraph."]
    assert "Financial stability" not in r["text"] and "not text" not in r["text"] and "views expressed" not in r["text"]
    assert r["pdf"] == f"https://www.bis.org/speeches/{slug}.pdf"      # its own PDF, not the slides
    assert L.parse_speech(speech_html(slug, "T", "D", ["x"], pdf=False), "https://www.bis.org/speeches/" + slug)["pdf"] is None


def test_description_date_is_the_last_date():
    assert L.description_date("Speech at the 2025 conference (5 May 2025), Paris, 18 September 2026.") == "2026-09-18"
    assert L.description_date("Speech by Mr A, Governor, Stockholm.") == ""
    # the bulk rule then dates the speech; a description date after publication falls back to the publication date
    row = {"url": "https://www.bis.org/speeches/20261210-a-talk", "date": L.description_date("..., 1 December 2026.")}
    assert bis.speech_date(row) == (pd.Timestamp("2026-12-01"), "date field")
    late = {"url": "https://www.bis.org/speeches/20261210-a-talk", "date": "2026-12-20"}
    assert bis.speech_date(late)[0] == pd.Timestamp("2026-12-10")


def test_pdf_text_joins_hyphenated_line_breaks():
    t = L.pdf_text(make_pdf(["Higher infla-", "tion is a concern.", "Long-run growth."]))
    assert "inflation is a concern." in t and "Long-run growth." in t


# ------------------------------------------------------------------------------- listing and cache
def test_listing_pages_until_total_and_drops_repeats(tmp_path, no_network):
    start = dt.date(2026, 9, 23)
    p0 = listing_html([card(f"20261210-s{i}", "10 Dec 2026", f"S{i}", "d") for i in range(10)], 13)
    # a speech published while paging pushes s9 onto the next page; one card is older than start
    p1 = listing_html([card("20261210-s9", "10 Dec 2026", "S9", "d"), card("20261001-s10", "1 Oct 2026", "S10", "d"),
                       card("20260901-old", "1 Sep 2026", "Old", "d")], 13, first=11)
    # only 12 distinct speeches came back for a total of 13, so it reads on until a page is empty
    put_listing(tmp_path, start, [p0, p1, listing_html([], 13, first=14)])
    cards = L.listing(start, TODAY, tmp_path)
    assert [c["url"].rsplit("/", 1)[-1] for c in cards] == [f"20261210-s{i}" for i in range(10)] + ["20261001-s10"]


def test_listing_follows_a_total_that_grows_while_paging(tmp_path, no_network):
    start = dt.date(2026, 9, 23)
    # page 0 says 11; a new speech is published before page 1 is read, so s9 moves to page 1 and s10 to page 2
    p0 = listing_html([card(f"20261210-s{i}", "10 Dec 2026", f"S{i}", "d") for i in range(10)], 11)
    p1 = listing_html([card(f"20261210-s{i}", "10 Dec 2026", f"S{i}", "d") for i in range(9, 19)][:2], 12, first=11)
    p2 = listing_html([card("20261210-s11", "10 Dec 2026", "S11", "d")], 12, first=12)
    put_listing(tmp_path, start, [p0, p1, p2])
    cards = L.listing(start, TODAY, tmp_path)
    assert [c["url"].rsplit("/", 1)[-1] for c in cards] == [f"20261210-s{i}" for i in range(12)]


def test_listing_raises_when_the_layout_changes(tmp_path, no_network):
    start = dt.date(2026, 9, 23)
    put_listing(tmp_path, start, ["<html><body>A new design</body></html>"])
    with pytest.raises(RuntimeError, match="layout"):
        L.listing(start, TODAY, tmp_path)


def test_speech_page_and_pdf_are_downloaded_once(tmp_path, monkeypatch, no_network):
    url = "https://www.bis.org/speeches/20261210-a-talk"
    pdf = make_pdf(["A line."])
    calls = []

    def fake_get(u, params=None):
        calls.append(u)
        return pdf if u.endswith(".pdf") else b"<html>page</html>"
    monkeypatch.setattr(L, "_get", fake_get)
    assert L.speech_page(url, TODAY, tmp_path) == "<html>page</html>"
    assert L.speech_pdf(url + ".pdf", TODAY, tmp_path) == pdf
    # a later day reuses the copies
    assert L.speech_page(url, TODAY + dt.timedelta(days=3), tmp_path) == "<html>page</html>"
    assert L.speech_pdf(url + ".pdf", TODAY + dt.timedelta(days=3), tmp_path) == pdf
    assert calls == [url, url + ".pdf"]
    saved = tmp_path / "bis" / TODAY.isoformat() / "page-20261210-a-talk.html.gz"
    assert gzip.decompress(saved.read_bytes()) == b"<html>page</html>"
    m = cache.read_manifest(tmp_path)
    assert [r["kind"] for r in m] == ["speech page (gzip)", "speech pdf"] and m[0]["url"] == url


def test_speech_pdf_refuses_a_page_that_is_not_a_pdf(tmp_path, monkeypatch):
    monkeypatch.setattr(L, "_get", lambda u, params=None: b"<html>error</html>")
    with pytest.raises(RuntimeError, match="not a PDF"):
        L.speech_pdf("https://www.bis.org/speeches/20261210-a-talk.pdf", TODAY, tmp_path)
    assert not (tmp_path / "bis").exists() or not any((tmp_path / "bis").rglob("pdf-*"))


# ---------------------------------------------------------------------------------- load_new
def site(tmp_path, monkeypatch, pdf_lines=None, broken=()):
    """Listing with five speeches; pages and PDFs served by a fake _get."""
    start = dt.date(2026, 9, 23)
    rb = "Speech by Mr A, Governor of the Sveriges Riksbank, Stockholm, 1 December 2026."
    specs = [("20261210-riks", "10 Dec 2026", rb, True),
             ("20261209-ecb", "9 Dec 2026", "Speech by Ms B, Member of the Executive Board of the European Central Bank, Frankfurt, 2 December 2026.", False),
             ("20261208-boe", "8 Dec 2026", "Speech by Mr C, Governor of the Bank of England, London, 3 December 2026.", True),
             ("20260929-inbulk", "29 Sep 2026", "Remarks by Ms D, Member of the Board of Governors of the Federal Reserve System, 25 September 2026.", True),
             ("20261207-fed", "7 Dec 2026", "Remarks by Ms D, Member of the Board of Governors of the Federal Reserve System, 4 December 2026.", True)]
    put_listing(tmp_path, start, [listing_html([card(s, d, s, desc) for s, d, desc, _ in specs], len(specs))])
    pages = {s: speech_html(s, s, desc, ["Page paragraph. " + FILLER], pdf=p) for s, _, desc, p in specs}
    pdf = make_pdf(pdf_lines or ["## PDF text", FILLER[:90], FILLER[90:180], "Inflation is high and rising."] * 8)

    def fake_get(u, params=None):
        slug = u.rsplit("/", 1)[-1]
        if slug in broken:
            raise L.requests.ConnectionError("down")
        return pdf if u.endswith(".pdf") else pages[slug].encode()
    monkeypatch.setattr(L, "_get", fake_get)
    bulk = pd.DataFrame({"url": ["https://www.bis.org/speeches/20260930-last-in-bulk", "https://www.bis.org/speeches/20260929-inbulk",
                                 "https://www.bis.org/review/r260801a.htm"], "title": "In bulk", "file_year": 2026})
    return bulk


def test_load_new_adds_only_kept_institutions_missing_from_the_bulk(tmp_path, monkeypatch, no_network):
    bulk = site(tmp_path, monkeypatch)
    new = L.load_new(bulk, TODAY, raw_root=tmp_path)
    assert list(new.columns) == ["url", "title", "description", "date", "text", "author", "pdf", "institution"]
    assert new.institution.tolist() == ["riksbank", "ecb", "fed"]
    assert [u.rsplit("/", 1)[-1] for u in new.url] == ["20261210-riks", "20261209-ecb", "20261207-fed"]
    t = new.set_index(new.url.str.rsplit("/", n=1).str[-1])
    assert t.loc["20261210-riks", "text"].startswith("## PDF text") and t.loc["20261210-riks", "date"] == "2026-12-01"
    assert t.loc["20261209-ecb", "text"].startswith("## Ann Author: 20261209-ecb") and pd.isna(t.loc["20261209-ecb", "pdf"])


def test_load_new_uses_the_page_when_the_pdf_has_no_text(tmp_path, monkeypatch, no_network):
    bulk = site(tmp_path, monkeypatch, pdf_lines=[" "])
    new = L.load_new(bulk, TODAY, raw_root=tmp_path)
    assert new.text.str.startswith("## Ann Author").all()


def test_load_new_uses_the_page_when_the_pdf_is_damaged(tmp_path, monkeypatch, no_network, capsys):
    bulk = site(tmp_path, monkeypatch)
    real = L._get
    monkeypatch.setattr(L, "_get", lambda u, params=None: b"%PDF-1.4 broken" if u.endswith(".pdf") else real(u, params))
    new = L.load_new(bulk, TODAY, raw_root=tmp_path)
    assert len(new) == 3 and new.text.str.startswith("## Ann Author").all()
    assert "cannot be read" in capsys.readouterr().out


def test_load_new_skips_a_speech_it_cannot_download(tmp_path, monkeypatch, no_network, capsys):
    bulk = site(tmp_path, monkeypatch, broken=("20261209-ecb",))
    new = L.load_new(bulk, TODAY, raw_root=tmp_path)
    assert [u.rsplit("/", 1)[-1] for u in new.url] == ["20261210-riks", "20261207-fed"]
    assert "skipped for now" in capsys.readouterr().out


def test_the_website_is_read_from_the_newest_publication_in_the_bulk_files():
    bulk = pd.DataFrame({"url": ["https://www.bis.org/review/r260813a.htm", "https://www.bis.org/speeches/20260930-x", "odd"], "file_year": 2026})
    assert L.periods(bulk) == [(dt.date(2026, 9, 23), None)]
    with pytest.raises(ValueError, match="no publication date"):
        L.periods(pd.DataFrame({"url": ["odd"], "file_year": 2026}))


# ------------------------------------------------------------------------- joining the bulk corpus
def bulk_zip(raw, year, rows):
    d = raw / "bis" / TODAY.isoformat()
    d.mkdir(parents=True, exist_ok=True)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr(f"speeches_{year}.csv", pd.DataFrame(rows).to_csv(index=False))
    (d / f"speeches-{year}.zip").write_bytes(buf.getvalue())


def test_load_corpus_with_listing_keeps_the_bulk_version(tmp_path, monkeypatch):
    fed = "Remarks by Ms D, Member of the Board of Governors of the Federal Reserve System, Washington DC, {}."
    bulk_zip(tmp_path, 2026, [
        {"url": "https://www.bis.org/speeches/20260930-a", "title": "A", "description": fed.format("25 September 2026"),
         "date": "2026-09-25 00:00:00", "text": "## A\n\n" + FILLER, "author": "D"},
        {"url": "https://www.bis.org/speeches/20260929-b", "title": "B", "description": "Speech by Mr C, Governor of the Bank of England, 20 September 2026.",
         "date": "2026-09-20 00:00:00", "text": FILLER, "author": "C"}])
    listing_rows = pd.DataFrame([
        # the same URL as a bulk speech: the bulk row stays
        {"url": "https://www.bis.org/speeches/20260930-a", "title": "A", "description": fed.format("25 September 2026"),
         "date": "2026-09-25", "text": "## other extraction\n\n" + FILLER, "author": "D", "pdf": None},
        # the same text as a bulk speech, published again later: counts once, at the first publication
        {"url": "https://www.bis.org/speeches/20261002-a-again", "title": "A", "description": fed.format("1 October 2026"),
         "date": "2026-10-01", "text": "## A\n\n" + FILLER, "author": "D", "pdf": None},
        {"url": "https://www.bis.org/speeches/20261210-c", "title": "C", "description": fed.format("1 December 2026"),
         "date": "2026-12-01", "text": "## C\n\n" + FILLER + " New.", "author": "D", "pdf": "x.pdf"}])
    seen = {}

    def fake_load_new(bulk, today, keep, raw_root):
        seen["urls"] = set(bulk.url)
        return listing_rows
    from src.text import bis_listing
    monkeypatch.setattr(bis_listing, "load_new", fake_load_new)
    c = bis.load_corpus(years=[2026], today=TODAY, listing=True, raw_root=tmp_path)
    assert seen["urls"] == {"https://www.bis.org/speeches/20260930-a", "https://www.bis.org/speeches/20260929-b"}  # every bulk URL, any institution
    assert c.speech_id.tolist() == ["20260930-a", "20261210-c"]
    assert c.source.tolist() == ["bulk", "listing"]
    assert c.text.iloc[0].startswith("## A")
    r = c.iloc[1]
    assert r.speech_date == pd.Timestamp("2026-12-01") and r.date_source == "date in the description"
    assert r.file_year == 2026 and r.institution == "fed" and bool(r.english)
    assert "pdf" not in c.columns

    only_bulk = bis.load_corpus(years=[2026], today=TODAY, raw_root=tmp_path)
    assert only_bulk.speech_id.tolist() == ["20260930-a"] and set(only_bulk.source) == {"bulk"}


# ------------------------------------------------------------------------------------- FinBERT cache
class FakeModel:
    def __init__(self):
        self.n = 0

    def tone(self, sents):
        self.n += 1
        return 0.5, len(sents)


def test_finbert_listing_cache_is_separate_and_pruned(tmp_path, monkeypatch):
    from src.text import run_text
    monkeypatch.setattr(run_text, "FB", tmp_path)
    pd.DataFrame({"speech_id": ["old-listing", "now-in-bulk"], "tone": [0.1, 0.2], "n_sent": [3, 3]}).to_csv(tmp_path / "listing.csv", index=False)
    pd.DataFrame({"speech_id": ["b1"], "tone": [0.9], "n_sent": [4]}).to_csv(tmp_path / "2026.csv", index=False)
    c = pd.DataFrame({"speech_id": ["b1", "now-in-bulk", "l1", "old-listing"], "source": ["bulk", "bulk", "listing", "listing"],
                      "file_year": 2026, "english": True, "text": FILLER})
    m = FakeModel()
    run_text.finbert_year(c, 2026, m)           # scores the bulk speech that was on the website before
    run_text.finbert_year(c, "listing", m)      # drops it from listing.csv, scores the new one
    assert m.n == 2
    assert sorted(pd.read_csv(tmp_path / "2026.csv").speech_id) == ["b1", "now-in-bulk"]
    assert sorted(pd.read_csv(tmp_path / "listing.csv").speech_id) == ["l1", "old-listing"]
    fb = run_text.finbert_scores()
    meta = c[["speech_id", "source"]].merge(fb, on=["speech_id", "source"], how="left").set_index("speech_id")
    assert meta.loc["now-in-bulk", "tone"] == 0.5 and meta.loc["old-listing", "tone"] == 0.1 and meta.loc["b1", "tone"] == 0.9


# ------------------------------------------------------------------------------------------ dashboard
def test_dashboard_note_says_how_speeches_were_collected():
    from src.report import site_data
    s = pd.DataFrame({"url": ["https://www.bis.org/review/r260813a.htm", "https://www.bis.org/speeches/20260930-x",
                              "https://www.bis.org/speeches/20261210-y"], "source": ["bulk", "bulk", "listing"]})
    col = site_data.collection(s)
    assert col == {"bulk_newest_publication": "2026-09-30", "from_website": 1}
    note = site_data.text_note(col)
    assert "2026-09-30" in note and "the 1 speech not in them yet" in note and "BIS website" in note
    # scores written before the website was added have no source column
    old = site_data.collection(s.drop(columns="source"))
    assert old["from_website"] == 0 and "website" not in site_data.text_note(old)
