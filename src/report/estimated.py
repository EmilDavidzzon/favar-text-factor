"""When each group of models was last estimated: reports/results/estimated.json.

Every script that estimates a model calls note() once its results are written. The report prints these dates, because its
own build date changes every day while the estimates do not. The date is the real one also in a run on frozen files
(tools/frozen.py sets the date only for the modules that look for the files of a day).
"""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

FILE = Path(__file__).resolve().parents[2] / "reports" / "results" / "estimated.json"

# name in the file -> name in the report; the first four are run by the daily job when new monthly data have arrived
MONTHLY = {"us_replication": "the US replication", "sweden_favar": "the Swedish FAVARs", "local_projections": "the local projections",
           "speech_favar": "the models with speech factors"}
BY_HAND = {"us_extension": "the US extension", "one_step": "the one-step estimates", "sub_samples": "the 2-year-yield runs before and after 2015",
           "first_round": "the first-round runs of Table~\\ref{tab:firstround}", "added": "the other FAVARs of Appendix~\\ref{app:added}"}
PARTS = {**MONTHLY, **BY_HAND}


def note(part: str, file: Path | None = None) -> None:
    if part not in PARTS:
        raise ValueError(part)
    file = file or FILE
    dates = json.loads(file.read_text()) if file.exists() else {}
    dates[part] = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    file.write_text(json.dumps(dates, indent=1, sort_keys=True) + "\n")


def day(iso: str) -> str:
    """2026-12-22 as 22 December 2026."""
    d = dt.datetime.strptime(iso, "%Y-%m-%d")
    return f"{d.day} {d.strftime('%B %Y')}"


def join(words: list[str]) -> str:
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]


def main_date(dates: dict) -> str:
    """The last estimation of the models that the daily job keeps up to date."""
    return day(max(dates[p] for p in MONTHLY))


def sentence(dates: dict) -> str:
    """The days of the last estimation, oldest first, each with its models in brackets."""
    if set(dates) != set(PARTS):
        raise ValueError(f"estimated.json and the list of models differ: {sorted(set(dates) ^ set(PARTS))}")
    days = sorted(set(dates.values()))
    return join([f"{day(d)} ({join([PARTS[p] for p in PARTS if dates[p] == d])})" for d in days])
