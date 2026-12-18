"""Fetch the euro area panel for the foreign block (config/series_euro_area.yaml).

    python -m src.fetch.euro_area
"""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import yaml

from src.fetch.sweden import fetch_all

REPO = Path(__file__).resolve().parents[2]
CONFIG = REPO / "config" / "series_euro_area.yaml"
OUT = REPO / "data" / "processed" / "euro_area_levels.csv"
INFO = REPO / "data" / "processed" / "euro_area_fetch_info.json"


def main() -> None:
    cfg = yaml.safe_load(CONFIG.read_text())
    today = dt.date.today()
    levels, info = fetch_all(cfg, today)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    levels.to_csv(OUT)
    info["fetched"] = today.isoformat()
    INFO.write_text(json.dumps(info, indent=2))
    for c in levels:
        x = levels[c].dropna()
        print(f"{c:16s} {x.index.min():%Y-%m} {x.index.max():%Y-%m} {len(x)}")


if __name__ == "__main__":
    main()
