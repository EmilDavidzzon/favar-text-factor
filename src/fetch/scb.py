"""Statistics Sweden (SCB) PxWeb API, version 1 (api.scb.se/OV0104/v1/doris/en/ssd/).

A table is addressed by its path in SCB's subject tree, e.g.
``NV/NV0402/NV0402A/IPI2010KedjM``. A query selects values for each
variable; the response is JSON-stat 2.0. SCB allows about 10 calls per 10
seconds per IP, so calls are spaced by at least 1.1 seconds; timeouts and 429
or 5xx responses are tried again (src/fetch/retry.py). So is 400: on 28 December
2026 SCB refused requests with "400 Bad Request" that it answered when they were
made again, for a different table in each of two runs.

Each response is saved under data/raw/scb/<download date>/ together with the
query that produced it, and reused if the same query was already made today.
"""

from __future__ import annotations

import datetime as dt
import json
import time

import numpy as np
import pandas as pd
import requests

from src.fetch.cache import RAW_ROOT, cached_today, query_key, save_raw
from src.fetch.retry import PASSING, with_retries

BASE = "https://api.scb.se/OV0104/v1/doris/en/ssd/"
SOURCE = "scb"
MIN_INTERVAL = 1.1
_last_call = [0.0]


class ScbError(RuntimeError):
    pass


def _pace() -> None:
    wait = MIN_INTERVAL - (time.monotonic() - _last_call[0])
    if wait > 0:
        time.sleep(wait)
    _last_call[0] = time.monotonic()


def _request(session: requests.Session, method: str, url: str, **kw) -> requests.Response:
    def send():
        _pace()
        return session.request(method, url, timeout=120, **kw)
    r = with_retries(send, tries=5, wait=10, passing=(400, *PASSING))   # a query that is really wrong still fails, 100 s later
    if not r.ok:
        raise ScbError(f"SCB {method} {url} failed: {r.status_code} {r.text[:200]}")
    return r


def table_metadata(path: str, session: requests.Session | None = None) -> dict:
    session = session or requests.Session()
    return _request(session, "GET", BASE + path).json()


def parse_jsonstat2(js: dict) -> pd.DataFrame:
    """Flatten a JSON-stat 2.0 dataset into a long frame: one column per dimension plus 'value'.

    Values are stored row-major with the last dimension varying fastest.
    """
    ids, sizes = js["id"], js["size"]
    codes = []
    for d in ids:
        idx = js["dimension"][d]["category"]["index"]
        order = sorted(idx, key=idx.get) if isinstance(idx, dict) else list(idx)
        codes.append(order)
    n = int(np.prod(sizes))
    raw = js["value"]
    if isinstance(raw, dict):  # sparse form: {"position": value}
        values = np.full(n, np.nan)
        for k, v in raw.items():
            values[int(k)] = np.nan if v is None else v
    else:
        values = np.array([np.nan if v is None else v for v in raw], dtype=float)
    if len(values) != n:
        raise ScbError(f"JSON-stat size mismatch: {len(values)} values for sizes {sizes}")
    grid = pd.MultiIndex.from_product(codes, names=ids).to_frame(index=False)
    grid["value"] = values
    return grid


def fetch_table(path: str, selection: dict[str, list[str]], today: dt.date | None = None,
                session: requests.Session | None = None, raw_root=RAW_ROOT) -> tuple[pd.DataFrame, str]:
    """Query a table. `selection` maps variable code -> list of value codes; time is always all values.

    Returns (long frame, raw file name).
    """
    today = today or dt.date.today()
    session = session or requests.Session()
    url = BASE + path
    meta = table_metadata(path, session)
    query = {"query": [], "response": {"format": "json-stat2"}}
    for v in meta["variables"]:
        code = v["code"]
        if v.get("time") or code.lower() == "tid":
            continue
        if code not in selection:
            raise ScbError(f"{path}: no selection given for variable {code}")
        bad = [x for x in selection[code] if x not in v["values"]]
        if bad:
            raise ScbError(f"{path}: values {bad} not in variable {code}")
        query["query"].append({"code": code, "selection": {"filter": "item", "values": list(selection[code])}})
    unknown = set(selection) - {v["code"] for v in meta["variables"]}
    if unknown:
        raise ScbError(f"{path}: unknown variables {sorted(unknown)}")
    fname = path.replace("/", "_") + f"__{query_key(url, query)}.json"
    cached = cached_today(SOURCE, fname, today, raw_root)
    if cached is not None:
        js = json.loads(cached.read_text())
    else:
        r = _request(session, "POST", url, json=query)
        js = r.json()
        save_raw(SOURCE, fname, r.content, url, "table", today, vintage=meta.get("updated", "")[:10]
                 if isinstance(meta.get("updated"), str) else "", raw_root=raw_root)
        (raw_root / SOURCE / today.isoformat() / (fname[:-5] + ".query.json")).write_text(json.dumps(query, indent=1))
    return parse_jsonstat2(js), fname


def monthly_index(codes: pd.Series) -> pd.DatetimeIndex:
    """'2001M01' -> month-start timestamps."""
    s = codes.astype(str)
    if not s.str.match(r"^\d{4}M\d{2}$").all():
        raise ScbError(f"Not monthly time codes, e.g. {s.iloc[0]}")
    return pd.DatetimeIndex(pd.to_datetime(s.str.replace("M", "-"), format="%Y-%m"))


# ---------------------------------------------------------------- table notes (v2 beta API)
V2 = "https://api.scb.se/ov0104/v2beta/api/v2/"


def table_notes(path: str, today: dt.date | None = None, session: requests.Session | None = None,
                raw_root=RAW_ROOT) -> dict:
    """Notes SCB attaches to a table, read from the v2 beta API (v1 does not serve them).

    The v2 API uses different table ids, so the match is made on the folder path, the
    dimension codes and the number of time periods. Returns
    {"v2_id", "label", "notes", "matched_on"}; v2_id is None if no table matched.
    """
    today = today or dt.date.today()
    session = session or requests.Session()
    name = path.split("/")[-1]
    folders = path.split("/")[:-1]
    v1 = table_metadata(path, session)
    v1_dims = {v["code"] for v in v1["variables"]}
    v1_periods = len(next(v for v in v1["variables"] if v.get("time") or v["code"].lower() == "tid")["values"])
    found = _request(session, "GET", V2 + "tables", params={"query": name, "lang": "en", "pageSize": 50}).json()
    best = None
    for t in found.get("tables", []):
        tpaths = [[p["id"] for p in tp] for tp in t.get("paths", [])]
        if folders not in tpaths:
            continue
        m = _request(session, "GET", V2 + f"tables/{t['id']}/metadata", params={"lang": "en"}).json()
        dims = set(m["id"])
        periods = m["size"][m["id"].index("Tid")] if "Tid" in m["id"] else -1
        if dims == v1_dims and abs(periods - v1_periods) <= 1:
            best = (t, m)
            break
    if best is None:
        return {"v2_id": None, "label": None, "notes": [], "matched_on": "no match"}
    t, m = best
    content = json.dumps(m, ensure_ascii=False).encode()
    fname = f"notes_{name}__{t['id']}.json"
    if cached_today(SOURCE, fname, today, raw_root) is None:
        save_raw(SOURCE, fname, content, V2 + f"tables/{t['id']}/metadata", "notes", today, raw_root=raw_root)
    notes = [n if isinstance(n, str) else n.get("value", str(n)) for n in (m.get("note") or [])]
    return {"v2_id": t["id"], "label": t["label"], "notes": notes, "matched_on": "folder, dimensions, periods"}
