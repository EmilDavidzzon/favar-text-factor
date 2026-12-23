"""Counts behind what the report says about its data and its bands, which no other script writes.

    python -m src.report.disclosures [--jobs 4]

Added on 23 December 2026, after the results (decisions log of that day; audit findings A11, A12, C6, C11, D3, D8, D10 and E2).
It changes no result. It counts, in the inputs and in the stored scores:

  speeches   what the BIS items are, by their titles and descriptions, and the AUC of the hawkishness score on speeches
             alone; items without a dictionary match; items whose tone comes from their first sentences; items that the
             BIS published in a later month, and the forecast origins whose factor changes with that; phrases counted twice
  vintages   how many FRED-MD vintages lose series because the current appendix gives them no group
  indicator  how often the policy rate moved in the window of the rule that chose the 2-year yield
  pair_roots the largest roots of the US forecasting VARs with and without speeches at the two origins where some of their forecasts explode
  orders     how much the responses of the main US run change when orders and inventories are fast, as in BBE's appendix
  bands      how often the 90% bands of the local projections cover the true response in samples simulated from the
             main Swedish model

Writes reports/results/disclosures.json. Not part of the daily run: the numbers in the report describe the files frozen
on 22 December 2026 (python tools/frozen.py src.report.disclosures).
"""

from __future__ import annotations

import argparse
import copy
import datetime as dt
import html
import json
import re
import warnings
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from src.fetch.fred_md import add_vintage_option
from src.models import run_sweden_favar as sw
from src.models.favar import observation_loadings
from src.models.local_projections import local_projection
from src.models.open_favar import build_states, fit_block_var
from src.models.run_lp import HORIZON, P_LAGS
from src.models.var import fit_var, simulate_var
from src.text import bis, score
from src.text import run_text as R
from src.text import validity as V
from src.text.validate import auc

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "reports" / "results" / "disclosures.json"
BANKS = V.INSTITUTIONS
SEED, SAMPLES, CHUNKS = 20261223, 400, 20
ORDERS = ("AMDMNOx", "AMDMUOx", "BUSINVx", "ISRATIOx")      # the orders and inventories of FRED-MD that are in the US panel
BAND_SERIES = ("GDP_IND", "IP_BD", "LFS_UNEMP_RATE", "CPIF", "KIX", "HOUSE_PRICE")     # the panels of the local projection figure

# What an item is, from "title | description" in lower case. The first pattern that matches decides; the rest are speeches.
KINDS = (
    ("press conference", r"press (?:conference|briefing)"),
    ("interview", r"(?:\| |: |^)(?:an |transcript of an? (?:short )?(?:video )?)?interview|\binterview (?:with|in|by|on|for)\b|\bq&a\b"),
    ("hearing", r"testimon|(?<!public )\bhearing\b|\bparliament\b|riksdag|bundestag|assembl[ée]e nationale|diputados|tweede kamer"
                r"|us congress|senate|us house of representatives|house (?:sub)?committee|house financial services"
                r"|committee on (?:finance|economic and monetary|banking and financial|financial services|the budget)"),
    ("article", r"\| (?:an? )?(?:article|opinion piece|op-?ed|blog post|commentary|guest article)|\| (?:english translation of an? )?contribution [^|]*published in"),
)


def kind(title: str, description: str) -> str:
    text = re.sub(r"\s+", " ", html.unescape(html.unescape(f"{title} | {description}"))).lower()
    return next((name for name, pattern in KINDS if re.search(pattern, text)), "speech")


# ----------------------------------------------------------------------------------------- speeches
@lru_cache(maxsize=1)
def policy_phrases() -> tuple[list[tuple[str, int]], re.Pattern]:
    """The policy phrases of the dictionary, longest first, with their side (0 hawkish, 1 dovish), and one pattern for all."""
    d = score.dictionary()
    phrases = sorted([(p, 0) for p in d["policy_hawkish"]] + [(p, 1) for p in d["policy_dovish"]], key=lambda x: -len(x[0]))
    return phrases, re.compile("|".join(re.escape(p) for p, _ in phrases))


