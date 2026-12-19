"""Score all speeches and build the monthly text factors (Phase 4).

    python -m src.text.run_text [--no-finbert] [--no-listing] [--years 2024 2025]

Writes (committed, no speech text):
  data/scores/speech_scores.csv     one row per speech: metadata, dictionary scores, FinBERT tone
  data/scores/finbert/<year>.csv    FinBERT tone per speech from the bulk files, cached by year so runs can resume
  data/scores/finbert/listing.csv   FinBERT tone per speech from the BIS website (published after the newest
                                    speech in the bulk files); a speech leaves it when it appears in the bulk files
                                    and is scored again from the bulk text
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
META_COLS = ["speech_id", "url", "institution", "speech_date", "date_source", "source", "title", "english", "n_tokens"]


def corpus(listing: bool = True) -> pd.DataFrame:
    c = bis.load_corpus(listing=listing)
    c["speech_date"] = pd.to_datetime(c["speech_date"])
    return c


def dictionary_table(c: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for _, r in c.iterrows():
        d = score.dictionary_scores(r["text"])
        rows.append({"speech_id": r["speech_id"], **{k: d[k] for k in ("hawk", "hawk_h", "hawk_d", "no_signal", "uncert_raw")},
                     "n_tokens": d["n_tokens"]})
    return pd.DataFrame(rows)


def finbert_year(c: pd.DataFrame, year: int | str, model) -> pd.DataFrame:
    """Tone for the bulk speeches of one file year, cached in data/scores/finbert/<year>.csv, or with
    year="listing" for the speeches from the website, cached in data/scores/finbert/listing.csv."""
    FB.mkdir(parents=True, exist_ok=True)
    path = FB / f"{year}.csv"
    have = pd.read_csv(path) if path.exists() else pd.DataFrame(columns=["speech_id", "tone", "n_sent"])
    mine = c[c.source == "listing"] if year == "listing" else c[(c.source == "bulk") & (c.file_year == year)]
    if year == "listing":
        # speeches that have since appeared in the bulk files are scored from the bulk text instead
        kept = have[have.speech_id.isin(mine.speech_id)]
        if len(kept) < len(have):
            have = kept.reset_index(drop=True)
            have.to_csv(path, index=False)
    # A speech cached with no scored sentence because its text was not English, and English now, had its
    # text corrected since (decisions log, 2026-12-19, "speeches stored as whole web pages"): score it again.
    stale = (have.n_sent == 0) & have.speech_id.isin(mine.loc[mine.english.astype(bool), "speech_id"])
    if stale.any():
        have = have[~stale].reset_index(drop=True)
    todo = mine[~mine.speech_id.isin(have.speech_id)]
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


def finbert_scores() -> pd.DataFrame:
    """Cached tone with the source it was computed from: <year>.csv from bulk text, listing.csv from the website."""
    parts = [pd.read_csv(f).assign(source="listing" if f.stem == "listing" else "bulk") for f in sorted(FB.glob("*.csv"))] \
        if FB.exists() else []
    if not parts:
        return pd.DataFrame(columns=["speech_id", "tone", "n_sent", "source"])
    return pd.concat(parts, ignore_index=True).drop_duplicates(["speech_id", "source"])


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
    ap.add_argument("--no-listing", action="store_true", help="bulk files only, as before the website was added")
    a = ap.parse_args(argv)
    OUT.mkdir(parents=True, exist_ok=True)
    c = corpus(listing=not a.no_listing)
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
        if (c.source == "listing").any() or (FB / "listing.csv").exists():
            finbert_year(c, "listing", model)
            print("finbert listing done", flush=True)
    meta = meta.merge(finbert_scores(), on=["speech_id", "source"], how="left")
    meta["speech_date"] = pd.to_datetime(meta["speech_date"])
    meta.sort_values(["speech_date", "speech_id"]).to_csv(OUT / "speech_scores.csv", index=False, float_format="%.6g")
    monthly(meta).to_csv(OUT / "monthly_factors.csv", index=False, float_format="%.6g")
    print(meta.groupby("institution")[["hawk", "tone", "uncert"]].describe().T.round(3).to_string())


if __name__ == "__main__":
    main()
