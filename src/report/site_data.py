"""Write the JSON files the dashboard reads (site/data/). Only committed result files are used.

    python -m src.report.site_data
"""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from src.report import claims, estimated, target_units
from src.report.estimated import join

REPO = Path(__file__).resolve().parents[2]
RES = REPO / "reports" / "results"
OUT = REPO / "site" / "data"
SCORES = REPO / "data" / "scores"

# Dated events for the speech chart: two for every bank, and each bank's own, by the month its rate changed.
RIKSBANK, ECB, FED = "Riksbank policy rate series", "ECB deposit facility rate (FM.D.U2.EUR.4F.KR.DFR.LEV)", "upper limit of the federal funds target range (FRED, DFEDTARU)"
EVENTS = [
    {"date": "2008-09", "label": "Global financial crisis deepens", "source": "date only"},
    {"date": "2008-12", "label": "Fed: rate cut to near zero", "source": FED, "bank": "fed"},
    {"date": "2014-06", "label": "ECB: deposit rate below zero", "source": ECB, "bank": "ecb"},
    {"date": "2015-02", "label": "Riksbank: rate below zero, bond purchases start", "source": "Riksbank Study 2022:2", "bank": "riksbank"},
    {"date": "2015-12", "label": "Fed: first rise from near zero", "source": FED, "bank": "fed"},
    {"date": "2020-03", "label": "Pandemic", "source": "date only"},
    {"date": "2022-03", "label": "Fed: first rise after the pandemic", "source": FED, "bank": "fed"},
    {"date": "2022-05", "label": "Riksbank raises the policy rate from zero", "source": RIKSBANK, "bank": "riksbank"},
    {"date": "2022-07", "label": "ECB: first rise since 2011", "source": ECB, "bank": "ecb"},
]


def clean(x):
    if isinstance(x, float) and (np.isnan(x) or np.isinf(x)):
        return None
    return x


def significance(se: pd.DataFrame) -> str:
    """Whether the 90% bands of the Swedish responses that people look at exclude zero anywhere."""
    names = {"GDP_IND": "GDP", "IP_BD": "industrial production", "CPIF": "CPIF", "KIX": "the krona index (KIX)"}
    out = [names[k] for k in names if ((se.series == k) & ((se.q05 > 0) | (se.q95 < 0))).any()]
    if not out:
        return "The responses of GDP, industrial production, CPIF and the krona index (KIX) are not significant: their 90% bands include zero at every horizon."
    return f"The 90% band excludes zero at some horizon for {join(out)}" + (f", but not for {join([v for v in names.values() if v not in out])}." if len(out) < len(names) else ".")


def irfs() -> dict:
    out = {}
    us = pd.read_csv(RES / "us_bbe_irfs.csv")
    ucfg = yaml.safe_load((REPO / "config" / "us_bbe.yaml").read_text())
    vs = []
    for v in ucfg["irf_variables"]:
        g = us[(us.run == "main") & (us.series == v["series"])].sort_values("horizon")
        if g.empty:
            continue
        vs.append({"id": v["series"], "label": v["label"], "unit": g.units.iloc[0], "h": g.horizon.tolist(),
                   "point": g.point.round(4).tolist(), "lo": g.lower.round(4).tolist(), "hi": g.upper.round(4).tolist()})
    out["us"] = {"title": "US, 1959:03 to 2001:08, 25 bp funds rate shock (BBE replication)", "band": "90%", "variables": vs}
    se = pd.read_csv(RES / "sweden_favar_irf.csv")
    fcfg = yaml.safe_load((REPO / "config" / "sweden_favar.yaml").read_text())
    meta = json.loads((RES / "sweden_favar_meta.json").read_text())["main"]
    ind_label = {"POLICY_RATE": "policy rate", "GVB_2Y": "2-year government bond"}.get(meta["indicator"], meta["indicator"])
    items = [{"id": meta["indicator"], "label": f"{ind_label} (indicator)", "unit": "pp"}] + [t for t in fcfg["targets"] if t["id"] != meta["indicator"]]
    vs = []
    for t in items:
        g = se[(se.spec == "main") & (se.series == t["id"])].sort_values("h")
        if g.empty:
            continue
        vs.append({"id": t["id"], "label": t["label"], "unit": t["unit"], "h": g.h.tolist(), "point": g.point.round(4).tolist(),
                   "lo": g.q05.round(4).tolist(), "hi": g.q95.round(4).tolist()})
    first = json.loads((RES / "sweden_favar_meta.json").read_text()).get("first_main_gvb2y", {})
    note = (significance(se[se.spec == "main"]) + f" The model was chosen by a rule (largest VAR root below 1; here {meta['point_max_root']}) that was written after the first main run, "
            f"with the 2-year yield, had turned out explosive (its root is {first.get('point_max_root')} with today's code). The report has the other runs, among them two with that yield that are stable and do have significant responses.")
    out["sweden"] = {"title": f"Sweden, {meta['sample'][0]} to {meta['sample'][1]}, 25 bp shock to the {ind_label}, euro area block",
                     "band": "90%", "variables": vs, "note": note}
    return out


