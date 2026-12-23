"""BIS central bankers' speeches published after the newest speech in the bulk files.

The yearly bulk files (src/text/bis.py) are refreshed by the BIS in batches and can lag the website
by months: on 2026-12-19 the newest speech in speeches-2026.zip was published on 2026-09-30, while
the website listed Riksbank, ECB and Fed speeches published up to 10, 15 and 17 December. This
module fills the gap from the website and nothing else:

  listing  https://www.bis.org/speeches/central-bank?start_date=YYYY-MM-DD&page=N
           10 speeches per page, newest first, with URL, publication date, title, description
           and author. Read from OVERLAP_DAYS before the newest publication in the bulk files.
  speech   https://www.bis.org/speeches/<YYYYMMDD>-<slug>, read only for speeches whose speaker works
           for one of the kept institutions (the bulk rule, bis.affiliations) and whose URL is not in
           the bulk files.
  PDF      https://www.bis.org/speeches/<YYYYMMDD>-<slug>.pdf, when the speech page links it.

Each speech becomes a row with the bulk CSV's columns (url, title, description, date, text, author),
so the bulk rules apply unchanged: `date` is the last date in the description, which is how the
BIS fills the bulk `date` field (509 of 510 rows in speeches-2026.zip), and bis.speech_date then
checks it against the publication date in the URL.

Text, following what the bulk file holds for speeches in the new URL format: the text of the
speech's PDF when the page links one (many pages show only the first paragraphs), otherwise the
paragraphs on the page, after "## <author>: <title>", the description and "* * *". On the 26
Riksbank, ECB and Fed speeches that are in both speeches-2026.zip and on the website, this rule gives
the same hawkish and dovish counts as the bulk text for all 26 (token counts within 1% for the 20
with a PDF). For the 6 without a PDF the bulk text is the whole web page, including about 15,000
characters of site navigation, which this module leaves out.

Turn of the year: the BIS posts a year's first file some time into the year, perhaps before the old year's file
is complete. Until then the listing is read from the end of the old file. What it is read for afterwards is in
periods.

Politeness: one request at a time with DELAY seconds between requests, a user agent that names the
project, and nothing under the paths robots.txt disallows. Caching: listing pages are kept for the
day (data/raw/bis_listing/<date>/); speech pages (gzipped) and PDFs are kept for good
(data/raw/bis/<date>/, reused from any earlier date), so each is downloaded once. The daily workflow
caches data/raw/bis between runs. Every download is logged in data/raw/MANIFEST.csv. Speech text is
never committed.
"""

from __future__ import annotations

import datetime as dt
import gzip
import io
import re
import time
from html.parser import HTMLParser
from pathlib import Path

import pandas as pd
import requests

from src.fetch.cache import RAW_ROOT, cached_today, save_raw
from src.fetch.retry import with_retries
from src.text import bis

SITE = "https://www.bis.org"
LISTING = SITE + "/speeches/central-bank"
LISTING_SOURCE = "bis_listing"   # one folder per day, not kept by the workflow cache
PAGE_SOURCE = bis.SOURCE         # data/raw/bis, kept by the workflow cache
USER_AGENT = "favar-text-factor/0.1 (research, non-commercial; https://github.com/EmilDavidzzon/favar-text-factor)"
DELAY = 1.0
OVERLAP_DAYS = 7
# The first new year whose days between the two yearly files are read from the website. The files of 2025 and 2026
# leave such a hole too: the website has 9 speeches published from 3 to 17 February 2026 that are in neither, 8 by
# the Fed and 1 by the Riksbank. Reading them changes scores from January to March 2026, so they are left out until
# that is decided; 2026 here adds them.
FIRST_TURN = 2027
MAX_PAGES = 300
MAX_EMPTY = 0.1                  # largest share of speeches on the listing without a title, a description or a date

MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"
_LONG_DATE = re.compile(rf"(\d{{1,2}})\s+({MONTHS})\s+(\d{{4}})")
_TOTAL = re.compile(r"Displaying\s+\d+\s*-\s*\d+\s+of\s+(\d+)")
_CHARS = bis.CHARS
clean = bis.clean


def _tag_text(block: str, cls: str) -> str:
    m = re.search(rf'<[a-z0-9]+[^>]*class="[^"]*\b{re.escape(cls)}\b[^"]*"[^>]*>(.*?)</[a-z0-9]+>', block, re.S)
    return clean(re.sub(r"<[^>]+>", " ", m.group(1))) if m else ""


