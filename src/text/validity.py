"""Policy and market tests of the speech scores (decisions log, 2026-12-19, tests of the text factor).

    python -m src.text.validity

Policy validity: does an institution's monthly score predict the direction of its policy rate in the
next month (hike, hold, cut)? Market validity: does it move with the 2-year government yield, over
the month and around the speech date? The tests and thresholds were written into the decisions log
before this script was run.
"""

from __future__ import annotations

import json
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from src.fetch import ecb, fred_api, riksbank
from src.fetch.riksbank_events import fetch_events, fetch_implementation_dates
from src.text.validate import auc

REPO = Path(__file__).resolve().parents[2]
SCORES = REPO / "data" / "scores"
OUT = REPO / "reports" / "results"
THRESHOLD = 0.05          # percentage points
INSTITUTIONS = ("riksbank", "ecb", "fed")
LABELS = {-1: "cut", 0: "hold", 1: "hike"}
# The cut of 15 October 2008 was decided on 8 October (Riksbank press release "Repo rate cut to 4.25 per cent"). The event
# database gives no implementation date for it, and an announcement on liquidity of 13 October lies in between.
DECIDED_ON = {pd.Timestamp("2008-10-15"): pd.Timestamp("2008-10-08")}


def policy_rates() -> dict[str, pd.Series]:
    rb = riksbank.fetch_series("SECBREPOEFF")[0]
    dfr = ecb.fetch_series("FM/D.U2.EUR.4F.KR.DFR.LEV", daily=True)
    old, new = fred_api.fetch_series("DFEDTAR"), fred_api.fetch_series("DFEDTARU")
    fed = pd.concat([old[old.index <= "2008-12-15"], new[new.index >= "2008-12-16"]])
    return {k: v.dropna().sort_index() for k, v in (("riksbank", rb), ("ecb", dfr), ("fed", fed))}


def yields_2y() -> dict[str, pd.Series]:
    se = riksbank.fetch_series("SEGVB2YC")[0]
    ea = ecb.fetch_series("YC/B.U2.EUR.4F.G_N_A.SV_C_YM.SR_2Y", daily=True)
    us = fred_api.fetch_series("DGS2")
    return {k: v.dropna().sort_index() for k, v in (("riksbank", se), ("ecb", ea), ("fed", us))}


def month_end(daily: pd.Series) -> pd.Series:
    m = daily.groupby(daily.index.to_period("M")).last()
    return m


def direction(dx: pd.Series) -> pd.Series:
    return pd.Series(np.where(dx >= THRESHOLD, 1, np.where(dx <= -THRESHOLD, -1, 0)), index=dx.index)


def aucs(score: np.ndarray, y: np.ndarray) -> dict:
    return {"hike_vs_cut": round(auc(score[y == 1], score[y == -1]), 3),
            "hike_vs_rest": round(auc(score[y == 1], score[y != 1]), 3),
            "cut_vs_rest": round(auc(-score[y == -1], -score[y != -1]), 3)}


def ordered_logit(df: pd.DataFrame, score: str, pooled: bool, extra: tuple[str, ...] = ()) -> dict:
    """The next decision on the standardised score and this month's decision (and any extra columns of df)."""
    from statsmodels.miscmodels.ordinal_model import OrderedModel
    X = pd.DataFrame({"score": df[score + "_z"], "now_hike": (df.now == 1).astype(float), "now_cut": (df.now == -1).astype(float),
                      **{c: df[c].astype(float) for c in extra}})
    if pooled:
        for inst in INSTITUTIONS[1:]:
            X["inst_" + inst] = (df.institution == inst).astype(float)
    X = X.loc[:, X.std() > 0]
    y = pd.Categorical(df.next, categories=[-1, 0, 1], ordered=True)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            r = OrderedModel(y, X, distr="logit").fit(method="bfgs", disp=False, maxiter=2000)
        return {"coef": round(float(r.params["score"]), 3), "se": round(float(r.bse["score"]), 3),
                "p": round(float(r.pvalues["score"]), 4), "n": int(len(df))}
    except Exception as e:   # noqa: BLE001 - reported, not hidden
        return {"error": str(e)[:200], "n": int(len(df))}