def phrase_counts(sentence: str, once: bool) -> tuple[int, int]:
    """Hawkish and dovish policy phrases in a sentence. As in src.text.score, or with every stretch of text counted once
    (the longest phrase wins), so that "rate cuts" is not also "rate cut"."""
    found, used = [0, 0], []
    phrases, _ = policy_phrases()
    for p, side in phrases:
        for m in re.finditer(re.escape(p), sentence):
            if once and any(a < m.end() and m.start() < b for a, b in used):
                continue
            used.append((m.start(), m.end()))
            found[side] += 1
    return found[0], found[1]


def text_counts(text: str) -> dict:
    """What needs the text itself: phrases counted twice, and whether any sentence mentions a concept."""
    d = score.dictionary()
    concepts, any_phrase = d["hawk_concepts"] + d["dove_concepts"], policy_phrases()[1]
    out = {"h_all": 0, "d_all": 0, "h_once": 0, "d_once": 0, "concept": False}
    for s in score.sentences(text):
        t = score.tokens(s)
        low = " ".join(t)
        if any_phrase.search(low):
            for key, once in (("all", False), ("once", True)):
                h, dv = phrase_counts(low, once)
                out["h_" + key] += h
                out["d_" + key] += dv
        out["concept"] = out["concept"] or bool(score._concept_positions(t, concepts))
    return out


def factor_as_published(s: pd.DataFrame, month: pd.Period, origin: pd.Period) -> float:
    """The hawkishness factor of a month from the items that the BIS had published by the end of the origin month: the
    mean of the latest month with such an item, as src.text.run_text.monthly does with all items."""
    g = s[(s.month <= month) & (s.published <= origin)]
    return float(g[g.month == g.month.max()].hawk.mean())


def next_moves(rates: dict) -> dict[str, pd.Series]:
    """Direction of each bank's policy rate in the following month, for the months that src.text.validity uses."""
    out = {}
    for b in BANKS:
        end = V.month_end(rates[b])
        out[b] = V.direction(end.shift(-1) - end).loc[end.index[1]:V.last_finished_month(rates[b]) - 1]
    return out


def aucs(items: pd.DataFrame, moves: dict) -> dict:
    """AUC of the monthly hawkishness score, a hike next month against a cut, as in src.text.validity."""
    out = {}
    for b in BANKS:
        monthly = items[items.institution == b].groupby("month").hawk.mean().round(6)
        x = pd.concat([monthly.rename("hawk"), moves[b].rename("next")], axis=1, join="inner")
        out[b] = round(auc(x.hawk[x.next == 1].to_numpy(), x.hawk[x.next == -1].to_numpy()), 3)
    return out


def aucs_without_as_many(items: pd.DataFrame, moves: dict, drop: pd.Series, draws: int = 500) -> dict:
    """The same AUCs when, instead of the items marked in drop, equally many items drawn at random are left out."""
    rng, res = np.random.default_rng(SEED), []
    for _ in range(draws):
        keep = np.ones(len(items), dtype=bool)
        for b in BANKS:
            of_bank = np.flatnonzero(items.institution == b)
            keep[rng.choice(of_bank, size=int((drop & (items.institution == b)).sum()), replace=False)] = False
        res.append(aucs(items[keep], moves))
    r = pd.DataFrame(res)
    return {b: {"mean": round(float(r[b].mean()), 3), "p05": round(float(r[b].quantile(0.05)), 3)} for b in BANKS}


