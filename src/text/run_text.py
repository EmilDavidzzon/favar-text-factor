"""Score all speeches and build the monthly text factors (Phase 4).

    python -m src.text.run_text [--no-finbert] [--years 2024 2025]

Writes (committed, no speech text):
  data/scores/speech_scores.csv     one row per speech: metadata, dictionary scores, FinBERT tone
  data/scores/finbert/<year>.csv    FinBERT tone per speech, cached by year so runs can resume
  data/scores/monthly_factors.csv   per institution and month: mean scores, speech count, carried-forward flag
"""

from __future__ import annotations

import argparse
import datetime as dt
from pathlib import Path

import numpy as np
import pandas as pd

from src.text import bis, score

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "data" / "scores"
FB = OUT / "finbert"
MIN_TOKENS = 300
META_COLS = ["speech_id", "url", "institution", "speech_date", "date_source", "title", "english", "n_tokens"]


def corpus() -> pd.DataFrame:
    c = bis.load_corpus()
    c["speech_date"] = pd.to_datetime(c["speech_date"])
    return c


def dictionary_table(c: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for _, r in c.iterrows():
        d = score.dictionary_scores(r["text"])
        rows.append({"speech_id": r["speech_id"], **{k: d[k] for k in ("hawk", "hawk_h", "hawk_d", "no_signal", "uncert_raw")},
                     "n_tokens": d["n_tokens"]})
    return pd.DataFrame(rows)


def finbert_year(c: pd.DataFrame, year: int, model) -> pd.DataFrame:
    """Tone for the speeches of one file year; cached in data/scores/finbert/<year>.csv."""
    FB.mkdir(parents=True, exist_ok=True)
    path = FB / f"{year}.csv"
    have = pd.read_csv(path) if path.exists() else pd.DataFrame(columns=["speech_id", "tone", "n_sent"])
    todo = c[(c.file_year == year) & ~c.speech_id.isin(have.speech_id)]
    if todo.empty:
        return have
    k = score.dictionary()["finbert"]["max_sentences"]
    rows = []
    for _, r in todo.iterrows():
        if not r["english"]:
            rows.append({"speech_id": r["speech_id"], "tone": np.nan, "n_sent": 0})
            continue
        t, n = model.tone(score.finbert_sentences(r["text"], k))
        rows.append({"speech_id": r["speech_id"], "tone": round(t, 6), "n_sent": n})
    out = pd.concat([have, pd.DataFrame(rows)], ignore_index=True)
    out.to_csv(path, index=False)
    return out


def monthly(scores: pd.DataFrame, end: str | None = None) -> pd.DataFrame:
    """Mean scores per institution and month of the speech; empty months carry the last value forward."""
    s = scores[scores.english & (scores.n_tokens >= MIN_TOKENS)].copy()
    s["month"] = s.speech_date.dt.to_period("M").dt.to_timestamp()
    # months after the last speech up to the last complete month also carry the last value forward
    last_complete = (pd.Timestamp.today().to_period("M") - 1).to_timestamp()
    end = pd.Timestamp(end) if end else max(s.month.max(), last_complete)
    out = []
    for inst, g in s.groupby("institution"):
        m = g.groupby("month").agg(hawk=("hawk", "mean"), tone=("tone", "mean"), uncert=("uncert", "mean"),
                                   n_speeches=("speech_id", "count"))
        idx = pd.date_range(m.index.min(), end, freq="MS")
        m = m.reindex(idx)
        m["n_speeches"] = m["n_speeches"].fillna(0).astype(int)
        m["carried_forward"] = m["n_speeches"] == 0
        m[["hawk", "tone", "uncert"]] = m[["hawk", "tone", "uncert"]].ffill()
        m["institution"] = inst
        out.append(m.rename_axis("month").reset_index())
    return pd.concat(out, ignore_index=True)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-finbert", action="store_true")
    ap.add_argument("--years", nargs="*", type=int)
    a = ap.parse_args(argv)
    OUT.mkdir(parents=True, exist_ok=True)
    c = corpus()
    d = dictionary_table(c)
    meta = c[[x for x in META_COLS if x != "n_tokens"] + ["file_year"]].merge(d, on="speech_id", how="left")
    p99 = meta.loc[meta.english, "uncert_raw"].quantile(0.99)
    meta["uncert"] = (meta["uncert_raw"] / p99).clip(upper=1.0)
    years = a.years or sorted(c.file_year.unique())
    if not a.no_finbert:
        model = score.FinBert()
        for y in years:
            finbert_year(c, y, model)
            print(f"finbert {y} done", flush=True)
    fb = pd.concat([pd.read_csv(f) for f in sorted(FB.glob("*.csv"))], ignore_index=True) if FB.exists() and any(FB.glob("*.csv")) \
        else pd.DataFrame(columns=["speech_id", "tone", "n_sent"])
    meta = meta.merge(fb.drop_duplicates("speech_id"), on="speech_id", how="left")
    meta["speech_date"] = pd.to_datetime(meta["speech_date"])
    meta.sort_values(["speech_date", "speech_id"]).to_csv(OUT / "speech_scores.csv", index=False, float_format="%.6g")
    monthly(meta).to_csv(OUT / "monthly_factors.csv", index=False, float_format="%.6g")
    print(meta.groupby("institution")[["hawk", "tone", "uncert"]].describe().T.round(3).to_string())


if __name__ == "__main__":
    main()
