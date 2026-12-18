"""Sveriges Riksbank SWEA API (api.riksbank.se/swea/v1), no key needed.

Observations come daily (business days). Monthly values are the average of
the daily observations in each month, and a month counts only if it is
complete (the current month is dropped). The API publishes no rate limit in
its headers; calls are spaced by 2 seconds and 429 or 5xx responses are
retried with backoff.
"""

from __future__ import annotations

import datetime as dt
import json
import time

import pandas as pd
import requests

from src.fetch.cache import RAW_ROOT, cached_today, save_raw

BASE = "https://api.riksbank.se/swea/v1/"
SOURCE = "riksbank"
MIN_INTERVAL = 2.0
_last_call = [0.0]


class RiksbankError(RuntimeError):
    pass


def _get(session: requests.Session, url: str) -> requests.Response:
    for attempt in range(5):
        wait = MIN_INTERVAL - (time.monotonic() - _last_call[0])
        if wait > 0:
            time.sleep(wait)
        _last_call[0] = time.monotonic()
        r = session.get(url, timeout=120)
        if r.status_code in (429, 500, 502, 503, 504):
            time.sleep(10 * (attempt + 1))
            continue
        if not r.ok:
            raise RiksbankError(f"Riksbank GET {url} failed: {r.status_code} {r.text[:200]}")
        return r
    raise RiksbankError(f"Riksbank GET {url} kept failing ({r.status_code})")


def parse_observations(obs: list[dict]) -> pd.Series:
    if not obs:
        raise RiksbankError("No observations returned")
    s = pd.Series({pd.Timestamp(o["date"]): o["value"] for o in obs}, dtype=float).sort_index()
    return s


def to_monthly_mean(daily: pd.Series, today: dt.date) -> pd.Series:
    """Average of daily observations per month; drops the month containing `today`."""
    m = daily.groupby(daily.index.to_period("M")).mean()
    m = m[m.index < pd.Period(today, "M")]
    m.index = m.index.to_timestamp()
    return m


def fetch_series(series_id: str, start: str = "1990-01-01", today: dt.date | None = None,
                 session: requests.Session | None = None, raw_root=RAW_ROOT) -> tuple[pd.Series, pd.Series]:
    """Returns (daily series, monthly averages)."""
    today = today or dt.date.today()
    session = session or requests.Session()
    url = f"{BASE}Observations/{series_id}/{start}/{today.isoformat()}"
    fname = f"{series_id}__{start}_{today.isoformat()}.json"
    cached = cached_today(SOURCE, fname, today, raw_root)
    if cached is not None:
        obs = json.loads(cached.read_text())
    else:
        r = _get(session, url)
        obs = r.json()
        save_raw(SOURCE, fname, r.content, url, "series", today, raw_root=raw_root)
    daily = parse_observations(obs)
    return daily, to_monthly_mean(daily, today)