def parse_listing(page: str) -> tuple[list[dict], int | None]:
    """Speeches on one listing page (url, pub_date, title, description, author) and the total the page reports."""
    out = []
    for block in page.split('<div class="card-wrapper">')[1:]:
        href = re.search(r'<a href="(/speeches/[^"]+)"', block)
        if not href:
            continue
        try:
            pub = pd.Timestamp(_tag_text(block, "card-date"))
        except ValueError:
            pub = None
        box = re.search(r'class="card-author"[^>]*>(.*?)</div>', block, re.S)
        authors = [clean(re.sub(r"<[^>]+>", " ", a)) for a in re.findall(r"<a\b[^>]*>(.*?)</a>", box.group(1), re.S)] if box else []
        out.append({"url": SITE + href.group(1), "pub_date": pub, "title": _tag_text(block, "card-heading"),
                    "description": _tag_text(block, "card-description"), "author": ", ".join(a for a in authors if a)})
    m = _TOTAL.search(page)
    return out, int(m.group(1)) if m else None


class _Body(HTMLParser):
    """Paragraph text inside the first <div class="text__component">."""

    BLOCKS = {"p", "div", "li", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote", "tr", "br"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.depth = 0          # div nesting inside the body; 0 = outside
        self.done = False
        self.skip = 0           # inside <script> or <style>
        self.paras: list[str] = []
        self.cur: list[str] = []

    def _flush(self):
        t = clean("".join(self.cur))
        if t:
            self.paras.append(t)
        self.cur = []

    def handle_starttag(self, tag, attrs):
        if self.done:
            return
        if self.depth == 0:
            if tag == "div" and "text__component" in (dict(attrs).get("class") or "").split():
                self.depth = 1
            return
        if tag in ("script", "style"):
            self.skip += 1
        elif tag == "div":
            self.depth += 1
        if tag in self.BLOCKS:
            self._flush()

    def handle_endtag(self, tag):
        if self.done or self.depth == 0:
            return
        if tag in ("script", "style"):
            self.skip = max(0, self.skip - 1)
        if tag in self.BLOCKS:
            self._flush()
        if tag == "div":
            self.depth -= 1
            if self.depth == 0:
                self.done = True

    def handle_data(self, data):
        if self.depth > 0 and not self.done and not self.skip:
            self.cur.append(data)


def _meta(page: str, name: str) -> str:
    m = re.search(rf'<meta\s+(?:name|property)="{re.escape(name)}"\s+content="([^"]*)"', page)
    return clean(m.group(1)) if m else ""


def description_date(description: str) -> str:
    """The last date written out in a description ("..., Dublin, 18 September 2026."), as YYYY-MM-DD, or ""."""
    m = _LONG_DATE.findall(description)
    if not m:
        return ""
    d, mon, y = m[-1]
    try:
        return pd.Timestamp(f"{d} {mon} {y}").strftime("%Y-%m-%d")
    except ValueError:
        return ""


def pdf_link(page: str, url: str) -> str | None:
    """The speech's own PDF (same slug as the page), not slides or other attachments."""
    slug = re.escape(url.rstrip("/").rsplit("/", 1)[-1])
    m = re.search(rf'href="((?:{re.escape(SITE)})?/speeches/{slug}\.pdf)"', page)
    if not m:
        return None
    return m.group(1) if m.group(1).startswith("http") else SITE + m.group(1)


def pdf_text(content: bytes) -> str:
    """Text of a PDF, pages joined by newlines; words split by a hyphen at a line end are joined."""
    from pypdf import PdfReader
    raw = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(content)).pages)
    return re.sub(r"([a-z])-\n([a-z])", r"\1\2", raw.translate(_CHARS))


def parse_speech(page: str, url: str, card: dict | None = None) -> dict:
    """One speech page as a row with the bulk CSV's columns, with the text on the page.

    The listing card fills fields the page lacks. load_new swaps in the PDF's text where there is a PDF.
    """
    card = card or {}
    title = _meta(page, "citation_title") or card.get("title", "")
    description = _meta(page, "description") or card.get("description", "")
    authors = re.findall(r'<meta\s+name="citation_author"\s+content="([^"]*)"', page)
    author = ", ".join(clean(a) for a in authors) or card.get("author", "")
    p = _Body()
    p.feed(page)
    p.close()
    head = f"## {author}: {title}" if author else f"## {title}"
    text = "\n\n".join([head, description, "* * *", *p.paras])
    return {"url": url, "title": title, "description": description, "date": description_date(description),
            "text": text, "author": author, "pdf": pdf_link(page, url)}


