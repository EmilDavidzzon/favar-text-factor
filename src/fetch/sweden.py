"""Fetch every series in config/series_sweden.yaml and return monthly levels.

SCB queries are grouped by table (one POST per table); Riksbank series are
fetched one by one and averaged to months. Splices and derived spreads are
built here, on monthly levels, before any seasonal adjustment or
transformation.

Usage: python -m src.fetch.sweden   (writes data/processed/sweden_levels.csv)
"""

from __future__ import annotations

import datetime as dt
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
import requests
import yaml

from src.fetch import ecb, eurostat, fred_api, riksbank, scb

REPO = Path(__file__).resolve().parents[2]
CONFIG = REPO / "config" / "series_sweden.yaml"
OUT = REPO / "data" / "processed" / "sweden_levels.csv"
INFO = REPO / "data" / "processed" / "sweden_fetch_info.json"


def _scb_specs(series: list[dict]) -> list[dict]:
    """Every (table, select, fallback) the config needs, including splice parts."""
    specs = []
    for s in series:
        if s["source"] == "scb":
            specs.append({"id": s["id"], "table": s["table"], "select": s["select"], "fallback": s.get("fallback")})
        elif s["source"] == "splice":
            for i, p in enumerate(s["parts"]):
                specs.append({"id": f"{s['id']}#part{i}", "table": p["table"], "select": p["select"],
                              "fallback": p.get("fallback")})
    return specs


def extract(frame: pd.DataFrame, select: dict, fallback: dict | None = None, time_col: str = "Tid",
            to_index=scb.monthly_index) -> pd.Series:
    """Pick one series from a long frame; fill its gaps from the fallback selection if given."""
    def pick(sel):
        mask = np.ones(len(frame), dtype=bool)
        for k, v in sel.items():
            mask &= frame[k].astype(str).to_numpy() == str(v)
        sub = frame.loc[mask]
        if sub.empty:
            raise KeyError(f"No rows for selection {sel}")
        out = pd.Series(sub["value"].to_numpy(), index=to_index(sub[time_col]))
        return out.sort_index()
    s = pick(select)
    if fallback:
        alt = pick({**select, **fallback})
        s = s.reindex(s.index.union(alt.index))
        s = s.fillna(alt.reindex(s.index))
    return s


def splice(old: pd.Series, new: pd.Series) -> tuple[pd.Series, dict]:
    """Rescale `old` to `new` with the mean ratio over their overlap; use `new` wherever it exists."""
    old, new = old.dropna(), new.dropna()
    overlap = old.index.intersection(new.index)
    if len(overlap) == 0:
        raise ValueError("Splice parts do not overlap")
    ratio = float((new.loc[overlap] / old.loc[overlap]).mean())
    ratio_sd = float((new.loc[overlap] / old.loc[overlap]).std()) if len(overlap) > 1 else 0.0
    out = pd.concat([old[old.index < new.index.min()] * ratio, new]).sort_index()
    info = {"overlap": [str(overlap.min().date()), str(overlap.max().date())], "months": len(overlap),
            "ratio": round(ratio, 6), "ratio_sd": round(ratio_sd, 6)}
    return out, info


def fetch_all(cfg: dict, today: dt.date | None = None) -> tuple[pd.DataFrame, dict]:
    today = today or dt.date.today()
    series = cfg["series"]
    session = requests.Session()
    levels: dict[str, pd.Series] = {}
    info: dict = {"splices": {}, "scb_files": {}, "riksbank_files": {}}

    # SCB: one query per table with every value any series needs.
    specs = _scb_specs(series)
    by_table: dict[str, dict[str, set]] = defaultdict(lambda: defaultdict(set))
    for sp in specs:
        for sel in (sp["select"], sp["fallback"] or {}):  # both, so the fallback never replaces the primary
            for k, v in sel.items():
                by_table[sp["table"]][k].add(str(v))
    frames = {}
    for table, sel in by_table.items():
        frame, fname = scb.fetch_table(table, {k: sorted(v) for k, v in sel.items()}, today=today, session=session)
        frames[table] = frame
        info["scb_files"][table] = fname
    raw: dict[str, pd.Series] = {sp["id"]: extract(frames[sp["table"]], sp["select"], sp["fallback"]) for sp in specs}

    # Eurostat: one query per dataset (geo=SE plus every value the series need).
    eu_frames = {}
    eu_needs: dict[str, dict[str, set]] = defaultdict(lambda: defaultdict(set))
    for s in series:
        if s["source"] == "eurostat":
            for k, v in {"geo": s.get("geo", cfg.get("geo", "SE")), **s["select"]}.items():
                eu_needs[s["dataset"]][k].add(str(v))
    for ds, sel in eu_needs.items():
        params = {k: sorted(v) for k, v in sel.items()}
        params.setdefault("geo", [cfg.get("geo", "SE")])
        eu_frames[ds] = eurostat.fetch_dataset(ds, params, today=today)
        info.setdefault("eurostat_datasets", []).append(ds)

    for s in series:
        sid = s["id"]
        if s["source"] == "eurostat":
            levels[sid] = extract(eu_frames[s["dataset"]], {"geo": s.get("geo", cfg.get("geo", "SE")), **s["select"]},
                                  time_col="time", to_index=eurostat.monthly_index).dropna()
        elif s["source"] == "scb":
            levels[sid] = raw[sid]
        elif s["source"] == "splice":
            parts = [raw[f"{sid}#part{i}"] for i in range(len(s["parts"]))]
            out = parts[0]
            for nxt in parts[1:]:
                out, sinfo = splice(out, nxt)
                info["splices"][sid] = sinfo
            levels[sid] = out
        elif s["source"] == "riksbank":
            _, monthly = riksbank.fetch_series(s["series"], start="1990-01-01", today=today, session=session)
            levels[sid] = monthly
            info["riksbank_files"][sid] = s["series"]
        elif s["source"] == "ecb":
            levels[sid] = ecb.fetch_series(s["series"], today=today).dropna()
            info.setdefault("ecb_series", {})[sid] = s["series"]
        elif s["source"] == "fred":
            x = fred_api.fetch_series(s["series"], today=today).dropna()
            x.index = x.index.to_period("M").to_timestamp()
            levels[sid] = x
            info.setdefault("fred_series", {})[sid] = s["series"]
    for s in series:
        if s["source"] == "derived":
            a, b = s["diff"]
            levels[s["id"]] = (levels[a] - levels[b]).dropna()
    df = pd.DataFrame(levels).sort_index()
    df.index.name = "date"
    return df[[s["id"] for s in series]], info


def main() -> None:
    cfg = yaml.safe_load(CONFIG.read_text())
    df, info = fetch_all(cfg)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT)
    INFO.write_text(json.dumps({**info, "fetched": dt.date.today().isoformat()}, indent=1))
    print(f"{df.shape[1]} series, {df.index.min().date()} to {df.index.max().date()} -> {OUT.relative_to(REPO)}")
    for k, v in info["splices"].items():
        print("splice", k, v)


if __name__ == "__main__":
    main()