def speeches() -> dict:
    c = R.corpus()
    s = pd.read_csv(V.SCORES / "speech_scores.csv", parse_dates=["speech_date"])
    if set(c.speech_id) != set(s.speech_id):
        raise RuntimeError("the corpus and data/scores/speech_scores.csv hold different items; run src.text.run_text first")
    extra = pd.DataFrame([text_counts(t) for t in c.text], index=c.speech_id)
    extra["kind"] = [kind(t, d) for t, d in zip(c.title, c.description)]
    s = s.join(extra, on="speech_id")
    used = s[s.english & (s.n_tokens >= R.MIN_TOKENS)].copy()            # the items in the monthly means
    used["month"] = used.speech_date.dt.to_period("M")
    dated = ~used.date_source.str.startswith("publication date")         # the others have the publication date as their date
    used["published"] = pd.PeriodIndex([bis.publication_date(u) or d for u, d in zip(used.url, used.speech_date)], freq="M")
    late = used.published > used.month
    moves = next_moves(V.policy_rates())
    stored = json.loads((V.OUT / "text_policy_validity.json").read_text())
    everything = aucs(used, moves)
    if any(everything[b] != stored[b]["hawk"]["auc"]["hike_vs_cut"] for b in BANKS):
        raise RuntimeError("the AUCs differ from text_policy_validity.json; run src.text.validity first")
    matches = used.hawk_h + used.hawk_d
    h, d = s.hawk_h - s.h_all + s.h_once, s.hawk_d - s.d_all + s.d_once
    once = ((h - d) / (h + d).where(h + d > 0)).fillna(0.0)
    labels = pd.read_csv(V.SCORES / "validation_labels.csv")
    labels = labels[labels.speech_id.isin(used.speech_id[matches == 0])]
    factor = pd.read_csv(V.SCORES / "monthly_factors.csv", parse_dates=["month"])
    changed = {}
    for country, bank, model in (("sweden", "riksbank", "FAVAR_TEXT"), ("us", "fed", "FAVAR_TEXT_97")):
        f = factor[factor.institution == bank].set_index(factor.month.dt.to_period("M")[factor.institution == bank]).hawk
        g = used[used.institution == bank]
        origins = []          # last month of data and origin month; in the US the origin is the vintage, one month later
        for path in sorted((REPO / "reports" / "results" / "forecasts" / country).glob("*.csv")):
            x = pd.read_csv(path, usecols=["model", "data_end"])
            origins += [(pd.Period(m, "M"), pd.Period(path.stem, "M")) for m in x[x.model == model].data_end.unique()]
        differs = [abs(factor_as_published(g, last, origin) - f[last]) > 1e-4 for last, origin in origins]
        changed[country] = {"origins": len(origins), "changed": int(sum(differs))}
    ecb = used[used.institution == "ecb"]
    return {
        "items": {b: int((s.institution == b).sum()) for b in BANKS},
        "kinds": {b: {k: int(((s.institution == b) & (s.kind == k)).sum()) for k in [n for n, _ in KINDS] + ["speech"]} for b in BANKS},
        "ecb_months_with_press_conference": round(float((ecb.kind == "press conference").groupby(ecb.month).any().mean()), 3),
        "auc_all": everything,
        "auc_speeches_only": aucs(used[used.kind == "speech"], moves),
        "auc_without_as_many_at_random": aucs_without_as_many(used, moves, used.kind != "speech"),
        "auc_with_a_match": aucs(used[matches > 0], moves),
        "english": int(s.english.sum()), "not_english": int((~s.english).sum()),
        "english_without_concept_sentence": int((s.english & ~s.concept).sum()),
        "english_without_tone": int((s.english & s.tone.isna()).sum()),
        "in_monthly_means": int(len(used)),
        "no_match": int((matches == 0).sum()),
        "no_match_labels": {k: int(v) for k, v in labels.label.value_counts().items()},
        "score_of_one": int(((used.hawk.abs() == 1) & (matches > 0)).sum()),
        "score_of_one_on_one_match": int((matches == 1).sum()),
        "published_in_a_later_month": round(float(late[dated].mean()), 3),
        "origins_whose_factor_changes": changed,
        "phrases_counted_twice": int((s.h_all - s.h_once + s.d_all - s.d_once).sum()),
        "correlation_when_counted_once": round(float(s.hawk.corr(once)), 4),
    }