def _get(url: str, params: dict | None = None) -> bytes:
    def send():
        time.sleep(DELAY)
        return requests.get(url, params=params, timeout=60, headers={"User-Agent": USER_AGENT})
    r = with_retries(send, tries=2)     # a day can have dozens of speech pages; a page that fails is asked for again tomorrow
    if r.status_code != 200:
        raise RuntimeError(f"BIS {r.url}: HTTP {r.status_code}")
    return r.content


def listing_page(start: dt.date, page: int, today: dt.date, raw_root: Path = RAW_ROOT, end: dt.date | None = None) -> str:
    """One listing page, downloaded at most once a day."""
    fname = f"listing-from-{start.isoformat()}{f'-to-{end.isoformat()}' if end else ''}-p{page:03d}.html"
    hit = cached_today(LISTING_SOURCE, fname, today, raw_root=raw_root)
    if hit is not None:
        return hit.read_text(encoding="utf-8", errors="replace")
    params = {"start_date": start.isoformat(), **({"end_date": end.isoformat()} if end else {}), "page": page}
    content = _get(LISTING, params)
    url = requests.Request("GET", LISTING, params=params).prepare().url
    save_raw(LISTING_SOURCE, fname, content, url, "speech listing", today, raw_root=raw_root)
    return content.decode("utf-8", errors="replace")


def listing(start: dt.date, today: dt.date, raw_root: Path = RAW_ROOT, end: dt.date | None = None) -> list[dict]:
    """Every speech the listing shows as published from start to end (or to today), newest first."""
    uniq: dict[str, dict] = {}   # a speech published while paging shifts cards to the next page
    total = None
    for page in range(MAX_PAGES):
        cards, n = parse_listing(listing_page(start, page, today, raw_root, end))
        if page == 0 and (n is None or (n > 0 and not cards)):
            raise RuntimeError("BIS listing: no speeches or no total found on the first page; has the page layout changed?")
        total = n if n is not None else total
        for c in cards:
            uniq.setdefault(c["url"], c)
        if not cards or len(uniq) >= total:
            break
    else:
        raise RuntimeError(f"BIS listing: more than {MAX_PAGES} pages from {start}")
    # Without its description a speech belongs to no bank and would be left out. One odd card can happen; many mean
    # that the page has changed (audit finding G4).
    for field, name in (("title", "title"), ("description", "description"), ("pub_date", "publication date")):
        empty = [c["url"] for c in uniq.values() if not c[field]]
        if len(empty) > MAX_EMPTY * len(uniq):
            raise RuntimeError(f"BIS listing: {len(empty)} of {len(uniq)} speeches have no {name}; has the page layout changed?")
        if empty:
            print(f"BIS listing: no {name} for {', '.join(empty)}")
    return [c for c in uniq.values() if c["pub_date"] is None or start <= c["pub_date"].date() <= (end or dt.date.max)]


def speech_page(url: str, today: dt.date, raw_root: Path = RAW_ROOT) -> str:
    """A speech page, downloaded once and kept (gzipped) under data/raw/bis/<date>/."""
    slug = url.rstrip("/").rsplit("/", 1)[-1]
    fname = f"page-{slug}.html.gz"
    old = sorted((raw_root / PAGE_SOURCE).glob(f"*/{fname}"))
    if old:
        return gzip.decompress(old[-1].read_bytes()).decode("utf-8", errors="replace")
    content = _get(url)
    save_raw(PAGE_SOURCE, fname, gzip.compress(content, mtime=0), url, "speech page (gzip)", today, raw_root=raw_root)
    return content.decode("utf-8", errors="replace")


def speech_pdf(url: str, today: dt.date, raw_root: Path = RAW_ROOT) -> bytes:
    """A speech's PDF, downloaded once and kept under data/raw/bis/<date>/."""
    fname = "pdf-" + url.rstrip("/").rsplit("/", 1)[-1]
    old = sorted((raw_root / PAGE_SOURCE).glob(f"*/{fname}"))
    if old:
        return old[-1].read_bytes()
    content = _get(url)
    if not content.startswith(b"%PDF"):
        raise RuntimeError(f"BIS {url}: not a PDF")
    save_raw(PAGE_SOURCE, fname, content, url, "speech pdf", today, raw_root=raw_root)
    return content


def speech_row(url: str, today: dt.date, card: dict | None = None, raw_root: Path = RAW_ROOT) -> dict:
    """The bulk-style row for one speech: the PDF's text if the page links a PDF, otherwise the page's."""
    row = parse_speech(speech_page(url, today, raw_root), url, card)
    if row["pdf"]:
        content = speech_pdf(row["pdf"], today, raw_root)
        try:
            text = pdf_text(content)
        except Exception as e:  # a damaged PDF: the page still has the start of the speech
            print(f"BIS {row['pdf']}: the PDF cannot be read ({type(e).__name__}); the page's text is used")
            return row
        if not bis.is_english(text) and bis.is_english(row["text"]):
            print(f"BIS {row['pdf']}: no usable text in the PDF; the page's text is used")
        else:
            row["text"] = text
    return row


