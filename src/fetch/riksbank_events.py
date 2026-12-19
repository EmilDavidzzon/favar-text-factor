"""Riksbank monetary policy event study database (high-frequency surprises), riksbank.se.

The database that accompanies Riksbank Working Paper 445: event-level changes in swap rates
(1 month to 10 years), the krona and the stock index around Riksbank announcements. It does not
contain the paper's target and path factors.

    from src.fetch.riksbank_events import fetch_events, monthly_instrument
"""

from __future__ import annotations

import datetime as dt
import io

import numpy as np
import pandas as pd
import requests

from src.fetch.cache import RAW_ROOT, cached_today, save_raw

URL = ("https://www.riksbank.se/globalassets/media/forskning/databas---event-studies-of-swedish-monetary-policy/"
       "database-for-event-studies-of-swedish-monetary-policy.xlsx")
PAGE = "https://www.riksbank.se/en-gb/about-the-riksbank/the-tasks-of-the-riksbank/research/database-for-event-studies-of-swedish-monetary-policy/"
SOURCE = "riksbank_events"


def fetch_events(today: dt.date | None = None, raw_root=RAW_ROOT) -> pd.DataFrame:
    today = today or dt.date.today()
    fname = "database-for-event-studies-of-swedish-monetary-policy.xlsx"
    hit = cached_today(SOURCE, fname, today, raw_root=raw_root)
    if hit is not None:
        content = hit.read_bytes()
    else:
        old = sorted((raw_root / SOURCE).glob(f"*/{fname}")) if (raw_root / SOURCE).exists() else []
        try:
            r = requests.get(URL, timeout=120)
            r.raise_for_status()
            content = r.content
            save_raw(SOURCE, fname, content, URL, "events", today, raw_root=raw_root)
        except requests.RequestException:
            if not old:
                raise
            content = old[-1].read_bytes()
    df = pd.read_excel(io.BytesIO(content), sheet_name="Database")
    df["Date"] = pd.to_datetime(df["Date"])
    return df


def monthly_instrument(events: pd.DataFrame, column: str = "2yr") -> pd.Series:
    """Surprises summed over each month (as in WP 445); zero in months without an event, from the
    first to the last event month; missing outside that range."""
    s = pd.to_numeric(events[column], errors="coerce").fillna(0.0)
    m = s.groupby(events["Date"].dt.to_period("M")).sum()
    idx = pd.period_range(m.index.min(), m.index.max(), freq="M")
    out = m.reindex(idx, fill_value=0.0)
    out.index = out.index.to_timestamp()
    out.name = f"HF_{column}"
    return out.astype(float)
