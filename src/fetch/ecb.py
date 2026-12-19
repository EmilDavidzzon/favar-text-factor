"""ECB Data Portal API (data-api.ecb.europa.eu), CSV format.

Series are addressed as "<flow>/<key>", e.g. "FM/M.U2.EUR.RT.MM.EURIBOR3MD_.HSTA". Daily and
business-day series are averaged to months; the current month is dropped. Raw responses are cached
under data/raw/ecb/<date>/ and listed in the manifest.
"""

from __future__ import annotations

import datetime as dt
import io
import time

import pandas as pd
import requests

from src.fetch.cache import RAW_ROOT, cached_today, save_raw

BASE = "https://data-api.ecb.europa.eu/service/data/"
SOURCE = "ecb"
MIN_INTERVAL = 1.0
_last = [0.0]


class EcbError(RuntimeError):
    pass


def _get(url: str, params: dict) -> requests.Response:
    for attempt in range(4):
        wait = MIN_INTERVAL - (time.monotonic() - _last[0])
        if wait > 0:
            time.sleep(wait)
        try:
            r = requests.get(url, params=params, timeout=120)
        finally:
            _last[0] = time.monotonic()
        if r.status_code == 200:
            return r
        if r.status_code not in (429, 500, 502, 503, 504):
            break
        time.sleep(2 ** (attempt + 1))
    raise EcbError(f"ECB {url} failed: HTTP {r.status_code}")


def fetch_series(series: str, today: dt.date | None = None, raw_root=RAW_ROOT, daily: bool = False) -> pd.Series:
    """Monthly series; daily series are averaged by month unless daily=True."""
    today = today or dt.date.today()
    fname = series.replace("/", "__") + ".csv"
    cached = cached_today(SOURCE, fname, today, raw_root=raw_root)
    url = BASE + series
    params = {"format": "csvdata", "detail": "dataonly"}
    if cached is not None:
        text = cached.read_text()
    else:
        r = _get(url, params)
        text = r.text
        save_raw(SOURCE, fname, r.content, r.url, "series", today, raw_root=raw_root)
    df = pd.read_csv(io.StringIO(text))
    if df.empty:
        raise EcbError(f"ECB {series}: no observations")
    t = df["TIME_PERIOD"].astype(str)
    v = pd.to_numeric(df["OBS_VALUE"], errors="coerce").to_numpy()
    if t.str.match(r"^\d{4}-\d{2}$").all():
        return pd.Series(v, index=pd.DatetimeIndex(pd.to_datetime(t, format="%Y-%m")), name=series).sort_index()
    obs = pd.Series(v, index=pd.DatetimeIndex(pd.to_datetime(t)), name=series).sort_index()
    if daily:
        return obs
    daily = obs
    cur = pd.Timestamp(today).to_period("M")
    daily = daily[daily.index.to_period("M") < cur]
    m = daily.groupby(daily.index.to_period("M")).mean()
    m.index = m.index.to_timestamp()
    return m
