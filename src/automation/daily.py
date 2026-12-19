"""Daily update, run by GitHub Actions (.github/workflows/daily.yml) without Claude.

    python -m src.automation.daily

Steps, each isolated so that one failure keeps the last good data of the others:
  1. fetch: FRED-MD (current and new vintages), SCB, Riksbank, Eurostat, ECB
  2. text: BIS speeches (the yearly bulk files, plus the BIS website for speeches published since the
     newest one in them, src/text/bis_listing.py), scored with the frozen pipeline; rebuild the monthly factors
  3. ledger: live forecasts at a new monthly origin, scores for outcomes that arrived
  4. monthly (only when a new FRED-MD vintage or a new Swedish month arrived): panels and FAVARs
  5. report and site data
Every run appends one line to reports/run_log.md and writes site/data/status.json.
"""

from __future__ import annotations

import datetime as dt
import json
import traceback
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
STATE = REPO / "live" / "state.json"
LOG = REPO / "reports" / "run_log.md"
STATUS = REPO / "site" / "data" / "status.json"


def step(name: str, fn, status: dict) -> bool:
    try:
        fn()
        status["steps"][name] = {"ok": True, "at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")}
        return True
    except Exception as e:  # keep going; the site shows the failure date
        status["steps"][name] = {"ok": False, "at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
                                 "error": f"{type(e).__name__}: {e}"[:300]}
        traceback.print_exc()
        return False


def fetch_all() -> None:
    from src.fetch import euro_area, fred_md, sweden
    fred_md.main([])
    sweden.main()
    euro_area.main()


def text() -> None:
    from src.text import run_text, validate
    run_text.main([])
    validate.main()


def ledger() -> None:
    from src.eval import live
    live.main()


def data_marks() -> dict:
    import pandas as pd
    from src.fetch import fred_md
    lv = pd.read_csv(REPO / "data" / "processed" / "sweden_levels.csv", index_col=0, parse_dates=True)
    return {"fred_md_vintage": max(fred_md.list_vintages()), "sweden_last_cpif": str(lv["CPIF"].last_valid_index().date())}


def monthly() -> None:
    old = json.loads(STATE.read_text()) if STATE.exists() else {}
    new = data_marks()
    if old.get("marks") == new:
        print("no new monthly data; FAVARs not re-estimated")
        return
    from src.models import run_lp, run_sweden_favar, run_text_favar, run_us_bbe
    from src.panel import run_sweden_panel
    run_sweden_panel.main()
    run_us_bbe.main()
    run_sweden_favar.main([])   # re-applies the stability rule (decisions log, 2026-12-19)
    run_lp.main()
    run_text_favar.main()
    STATE.parent.mkdir(exist_ok=True)
    STATE.write_text(json.dumps({"marks": new, "updated": dt.date.today().isoformat()}, indent=1) + "\n")


def report() -> None:
    from src.report import generate, site_data
    generate.main()
    site_data.main()


def main() -> None:
    status = {"run_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "steps": {}}
    if STATUS.exists():
        status["last_success"] = json.loads(STATUS.read_text()).get("last_success", {})
    else:
        status["last_success"] = {}
    for name, fn in (("fetch", fetch_all), ("text", text), ("ledger", ledger), ("monthly", monthly), ("report", report)):
        if step(name, fn, status):
            status["last_success"][name] = status["steps"][name]["at"]
    STATUS.parent.mkdir(parents=True, exist_ok=True)
    STATUS.write_text(json.dumps(status, indent=1) + "\n")
    ok = [k for k, v in status["steps"].items() if v["ok"]]
    bad = [k for k, v in status["steps"].items() if not v["ok"]]
    line = f"- {status['run_at']}: ok {', '.join(ok) or 'none'}" + (f"; failed {', '.join(bad)}" if bad else "") + "\n"
    if not LOG.exists():
        LOG.write_text("# Run log\n\nOne line per automated run (GitHub Actions).\n\n")
    with LOG.open("a") as f:
        f.write(line)
    print(line.strip())


if __name__ == "__main__":
    main()