def periods(bulk: pd.DataFrame) -> list[tuple[dt.date, dt.date | None]]:
    """The publication dates to read from the website, as (first day, last day), where None means until today.

    bulk has the url and the file_year of every speech in the bulk files. A yearly file holds the speeches given in
    its year, and the BIS publishes some of them in the next, so only the publications in a file's own year say which
    days it covers. The website is read from the end of the latest file and, from FIRST_TURN on, also between the end
    of the file before it and its start. While the older file holds nothing published after that start, it may lack
    late speeches, which can be anywhere after its end, and everything since then is read. Each period reaches
    OVERLAP_DAYS into the files.
    """
    pub = pd.to_datetime(pd.Series([bis.publication_date(u) for u in bulk["url"]], index=bulk.index))
    own = pub[pub.dt.year == bulk["file_year"]].groupby(bulk["file_year"])
    first, last = own.min(), own.max()
    if last.empty:
        raise ValueError("no publication date in the bulk speeches")
    year, overlap = last.index.max(), pd.Timedelta(days=OVERLAP_DAYS)
    latest = ((last[year] - overlap).date(), None)
    if year < FIRST_TURN or year - 1 not in last.index:
        return [latest]
    old_end = (last[year - 1] - overlap).date()
    if pub[bulk["file_year"] == year - 1].max() < first[year]:
        return [(old_end, None)]
    return [(old_end, (first[year] + overlap).date()), latest]


def under_old_address(cards: list[dict], bulk: pd.DataFrame) -> set[str]:
    """Addresses of the cards whose speech a bulk file has under an old address.

    The BIS changed its addresses during 2026. The files use the old ones (review/r260217a.htm) up to August, the
    website shows the new ones (speeches/20260217-...). A file's title then starts with the speaker's name, and the
    day of publication and the text can differ a little, so bis.dedupe would keep both.
    """
    def key(title: str) -> str:
        return re.sub(r"[^a-z0-9]+", " ", title.lower()).strip()
    days: dict[str, list] = {}
    for url, title in zip(bulk["url"], bulk["title"]):
        day = bis.publication_date(url)
        if "/review/" in url and day is not None:
            days.setdefault(key(str(title)), []).append(day)
    out = set()
    for c in cards:
        day = bis.publication_date(c["url"])
        if day is not None and any(abs((day - d).days) <= OVERLAP_DAYS for d in days.get(key(f"{c['author']}: {c['title']}"), [])):
            out.add(c["url"])
    return out


def load_new(bulk: pd.DataFrame, today: dt.date | None = None, keep=("riksbank", "ecb", "fed"),
             raw_root: Path = RAW_ROOT) -> pd.DataFrame:
    """Speeches by the kept institutions that the listing has and the bulk files do not, as bulk-style rows.

    A speech page that cannot be downloaded is skipped with a message and tried again on the next run;
    a listing that cannot be read raises, so the text step fails and the site keeps the last good data.
    """
    today = today or dt.date.today()
    spans = periods(bulk)
    rows = []
    cards = list({c["url"]: c for start, end in spans for c in listing(start, today, raw_root, end)}.values())
    have = set(bulk["url"]) | under_old_address(cards, bulk)
    banks = bis.affiliations(pd.DataFrame(cards, columns=["url", "description", "author"]))
    undated = [c["url"] for c, bank in zip(cards, banks) if bank in keep and bis.publication_date(c["url"]) is None]
    if undated:
        raise RuntimeError(f"BIS listing: no publication date in the address of {', '.join(undated[:5])}; has the form of the addresses changed?")
    for c, bank in zip(cards, banks):
        if bank not in keep or c["url"] in have:
            continue
        try:
            rows.append({**speech_row(c["url"], today, c, raw_root), "institution": bank})
        except (requests.RequestException, RuntimeError) as e:
            print(f"BIS speech skipped for now: {c['url']}: {e}")
    days = " and ".join(f"from {start}" + (f" to {end}" if end else "") for start, end in spans)
    print(f"BIS listing {days}: {len(cards)} speeches, {len(rows)} new by {', '.join(keep)}")
    return pd.DataFrame(rows, columns=["url", "title", "description", "date", "text", "author", "pdf", "institution"])
