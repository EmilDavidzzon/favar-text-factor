"""Live forecast ledger.

    python -m src.eval.live

At each new monthly origin the frozen models of config/preregistration.yaml write forecasts for every
target and horizon to live/forecasts.csv (append-only), before the outcome is published. When an
outcome becomes available, live/scores.csv gets one row per forecast. Each ledger row is hashed when
it is written (live/forecasts.sha256); src/eval/check_ledger.py compares the files with the last commit.

A row counts only if it was written before the outcome's first release (docs/SPEC.md, 2026-12-23). For Sweden
the data the run has just downloaded show whether the outcome is out. The FRED-MD file behind a US forecast can
be older than the release, so FRED is asked for the day; live/first_releases.csv keeps the days found.

Units of the forecast column (live/README.md): ip and inflation are average annualised growth over the h months
ahead in per cent (1200 times the log change, divided by h); unemployment is the change in the rate over the h
months, in percentage points. None of them is a level.
"""

from __future__ import annotations

import csv
import datetime as dt
import hashlib
import traceback
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from src.eval import run_forecasts as R
from src.fetch import fred_api

REPO = Path(__file__).resolve().parents[2]
LIVE = REPO / "live"
FCST = LIVE / "forecasts.csv"
HASH = LIVE / "forecasts.sha256"
SCORES = LIVE / "scores.csv"
RELEASES = LIVE / "first_releases.csv"
FIELDS = ["country", "origin", "data_end", "target", "h", "model", "forecast", "input_sha256", "written_at"]
SCORE_FIELDS = ["country", "origin", "target", "h", "model", "forecast", "outcome", "error", "scored_at"]
RELEASE_FIELDS = ["series", "month", "first_release"]
MODELS = {"sweden": R.ALL, "us": [m for m in R.ALL if m != "FAVAR_TEXT"]}
CYCLE = 12   # origins that share one choice of hyperparameters, as in run_forecasts.run


class NoSpeechScores(RuntimeError):
    """The speech scores do not reach the origin, so the model with speeches has no forecast."""


def row_hash(row: dict) -> str:
    return hashlib.sha256("|".join(str(row[k]) for k in FIELDS).encode()).hexdigest()


def read_ledger() -> pd.DataFrame:
    return pd.read_csv(FCST, dtype=str) if FCST.exists() else pd.DataFrame(columns=FIELDS)


