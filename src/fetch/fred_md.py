"""Download and read FRED-MD (McCracken and Ng) from the St. Louis Fed research site.

The site has no fixed URL for the current file. The research page links a file
labelled "current.csv" that points at the latest dated vintage (for example
``monthly/2026-11-md.csv``), lists the dated files for the current year, and
offers older vintages as zip archives. This module parses that page, so a
change in its layout makes the fetch fail loudly instead of guessing.

Raw files are cached under ``data/raw/fred_md/<download date>/`` and never
overwritten. Every download is appended to ``data/raw/MANIFEST.csv``.

Note on the user agent: the site drops requests whose User-Agent is an unknown
custom string, but serves the default ``python-requests/<version>`` agent, so
that default is used as is.

Usage::

    python -m src.fetch.fred_md            # fetch current file, dated files and archives
    python -m src.fetch.fred_md --current-only
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import io
import re
import time
import zipfile
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse

import pandas as pd
import requests

from src.fetch.retry import with_retries

PAGE_URL = "https://www.stlouisfed.org/research/economists/mccracken/fred-databases"
REPO_ROOT = Path(__file__).resolve().parents[2]
RAW_ROOT = REPO_ROOT / "data" / "raw"
SOURCE_DIR = "fred_md"
MANIFEST = RAW_ROOT / "MANIFEST.csv"
MANIFEST_FIELDS = [
    "source",
    "kind",
    "vintage",
    "filename",
    "url",
    "download_date",
    "sha256",
    "bytes",
    "path",
]
REQUEST_PAUSE_SECONDS = 1.0
TIMEOUT_SECONDS = 120

# A dated monthly file, e.g. .../fred-md/monthly/2026-11-md.csv or 2026-rev-08-md.csv
_MONTHLY_RE = re.compile(r"/fred-md/monthly/(\d{4})-(rev-)?(\d{2})-md\.csv$", re.I)
# Vintage archives, e.g. historical_fred-md.zip, historical-vintages-of-fred-md-2015-01-to-2025-12.zip
_HIST_ZIP_RE = re.compile(r"/fred-md/historical[^/]*fred-md[^/]*\.zip$", re.I)
_APPENDIX_RE = re.compile(r"/fred-md/fred-md_appendix[^/]*\.zip$", re.I)


class FredMdError(RuntimeError):
    """Raised when the FRED-MD page or files do not look as expected."""


@dataclass(frozen=True)
class RemoteFile:
    kind: str  # "monthly", "historical_zip" or "appendix"
    url: str
    filename: str
    vintage: str = ""  # YYYY-MM for monthly files
    revised: bool = False


@dataclass(frozen=True)
class PageLinks:
    current: RemoteFile
    monthly: tuple[RemoteFile, ...]
    historical_zips: tuple[RemoteFile, ...]
    appendix: RemoteFile | None


class _AnchorParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.anchors: list[tuple[str, str]] = []
        self._href: str | None = None
        self._text: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self._href = dict(attrs).get("href")
            self._text = []

    def handle_data(self, data):
        if self._href is not None:
            self._text.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self._href is not None:
            self.anchors.append((self._href, "".join(self._text).strip()))
            self._href = None


def _filename(url: str) -> str:
    return Path(urlparse(url).path).name


def _monthly_file(url: str) -> RemoteFile | None:
    m = _MONTHLY_RE.search(urlparse(url).path)
    if not m:
        return None
    year, rev, month = m.groups()
    return RemoteFile(
        kind="monthly",
        url=url,
        filename=_filename(url),
        vintage=f"{year}-{month}",
        revised=bool(rev),
    )


def parse_page(html: str, base_url: str = PAGE_URL) -> PageLinks:
    """Extract FRED-MD file links from the research page HTML."""
    parser = _AnchorParser()
    parser.feed(html)

    current = None
    monthly: dict[str, RemoteFile] = {}
    zips: dict[str, RemoteFile] = {}
    appendix = None
    for href, text in parser.anchors:
        url = urljoin(base_url, href)
        path = urlparse(url).path
        mf = _monthly_file(url)
        if mf is not None:
            monthly[mf.filename] = mf
            if text.lower() == "current.csv":
                if current is not None and current.url != url:
                    raise FredMdError("More than one FRED-MD 'current.csv' link on the page")
                current = mf
        elif _HIST_ZIP_RE.search(path):
            zips[_filename(url)] = RemoteFile("historical_zip", url, _filename(url))
        elif _APPENDIX_RE.search(path):
            appendix = RemoteFile("appendix", url, _filename(url))

    if current is None:
        raise FredMdError("No FRED-MD 'current.csv' link found on the research page")
    if not zips:
        raise FredMdError("No FRED-MD historical vintage archives found on the research page")
    return PageLinks(
        current=current,
        monthly=tuple(sorted(monthly.values(), key=lambda f: f.filename)),
        historical_zips=tuple(sorted(zips.values(), key=lambda f: f.filename)),
        appendix=appendix,
    )


# --------------------------------------------------------------------------- manifest


def read_manifest(path: Path = MANIFEST) -> list[dict]:
    if not path.exists():
        return []
    with path.open(newline="") as fh:
        return list(csv.DictReader(fh))


def _append_manifest(row: dict, path: Path = MANIFEST) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.exists()
    with path.open("a", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=MANIFEST_FIELDS)
        if new:
            writer.writeheader()
        writer.writerow({k: row.get(k, "") for k in MANIFEST_FIELDS})


def _already_cached(filename: str, manifest: list[dict], raw_root: Path) -> Path | None:
    for row in manifest:
        if row["source"] == SOURCE_DIR and row["filename"] == filename:
            p = raw_root / row["path"]
            if p.exists():
                return p
    return None


# --------------------------------------------------------------------------- download


def _ask(session: requests.Session, url: str, stream: bool = False) -> requests.Response:
    resp = session.get(url, timeout=TIMEOUT_SECONDS, stream=stream)
    resp.raise_for_status()
    return resp


def _get(session: requests.Session, url: str) -> requests.Response:
    return with_retries(lambda: _ask(session, url))


def _download(session: requests.Session, rf: RemoteFile, dest_dir: Path) -> tuple[Path, str, int]:
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / rf.filename
    if dest.exists():
        raise FredMdError(f"Refusing to overwrite existing raw file {dest}")
    tmp = dest.with_suffix(dest.suffix + ".part")

    def transfer() -> tuple[str, int]:   # from the start each time, so a file that breaks off is never kept
        h, n = hashlib.sha256(), 0
        with _ask(session, rf.url, stream=True) as resp, tmp.open("wb") as fh:
            for chunk in resp.iter_content(chunk_size=1 << 20):
                fh.write(chunk)
                h.update(chunk)
                n += len(chunk)
        return h.hexdigest(), n
    sha, n = with_retries(transfer)
    if n == 0:
        tmp.unlink()
        raise FredMdError(f"Empty download from {rf.url}")
    tmp.rename(dest)
    return dest, sha, n


def fetch(
    raw_root: Path = RAW_ROOT,
    current_only: bool = False,
    today: dt.date | None = None,
    session: requests.Session | None = None,
) -> dict:
    """Download the current FRED-MD file and any vintages not yet cached.

    The current file is downloaded on every run (it is the moving target).
    Dated monthly files, archives and the appendix are downloaded only if no
    cached copy is recorded in the manifest.
    """
    today = today or dt.date.today()
    session = session or requests.Session()
    manifest_path = raw_root / "MANIFEST.csv"
    manifest = read_manifest(manifest_path)
    dest_dir = raw_root / SOURCE_DIR / today.isoformat()

    page = _get(session, PAGE_URL).text
    links = parse_page(page)

    todo: list[tuple[RemoteFile, str]] = [(links.current, "current")]
    if not current_only:
        for rf in links.monthly:
            if rf.filename != links.current.filename:
                todo.append((rf, "monthly"))
        todo += [(rf, rf.kind) for rf in links.historical_zips]
        if links.appendix is not None:
            todo.append((links.appendix, "appendix"))

    done, skipped = [], []
    for rf, kind in todo:
        cached = _already_cached(rf.filename, manifest, raw_root)
        if cached is not None and (kind != "current" or cached.parent == dest_dir):
            skipped.append(rf.filename)
            continue
        if (dest_dir / rf.filename).exists():
            skipped.append(rf.filename)
            continue
        time.sleep(REQUEST_PAUSE_SECONDS)
        path, sha, nbytes = _download(session, rf, dest_dir)
        row = {
            "source": SOURCE_DIR,
            "kind": kind,
            "vintage": rf.vintage + ("-rev" if rf.revised else ""),
            "filename": rf.filename,
            "url": rf.url,
            "download_date": today.isoformat(),
            "sha256": sha,
            "bytes": nbytes,
            "path": path.relative_to(raw_root).as_posix(),
        }
        _append_manifest(row, manifest_path)
        manifest.append(row)
        done.append(rf.filename)
    return {"current": links.current.filename, "downloaded": done, "skipped": skipped}


# --------------------------------------------------------------------------- reading


def read_fred_md_csv(source) -> tuple[pd.DataFrame, pd.Series]:
    """Read a FRED-MD CSV into (data, tcodes).

    The file has a header row with ``sasdate`` and the series names, a second
    row starting with ``Transform:`` that holds the transformation codes, then
    one row per month. Dates are returned as month-start timestamps.
    """
    raw = pd.read_csv(source, dtype=str, skip_blank_lines=True)
    first_col = raw.columns[0]
    is_tcode_row = raw[first_col].astype(str).str.strip().str.lower().str.startswith("transform")
    if not is_tcode_row.any():
        raise FredMdError("FRED-MD file has no 'Transform:' row")
    tcodes = raw.loc[is_tcode_row].iloc[0, 1:].astype(float).astype(int)
    tcodes.name = "tcode"

    body = raw.loc[~is_tcode_row].copy()
    body = body[body[first_col].notna() & (body[first_col].astype(str).str.strip() != "")]
    dates = pd.to_datetime(body[first_col], format="%m/%d/%Y", errors="coerce")
    if dates.isna().any():
        bad = body.loc[dates.isna(), first_col].head(3).tolist()
        raise FredMdError(f"Unparseable FRED-MD dates, e.g. {bad}")
    data = body.iloc[:, 1:].apply(pd.to_numeric, errors="coerce")
    data.index = pd.DatetimeIndex(dates.values, name="date").to_period("M").to_timestamp()
    data.columns = [c.strip() for c in data.columns]
    tcodes.index = data.columns
    return data, tcodes


def _newest(kind: str, raw_root: Path) -> Path:
    """The file of this kind that was downloaded last, among those on this machine. The manifest is in the repository
    and the daily job adds to it, so its newest lines can name files that are not here."""
    rows = [r for r in read_manifest(raw_root / "MANIFEST.csv")
            if r["source"] == SOURCE_DIR and r["kind"] == kind and (raw_root / r["path"]).exists()]
    if not rows:
        raise FredMdError(f"No {kind} FRED-MD file on this machine. Run python -m src.fetch.fred_md first.")
    return raw_root / max(rows, key=lambda r: (r["download_date"], r["filename"]))["path"]


def latest_current_path(raw_root: Path = RAW_ROOT) -> Path:
    """Path of the most recently downloaded current FRED-MD file."""
    return _newest("current", raw_root)


def load_current(raw_root: Path = RAW_ROOT, vintage: str | None = None) -> tuple[pd.DataFrame, pd.Series]:
    """The newest file, or the vintage asked for ("2026-11"), so that a published US result can be computed again after
    newer files have come."""
    return load_vintage(vintage, raw_root) if vintage else read_fred_md_csv(latest_current_path(raw_root))


def add_vintage_option(ap) -> None:
    ap.add_argument("--vintage", help='FRED-MD vintage to use, for example 2026-11 (default: the newest file); see "How to reproduce" in README.md')


# Archive members are named like "1999-08.csv", "2017-03.csv", "FRED-MD_2024m03.csv"
# or "FRED-MD-2025m08.csv".
_ZIP_MEMBER_RE = re.compile(r"(?:^|[/_-])(\d{4})(?:-|m)(\d{2})(?:-md)?\.csv$", re.I)


def list_vintages(raw_root: Path = RAW_ROOT) -> dict[str, tuple[Path, str | None]]:
    """Map vintage 'YYYY-MM' to (file path, zip member or None).

    Later entries win, so a revised dated file replaces the archive copy and a
    dated monthly file replaces an archive member for the same month.
    """
    out: dict[str, tuple[Path, str | None]] = {}
    rows = [r for r in read_manifest(raw_root / "MANIFEST.csv") if r["source"] == SOURCE_DIR]
    for r in sorted(rows, key=lambda r: r["kind"] != "historical_zip"):
        p = raw_root / r["path"]
        if not p.exists():
            continue
        if r["kind"] == "historical_zip":
            with zipfile.ZipFile(p) as zf:
                for member in zf.namelist():
                    m = _ZIP_MEMBER_RE.search(member)
                    if m and not Path(member).name.startswith("._"):
                        out.setdefault(f"{m.group(1)}-{m.group(2)}", (p, member))
    for r in sorted(rows, key=lambda r: (r["download_date"], r["vintage"])):
        if r["kind"] in ("monthly", "current") and r["vintage"]:
            p = raw_root / r["path"]
            if p.exists():
                out[r["vintage"][:7]] = (p, None)
    return dict(sorted(out.items()))


def load_vintage(vintage: str, raw_root: Path = RAW_ROOT) -> tuple[pd.DataFrame, pd.Series]:
    """Load one historical vintage, e.g. load_vintage('2008-06')."""
    vintages = list_vintages(raw_root)
    if vintage not in vintages:
        raise FredMdError(f"Vintage {vintage} not cached")
    path, member = vintages[vintage]
    if member is None:
        return read_fred_md_csv(path)
    with zipfile.ZipFile(path) as zf:
        return read_fred_md_csv(io.BytesIO(zf.read(member)))


GROUP_NAMES = {
    1: "Output and income",
    2: "Labor market",
    3: "Housing",
    4: "Consumption, orders and inventories",
    5: "Money and credit",
    6: "Interest and exchange rates",
    7: "Prices",
    8: "Stock market",
}


def load_appendix(raw_root: Path = RAW_ROOT) -> pd.DataFrame:
    """The 'updated' FRED-MD appendix: series id, tcode, description and group.

    Indexed by the series name as it appears in the data files. Matching is
    case-insensitive because the appendix and the data differ in case for a
    few names (e.g. IPB51222s vs IPB51222S).
    """
    with zipfile.ZipFile(_newest("appendix", raw_root)) as zf:
        member = next(n for n in zf.namelist() if n.endswith("FRED-MD_updated_appendix.csv"))
        app = pd.read_csv(io.BytesIO(zf.read(member)), encoding="latin-1")
    app["fred"] = app["fred"].str.strip()
    app["group_name"] = app["group"].map(GROUP_NAMES)
    return app.set_index("fred")[["id", "tcode", "description", "group", "group_name"]]


def match_appendix(columns, appendix: pd.DataFrame) -> pd.DataFrame:
    """Reindex the appendix to data column names, matching case-insensitively."""
    lookup = {k.lower(): k for k in appendix.index}
    keys = [lookup.get(c.lower()) for c in columns]
    out = appendix.reindex(keys)
    out.index = list(columns)
    return out


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--current-only", action="store_true", help="fetch only the current file")
    args = ap.parse_args(argv)
    result = fetch(current_only=args.current_only)
    print(f"current file: {result['current']}")
    print(f"downloaded: {len(result['downloaded'])} {result['downloaded']}")
    print(f"already cached: {len(result['skipped'])}")


if __name__ == "__main__":
    main()
