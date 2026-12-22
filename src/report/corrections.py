"""The numbers before and after the corrections of 22 December 2026, side by side.

    python -m src.report.corrections

Reads three sets of result files and writes reports/results/corrections_2026-12-22.csv, one row per number:

  published         reports/results/before_corrections_2026-12-22/published
  old_code          the uncorrected code on the input files frozen on 22 December: before_corrections_2026-12-22/
                    old_code_frozen_data, and the published file where the two are identical
  corrected         reports/results, the corrected code on the same frozen files

old_code against published is the effect of revised data, corrected against old_code the effect of the corrections. The
one-step rows are the exception: the old sampler draws other numbers on another processor, so the first difference holds
that too. Run on 22 December 2026 and not part of the daily run: the daily run rewrites some files in reports/results
with newer data, so the comparison has to stay as it was.
"""

from __future__ import annotations

import json
import tempfile
from functools import cached_property
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
RES = REPO / "reports" / "results"
BEFORE = RES / "before_corrections_2026-12-22"
OUT = RES / "corrections_2026-12-22.csv"
SETS = {"published": [BEFORE / "published"], "old_code": [BEFORE / "old_code_frozen_data", BEFORE / "published"], "corrected": [RES]}
HORIZONS = (1, 3, 6, 12)
INSTITUTIONS = {"riksbank": "Riksbank", "ecb": "ECB", "fed": "Federal Reserve", "pooled": "pooled"}
SE_RUNS = {"K5": "5 factors", "p4": "4 lags", "start2005": "sample from 2005", "foreign_alt": "3-month Euribor (foreign)", "closed": "no foreign block",
           "tb12m": "12-month T-bill", "first_main_gvb2y": "first run (2-year yield)"}
RUNS_ORDER = ["main", "first_main_gvb2y", "cand_a_proxy", "K5", "p4", "pAIC", "tb12m", "start2005", "foreign_alt", "closed"]


class Results:
    """One set of result files; the first folder that has a file wins."""

    def __init__(self, folders: list[Path]):
        self.folders = folders

    def path(self, name: str) -> Path:
        for f in self.folders:
            if (f / name).exists():
                return f / name
        if name.startswith("scores/"):
            return REPO / "data" / name
        raise FileNotFoundError(name)

    def json(self, name):
        return json.loads(self.path(name).read_text())

    def csv(self, name):
        return pd.read_csv(self.path(name))

    @cached_property
    def us(self):
        return self.csv("us_bbe_irfs.csv").query("run == 'main'")

    @cached_property
    def us_meta(self):
        return self.json("us_bbe_meta.json")["runs"]["main"]

    @cached_property
    def ext(self):
        return self.csv("us_extension_irfs.csv")

    @cached_property
    def se(self):
        return self.csv("sweden_favar_irf.csv")

    @cached_property
    def se_meta(self):
        return self.json("sweden_favar_meta.json")

    @cached_property
    def gibbs(self):
        return self.csv("gibbs_irf.csv")

    @cached_property
    def policy(self):
        return self.json("text_policy_validity.json")

    @cached_property
    def labels(self):
        return self.json("text_validation.json")

    def rmse(self, country):
        return self.csv(f"tab_fc_rmse_{country}.csv").set_index(["target", "h"])

    def cw(self, country, pair):
        t = self.csv(f"tab_fc_tests_{country}.csv")
        return t[(t.test == "Clark-West") & (t.model == pair)].set_index(["target", "h"]).p

    def dm(self, country, model):
        t = self.csv(f"tab_fc_tests_{country}.csv")
        return t[(t.test == "DM-HLN vs AR") & (t.model == model)].set_index(["target", "h"])


def at(irf: pd.DataFrame, series: str, h: int, col: str = "point", **where) -> float:
    x = irf[irf.series == series]
    for k, v in where.items():
        x = x[x[k] == v]
    hcol = "h" if "h" in x else "horizon"
    return float(x[x[hcol] == h][col].iloc[0])


