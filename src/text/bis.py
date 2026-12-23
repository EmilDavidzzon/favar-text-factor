"""BIS central bankers' speeches: bulk download, parsing and institution tagging.

Speeches published after the newest one in the bulk files come from the BIS website instead
(src/text/bis_listing.py, load_corpus(listing=True)).

Source: https://www.bis.org/cbspeeches/download.htm, one zip per year with a CSV
(url, title, description, date, text, author). Use is allowed for non-commercial purposes.
The zips are cached under data/raw/bis/<date>/ (gitignored). The speech text is never committed;
only metadata, URLs and scores are.

Speech date: the CSV's `date` field has errors (for example a January speech dated December of
the same year). The URL carries the BIS publication date (rYYMMDDx). A speech is dated by the
`date` field if it falls within 120 days before the publication date; otherwise by the
publication date, which is never earlier than the speech, so no speech is counted before it
was given.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import html
import io
import re
import time
import unicodedata
import zipfile
from pathlib import Path

import pandas as pd
import requests

from src.fetch.cache import RAW_ROOT, cached_today, save_raw
from src.fetch.retry import with_retries

BASE = "https://www.bis.org/pages/download-central-bankers-speeches/"
SOURCE = "bis"
FIRST_YEAR = 1996

# The three central banks under the names the BIS files use, old names and misspellings of the Riksbank included.
BANKS = {
    "riksbank": r"\bri[ks]{1,3}bank(?:en)?\b|\bbank of sweden\b|\bswedish (?:central|national) bank\b|\bcentral bank of sweden\b",
    "ecb": r"\beurop(?:ean|\.) central bank\b|\becb\b",
    "fed": r"\bfederal reserve\b",
}
# Other central banks and institutions that employ speakers. Committees (Basel Committee, ...) are not employers.
OTHER = (r"\bbank of\b|\bcentral bank\b|\bcentr\. bank\b|\bnational bank\b|nationalbank(?:en)?\b|\breserve bank\b|\bbundesbank\b"
         r"|\blandeszentralbank\b|\bbanque\b|\bbanco\b|\bbanca\b|\bbanka\b|\bbankas\b|\bnederlandsche bank\b|\bnetherlands bank\b"
         r"|\bnorges bank\b|\beesti pank\b|\bnemzeti bank\b|\bbangko sentral\b|\bbank negara\b|\bbank indonesia\b"
         r"|\bbank for international settlements\b|\bmonetary (?:authority|institute|fund|agency)\b")
EMPLOYER = re.compile("|".join(f"(?P<{k}>{p})" for k, p in BANKS.items()) + f"|(?P<other>{OTHER})", re.I)
# Words that end the part of a description that says who the speaker is and begin the venue or the occasion.
VENUE = re.compile(r"\b(?:at|before|held|given|delivered|organi[sz]ed|hosted|during|conducted|sponsored|published|prepared|marking)\b"
                   r"|\bon (?:the occasion|\d)|, (?:to|for|in|on)\b", re.I)
HONORIFIC = r"(?:Mr|Ms|Mrs|Dr|Prof|Professor|Sir|Lord|Dame|Messrs|Mme|Miss)\b\.?"
TITLED_NAME = re.compile(r"\b(?:by|with|of|from|between)\s+(?:the\s+)?" + HONORIFIC + r"\s+(?:[A-Z][\w.\-']*\s*)+")


def year_file(year: int, today: dt.date | None = None, raw_root: Path = RAW_ROOT, refresh: bool = False) -> Path | None:
    """Path of the year's zip, downloading it if today's copy is not cached.

    Past years are reused from any earlier download unless refresh is set; the current and the
    previous year are downloaded again once per day, since the BIS keeps adding speeches.

    None if the current year has no file yet. The BIS posts the first one some time into the year; until then the
    year's speeches come from the website (load_corpus with listing=True). Any other failure raises, and so does a
    file that was there before and is gone.
    """
    today = today or dt.date.today()
    fname = f"speeches-{year}.zip"
    hit = cached_today(SOURCE, fname, today, raw_root=raw_root)
    if hit is not None:
        return hit
    if not refresh and year < today.year - 1:
        old = sorted((raw_root / SOURCE).glob(f"*/{fname}"))
        if old:
            return old[-1]
    time.sleep(1.0)
    r = with_retries(lambda: requests.get(BASE + fname, timeout=300))
    if r.status_code == 404 and year == today.year and not list((raw_root / SOURCE).glob(f"*/{fname}")):
        print(f"BIS {fname}: no file for {year} yet")
        return None
    if r.status_code != 200:
        raise RuntimeError(f"BIS {fname}: HTTP {r.status_code}")
    return save_raw(SOURCE, fname, r.content, BASE + fname, "speeches", today, raw_root=raw_root)


def read_year(path: Path) -> pd.DataFrame:
    with zipfile.ZipFile(path) as z:
        name = [n for n in z.namelist() if n.endswith(".csv")][0]
        df = pd.read_csv(io.BytesIO(z.read(name)), dtype=str, keep_default_na=False)
    return df


def publication_date(url: str) -> pd.Timestamp | None:
    m2 = re.search(r"/speeches/(\d{4})(\d{2})(\d{2})-", url)   # URL format used from 2026
    if m2:
        try:
            return pd.Timestamp(year=int(m2.group(1)), month=int(m2.group(2)), day=int(m2.group(3)))
        except ValueError:
            return None
    m = re.search(r"/r(\d{2})(\d{2})(\d{2})[a-z]*\.(?:htm|pdf)", url)
    if not m:
        return None
    yy, mm, dd = (int(x) for x in m.groups())
    year = 1900 + yy if yy >= 90 else 2000 + yy
    try:
        return pd.Timestamp(year=year, month=mm, day=dd)
    except ValueError:
        return None


def speech_date(row) -> tuple[pd.Timestamp | None, str]:
    pub = publication_date(row["url"])
    try:
        d = pd.Timestamp(row["date"][:10])
    except (ValueError, TypeError):
        d = None
    if d is not None and pub is not None and pub - pd.Timedelta(days=120) <= d <= pub:
        return d, "date field"
    if pub is not None:
        return pub, "publication date (date field inconsistent)"
    return d, "date field (no publication date)"


def _fold(s: str) -> str:
    """Lower case without accents, character by character, so positions stay the same."""
    return "".join(unicodedata.normalize("NFKD", c)[0] for c in s).lower()


def _speaker(description: str, author: str) -> tuple[int, int]:
    """Where the speaker's name starts and ends in the description; (0, 0) if it isn't there.

    The author field gives the name; if its last word is not in the description, the first name with a title counts."""
    words = [w for w in re.split(r"[\s,]+", _fold(clean(author))) if len(w.strip(".")) > 1 and w.strip(".") not in ("jr", "sr", "ii", "iii")]
    folded = _fold(description)
    last = folded.find(words[-1]) if words else -1
    if last >= 0:
        first = folded.rfind(words[0], 0, last) if len(words) > 1 else -1
        return (first if first >= 0 else last), last + len(words[-1])
    m = TITLED_NAME.search(description)
    return (m.start(), m.end()) if m else (0, 0)


def employer(description: str, author: str = "") -> str | None:
    """The institution the speaker works for: a key of BANKS, "other", or None if the description names none.

    It is the first institution named after the speaker's name and before the venue or the occasion ("..., Governor of
    the Bank of Albania, at the European Central Bank"), otherwise the one named before the name ("by the Governor of
    the Bank of Sweden, Mr ..."). Decisions log, 2026-12-22, point 3 (D1).
    """
    d = clean(html.unescape(description))      # some rows are escaped twice
    start, end = _speaker(d, author)
    before = d[:start]
    says_who = re.search(r"\b(?:by|of|from|to|with)\b", before)
    for part in (d[end:], before[says_who.end():] if says_who else ""):
        venue = VENUE.search(part)
        m = EMPLOYER.search(part[:venue.start()] if venue else part)
        if m:
            return m.lastgroup
    return None


def institution(description: str, author: str = "") -> str | None:
    """The speaker's bank if it is one of the three, otherwise None."""
    e = employer(description, author)
    return e if e in BANKS else None


