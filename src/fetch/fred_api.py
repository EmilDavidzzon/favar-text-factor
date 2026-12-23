"""FRED API (api.stlouisfed.org) for single series that are not in FRED-MD.

The key is read from the environment variable FRED_API_KEY. It is sent as a query parameter
and never written anywhere: the cached file holds only the JSON body, the manifest URL leaves
the key out, and error messages are built without the request URL.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import time

import pandas as pd
import requests

from src.fetch.cache import RAW_ROOT, save_raw, cached_today

BASE = "https://api.stlouisfed.org/fred/"
SOURCE = "fred_api"
MIN_INTERVAL = 1.0  # FRED allows 120 requests a minute; stay well under it
_last_call = [0.0]


class FredApiError(RuntimeError):
    pass


def _key() -> str:
    key = os.environ.get("FRED_API_KEY", "")
    if not key:
        raise FredApiError("FRED_API_KEY is not set")
    return key


def _get(endpoint: str, params: dict) -> dict:
    wait = MIN_INTERVAL - (time.monotonic() - _last_call[0])
    if wait > 0:
        time.sleep(wait)
    full = {**params, "api_key": _key(), "file_type": "json"}
    for attempt in range(3):
        try:
            r = requests.get(BASE + endpoint, params=full, timeout=60)
        except requests.RequestException as e:  # message could contain the URL, so do not pass it on
            err = type(e).__name__
            time.sleep(2 ** attempt)
            continue
        finally:
            _last_call[0] = time.monotonic()
        if r.status_code == 200:
            return r.json()
        err = f"HTTP {r.status_code}"
        if r.status_code not in (429, 500, 502, 503, 504):
            break
        time.sleep(2 ** attempt)
    raise FredApiError(f"FRED {endpoint} {params} failed: {err}")


def public_url(endpoint: str, params: dict) -> str:
    q = "&".join(f"{k}={v}" for k, v in sorted(params.items()))
    return f"{BASE}{endpoint}?{q}"


def series_info(series_id: str) -> dict:
    js = _get("series", {"series_id": series_id})
    if not js.get("seriess"):
        raise FredApiError(f"FRED has no series {series_id}")
    return js["seriess"][0]


def fetch_series(series_id: str, today: dt.date | None = None, raw_root=RAW_ROOT) -> pd.Series:
    """Monthly (or native-frequency) observations as a float Series indexed by date."""
    today = today or dt.date.today()
    fname = f"{series_id}.json"
    cached = cached_today(SOURCE, fname, today, raw_root=raw_root)
    if cached is not None:
        js = json.loads(cached.read_text())
    else:
        params = {"series_id": series_id}
        js = _get("series/observations", params)
        info = series_info(series_id)
        js["series_info"] = info
        save_raw(SOURCE, fname, json.dumps(js).encode(), public_url("series/observations", params),
                 "series", today, vintage=info.get("last_updated", ""), raw_root=raw_root)
    obs = pd.DataFrame(js["observations"])
    vals = pd.to_numeric(obs["value"].replace(".", None), errors="coerce")
    return pd.Series(vals.to_numpy(), index=pd.DatetimeIndex(pd.to_datetime(obs["date"])), name=series_id)


def first_releases(series_id: str, start: str) -> dict[str, str]:
    """The day FRED first had a value for each month from `start` (YYYY-MM) on, e.g. {"2026-11": "2026-12-04"}.

    A month without a value is left out, also one with an empty record only (October 2025, never published).
    """
    first = pd.Timestamp(start)
    # FRED answers HTTP 400 when the real-time period starts after today, so it starts a month before the first month asked for
    js = _get("series/observations", {"series_id": series_id, "observation_start": f"{first:%Y-%m-%d}",
                                      "realtime_start": f"{first - pd.DateOffset(months=1):%Y-%m-%d}", "realtime_end": "9999-12-31"})
    days: dict[str, str] = {}
    for o in js["observations"]:
        if o["value"] != ".":
            month = o["date"][:7]
            days[month] = min(o["realtime_start"], days.get(month, "9999"))
    return days