def last_finished_month(daily: pd.Series) -> pd.Period:
    """The last month that is over in a daily series, that is, whose last weekday the series has reached."""
    end = daily.index.max()
    month = end.to_period("M")
    last_weekday = pd.bdate_range(month.start_time, month.end_time.normalize())[-1]
    return month if end >= last_weekday else month - 1


def policy_monthly(mf: pd.DataFrame, rates: dict) -> tuple[dict, pd.DataFrame, pd.DataFrame]:
    rows = []
    for inst in INSTITUTIONS:
        me = month_end(rates[inst])
        nxt = direction(me.shift(-1) - me).rename("next")
        now = direction(me - me.shift(1)).rename("now")
        last_ok = last_finished_month(rates[inst]) - 1     # the next month must be over
        f = mf[(mf.institution == inst) & ~mf.carried_forward].copy()
        f["period"] = pd.to_datetime(f.month).dt.to_period("M")
        f = f[(f.period >= me.index[1]) & (f.period <= last_ok)]
        f = f.join(nxt, on="period").join(now, on="period").dropna(subset=["next", "now"])
        for sc in ("hawk", "tone"):
            f[sc + "_z"] = (f[sc] - f[sc].mean()) / f[sc].std()
        rows.append(f)
    d = pd.concat(rows, ignore_index=True)
    d[["next", "now"]] = d[["next", "now"]].astype(int)
    res, conf = {}, []
    for inst in INSTITUTIONS + ("pooled",):
        g = d if inst == "pooled" else d[d.institution == inst]
        r = {"n_months": int(len(g)), "sample": [str(g.period.min()), str(g.period.max())],
             "next_decisions": {LABELS[k]: int(v) for k, v in g.next.value_counts().sort_index().items()}}
        for sc in ("hawk", "tone"):
            gg = g.dropna(subset=[sc])
            s = gg[sc + "_z"].to_numpy() if inst == "pooled" else gg[sc].to_numpy()
            r[sc] = {"auc": aucs(s, gg.next.to_numpy()), "ordered_logit": ordered_logit(gg, sc, inst == "pooled")}
            if inst != "pooled":
                lo, hi = gg[sc].quantile([1 / 3, 2 / 3])
                pred = np.where(gg[sc] > hi, "hike", np.where(gg[sc] < lo, "cut", "hold"))
                ct = pd.crosstab(gg.next.map(LABELS), pred).reindex(index=["cut", "hold", "hike"], columns=["cut", "hold", "hike"], fill_value=0)
                ct.index.name = "next decision"
                conf.append(ct.reset_index().assign(institution=inst, score=sc))
        res[inst] = r
    return res, pd.concat(conf, ignore_index=True), d


def riksbank_decisions(rate: pd.Series, announcements: pd.DatetimeIndex, implemented: pd.Series) -> pd.Series:
    """The change in the policy rate decided at each announcement, in percentage points (0: a hold).

    A change belongs to the announcement whose implementation date is the day of the change, otherwise to the latest
    announcement before that day, with one exception by hand (DECIDED_ON). Changes after the last implementation date
    in the database belong to announcements that the database doesn't have yet.
    """
    out = pd.Series(0.0, index=announcements)
    change = rate.diff()
    change = change[(change.abs() > 1e-9) & (change.index > announcements.min()) & (change.index <= implemented.max())]
    for day, size in change.items():
        on_that_day = implemented.index[implemented == day]
        if day in DECIDED_ON:
            decided = DECIDED_ON[day]
        elif len(on_that_day):
            decided = on_that_day[-1]
        else:
            decided = announcements[announcements < day][-1]
        if decided in out.index:
            out[decided] += size
    return out


def meeting_speeches(sc: pd.DataFrame, rate: pd.Series) -> tuple[pd.DataFrame, pd.DatetimeIndex]:
    """The Riksbank's speeches with the decision of the next announcement, and all announcement dates."""
    ev = fetch_events()
    ann = sorted(pd.to_datetime(ev.loc[ev["Type of announcement"].str.contains("Announcement"), "Date"]).unique())
    ann = pd.DatetimeIndex(ann)
    decided = riksbank_decisions(rate, ann, fetch_implementation_dates())
    s = sc[(sc.institution == "riksbank") & sc.date_source.eq("date field") & sc.english].copy()
    s["speech_date"] = pd.to_datetime(s.speech_date)
    s = s[(s.speech_date >= ann.min()) & (s.speech_date < ann.max())]
    s["next"] = direction(decided).reindex([ann[ann > d][0] for d in s.speech_date]).to_numpy()
    return s, ann