def affiliations(df: pd.DataFrame) -> list[str | None]:
    """institution() for every row. A description that names no employer takes the one of the same speaker's nearest
    speech in df (by publication date, the earlier one of two at the same distance)."""
    emp = pd.Series([employer(d, a) for d, a in zip(df["description"], df["author"])], index=range(len(df)), dtype=object)
    who = pd.Series([_fold(clean(a)) for a in df["author"]], index=emp.index)
    day = pd.Series([publication_date(u) for u in df["url"]], index=emp.index, dtype="datetime64[ns]")
    named = emp.notna() & day.notna()
    for i in emp.index[emp.isna() & day.notna() & (who != "")]:
        same = emp.index[named & (who == who[i])]
        if len(same):
            gap = day[same] - day[i]
            emp[i] = emp[min(same, key=lambda j: (abs(gap[j]), gap[j]))]
    return [e if e in BANKS else None for e in emp]


CHARS = str.maketrans({"\u00a0": " ", "\u2018": "'", "\u2019": "'", "\u201a": "'", "\u201b": "'",
                       "\u201c": '"', "\u201d": '"', "\u201e": '"', "\u2013": "-", "\u2014": "-", "\u2026": "..."})


def clean(s: str) -> str:
    """Unescape HTML entities, map typographic quotes, dashes and no-break spaces to plain ASCII, collapse spaces."""
    return re.sub(r"\s+", " ", html.unescape(s).translate(CHARS)).strip()