def add_rows(path: Path, fields: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(exist_ok=True)
    new_file = not path.exists()
    with path.open("a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        if new_file:
            w.writeheader()
        w.writerows(rows)


def append(rows: list[dict]) -> None:
    add_rows(FCST, FIELDS, rows)
    with HASH.open("a") as f:
        for r in rows:
            f.write(row_hash({k: str(r[k]) for k in FIELDS}) + "\n")


def input_hash(country: str, origin: str) -> str:
    if country == "sweden":
        p = REPO / "data" / "processed" / "sweden_levels.csv"
        return hashlib.sha256(p.read_bytes()).hexdigest()
    from src.fetch import fred_md
    v = fred_md.list_vintages()[origin][0]
    return hashlib.sha256(Path(v).read_bytes()).hexdigest()


def latest_origin(country: str, D) -> str:
    if country == "sweden":
        lv = D.lv
        need = list(D.targets.values())
        last = min(lv[c].last_valid_index() for c in need)  # slow targets: origin is the month after the last target
        return (last + pd.DateOffset(months=1)).strftime("%Y-%m")
    return D.origins()[-1]


def settings_origin(country: str, origin: str, prereg: dict) -> str:
    """The origin whose data choose the hyperparameters: the first of its cycle of 12, counted from the first origin of the
    backtest, as in run_forecasts.run. The first 164 rows (origin 2026-11) chose at their own origin (audit finding A9)."""
    s = prereg["samples"][country]
    first = pd.Period(s["evaluation_from"] if country == "sweden" else s["first_origin_vintage"], "M")
    return str(first + (pd.Period(origin, "M") - first).n // CYCLE * CYCLE)


def outcome_month(data_end: str, h: int | str) -> str:
    """The last month of a US forecast. The outcome is out when this month has a value."""
    return str(pd.Period(data_end, "M") + int(h))


def check_us_series(D, origin: str) -> None:
    """The frozen US models need the series they had: every one that the last monthly run used has to be in the new file."""
    from src.models.run_us_bbe import check_series
    check_series(D.fred_md.load_vintage(origin)[0].columns)


def release_dates(wanted: set[tuple[str, str]]) -> dict[tuple[str, str], str]:
    """(US series, month) -> the day of its first release, for the months that have one.

    A day once found is kept in live/first_releases.csv, so later runs count the same rows without asking again."""
    kept = pd.read_csv(RELEASES, dtype=str) if RELEASES.exists() else pd.DataFrame(columns=RELEASE_FIELDS)
    days = dict(zip(zip(kept.series, kept.month), kept.first_release))
    new = []
    for series in sorted({s for s, _ in wanted}):
        months = sorted(m for s, m in wanted if s == series and (s, m) not in days)
        if months:
            found = fred_api.first_releases(series, months[0])
            new += [{"series": series, "month": m, "first_release": found[m]} for m in months if m in found]
    if new:
        add_rows(RELEASES, RELEASE_FIELDS, new)
    return {**days, **{(r["series"], r["month"]): r["first_release"] for r in new}}


def forecast_now(country: str) -> int:
    prereg = yaml.safe_load(R.PREREG.read_text())
    D = R.SwedenData(prereg) if country == "sweden" else R.UsData(prereg)
    if country == "sweden":
        D.end = latest_origin(country, D)
    origin = latest_origin(country, D)
    led = read_ledger()
    last = max(led.origin[led.country == country], default="")
    if origin == last:
        return 0
    if origin < last:   # rows for an old origin would come after its outcomes
        raise RuntimeError(f"the data now end at origin {origin}, before the last one in the ledger, {last}; nothing written")
    if country == "us":
        check_us_series(D, origin)
    key = pd.Timestamp if country == "sweden" else str
    d = D.at(key(origin))
    chosen = settings_origin(country, origin, prereg)
    d_hp = d if chosen == origin else D.at(key(chosen))
    ih = input_hash(country, origin)
    data_end = d["date"].strftime("%Y-%m")
    t_truth = pd.Timestamp(origin) if country == "sweden" else d["date"]
    out = release_dates({(s, outcome_month(data_end, h)) for s in D.targets.values() for h in prereg["horizons"]}) if country == "us" else {}
    rows = []
    for tg in D.targets:
        for h in prereg["horizons"]:
            # targets are published on different dates: a forecast whose outcome is already out is not written
            if not np.isnan(D.truth(t_truth, tg, h)) or (D.targets[tg], outcome_month(data_end, h)) in out:
                continue
            hp = R.select_hp(d_hp, tg, h)
            fc = R.forecasts(d, tg, h, hp, MODELS[country])
            for m in MODELS[country]:
                v = fc.get(m)
                if m == "FAVAR_TEXT" and (v is None or np.isnan(v)):
                    # a row never changes once it is written, so the whole origin waits for the scores
                    raise NoSpeechScores(f"{country} {origin}: no {m} forecast of {tg} at h = {h}, because the speech scores do not "
                                         "reach the origin; nothing written, the next run tries again")
                rows.append({"country": country, "origin": origin, "data_end": data_end, "target": tg, "h": h,
                             "model": m, "forecast": "" if v is None or np.isnan(v) else f"{v:.6g}", "input_sha256": ih})
    if rows:
        now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        append([{**r, "written_at": now} for r in rows])
    return len(rows)


def score() -> int:
    """Score every forecast whose outcome is in the data, once. A US row from the day of the outcome's first release or later
    gets no score; the day itself is left out because FRED gives no hour."""
    led = read_ledger()
    if led.empty:
        return 0
    prereg = yaml.safe_load(R.PREREG.read_text())
    done = pd.read_csv(SCORES, dtype=str) if SCORES.exists() else pd.DataFrame(columns=SCORE_FIELDS)
    key = set(zip(done.country, done.origin, done.target, done.h, done.model))
    Ds, ready = {}, []
    for _, r in led.iterrows():
        if (r.country, r.origin, r.target, r.h, r.model) in key or pd.isna(r.forecast) or r.forecast == "":
            continue
        if r.country not in Ds:
            Ds[r.country] = R.SwedenData(prereg) if r.country == "sweden" else R.UsData(prereg)
        t = pd.Timestamp(r.origin) if r.country == "sweden" else pd.Timestamp(r.data_end)
        y = Ds[r.country].truth(t, r.target, int(r.h))
        if not np.isnan(y):
            ready.append((r, y, (Ds[r.country].targets[r.target], outcome_month(r.data_end, r.h)) if r.country == "us" else None))
    days, problem = {}, None
    try:
        days = release_dates({k for _, _, k in ready if k})
    except fred_api.FredApiError as e:   # the Swedish rows do not wait; the US rows are tried again by the next run
        problem = e
    now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    out = []
    for r, y, k in ready:
        if k and k not in days:
            problem = problem or RuntimeError(f"FRED gives no release day for {k[0]} in {k[1]}, so its forecasts are not scored")
            continue
        if k and r.written_at[:10] >= days[k]:
            continue
        out.append({"country": r.country, "origin": r.origin, "target": r.target, "h": r.h, "model": r.model,
                    "forecast": r.forecast, "outcome": f"{y:.6g}", "error": f"{y - float(r.forecast):.6g}", "scored_at": now})
    if out:
        add_rows(SCORES, SCORE_FIELDS, out)
    if problem:
        raise problem
    return len(out)


def main() -> None:
    """Sweden, the US and the scores on their own: what fails is reported at the end and tried again by the next run."""
    failed = []
    for name, fn in (("sweden", lambda: forecast_now("sweden")), ("us", lambda: forecast_now("us")), ("scores", score)):
        try:
            print(f"{name}: {fn()} new rows")
        except Exception as e:
            traceback.print_exc()
            failed.append(f"{name}: {type(e).__name__}: {e}")
    if failed:
        raise RuntimeError("; ".join(failed))


if __name__ == "__main__":
    main()
