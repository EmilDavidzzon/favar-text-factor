"""Shared raw-download cache: one folder per source and download date, plus the manifest.

Files are written once and never overwritten. Every write is logged in
data/raw/MANIFEST.csv with the same columns the FRED-MD fetcher uses.
"""

from __future__ import annotations

import csv
import datetime as dt
import hashlib
import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
RAW_ROOT = REPO_ROOT / "data" / "raw"
MANIFEST_FIELDS = ["source", "kind", "vintage", "filename", "url", "download_date", "sha256", "bytes", "path"]


def read_manifest(raw_root: Path = RAW_ROOT) -> list[dict]:
    path = raw_root / "MANIFEST.csv"
    if not path.exists():
        return []
    with path.open(newline="") as fh:
        return list(csv.DictReader(fh))


def append_manifest(row: dict, raw_root: Path = RAW_ROOT) -> None:
    path = raw_root / "MANIFEST.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.exists()
    with path.open("a", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=MANIFEST_FIELDS)
        if new:
            writer.writeheader()
        writer.writerow({k: row.get(k, "") for k in MANIFEST_FIELDS})


def query_key(url: str, query: dict | None = None) -> str:
    """Short stable hash of a request, used in raw file names."""
    blob = json.dumps({"url": url, "query": query}, sort_keys=True).encode()
    return hashlib.sha256(blob).hexdigest()[:12]


def cached_today(source: str, filename: str, today: dt.date, raw_root: Path = RAW_ROOT) -> Path | None:
    p = raw_root / source / today.isoformat() / filename
    return p if p.exists() else None


def save_raw(source: str, filename: str, content: bytes, url: str, kind: str, today: dt.date,
             vintage: str = "", raw_root: Path = RAW_ROOT) -> Path:
    """Write a raw response once and log it. Refuses to overwrite."""
    dest_dir = raw_root / source / today.isoformat()
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / filename
    if dest.exists():
        raise FileExistsError(f"Refusing to overwrite {dest}")
    dest.write_bytes(content)
    append_manifest({
        "source": source, "kind": kind, "vintage": vintage, "filename": filename, "url": url,
        "download_date": today.isoformat(), "sha256": hashlib.sha256(content).hexdigest(),
        "bytes": len(content), "path": dest.relative_to(raw_root).as_posix(),
    }, raw_root)
    return dest