def outside_zero(irf: pd.DataFrame, series: str, lo: str, hi: str, side: str = "both", **where) -> int:
    x = irf[irf.series == series]
    for k, v in where.items():
        x = x[x[k] == v]
    below, above = x[hi] < 0, x[lo] > 0
    return int((below if side == "below" else (below | above)).sum())


def rows(r: Results) -> list[tuple[str, str, str, str]]:
    """(part, quantity, findings that touch it, value) for one set of files."""
    out: list[tuple[str, str, str, str]] = []

    def add(part, what, codes, value, fmt="{}"):
        out.append((part, what, codes, "" if value is None else fmt.format(value)))

    # ---------------------------------------------------------------- US replication
    p = "US replication, 1959 to 2001"
    import yaml
    ref = yaml.safe_load((REPO / "config" / "bbe_reference.yaml").read_text())["variables"]
    comp = [k for k, v in ref.items() if v["same_transformation"] and k != "FEDFUNDS"]
    gap = pd.Series({k: abs(r.us_meta["r2"][k] - ref[k]["bbe_r2"]) for k in comp})
    add(p, f"series within 0.1 of BBE's Table I (of {len(gap)})", "C2", int((gap <= 0.1).sum()))
    add(p, "mean absolute gap to Table I", "C2", gap.mean(), "{:.3f}")
    ip = r.us[r.us.series == "INDPRO"].set_index("horizon").point
    cpi = r.us[r.us.series == "CPIAUCSL"].set_index("horizon").point
    add(p, "industrial production, trough (per cent)", "C2", ip.min(), "{:+.2f}")
    add(p, "industrial production, month of the trough", "C2", int(ip.idxmin()))
    add(p, "industrial production after 48 months", "C2", ip.iloc[-1], "{:+.2f}")
    add(p, "CPI, highest response", "C2", cpi.max(), "{:+.2f}")
    add(p, "CPI, first month below zero", "C2", int(cpi[cpi < 0].index.min()))
    add(p, "largest root", "C2", r.us_meta["point_max_root"], "{:.4f}")

    # ---------------------------------------------------------------- US extension
    em = r.json("us_extension_meta.json")
    for run, name in (("ext_gs1", "1-year yield"), ("ext_wuxia", "Wu-Xia rate")):
        p = f"US extension, {name}"
        add(p, "largest root", "C2", em[run]["point_max_root"], "{:.4f}")
        for sid, lab in (("INDPRO", "industrial production"), ("UNRATE", "unemployment rate"), ("CPIAUCSL", "CPI")):
            for h in (24, 48):
                add(p, f"{lab} after {h} months", "C2", at(r.ext, sid, h, run=run), "{:+.2f}")
        add(p, "industrial production: months with the 90% band below zero (of 49)", "C2", outside_zero(r.ext, "INDPRO", "lower", "upper", "below", run=run))

    # ---------------------------------------------------------------- Sweden, main run
    p = "Swedish FAVAR, main run"
    sel = r.json("sweden_favar_selection.json")
    m = r.se_meta["main"]
    add(p, "chosen by the stability rule", "C2", {"cand_a_proxy": "proxy FAVAR", "cand_b_policy_rate": "policy rate"}.get(sel["selected"], sel["selected"]))
    add(p, "largest root", "C2", m["point_max_root"], "{:.4f}")
    add(p, "share of bootstrap draws with a root of 1 or more", "C2", m["draws_max_root_above_1"], "{:.2f}")
    for sid, lab, hs in (("GDP_IND", "GDP indicator", (12, 24, 48)), ("IP_BD", "industrial production", (24,)), ("CPIF", "CPIF", (12, 24, 48)),
                         ("KIX", "KIX (up: weaker krona)", (0, 12, 48)), ("LFS_UNEMP_RATE", "unemployment rate", (24,))):
        for h in hs:
            add(p, f"{lab} after {h} months" if h else f"{lab} on impact", "C2", at(r.se, sid, h, spec="main"), "{:+.2f}")
    for sid, lab in (("GDP_IND", "GDP indicator"), ("IP_BD", "industrial production"), ("CPIF", "CPIF"), ("KIX", "KIX")):
        add(p, f"{lab}: horizons with a 90% band that excludes zero (of 49)", "C2", outside_zero(r.se, sid, "q05", "q95", spec="main"))
    chk = r.csv("sweden_favar_wp445_check.csv")
    add(p, f"agrees with Working Paper 445 (of {len(chk)} items)", "C2", int(chk.agrees.astype(bool).sum()))
    add(p, f"90% band excludes zero in that comparison (of {len(chk)} items)", "C2, E1", int(chk.band_excludes_zero.astype(bool).sum()))

    # ---------------------------------------------------------------- Sweden, other runs
    p = "Swedish FAVARs, all runs"
    runs = [k for k in RUNS_ORDER if k in r.se_meta]
    stable = [k for k in runs if r.se_meta[k]["point_max_root"] < 1]
    add(p, f"runs that pass the stability rule (of {len(runs)})", "C2", len(stable))
    for sid, lab in (("GDP_IND", "GDP indicator"), ("CPIF", "CPIF"), ("KIX", "KIX")):
        for h in (12, 24, 48):
            v = [at(r.se, sid, h, spec=k) for k in stable]
            add(p, f"{lab} after {h} months: stable runs with a positive response", "C2", f"{sum(x > 0 for x in v)} of {len(v)}")
    for k, lab in SE_RUNS.items():
        add(p, f"{lab}: largest root", "C2", r.se_meta[k]["point_max_root"], "{:.4f}")
        add(p, f"{lab}: GDP, CPIF and KIX after 48 months", "C2",
            ", ".join(f"{at(r.se, s, 48, spec=k):+.2f}" for s in ("GDP_IND", "CPIF", "KIX")))
    sm = r.json("sweden_favar_subsample_meta.json")
    add(p, "2-year yield, 2001 to 2014: largest root", "C2", sm["pre2015"]["point_max_root"], "{:.4f}")
    add(p, "2-year yield, 2015 to 2026: largest root", "C2", sm["post2015"]["point_max_root"], "{:.4f}")

    # ---------------------------------------------------------------- local projections
    p = "Swedish local projections"
    lp = r.csv("sweden_lp.csv").query("spec == 'lp_main'")
    for sid, lab in (("GDP_IND", "GDP indicator"), ("CPIF", "CPIF"), ("KIX", "KIX")):
        add(p, f"{lab} after 36 months, local projection", "C2", at(lp, sid, 36), "{:+.2f}")
        add(p, f"{lab} after 36 months, FAVAR", "C2", at(r.se, sid, 36, spec="main"), "{:+.2f}")
    for sid, lab in (("GDP_IND", "GDP indicator"), ("IP_BD", "industrial production"), ("LFS_UNEMP_RATE", "unemployment rate"), ("CPIF", "CPIF"),
                     ("KIX", "KIX"), ("HOUSE_PRICE", "house prices")):
        j = lp[lp.series == sid].set_index("h").join(r.se[(r.se.spec == "main") & (r.se.series == sid)].set_index("h").point.rename("v"), how="inner").dropna()
        add(p, f"{lab}: horizons with the FAVAR inside the band (of {len(j)})", "C2", int(((j.v >= j.lower) & (j.v <= j.upper)).sum()))

    # ---------------------------------------------------------------- one-step estimation
    p = "One-step estimation"
    gm = r.json("gibbs_meta.json")
    for run, series in (("us_gibbs", (("FEDFUNDS", "US federal funds rate", (12, 48)), ("INDPRO", "US industrial production", (12, 48)), ("CPIAUCSL", "US CPI", (12, 48)))),
                        ("se_gibbs_closed", (("POLICY_RATE", "Swedish policy rate", (12, 48)), ("GDP_IND", "Swedish GDP indicator", (24, 48)),
                                             ("CPIF", "Swedish CPIF", (24, 48)), ("KIX", "KIX", (24, 48))))):
        for sid, lab, hs in series:
            for h in hs:
                add(p, f"{lab} after {h} months, posterior median", "B1, C2" if run.startswith("se") else "B1", at(r.gibbs, sid, h, "median", run=run), "{:+.2f}")
        add(p, f"{'US' if run.startswith('us') else 'Sweden'}: largest split R-hat of the responses", "B1", gm[run].get("rhat_max"), "{:.2f}")

    # ---------------------------------------------------------------- speeches
    p = "Speeches"
    s = r.csv("scores/speech_scores.csv")
    add(p, "speeches", "D1", len(s))
    for k in ("riksbank", "ecb", "fed"):
        add(p, f"speeches, {INSTITUTIONS[k]}", "D1", int((s.institution == k).sum()))
    add(p, "labelled speeches used", "D1", r.labels["hawk_300"]["n"])
    add(p, "rank correlation with the labels, dictionary score", "D1", r.labels["hawk_300"]["spearman"], "{:.3f}")
    add(p, "rank correlation with the labels, FinBERT tone", "D1", r.labels["tone_300"]["spearman"], "{:.3f}")
    p = "Next rate decision, monthly"
    for k, lab in INSTITUTIONS.items():
        q = r.policy[k]
        nd = q["next_decisions"]
        add(p, f"{lab}: months (cuts/holds/hikes next)", "D1, D9", f"{q['n_months']} ({nd.get('cut', 0)}/{nd.get('hold', 0)}/{nd.get('hike', 0)})")
        add(p, f"{lab}: AUC, hikes against cuts, dictionary score", "D1, D9", q["hawk"]["auc"]["hike_vs_cut"], "{:.3f}")
        add(p, f"{lab}: p-value of the dictionary score, ordered logit", "D1, D9", q["hawk"]["ordered_logit"]["p"], "{:.4f}")
        add(p, f"{lab}: AUC, hikes against cuts, FinBERT tone", "D1, D9", q["tone"]["auc"]["hike_vs_cut"], "{:.3f}")
    p = "Next decision after a Riksbank speech"
    q = r.policy["riksbank_meetings"]
    nd = q["next_decisions"]
    add(p, "speeches (cuts/holds/hikes next)", "D1, D2", f"{q['n_speeches']} ({nd.get('cut', 0)}/{nd.get('hold', 0)}/{nd.get('hike', 0)})")
    add(p, "AUC, hikes against cuts, dictionary score", "D1, D2", q["hawk"]["hike_vs_cut"], "{:.3f}")
    add(p, "AUC, hikes against cuts, FinBERT tone", "D1, D2", q["tone"]["hike_vs_cut"], "{:.3f}")
    mk = r.json("text_market_validity.json")
    p = "Speeches and 2-year yields"
    for k in ("riksbank", "ecb", "fed"):
        v = mk[k]["monthly"]["hawk"]
        add(p, f"{INSTITUTIONS[k]}: monthly rank correlation (p-value)", "D1, D9", f"{v['spearman']:.3f} ({v['spearman_p']:.4f})")
    p = "FAVARs with speeches"
    c = r.csv("text_favar_shock_comparison.csv").set_index("model").corr_with_no_text_shock
    for k, lab in (("se_text_before", "Sweden, speeches before the indicator"), ("se_text_after", "Sweden, speeches after the indicator"),
                   ("us_text_before", "US, speeches before the indicator"), ("us_text_after", "US, speeches after the indicator")):
        add(p, f"{lab}: correlation with the shock without speeches", "D1, C2", c[k], "{:.4f}")

    # ---------------------------------------------------------------- forecasts
    for country, label in (("sweden", "Sweden"), ("us", "US")):
        p = f"Forecasts, {label}"
        t = r.rmse(country)
        codes = "A2" if country == "sweden" else "C2"
        both = "A2, C2" if country == "sweden" else "C2"
        for tg in ("IP", "inflation", "unemployment"):
            add(p, f"{tg}: RMSE of the autoregression at 1, 3, 6 and 12 months", "A2" if country == "sweden" else "none", ", ".join(f"{t.loc[(tg, h), 'AR RMSE']:.3f}" for h in HORIZONS))
            for mdl in ("DI", "FAVAR", "FAVAR_TEXT", "BVAR", "ENET", "RF", "LGBM"):
                if mdl in t:
                    c_ = {"BVAR": f"{codes}, A5" if country == "sweden" else "A5, C2", "FAVAR_TEXT": both + ", D1"}.get(mdl, both)
                    add(p, f"{tg}: {mdl}, RMSE ratio at 1, 3, 6 and 12 months", c_, ", ".join(f"{t.loc[(tg, h), mdl]:.3f}" for h in HORIZONS))
        cw = r.cw(country, "FAVAR vs AR")
        dm = r.dm(country, "FAVAR")
        for tg in ("IP", "inflation", "unemployment"):
            add(p, f"{tg}: FAVAR, Clark-West p-values at 1, 3, 6 and 12 months", both, ", ".join(f"{cw[(tg, h)]:.4f}" for h in HORIZONS))
        cells = [(tg, h) for tg in ("inflation", "unemployment") for h in HORIZONS]
        add(p, "FAVAR, inflation and unemployment: Clark-West below 5 per cent", both, f"{sum(cw[k] < 0.05 for k in cells)} of 8")
        add(p, "the same, Diebold-Mariano, FAVAR more accurate", both, f"{sum(dm.p[k] < 0.05 and dm.stat[k] > 0 for k in cells)} of 8")
    pair = r.csv("tab_fc_text_pair.csv")
    for country, label in (("sweden", "Sweden"), ("us", "US")):
        p = f"Forecasts, {label}"
        x = pair[pair.country == country]
        add(p, "with speeches over without: lowest and highest RMSE ratio", "D1, A2, C2" if country == "sweden" else "D1, C2", f"{x['rel RMSE'].min():.3f} to {x['rel RMSE'].max():.3f}")
        add(p, f"with speeches: lowest Clark-West p-value (of {len(x)})", "D1, A2, C2" if country == "sweden" else "D1, C2", x["CW p"].min(), "{:.4f}")
    return out


