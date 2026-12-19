"""BIS central bankers' speeches published after the newest speech in the bulk files.

The yearly bulk files (src/text/bis.py) are refreshed by the BIS in batches and can lag the website
by months: on 2026-12-19 the newest speech in speeches-2026.zip was published on 2026-09-30, while
the website listed Riksbank, ECB and Fed speeches published up to 10, 15 and 17 December. This
module fills the gap from the website and nothing else:

  listing  https://www.bis.org/speeches/central-bank?start_date=YYYY-MM-DD&page=N
           10 speeches per page, newest first, with URL, publication date, title, description
           and author. Read from OVERLAP_DAYS before the newest publication in the bulk files.
  speech   https://www.bis.org/speeches/<YYYYMMDD>-<slug>, read only for speeches that the
           description assigns to one of the kept institutions (the bulk rule, bis.institution)
           and whose URL is not in the bulk files.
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
import html
import io
import re
import time
from html.parser import HTMLParser
from pathlib import Path

import pandas as pd
import requests

from src.fetch.cache import RAW_ROOT, cached_today, save_raw
from src.text import bis

SITE = "https://www.bis.org"
LISTING = SITE + "/speeches/central-bank"
LISTING_SOURCE = "bis_listing"   # one folder per day, not kept by the workflow cache
PAGE_SOURCE = bis.SOURCE         # data/raw/bis, kept by the workflow cache
USER_AGENT = "favar-text-factor/0.1 (research, non-commercial; https://github.com/EmilDavidzzon/favar-text-factor)"
DELAY = 1.0
OVERLAP_DAYS = 7
MAX_PAGES = 300

MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"
_LONG_DATE = re.compile(rf"(\d{{1,2}})\s+({MONTHS})\s+(\d{{4}})")
_TOTAL = re.compile(r"Displaying\s+\d+\s*-\s*\d+\s+of\s+(\d+)")
_CHARS = str.maketrans({"\u00a0": " ", "\u2018": "'", "\u2019": "'", "\u201a": "'", "\u201b": "'",
                        "\u201c": '"', "\u201d": '"', "\u201e": '"', "\u2013": "-", "\u2014": "-", "\u2026": "..."})


def clean(s: str) -> str:
    """Unescape HTML entities, map typographic quotes, dashes and no-break spaces to plain ASCII, collapse spaces."""
    return re.sub(r"\s+", " ", html.unescape(s).translate(_CHARS)).strip()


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
    time.sleep(DELAY)
    r = requests.get(url, params=params, timeout=60, headers={"User-Agent": USER_AGENT})
    if r.status_code != 200:
        raise RuntimeError(f"BIS {r.url}: HTTP {r.status_code}")
    return r.content


def listing_page(start: dt.date, page: int, today: dt.date, raw_root: Path = RAW_ROOT) -> str:
    """One listing page, downloaded at most once a day."""
    fname = f"listing-from-{start.isoformat()}-p{page:03d}.html"
    hit = cached_today(LISTING_SOURCE, fname, today, raw_root=raw_root)
    if hit is not None:
        return hit.read_text(encoding="utf-8", errors="replace")
    params = {"start_date": start.isoformat(), "page": page}
    content = _get(LISTING, params)
    url = requests.Request("GET", LISTING, params=params).prepare().url
    save_raw(LISTING_SOURCE, fname, content, url, "speech listing", today, raw_root=raw_root)
    return content.decode("utf-8", errors="replace")


def listing(start: dt.date, today: dt.date, raw_root: Path = RAW_ROOT) -> list[dict]:
    """Every speech the listing shows as published on or after start, newest first."""
    uniq: dict[str, dict] = {}   # a speech published while paging shifts cards to the next page
    total = None
    for page in range(MAX_PAGES):
        cards, n = parse_listing(listing_page(start, page, today, raw_root))
        if page == 0 and (n is None or (n > 0 and not cards)):
            raise RuntimeError("BIS listing: no speeches or no total found on the first page; has the page layout changed?")
        total = n if n is not None else total
        for c in cards:
            uniq.setdefault(c["url"], c)
        if not cards or len(uniq) >= total:
            break
    else:
        raise RuntimeError(f"BIS listing: more than {MAX_PAGES} pages from {start}")
    return [c for c in uniq.values() if c["pub_date"] is None or c["pub_date"].date() >= start]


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


def bulk_cutoff(bulk: pd.DataFrame) -> dt.date:
    """Newest publication date (from the URL) among the bulk speeches."""
    pubs = [d for d in map(bis.publication_date, bulk["url"]) if d is not None]
    if not pubs:
        raise ValueError("no publication date in the bulk speeches")
    return max(pubs).date()


def load_new(bulk: pd.DataFrame, today: dt.date | None = None, keep=("riksbank", "ecb", "fed"),
             raw_root: Path = RAW_ROOT) -> pd.DataFrame:
    """Speeches by the kept institutions that the listing has and the bulk files do not, as bulk-style rows.

    A speech page that cannot be downloaded is skipped with a message and tried again on the next run;
    a listing that cannot be read raises, so the text step fails and the site keeps the last good data.
    """
    today = today or dt.date.today()
    start = bulk_cutoff(bulk) - dt.timedelta(days=OVERLAP_DAYS)
    have = set(bulk["url"])
    rows = []
    cards = listing(start, today, raw_root)
    for c in cards:
        inst = bis.institution(c["description"], c["title"])
        if inst not in keep or c["url"] in have or bis.publication_date(c["url"]) is None:
            continue
        try:
            rows.append(speech_row(c["url"], today, c, raw_root))
        except (requests.RequestException, RuntimeError) as e:
            print(f"BIS speech skipped for now: {c['url']}: {e}")
    print(f"BIS listing from {start}: {len(cards)} speeches, {len(rows)} new by {', '.join(keep)}")
    return pd.DataFrame(rows, columns=["url", "title", "description", "date", "text", "author", "pdf"])
