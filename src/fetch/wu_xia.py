"""Wu-Xia shadow federal funds rate (Federal Reserve Bank of Atlanta), monthly.

    from src.fetch.wu_xia import fetch_series
"""

from __future__ import annotations

import datetime as dt
import io

import pandas as pd
import requests

from src.fetch.cache import RAW_ROOT, cached_today, save_raw
from src.fetch.retry import with_retries

URL = ("https://www.atlantafed.org/-/media/Project/Atlanta/FRBA/Documents/research-and-data/data/"
       "wu-xia-shadow-federal-funds-rate/WuXiaShadowRate.xlsx")
SOURCE = "atlantafed"


def _get() -> bytes:
    r = with_retries(lambda: requests.get(URL, timeout=120))
    r.raise_for_status()
    return r.content


def fetch_series(today: dt.date | None = None, raw_root=RAW_ROOT) -> pd.Series:
    today = today or dt.date.today()
    fname = "WuXiaShadowRate.xlsx"
    hit = cached_today(SOURCE, fname, today, raw_root=raw_root)
    if hit is not None:
        content = hit.read_bytes()
    else:
        content = _get()
        save_raw(SOURCE, fname, content, URL, "series", today, raw_root=raw_root)
    df = pd.read_excel(io.BytesIO(content), header=None)
    head = [str(x).lower() for x in df.iloc[0]]
    c_ffr = next(i for i, h in enumerate(head) if "effective federal funds" in h)
    c_wx = next(i for i, h in enumerate(head) if "shadow" in h)
    d = pd.to_datetime(df.iloc[1:, 0], errors="coerce")
    ffr = pd.to_numeric(df.iloc[1:, c_ffr], errors="coerce")
    wx = pd.to_numeric(df.iloc[1:, c_wx], errors="coerce")
    # The file gives the shadow rate only when the lower bound binds; otherwise the effective funds rate
    # (both at the last business day of the month). The combined series is the Wu-Xia policy measure.
    v = wx.where(wx.notna(), ffr)
    ok = d.notna() & v.notna()
    out = pd.Series(v[ok].to_numpy(dtype=float), index=pd.DatetimeIndex(d[ok]).to_period("M").to_timestamp(), name="WUXIA")
    return out[~out.index.duplicated()].sort_index()