# ----------------------------------------------------------------------------------------- vintages and the indicator
def vintages() -> dict:
    """FRED-MD vintages of the forecast comparison with series that the current appendix gives no group."""
    import yaml

    from src.fetch import fred_md
    prereg = yaml.safe_load((REPO / "config" / "preregistration.yaml").read_text())
    appendix, lost = fred_md.load_appendix(), {}
    for v in sorted(fred_md.list_vintages()):
        if v >= prereg["samples"]["us"]["first_origin_vintage"]:
            data = fred_md.load_vintage(v)[0]
            lost[v] = int(fred_md.match_appendix(data.columns, appendix)["group"].isna().sum())
    n = pd.Series(lost)
    return {"vintages": len(n), "with_series_left_out": int((n > 0).sum()), "most_left_out": int(n.max()),
            "last_with_series_left_out": n.index[n > 0].max()}


def indicator() -> dict:
    """How often the policy rate's monthly average moved in the window of the indicator rule."""
    scfg, _, _, lv, _ = sw.load_inputs()
    rule = scfg["policy"]["rule_check"]
    window = pd.date_range(*rule["window"], freq="MS")
    full = pd.date_range(scfg["sample"]["start"], scfg["sample"]["end"], freq="MS")
    x = lv["POLICY_RATE"]
    moved = int((x.diff().reindex(window).abs() > 1e-9).sum())
    return {"candidate": "POLICY_RATE", "first_obs": x.first_valid_index().strftime("%Y-%m"), "last_obs": x.last_valid_index().strftime("%Y-%m"),
            "coverage": round(float(x.reindex(full).notna().mean()), 4), "window": list(rule["window"]), "months": len(window), "moved": moved,
            "share": round(moved / len(window), 4), "needed": rule["min_moving_share"]}


def pair_roots() -> dict:
    """Largest root of the US forecasting VARs on windows from 1997, without and with speeches, at the origins that src.eval.added leaves out."""
    import yaml

    from src.eval import models, run_forecasts
    from src.eval.added import EXPLODES, PAIR
    data, out = run_forecasts.UsData(yaml.safe_load(run_forecasts.PREREG.read_text())), {}
    for origin in EXPLODES:
        d = data.at(origin, "1997-01")
        out[origin] = {target: {} for target in d["x"]}
        for target, x in d["x"].items():
            for name, txt in zip(PAIR, (None, d["txt"])):
                out[origin][target][name] = round(fit_var(*models.favar_states(x, d["X"], d["R"], txt=txt)).companion_max_root(), 4)
    return out


def orders_as_fast(vintage: str | None = None) -> dict:
    """Largest change of the main US run's point estimates over the plotted series and 48 months when orders and
    inventories are fast. They are slow in every run of the project."""
    import yaml

    from src.fetch import fred_md
    from src.models import run_us_bbe as us
    cfg, ref = yaml.safe_load(us.CONFIG.read_text()), yaml.safe_load(us.BBE_REFERENCE.read_text())
    data, tcodes = fred_md.load_current(vintage=vintage)
    appendix = fred_md.match_appendix(data.columns, fred_md.load_appendix())
    codes, _ = us.apply_transform_variant(tcodes, appendix, cfg["transforms"]["bbe_appendix"], ref["series_map"])
    policy = cfg["policy"]["series"]
    names = [policy] + [v["series"] for v in cfg["irf_variables"] if v["series"] != policy]
    points, slow = [], []
    for moved in ((), ORDERS):
        c = copy.deepcopy(cfg)
        c["speed"]["overrides"].update({s: "fast" for s in moved})
        panel = us.build_us_panel(data, codes, appendix, c, "bbe")
        slow.append(panel.slow)
        points.append(us.run_favar("main", panel, c, 3, 13, "bbe_appendix", n_boot=0, first_step="K")[0])
    if not all(slow[0][s] and not slow[1][s] for s in ORDERS):
        raise RuntimeError("the panel does not hold all four series, or they did not move")
    change = pd.Series(np.abs(points[1] - points[0]).max(axis=0), index=names).round(4)
    return {"moved": list(ORDERS), "largest_change": float(change.max()), "largest_in": change.idxmax(), "by_series": {k: float(v) for k, v in change.items()}}