# Bulk rows in the new URL format whose speech has no PDF hold the whole BIS web page as markdown:
# about 15,000 characters of site navigation, the title block, the speech, the BIS disclaimer and the
# footer (61 rows in speeches-2026.zip, 6 of them Riksbank, ECB or Fed). page_dump_text keeps what the
# page body gives (bis_listing.parse_speech): "## <author>: <title>", the description, "* * *" and the
# paragraphs of the speech. Decisions log, 2026-12-19, "speeches stored as whole web pages".
PAGE_DUMP_START = "#### [About the BIS](/about)"
PAGE_DUMP_END = "The views expressed in this speech are those of the speaker"


def _md_plain(p: str) -> str:
    """One markdown paragraph of a page dump as the text the HTML page gives for it."""
    p = re.sub(r"(?<!\))\s*\[(\d+)\]\(#footnote-[^)]*\)", r"\1", p)   # footnote markers sit on the word
    # the converter puts spaces between a link or emphasis and the punctuation next to it
    p = re.sub(r'(^|\s)(["(])\s+(\[|\*)', r"\1\2\3", p)
    p = re.sub(r'(\]\([^)]*\)|\*)\s+([,.;:!?)"])', r"\1\2", p)
    p = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", p)                      # images
    p = re.sub(r"\[\s*([^\]]*?)\s*\]\([^)]*\)", r"\1", p)            # links
    p = re.sub(r"^\s{0,3}#{1,6}\s+", "", p)                           # headings
    p = re.sub(r"^\s*(?:[-*+]|\d+\.)\s+", "", p)                      # list markers
    p = re.sub(r"(\*\*|__)(.+?)\1", r"\2", p)                          # bold
    p = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"\1", p)  # italics
    p = re.sub(r"\\([\\`*_{}\[\]()#+\-.!])", r"\1", p)                # escapes
    return clean(p)


def page_dump_text(text: str, title: str, description: str, author: str) -> str | None:
    """The speech in a bulk row that holds a whole web page, or None if the row is not one (or its layout is unknown)."""
    if not text.startswith(PAGE_DUMP_START):
        return None
    head, end = text.find("\n# "), text.find(PAGE_DUMP_END)
    if head < 0 or end < 0:
        return None
    paras: list[str] = []
    for p in re.split(r"\n\s*\n", text[head:end]):
        if re.fullmatch(r"\d+ Footnotes", p.strip()):   # the number before the heading is a count badge
            p = "Footnotes"
        if p.lstrip().startswith("|"):                  # the footnote table: one paragraph per cell, as on the page
            for row in p.splitlines():
                if not re.fullmatch(r"[\s|:\-]*", row):
                    paras += row.strip().strip("|").split("|")
            continue
        paras.append(p)
    want = clean(description)
    start = next((i for i, p in enumerate(paras) if _md_plain(p) == want), None)
    if start is None:
        return None
    body = [b for b in map(_md_plain, paras[start + 1:]) if b]
    author, title = clean(author), clean(title)
    first = f"## {author}: {title}" if author else f"## {title}"
    return "\n\n".join([first, _md_plain(paras[start]), "* * *", *body])


