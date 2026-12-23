"""Live forecast ledger (RUNBOOK section 8).

    python -m src.eval.live

At each new monthly origin the frozen models of config/preregistration.yaml write forecasts for every
target and horizon to live/forecasts.csv (append-only), before the outcome is published. When an
outcome becomes available, live/scores.csv gets one row per forecast. Each ledger row is hashed when
it is written (live/forecasts.sha256); tests/test_ledger.py fails if an existing row changes.

Units of the forecast column (live/README.md): ip and inflation are average annualised growth over the h months
ahead in per cent (1200 times the log change, divided by h); unemployment is the change in the rate over the h
months, in percentage points. None of them is a level.
"""

from __future__ import annotations

import csv
import datetime as dt
import hashlib
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from src.eval import run_forecasts as R

REPO = Path(__file__).resolve().parents[2]
LIVE = REPO / "live"
FCST = LIVE / "forecasts.csv"
HASH = LIVE / "forecasts.sha256"
SCORES = LIVE / "scores.csv"
FIELDS = ["country", "origin", "data_end", "target", "h", "model", "forecast", "input_sha256", "written_at"]
SCORE_FIELDS = ["country", "origin", "target", "h", "model", "forecast", "outcome", "error", "scored_at"]
MODELS = {"sweden": R.ALL, "us": [m for m in R.ALL if m != "FAVAR_TEXT"]}


class NoSpeechScores(RuntimeError):
    """The speech scores do not reach the origin, so the model with speeches has no forecast."""


def row_hash(row: dict) -> str:
    return hashlib.sha256("|".join(str(row[k]) for k in FIELDS).encode()).hexdigest()


def read_ledger() -> pd.DataFrame:
    return pd.read_csv(FCST, dtype=str) if FCST.exists() else pd.DataFrame(columns=FIELDS)


def append(rows: list[dict]) -> None:
    LIVE.mkdir(exist_ok=True)
    new_file = not FCST.exists()
    with FCST.open("a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new_file:
            w.writeheader()
        for r in rows:
            w.writerow(r)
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


def forecast_now(country: str) -> int:
    prereg = yaml.safe_load(R.PREREG.read_text())
    D = R.SwedenData(prereg) if country == "sweden" else R.UsData(prereg)
    if country == "sweden":
        D.end = latest_origin(country, D)
    origin = latest_origin(country, D)
    led = read_ledger()
    if ((led.country == country) & (led.origin == origin)).any():
        return 0
    d = D.at(pd.Timestamp(origin) if country == "sweden" else origin)
    now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    ih = input_hash(country, origin)
    rows = []
    t_truth = pd.Timestamp(origin) if country == "sweden" else d["date"]
    for tg in D.targets:
        for h in prereg["horizons"]:
            # targets are published on different dates: a forecast whose outcome is already out is not written
            if not np.isnan(D.truth(t_truth, tg, h)):
                continue
            hp = R.select_hp(d, tg, h)
            fc = R.forecasts(d, tg, h, hp, MODELS[country])
            for m in MODELS[country]:
                v = fc.get(m)
                if m == "FAVAR_TEXT" and (v is None or np.isnan(v)):
                    # a row never changes once it is written, so the whole origin waits for the scores
                    raise NoSpeechScores(f"{country} {origin}: no {m} forecast of {tg} at h = {h}, because the speech scores do not "
                                         "reach the origin; nothing written, the next run tries again")
                rows.append({"country": country, "origin": origin, "data_end": d["date"].strftime("%Y-%m"), "target": tg, "h": h,
                             "model": m, "forecast": "" if v is None or np.isnan(v) else f"{v:.6g}", "input_sha256": ih, "written_at": now})
    append(rows)
    return len(rows)


def score() -> int:
    led = read_ledger()
    if led.empty:
        return 0
    prereg = yaml.safe_load(R.PREREG.read_text())
    done = pd.read_csv(SCORES, dtype=str) if SCORES.exists() else pd.DataFrame(columns=SCORE_FIELDS)
    key = set(zip(done.country, done.origin, done.target, done.h, done.model))
    out = []
    now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    Ds = {}
    for _, r in led.iterrows():
        k = (r.country, r.origin, r.target, r.h, r.model)
        if k in key or r.forecast == "":
            continue
        if r.country not in Ds:
            Ds[r.country] = R.SwedenData(prereg) if r.country == "sweden" else R.UsData(prereg)
        D = Ds[r.country]
        t = pd.Timestamp(r.origin) if r.country == "sweden" else pd.Timestamp(r.data_end)
        y = D.truth(t, r.target, int(r.h))
        if np.isnan(y):
            continue
        f = float(r.forecast)
        out.append({"country": r.country, "origin": r.origin, "target": r.target, "h": r.h, "model": r.model,
                    "forecast": r.forecast, "outcome": f"{y:.6g}", "error": f"{y - f:.6g}", "scored_at": now})
    if out:
        new_file = not SCORES.exists()
        with SCORES.open("a", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=SCORE_FIELDS)
            if new_file:
                w.writeheader()
            w.writerows(out)
    return len(out)


def main() -> None:
    waiting = []
    for c in ("sweden", "us"):
        try:
            print(f"{c}: {forecast_now(c)} new forecasts")
        except NoSpeechScores as e:   # the other country and the scores do not wait
            waiting.append(str(e))
    print(f"scored: {score()}")
    if waiting:
        raise NoSpeechScores("; ".join(waiting))


if __name__ == "__main__":
    main()
