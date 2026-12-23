"""Eurostat dissemination API (JSON-stat 2.0), ec.europa.eu/eurostat/api/dissemination.

On 18 December 2026 every Eurostat interface returned server errors in the
afternoon and was back by 19:28 UTC (see reports/panel_report.md). `probe()` is
the check used before relying on it.
"""

from __future__ import annotations

import datetime as dt
import json
import time

import pandas as pd
import requests

from src.fetch.cache import RAW_ROOT, cached_today, query_key, save_raw
from src.fetch.retry import with_retries
from src.fetch.scb import parse_jsonstat2

BASE = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/"
SOURCE = "eurostat"


class EurostatError(RuntimeError):
    pass


def monthly_index(codes: pd.Series) -> pd.DatetimeIndex:
    """'2001-01' -> month-start timestamps."""
    s = codes.astype(str)
    if not s.str.match(r"^\d{4}-\d{2}$").all():
        raise EurostatError(f"Not monthly time codes, e.g. {s.iloc[0]}")
    return pd.DatetimeIndex(pd.to_datetime(s, format="%Y-%m"))


def _get(url: str, params: dict) -> requests.Response:
    def send():
        time.sleep(2)  # be polite; no published rate limit
        return requests.get(url, params=params, timeout=120)
    r = with_retries(send)
    if not r.ok:
        raise EurostatError(f"Eurostat {url} failed: {r.status_code} {r.text[:200]}")
    return r


def fetch_dataset(code: str, params: dict, today: dt.date | None = None, raw_root=RAW_ROOT):
    today = today or dt.date.today()
    url = BASE + code
    fname = f"{code}__{query_key(url, params)}.json"
    cached = cached_today(SOURCE, fname, today, raw_root=raw_root)
    if cached is not None:
        return parse_jsonstat2(json.loads(cached.read_text()))
    r = _get(url, params)
    save_raw(SOURCE, fname, r.content, r.url, "dataset", today, raw_root=raw_root)
    return parse_jsonstat2(r.json())


def probe(code: str = "prc_hicp_midx", params: dict | None = None) -> tuple[bool, str]:
    """One small request to see whether the API serves data. Returns (ok, message)."""
    params = params or {"geo": "SE", "coicop": "CP00", "unit": "I15", "lastTimePeriod": "2"}
    try:
        r = requests.get(BASE + code, params=params, timeout=90)
    except requests.RequestException as e:
        return False, f"request error: {type(e).__name__}"
    return r.ok, f"HTTP {r.status_code}: {r.text[:160]}"