def policy_meetings_riksbank(sc: pd.DataFrame, rate: pd.Series) -> dict:
    s, ann = meeting_speeches(sc, rate)
    out = {"n_speeches": int(len(s)), "announcements": int(len(ann)),
           "next_decisions": {LABELS[k]: int(v) for k, v in s.next.value_counts().sort_index().items()}}
    for scn in ("hawk", "tone"):
        g = s.dropna(subset=[scn])
        out[scn] = aucs(g[scn].to_numpy(), g.next.to_numpy())
    return out


def corr(x: pd.Series, y: pd.Series) -> dict:
    ok = x.notna() & y.notna()
    if ok.sum() < 10:
        return {"n": int(ok.sum())}
    pr, pp = stats.pearsonr(x[ok], y[ok])
    sr, sp = stats.spearmanr(x[ok], y[ok])
    return {"n": int(ok.sum()), "pearson": round(float(pr), 3), "pearson_p": round(float(pp), 4),
            "spearman": round(float(sr), 3), "spearman_p": round(float(sp), 4)}


def market(mf: pd.DataFrame, sc: pd.DataFrame, ylds: dict) -> dict:
    res = {}
    for inst in INSTITUTIONS:
        y = ylds[inst]
        me = month_end(y)
        dy = (me - me.shift(1)).rename("dy")
        f = mf[(mf.institution == inst) & ~mf.carried_forward].copy()
        f["period"] = pd.to_datetime(f.month).dt.to_period("M")
        f = f.join(dy, on="period").dropna(subset=["dy"])
        r = {"yield_sample": [str(y.index.min().date()), str(y.index.max().date())],
             "monthly": {s: corr(f[s], f.dy) for s in ("hawk", "tone")}}
        s = sc[(sc.institution == inst) & sc.date_source.eq("date field") & sc.english].copy()
        s["speech_date"] = pd.to_datetime(s.speech_date)
        s = s[(s.speech_date > y.index.min()) & (s.speech_date < y.index.max())]
        idx = y.index
        pos_b = idx.searchsorted(s.speech_date.to_numpy(), side="left") - 1
        pos_a = idx.searchsorted(s.speech_date.to_numpy(), side="right")
        ok = (pos_b >= 0) & (pos_a < len(idx))
        s = s[ok]
        s["dy_bp"] = 100 * (y.to_numpy()[pos_a[ok]] - y.to_numpy()[pos_b[ok]])
        r["speech_day"] = {"all": {sn: corr(s[sn], s.dy_bp) for sn in ("hawk", "tone")},
                           "with_signal": {sn: corr(s.loc[~s.no_signal, sn], s.loc[~s.no_signal, "dy_bp"]) for sn in ("hawk", "tone")}}
        res[inst] = r
    return res


def main() -> None:
    mf = pd.read_csv(SCORES / "monthly_factors.csv")
    sc = pd.read_csv(SCORES / "speech_scores.csv")
    rates = policy_rates()
    pol, conf, panel = policy_monthly(mf, rates)
    pol["riksbank_meetings"] = policy_meetings_riksbank(sc, rates["riksbank"])
    pol["definition"] = (f"next decision: change in the policy rate from the end of month t to the end of month t+1; "
                         f"hike if >= {THRESHOLD} pp, cut if <= -{THRESHOLD} pp; score: mean over the month's speeches")
    (OUT / "text_policy_validity.json").write_text(json.dumps(pol, indent=2) + "\n")
    conf.to_csv(OUT / "text_policy_confusion.csv", index=False)
    mk = market(mf, sc, yields_2y())
    (OUT / "text_market_validity.json").write_text(json.dumps(mk, indent=2) + "\n")
    print(json.dumps({"policy": {k: v for k, v in pol.items() if k != "definition"}, "market": mk}, indent=1))


if __name__ == "__main__":
    main()