def forecast_files(folders: list[Path], into: Path) -> Path:
    """One set of forecast files as links in a folder; the first folder that has a file wins."""
    for country in ("sweden", "us"):
        (into / country).mkdir(parents=True)
        for f in reversed(folders):
            for src in (f / "forecasts" / country).glob("*.csv"):
                link = into / country / src.name
                link.unlink(missing_ok=True)
                link.symlink_to(src)
    return into


def forecast_data(folders: list[Path]) -> dict[str, pd.DataFrame]:
    """The forecasts of one set of result files with their outcomes, by country."""
    from src.eval import evaluate as E
    stored = E.FC
    with tempfile.TemporaryDirectory() as tmp:
        try:
            E.FC = forecast_files(folders, Path(tmp) / "forecasts")
            return {c: E.load(c) for c in ("sweden", "us")}
        finally:
            E.FC = stored


def without_two_origins(us: pd.DataFrame) -> dict[str, str]:
    """RMSE ratios of the main US FAVAR without the origins May and June 2020, by target. The corrected filling moves the
    forecasts of these two far more than all others, so these ratios show what it does elsewhere."""
    from src.eval import evaluate as E
    from src.eval.added import EXPLODES
    out = {}
    for tg in ("ip", "inflation", "unemployment"):
        r = []
        for h in HORIZONS:
            w = E.wide(us, "expanding", tg, h)
            w = w[~w.index.isin(EXPLODES)]
            r.append(E.rmse(w["truth"] - w["FAVAR"]) / E.rmse(w["truth"] - w["AR"]))
        out[E.TARGET_LABEL[tg]] = ", ".join(f"{x:.3f}" for x in r)
    return out