def clean_page_dumps(df: pd.DataFrame) -> pd.DataFrame:
    """Bulk rows that hold a whole web page get the speech's text instead; other rows are left as they are."""
    df = df.copy()
    n = bad = 0
    for i in df.index[df["text"].str.startswith(PAGE_DUMP_START)]:
        r = df.loc[i]
        t = page_dump_text(r["text"], r["title"], r["description"], r["author"])
        if t is None:
            bad += 1
            print(f"BIS {r['url']}: whole web page in the bulk file, but the speech could not be located; left as it is")
            continue
        df.at[i, "text"] = t
        n += 1
    if n or bad:
        print(f"BIS bulk rows holding a whole web page: {n} cleaned, {bad} left as they are")
    return df


EN_WORDS = set("the of and to in that is for on with as this are be by it at from have has not".split())


def is_english(text: str) -> bool:
    w = re.findall(r"[a-z]+", text[:5000].lower())
    return len(w) > 50 and sum(x in EN_WORDS for x in w) / len(w) > 0.15


def tag(df: pd.DataFrame, keep=("riksbank", "ecb", "fed")) -> pd.DataFrame:
    """Rows by the kept institutions, with institution, speech date and its source, and the language flag."""
    df = df.copy()
    if "institution" not in df:      # speeches from the website come with it (bis_listing.load_new)
        df["institution"] = affiliations(df)
    df = df[df["institution"].isin(keep)].copy()
    dd = [speech_date(r) for _, r in df.iterrows()]
    df["speech_date"] = [d for d, _ in dd]
    df["date_source"] = [s for _, s in dd]
    df["english"] = [is_english(t) for t in df["text"]]
    return df


def dedupe(c: pd.DataFrame) -> pd.DataFrame:
    """One row per speech: by URL, then by text within an institution, keeping the first publication."""
    c = c.drop_duplicates("url")
    # The BIS sometimes publishes the same speech twice (a later re-release, or the old and the new URL
    # format in 2026). Identical text from the same institution counts once, at its first publication.
    norm = c["text"].str.lower().str.replace(r"[^a-z0-9]+", " ", regex=True).str.slice(0, 4000)
    c["_key"] = norm.map(lambda x: hashlib.sha1(x.encode()).hexdigest())
    # A whole web page that clean_page_dumps could not reduce starts with the site navigation, which every
    # such page shares, so its text says nothing about which speech it is: it is matched by URL only.
    dump = c["text"].str.startswith(PAGE_DUMP_START)
    c.loc[dump, "_key"] = "url:" + c.loc[dump, "url"]
    c = c.sort_values("speech_date", kind="stable").drop_duplicates(["institution", "_key"]).drop(columns="_key")
    c["speech_id"] = c["url"].str.rstrip("/").str.rsplit("/", n=1).str[-1].str.replace(r"\.(htm|pdf)$", "", regex=True)
    if c["speech_id"].duplicated().any():
        raise ValueError("speech ids are not unique")
    return c.sort_values("speech_date").reset_index(drop=True)


def load_corpus(years=None, today: dt.date | None = None, keep=("riksbank", "ecb", "fed"), listing: bool = False,
                raw_root: Path = RAW_ROOT) -> pd.DataFrame:
    """All speeches by the kept institutions, with dates, institution, language flag and text.

    With listing=True, speeches published on days that the bulk files do not cover are added from the
    BIS website (src/text/bis_listing.py). Column `source` says where a row comes from ("bulk" or
    "listing"); where both have a speech, the bulk row is kept, by URL and by text.
    """
    today = today or dt.date.today()
    years = years or range(FIRST_YEAR, today.year + 1)
    out, urls = [], []
    for y in years:
        path = year_file(y, today, raw_root=raw_root)
        if path is None:
            continue
        df = read_year(path)
        urls.append(df[["url", "title"]].assign(file_year=y))
        df = tag(clean_page_dumps(df), keep)
        df["file_year"] = y
        out.append(df)
    c = pd.concat(out, ignore_index=True)
    c["source"] = "bulk"
    if listing:
        from src.text import bis_listing
        new = bis_listing.load_new(pd.concat(urls, ignore_index=True), today, keep, raw_root=raw_root)
        if len(new):
            new = tag(new.drop(columns="pdf"), keep)
            # the listing's `date` is the date in the description, which is what the bulk `date` field holds
            new["date_source"] = new["date_source"].str.replace("date field", "date in the description", regex=False)
            new["file_year"] = [publication_date(u).year for u in new["url"]]
            new["source"] = "listing"
            c = pd.concat([c, new], ignore_index=True)
    return dedupe(c)
