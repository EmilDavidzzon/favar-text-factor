"""Daily update, run by GitHub Actions (.github/workflows/daily.yml) without Claude.

    python -m src.automation.daily
    python -m src.automation.daily --verdict

Steps, each isolated so that one failure keeps the last good data of the others:
  1. fetch_us, fetch_sweden, fetch_euro_area: FRED-MD (current and new vintages); Statistics Sweden, Riksbank,
     Eurostat, ECB and FRED for the Swedish panel; Eurostat and ECB for the euro area panel
  2. text: BIS speeches (the yearly bulk files, plus the BIS website for speeches published since the
     newest one in them, src/text/bis_listing.py), scored with the frozen pipeline; rebuild the monthly factors
  3. ledger: live forecasts at a new monthly origin, scores for outcomes that arrived
  4. monthly (only when a new FRED-MD vintage or a new Swedish month arrived): panels and FAVARs of both countries,
     published together or not at all: if one model fails, every result stays as it was
  5. report: generated tables and figures, site data; also whole or not at all
  6. pdf: the report itself; needs LaTeX, which the workflow installs before this script
Every run appends one line to reports/run_log.md and writes site/data/status.json. A failed step does not
fail the script, so the workflow commits what worked; its last step is --verdict, which reads status.json
and ends the job with an error if a step failed.
"""

from __future__ import annotations

import datetime as dt
import json
import shutil
import subprocess
import sys
import tempfile
import traceback
from contextlib import contextmanager
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
STATE = REPO / "live" / "state.json"
LOG = REPO / "reports" / "run_log.md"
STATUS = REPO / "site" / "data" / "status.json"
STEPS = ("fetch_us", "fetch_sweden", "fetch_euro_area", "text", "ledger", "monthly", "report", "pdf")   # functions below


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


@contextmanager
def all_or_nothing(*places: Path):
    """What the block writes in these files and folders stays only if the block gets to its end (audit finding G6)."""
    def files(p: Path) -> list[Path]:
        return [p] if p.is_file() else [f for f in p.rglob("*") if f.is_file()]
    with tempfile.TemporaryDirectory() as tmp:
        before = {f: Path(tmp) / str(i) for i, f in enumerate(f for p in places for f in files(p))}
        for f, copy in before.items():
            shutil.copy2(f, copy)
        try:
            yield
        except BaseException:
            for f in [f for p in places for f in files(p)]:
                if f not in before:
                    f.unlink()
            for f, copy in before.items():
                f.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(copy, f)
            raise


def fetch_us() -> None:
    from src.fetch import fred_md
    fred_md.main([])


def fetch_sweden() -> None:
    from src.fetch import sweden
    sweden.main()


def fetch_euro_area() -> None:
    from src.fetch import euro_area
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
    with all_or_nothing(REPO / "reports", STATE):
        run_sweden_panel.main()
        run_us_bbe.main([])
        run_sweden_favar.main([])   # re-applies the stability rule (decisions log, 2026-12-19)
        run_lp.main()
        run_text_favar.main([])
        STATE.parent.mkdir(exist_ok=True)
        STATE.write_text(json.dumps({"marks": new, "updated": dt.date.today().isoformat()}, indent=1) + "\n")


def report() -> None:
    from src.report import generate, site_data
    with all_or_nothing(REPO / "report" / "generated", REPO / "site" / "data"):
        generate.main()
        site_data.main()


def pdf() -> None:
    """If the report cannot be built, the page keeps the last PDF that could."""
    subprocess.run(["make", "-C", str(REPO / "report")], check=True)
    shutil.copy(REPO / "report" / "report.pdf", REPO / "site" / "report.pdf")


def verdict() -> int:
    """Exit code 1, with one error line per failed step for the Actions page, if a step of the last run failed."""
    bad = {k: v for k, v in json.loads(STATUS.read_text())["steps"].items() if not v["ok"]}
    for name, v in bad.items():
        print(f"::error::daily update, step {name}: {' '.join(v['error'].split())}")
    return 1 if bad else 0


def main(argv: list[str] | None = None) -> None:
    if "--verdict" in (sys.argv[1:] if argv is None else argv):
        if code := verdict():
            sys.exit(code)
        return
    status = {"run_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "steps": {}}
    old = json.loads(STATUS.read_text()).get("last_success", {}) if STATUS.exists() else {}
    status["last_success"] = {name: at for name, at in old.items() if name in STEPS}
    for name in STEPS:
        if step(name, globals()[name], status):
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