def sets_with_every_model(data: dict[str, pd.DataFrame]) -> tuple[dict[str, int], int]:
    """Number of 90% model confidence sets that keep every model, with each of the two bootstraps, and number of sets.

    The files from before the corrections only hold the random blocks, so the sets are computed again here."""
    from src.eval import evaluate as E
    from src.eval import stats as S
    n, total = {"stationary": 0, "circular": 0}, 0
    data = {**data, "us": data["us"][data["us"].origin >= "2005-01"]}
    for country, windows in (("sweden", ["expanding"]), ("us", ["expanding", "expanding_from_1997"])):
        for tg in ("ip", "inflation", "unemployment"):
            for h in HORIZONS:
                w = E.wide(data[country], windows, tg, h)
                losses = pd.DataFrame({m: (w["truth"] - w[m]) ** 2 for m in w.columns if m != "truth"})
                total += 1
                for b in n:
                    n[b] += int(S.mcs(losses, h, bootstrap=b).in_mcs.all())
    return n, total


def from_forecast_files() -> list[tuple[str, str, str, str, str, str]]:
    """The rows that need the single forecasts and not only the stored tables."""
    data = {k: forecast_data(v) for k, v in SETS.items()}
    ratio = {k: without_two_origins(d["us"]) for k, d in data.items()}
    out = [("Forecasts, US", f"{tg}: FAVAR, RMSE ratio without the origins May and June 2020 (made after the results)", "C2", *(ratio[k][tg] for k in SETS))
           for tg in ratio["corrected"]]
    counts = {k: sets_with_every_model(d) for k, d in data.items()}
    keys = ["country", "target", "h"]
    checks = (("corrected", "in_mcs", "circular"), ("corrected", "in_mcs_stationary", "stationary"), ("published", "in_mcs", "stationary"))
    for name, column, b in checks:      # what the evaluation itself stored
        stored = int(Results(SETS[name]).csv("forecast_mcs_long.csv").groupby(keys)[column].all().sum())
        if stored != counts[name][0][b]:
            raise RuntimeError(f"{name}, {b} blocks: {counts[name][0][b]} sets keep every model here, {stored} in the stored file")
    p, total = "Model confidence sets", counts["corrected"][1]
    return out + [(p, f"sets that keep every model (of {total}), {lab}", codes, *(str(counts[k][0][b]) for k in SETS))
                  for b, lab, codes in (("stationary", "blocks of random length", "A2, C2, A5"), ("circular", "blocks of h months (on the published forecasts counted afterwards)", "A6, A2, C2, A5"))]


def main() -> None:
    tab = None
    for name, folders in SETS.items():
        x = pd.DataFrame(rows(Results(folders)), columns=["part", "quantity", "findings", name])
        tab = x if tab is None else tab.merge(x, on=["part", "quantity", "findings"], how="outer", sort=False, validate="1:1")
    if tab[["part", "quantity"]].duplicated().any():
        raise RuntimeError("a row appears twice")
    order = {k: i for i, k in enumerate(zip(*[pd.DataFrame(rows(Results(SETS["corrected"])))[c] for c in (0, 1)]))}
    tab = tab.assign(o=[order[k] for k in zip(tab.part, tab.quantity)]).sort_values("o").drop(columns="o")
    tab = pd.concat([tab, pd.DataFrame(from_forecast_files(), columns=tab.columns)], ignore_index=True).fillna("")
    tab.to_csv(OUT, index=False)
    same = (tab.published == tab.corrected).sum()
    print(f"{len(tab)} rows; {same} the same before and after; {(tab.published != tab.old_code).sum()} changed by revised data")


if __name__ == "__main__":
    main()