def collection(s: pd.DataFrame) -> dict:
    """How the speeches were collected: the newest publication in the BIS bulk files and the count from the website."""
    from src.text.bis import publication_date
    src = s["source"] if "source" in s else pd.Series("bulk", index=s.index)
    pubs = [d for d in map(publication_date, s.loc[src == "bulk", "url"]) if d is not None]
    return {"bulk_newest_publication": max(pubs).strftime("%Y-%m-%d") if pubs else None,
            "from_website": int((src == "listing").sum())}


def text_note(col: dict) -> str:
    note = ("Monthly mean of dictionary hawkishness in [-1, 1]; months without speeches carry the last value forward. "
            "The BIS files press statements, interviews, hearings in parliament and a few articles as speeches, and they are included. Source: BIS central bankers' speeches, from the BIS yearly bulk files")
    if col["bulk_newest_publication"]:
        note += f" (newest speech in them published {col['bulk_newest_publication']})"
    if col["from_website"]:
        n = col["from_website"]
        note += (f" and, for the {n} speech{'es' if n != 1 else ''} not in them yet, from the BIS website "
                 "(the text of each speech's PDF, or of its page when there is no PDF), scored with the same frozen pipeline")
    return note + "."


def text() -> dict:
    m = pd.read_csv(SCORES / "monthly_factors.csv", parse_dates=["month"])
    s = pd.read_csv(SCORES / "speech_scores.csv", parse_dates=["speech_date"])
    series = {}
    for inst, g in m.groupby("institution"):
        g = g[g.month >= "1999-01"]
        series[inst] = {"month": g.month.dt.strftime("%Y-%m").tolist(), "hawk": [clean(round(x, 4)) for x in g.hawk],
                        "tone": [clean(round(x, 4)) if pd.notna(x) else None for x in g.tone],
                        "n": g.n_speeches.astype(int).tolist(), "carried": g.carried_forward.astype(bool).tolist()}
    latest = s.sort_values("speech_date").tail(25).iloc[::-1]
    sp = [{"date": r.speech_date.strftime("%Y-%m-%d"), "institution": r.institution, "title": r.title, "url": r.url,
           "hawk": clean(round(float(r.hawk), 3)), "hawkish": int(r.hawk_h), "dovish": int(r.hawk_d), "tone": clean(round(float(r.tone), 3)) if pd.notna(r.tone) else None}
          for r in latest.itertuples()]
    col = collection(s)
    return {"series": series, "events": EVENTS, "latest": sp, "last_speech": s.speech_date.max().strftime("%Y-%m-%d"),
            "collection": col, "note": text_note(col)}


def leaderboard() -> dict:
    out = {"tables": {}}
    for f in sorted(RES.glob("tab_fc_*.csv")):
        if f.stem.startswith("tab_fc_rolling_"):
            continue
        df = pd.read_csv(f)
        out["tables"][f.stem.replace("tab_fc_", "")] = {"columns": list(df.columns), "rows": [[clean(v) for v in r] for r in df.itertuples(index=False)]}
    sj = RES / "forecast_summary.json"
    if sj.exists():
        out["summary"] = json.loads(sj.read_text())
    led = REPO / "live" / "forecasts.csv"
    out["live"] = {"forecasts": 0, "scores": 0}
    if led.exists():
        out["live"]["forecasts"] = int(len(pd.read_csv(led)))
        out["live"]["latest_origin"] = {c: g.origin.max() for c, g in pd.read_csv(led, dtype=str).groupby("country")}
    sc = REPO / "live" / "scores.csv"
    if sc.exists():
        out["live"]["scores"] = int(len(pd.read_csv(sc)))
    out["units"] = target_units.for_site()
    out["prereg"] = (RES / "forecast_preregistration_hash.txt").read_text() if (RES / "forecast_preregistration_hash.txt").exists() else ""
    return out


def leaderboard_dates() -> dict:
    """The two parts of the leaderboard have their own dates: the evaluation behind its tables, and the newest row of the live ledger."""
    led, sj = REPO / "live" / "forecasts.csv", RES / "forecast_summary.json"
    evaluated = json.loads(sj.read_text()).get("evaluated") if sj.exists() else None
    return {"leaderboard": estimated.day(evaluated) if evaluated else "an unknown date",
            "ledger": estimated.day(pd.read_csv(led, dtype=str).written_at.max()[:10]) if led.exists() else ""}


def stamp(paths) -> str:
    ts = [p.stat().st_mtime for p in paths if p.exists()]
    return dt.datetime.fromtimestamp(max(ts), dt.timezone.utc).strftime("%Y-%m-%d") if ts else ""


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    data = {"irf.json": irfs(), "text.json": text(), "leaderboard.json": leaderboard(), "claims.json": claims.check()}
    for name, obj in data.items():
        (OUT / name).write_text(json.dumps(obj, separators=(",", ":"), default=str))
    # dates from the content, not file times (a fresh checkout resets those)
    updated = {"irf": estimated.main_date(json.loads(estimated.FILE.read_text())), "text": estimated.day(data["text.json"]["last_speech"]),
               **leaderboard_dates(), "generated": dt.date.today().isoformat()}
    (OUT / "updated.json").write_text(json.dumps(updated, indent=1))
    print(updated, *data["claims.json"]["notices"], sep="\n")


if __name__ == "__main__":
    main()