# ----------------------------------------------------------------------------------------- bands of the local projections
def truth_and_samples(S: np.ndarray, shock: int, n_foreign: int, targets: np.ndarray, growth: np.ndarray, p: int, impact: float) -> dict:
    """The estimated model as the true one: its VAR, the equations of the series and their responses to the policy shock."""
    var = fit_block_var(S, p, n_foreign)
    c, L, e = observation_loadings(targets, S)
    response = var.cholesky_irf(HORIZON, shock=shock, impact=impact) @ L.T
    response[:, growth] = 100 * np.cumsum(response[:, growth], axis=0)
    return {"var": var, "c": c, "L": L, "e": e, "response": response, "S": S, "shock": shock, "growth": growth, "impact": impact}


def covered(m: dict, seed: int, samples: int) -> np.ndarray:
    """In how many simulated samples the 90% band covers the true response (horizons x series)."""
    rng = np.random.default_rng(seed)
    T, p, u = len(m["S"]), m["var"].p, m["var"].resid
    out = np.zeros_like(m["response"])
    for _ in range(samples):
        S = simulate_var(m["var"], m["S"][:p], u[rng.integers(0, len(u), size=T - p)])
        for j in range(m["response"].shape[1]):
            e = m["e"][:, j][~np.isnan(m["e"][:, j])]
            x = m["c"][j] + S @ m["L"][j] + e[rng.integers(0, len(e), size=T)]
            level = 100 * np.cumsum(x) if m["growth"][j] else x
            lp = local_projection(level, x, S, m["shock"], p=P_LAGS, horizon=HORIZON, impact=m["impact"])
            out[:, j] += (lp["lower"] <= m["response"][:, j]) & (m["response"][:, j] <= lp["upper"])
    return out


def main_model() -> dict:
    inputs = sw.load_inputs()
    scfg, ecfg, fcfg, lv, ea = inputs
    spec = sw.selected_main_spec(fcfg)
    d = sw.prepare(spec, scfg, ecfg, lv, ea, sw.foreign_rule(ea, ecfg, scfg["sample"]["start"], scfg["sample"]["end"]))
    st = build_states(d["Zd"], d["slow"], d["Y"], d["Zf"], d["Yf"], spec["K"], spec["Kf"])
    x = d["targets"][list(BAND_SERIES)].to_numpy(dtype=float)
    return truth_and_samples(st.S, st.shock, st.n_foreign, x, np.array([d["tcode"][s] == 5 for s in BAND_SERIES]), spec["p"], spec["impact"])


def coverage(counts: np.ndarray, samples: int) -> dict:
    share = counts / samples
    at = lambda h: {s: round(float(v), 3) for s, v in zip(BAND_SERIES, share[h])}       # noqa: E731
    return {"samples": samples, "nominal": 0.9, "mean": round(float(share.mean()), 3), "at_12": round(float(share[12].mean()), 3),
            "at_48": round(float(share[48].mean()), 3), "mean_by_series": {s: round(float(v), 3) for s, v in zip(BAND_SERIES, share.mean(0))},
            "at_48_by_series": at(48)}


def _run(job):
    warnings.simplefilter("ignore", RuntimeWarning)
    f, args = job
    return f(*args)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--samples", type=int, default=SAMPLES)
    add_vintage_option(ap)
    a = ap.parse_args(argv)
    model = main_model()
    per_chunk = -(-a.samples // CHUNKS)
    jobs = [(speeches, ()), (vintages, ()), (pair_roots, ()), (orders_as_fast, (a.vintage,))] + [(covered, (model, SEED + k, per_chunk)) for k in range(CHUNKS)]
    with ProcessPoolExecutor(a.jobs) as ex:
        texts, vint, roots, orders, *counts = list(ex.map(_run, jobs))
    res = {"files_of": dt.date.today().isoformat(), "seed": SEED, "speeches": texts, "vintages": vint, "indicator": indicator(),
           "pair_roots": roots, "orders_as_fast": orders,
           "bands": {**coverage(sum(counts), per_chunk * CHUNKS), "root": round(model["var"].companion_max_root(), 4)}}
    OUT.write_text(json.dumps(res, indent=2) + "\n")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
