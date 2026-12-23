"""Write report/generated/: number macros, tables, figure copies and the results log.

    python -m src.report.generate

Everything in report/generated/ comes from files in reports/results/, data/scores/ and
reports/figures/; nothing is typed by hand. The results log gets one dated line per changed input,
from fixed templates.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
import shutil
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import yaml  # noqa: E402

from src.models.plots_us_bbe import AQUA, BLUE, INK, INK2, ORANGE  # noqa: E402
from src.models.run_sweden_favar import month_ranges  # noqa: E402
from src.report import claims, estimated, target_units  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
RES = REPO / "reports" / "results"
FIG = REPO / "reports" / "figures"
GEN = REPO / "report" / "generated"
SCORES = REPO / "data" / "scores"

macros: dict[str, str] = {}


RUN_LABELS = {"main": "main", "K5": "5 factors", "p4": "4 lags", "pAIC": "lags by AIC", "tb12m": "12-month T-bill",
              "start2005": "sample from 2005", "foreign_alt": "3-month Euribor (foreign)", "closed": "no foreign block",
              "first_main_gvb2y": "first run (2-year yield)", "cand_a_proxy": "proxy FAVAR (a)", "cand_b_policy_rate": "policy rate (b)",
              "pre2015": "2001-02 to 2014-12", "post2015": "2015-01 to 2026-09",
              "ext_gs1": "1-year Treasury yield", "ext_wuxia": "Wu-Xia shadow rate",
              "se_no_text": "Sweden, no speech factor", "se_text_before": "Sweden, speech factor before indicator",
              "se_text_after": "Sweden, speech factor after indicator", "us_no_text": "US, no speech factor",
              "us_text_before": "US, speech factor before indicator", "us_text_after": "US, speech factor after indicator"}
IND_LABELS = {"POLICY_RATE": "policy rate", "GVB_2Y": "2-year yield", "TB_12M": "12-month T-bill"}
WORDS = ("none", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve")


def mac(name: str, value, fmt: str = "{}") -> None:
    """A number for the texts. The minus of a negative number is set as a minus sign, in running text and in formulas; the
    hyphens of dates and names stay."""
    if not name.isalpha():
        raise ValueError(name)
    v = fmt.format(value) if not isinstance(value, str) else value
    macros[name] = re.sub(r"(?<![\w$)}])-(?=\d)", lambda m: r"\ensuremath{-}", v)


def outside_zero(lower, upper) -> tuple[str, str]:
    """The months in which a band lies below zero and those in which it lies above, as text; positions are the months."""
    lo, up = np.asarray(lower), np.asarray(upper)
    return month_ranges(np.flatnonzero(up < 0).tolist()) or "none", month_ranges(np.flatnonzero(lo > 0).tolist()) or "none"


def tex_escape(s) -> str:
    s = str(s)
    for a, b in (("\\", r"\textbackslash{}"), ("&", r"\&"), ("%", r"\%"), ("_", r"\_"), ("#", r"\#"), ("$", r"\$")):
        s = s.replace(a, b)
    return s


def breakable(s: str) -> str:
    """Allow line breaks after underscores, slashes and dots in escaped prose (file names, paths)."""
    return s.replace(r"\_", r"\_\allowbreak{}").replace("/", r"/\allowbreak{}")


def table(df: pd.DataFrame, path: Path, caption: str, label: str, colspec: str | None = None, fontsize: str = r"\small", one_page: bool = False) -> None:
    cols = list(df.columns)
    colspec = colspec or ("l" * len(cols))
    if len(df) > 35 and not one_page:   # too long for one float: break across pages
        longtable(df, path, caption, label, colspec)
        return
    lines = [r"\begin{table}[H]", r"\centering", fontsize, r"\begin{adjustbox}{max width=\linewidth}", rf"\begin{{tabular}}{{{colspec}}}", r"\toprule",
             " & ".join(tex_escape(c) for c in cols) + r" \\", r"\midrule"]
    for _, r in df.iterrows():
        lines.append(" & ".join(tex_escape(v) for v in r.to_list()) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{adjustbox}", rf"\caption{{{caption}}}", rf"\label{{{label}}}", r"\end{table}"]
    path.write_text("\n".join(lines) + "\n")


def figure_file(src: Path, name: str, caption: str, label: str, width: str = r"\linewidth") -> None:
    if not src.exists():
        return
    shutil.copy(src, GEN / name)
    (GEN / f"fig_{label}.tex").write_text(
        "\n".join([r"\begin{figure}[H]", r"\centering", rf"\includegraphics[width={width}]{{{name}}}",
                   rf"\caption{{{caption}}}", rf"\label{{fig:{label}}}", r"\end{figure}"]) + "\n")


# ------------------------------------------------------------------------------------ Phase 1
def us_replication() -> None:
    meta = json.loads((RES / "us_bbe_meta.json").read_text())
    r2 = pd.read_csv(RES / "us_bbe_r2.csv")
    irf = pd.read_csv(RES / "us_bbe_irfs.csv")
    m = meta["runs"]["main"]
    mac("usT", m["T"]); mac("usN", m["N"]); mac("usNslow", m["n_slow"])
    mac("usShockShare", round(100 * m["policy_shock_share"]), "{}\\%")
    mac("usBaiNg", meta["panels"]["bbe/bbe_appendix"]["bai_ng"]["IC_p2"])
    mac("usMaxRoot", m["point_max_root"])
    # R2 against BBE's Table I (QJE; the same values as Table 1 of the working paper), from the run metadata so
    # that every first-step reading is covered: K (main), K+M reduced to K (step_KM), K+M all kept (step_K1).
    ref = yaml.safe_load((REPO / "config" / "bbe_reference.yaml").read_text())["variables"]
    comp = [k for k, v in ref.items() if v["same_transformation"] and k != "FEDFUNDS"]
    for run, pre in (("main", "usMain"), ("step_KM", "usKM"), ("step_K1", "usKMFull")):
        rr = meta["runs"][run]["r2"]
        gap = pd.Series({k: abs(rr[k] - ref[k]["bbe_r2"]) for k in comp})
        mac(pre + "Comparable", len(gap)); mac(pre + "Within", int((gap <= 0.1).sum())); mac(pre + "Gap", round(gap.mean(), 3))
        mac(pre + "CpiR", round(float(rr["CPIAUCSL"]), 2))
        if run == "main":
            names = {"BOGMBASE": "the monetary base", "HOUST": "housing starts", "CES3000000008": "average hourly earnings"}
            label = r2[r2.run == "main"].set_index("series").label
            largest = gap.sort_values(ascending=False).head(3)
            mac("usMainLargestGaps", estimated.join([f"{names.get(k, label[k])} ({g:.3f})" for k, g in largest.items()]))
    ip = irf[(irf.run == "main") & (irf.series == "INDPRO")].set_index("horizon")
    mac("usIpTrough", round(ip.point.min(), 2)); mac("usIpTroughH", int(ip.point.idxmin())); mac("usIpEnd", round(ip.point.iloc[-1], 2))
    cpi = irf[(irf.run == "main") & (irf.series == "CPIAUCSL")].set_index("horizon")
    mac("usCpiMax", round(cpi.point.max(), 2)); mac("usCpiMaxH", int(cpi.point.idxmax()))
    neg = cpi.point[cpi.point < 0]
    mac("usCpiNegFrom", int(neg.index.min()) if len(neg) else "never")
    us_figure_one(meta, r2, irf)
    grid = pd.read_csv(RES / "us_bbe_grid.csv").query("transforms == 'bbe_appendix' and K == 3").set_index("p")
    mac("usCpiSixLags", f"{grid.cpi_h48[6]:+.2f}")
    for tag, run in (("End", "main"), ("Bic", "bic_lags")):
        w = irf[(irf.run == run) & (irf.series == "CPIAUCSL") & (irf.horizon == 48)].iloc[0]
        mac(f"usCpi{tag}", f"{w.point:+.2f}"); mac(f"usCpi{tag}Band", f"{w.lower:+.2f} to {w.upper:+.2f}")
    mac("usBicLags", meta["runs"]["bic_lags"]["p"])
    year, month = Path(meta["data"]["file"]).name[:7].split("-")
    mac("usVintage", pd.Timestamp(int(year), int(month), 1).strftime("%B %Y"))
    g = r2[(r2.run == "main") & r2.bbe_r2.notna()][["label", "r2", "bbe_r2", "same_transformation_as_bbe"]].copy()
    g["r2"] = g.r2.round(2); g["bbe_r2"] = g.bbe_r2.round(2)
    g["same_transformation_as_bbe"] = g.same_transformation_as_bbe.map({True: "yes", False: "no"})
    g.columns = ["Series", "R2, ours", "R2, BBE Table I", "same series and code"]
    table(g, GEN / "tab_us_r2.tex", "Share of each plotted series' variance explained by the factors and the funds rate: main run against Table I of BBE (2005, p.~414). Table 1 of the working paper has the same values. The counts in the text leave out the funds rate, whose share is 1 by construction.", "tab:usr2", "lrrl")
    figure_file(FIG / "us_bbe_main.png", "us_bbe_main.png", "US, 1959:03 to 2001:08: responses to a 25 bp funds rate shock, main specification (K = 3, 13 lags, 90\\% bands, 500 draws).", "usmain")
    figure_file(FIG / "us_bbe_main_bbe_layout.png", "us_bbe_main_bbe_layout.png", "US main run in the layout and standard deviation units of Figure II of BBE (2005, p.~408); the paper's figure itself is not reproduced here.", "uslayout")
    figure_file(FIG / "us_price_puzzle.png", "us_price_puzzle.png", "US: CPI response across specifications.", "uspp")
    figure_file(FIG / "gibbs_vs_two_step.png", "gibbs_vs_two_step.png", "One-step Bayesian FAVAR (Gibbs sampling, BBE's prior on the idiosyncratic variances, four chains pooled) against the two-step estimates. Sweden: the main specification (policy rate) without the foreign block, against the two-step run without it.", "gibbs")
    ext = RES / "us_extension_meta.json"
    if ext.exists():
        em = json.loads(ext.read_text())
        rows = [{"run": RUN_LABELS.get(k, k), "sample": f"{v['sample'][0][:7]} to {v['sample'][1][:7]}", "T": v["T"], "N": v["N"], "lags": v["p"],
                 "shock share": v["policy_shock_share"], "max root": v["point_max_root"]} for k, v in em.items()]
        table(pd.DataFrame(rows), GEN / "tab_us_ext.tex", "US extension runs: 1-year Treasury yield as indicator over the full sample, and the Wu-Xia shadow rate over its coverage.", "tab:usext", "llrrrrr")
        figure_file(FIG / "us_ext_gs1.png", "us_ext_gs1.png", "US extension: 25 bp shock to the 1-year Treasury yield, 1959:03 to 2026:09.", "usextgs1")
        figure_file(FIG / "us_ext_wuxia.png", "us_ext_wuxia.png", "US extension: 25 bp shock to the Wu-Xia shadow rate, 1960:01 to 2022:02.", "usextwx")


def us_figure_one(meta: dict, r2: pd.DataFrame, irf: pd.DataFrame) -> None:
    """The main run against Figure 1 of BBE's working paper: where the bands exclude zero, the lowest response and the last one.
    The paper's side was read once from the drawing and is stored in config/bbe_reference.yaml, with its precision."""
    ref = yaml.safe_load((REPO / "config" / "bbe_reference.yaml").read_text())
    names = r2[r2.run == "main"].set_index("series").label
    used = {"INDPRO": ("Ip", ("Below", "Sd", "SdMonth")), "CPIAUCSL": ("Cpi", ("Below", "SdEnd")), "CES3000000008": ("Earn", ("Below", "SdEnd")), "DPCERA3M086SBEA": ("Cons", ("Below",))}
    ranges = lambda x: ", ".join(str(a) if a == b else f"{a} to {b}" for a, b in x) or "none"      # noqa: E731
    rows = []
    for sid, b in ref["figure1"].items():
        key = sid + ":growth" if ref["variables"][sid].get("bbe_layout") == "growth" else sid
        x = irf[(irf.run == "main") & (irf.series == key)].sort_values("horizon")
        point = x.point.to_numpy() * meta["sd_units"][sid]
        below, above = outside_zero(x.lower, x.upper)
        rows.append({"series": names[sid], "below 0, here": below, "below 0, BBE": ranges(b["below"]), "above 0, here": above, "above 0, BBE": ranges(b["above"]),
                     "lowest (month), here": f"{point.min():.2f} ({point.argmin()})", "lowest (month), BBE": f"{b['lowest']:.2f} ({b['month']})",
                     "after 48m, here": f"{point[48]:.2f}", "after 48m, BBE": f"{b['after_48']:.2f}"})
        if sid == "INDPRO":          # the reading of BBE's first step that keeps all purged components
            mac("usKMFullIpSd", f"{irf[(irf.run == 'step_K1') & (irf.series == key)].point.min() * meta['sd_units'][sid]:.2f}")
        name, stats = used.get(sid, ("", ()))
        here = {"Below": below, "Sd": f"{point.min():.2f}", "SdMonth": int(point.argmin()), "SdEnd": f"{point[48]:.2f}"}
        there = {"Below": ranges(b["below"]), "Sd": f"{b['lowest']:.2f}", "SdMonth": b["month"], "SdEnd": f"{b['after_48']:.2f}"}
        for s in stats:
            mac("us" + name + s, here[s]); mac("bbe" + name + s, there[s])
    table(pd.DataFrame(rows).replace("-0.00", "0.00"), GEN / "tab_us_bands.tex",
          "The main US run against Figure 1 of BBE's working paper \\citep{bernanke2004feds} for the series that are comparable: months in which the 90\\% band lies below or above zero, the lowest response with its month, and the response after 48 months, in BBE's standard deviation units (payroll employment not cumulated, as in their figure). "
          "BBE's side is read from the vector graphics of that figure, and the first and last month of a range can be off by one or two. The published Figure II shows by eye the same point estimates, with bands that are close but not identical.",
          "tab:usbands", "lllllrrrr", r"\scriptsize\setlength{\tabcolsep}{4pt}")


# ------------------------------------------------------------------------------------ Sweden panel and FAVAR
def sweden() -> None:
    fz = json.loads((RES / "sweden_panel_freeze.json").read_text())
    mac("seT", fz["panel_shape"][0]); mac("seN", fz["panel_shape"][1])
    mac("seTrob", fz["panel_2005_shape"][0]); mac("seNrob", fz["panel_2005_shape"][1])
    meta = json.loads((RES / "sweden_favar_meta.json").read_text())
    rows = []
    selected = meta["main"].get("selected_candidate")
    for k, v in meta.items():
        if k == selected:   # same run as "main"
            continue
        rows.append({"run": RUN_LABELS.get(k, k) + (f" (= {RUN_LABELS.get(v['selected_candidate'], v['selected_candidate'])})" if k == "main" else ""),
                     "indicator": IND_LABELS.get(v["indicator"], v["indicator"]),
                     "identification": "instrument" if v.get("identification", "recursive") != "recursive" else "recursive",
                     "sample": f"{v['sample'][0]} to {v['sample'][1]}", "T": v["T"], "N (SE+EA)": f"{v['N_domestic']}+{v['N_foreign']}",
                     "K": v["K"], "lags": v["p"], "max root": f"{v['point_max_root']:.3f}",
                     "stable": "yes" if v["point_max_root"] < 1 else "no",
                     "draws root>=1": f"{v['draws_max_root_above_1']:.2f}"})
    df = pd.DataFrame(rows)
    table(df, GEN / "tab_se_specs.tex", "Swedish FAVAR runs. Max root: largest companion root of the point estimate; stable: below 1, the condition for a main result (decisions log, 19 December 2026); last column: share of bootstrap draws with a root of at least 1, which is raised by the way the bootstrap rebuilds the euro area series (Appendix~\\ref{app:details}). Runs that are not stable are reported, but their responses do not die out and are not valid as estimates of a policy shock's effects.", "tab:sespecs", "lllllrrrrll", r"\scriptsize")
    m = meta["main"]
    mac("seMaxRoot", m["point_max_root"]); mac("seShockShare", m["policy_shock_share"]); mac("seLags", m["p"])
    first = meta["first_main_gvb2y"]
    mac("seFirstRoot", first["point_max_root"])
    sel = json.loads((RES / "sweden_favar_selection.json").read_text())
    names = {"cand_a_proxy": "(a) proxy FAVAR, 2-year yield", "cand_b_policy_rate": "(b) policy rate",
             "cand_c_gvb2y_pre2015": "(c) 2-year yield to 2014-12", "cand_d_gvb2y_p4": "(d) 2-year yield, 4 lags"}
    srows = [{"candidate": names.get(c["candidate"], c["candidate"]), "largest root": f"{c['largest_root']:.4f}",
              "passes": "yes" if c["passes"] else "no",
              "first-stage F": f"{c['first_stage_F']:.1f}" if "first_stage_F" in c else "",
              "role": "main result" if c["role"] == "main" else "robustness (fails the rule)"} for c in sel["candidates"]]
    srows += [{"candidate": names.get(n, n), "largest root": "", "passes": "", "first-stage F": "", "role": "not run (an earlier candidate passed)"}
              for n in sel["not_run"]]
    table(pd.DataFrame(srows), GEN / "tab_se_selection.tex", "Choice of the main Swedish result under the stability rule: candidates in their fixed order; the first with a largest root below 1 is the main result. The first-stage F is for the indicator's VAR residual on the instrument.", "tab:sesel", "llllp{4.4cm}")
    cand = {c["candidate"]: c for c in sel["candidates"]}
    if "cand_a_proxy" in cand:
        mac("seProxyF", f"{cand['cand_a_proxy']['first_stage_F']:.1f}")
        mac("seProxyFRobust", f"{meta['cand_a_proxy']['first_stage_F_robust']:.1f}")
        mac("seProxyRoot", cand["cand_a_proxy"]["largest_root"])
    ind_label = {"POLICY_RATE": "the policy rate", "GVB_2Y": "the 2-year government bond yield"}.get(m["indicator"], m["indicator"])
    mac("seMainIndicator", ind_label)
    mac("seBaiNg", m["bai_ng_domestic"].get("IC_p2")); mac("seBaiNgF", m["bai_ng_foreign"].get("IC_p2"))
    ext = pd.read_csv(RES / "sweden_favar_wp445_check.csv")
    ext["agrees"] = ext.agrees.map({True: "yes", False: "no"}); ext["band_excludes_zero"] = np.where(ext.band_excludes_zero, "yes, " + ext["where"].fillna(""), "no")
    ext = ext.drop(columns="where")
    ext.columns = ["Item", "Riksbank WP 445", "This report (main run)", "Same sign/timing", "90% band excludes 0"]
    table(ext, GEN / "tab_se_wp445.tex", "Main Swedish run against the description of a target-rate shock in Riksbank Working Paper 445 (signs and timing only; the shocks differ in size and identification). h is the month after the shock.", "tab:wp445", "p{3.2cm}p{3.4cm}p{4.6cm}lp{2.6cm}", r"\scriptsize")
    fr = pd.read_csv(RES / "sweden_foreign_rule.csv")
    pr = pd.read_csv(RES / "sweden_policy_rule.csv")
    pol = pd.concat([pr.assign(block="Sweden"), fr.assign(block="euro area")], ignore_index=True)
    keep = [c for c in pol.columns if c in ("block", "candidate", "first_obs", "last_obs", "coverage") or c.startswith("moving") or c == "passes"]
    pol = pol[keep]
    pol["passes"] = pol.passes.map({True: "yes", False: "no"})
    note = ""
    if (RES / "disclosures.json").exists():
        x = json.loads((RES / "disclosures.json").read_text())
        ind = x["indicator"]
        rate = {"block": "Sweden", "candidate": f"{ind['candidate']} (not a candidate)", "first_obs": ind["first_obs"], "last_obs": ind["last_obs"], "coverage": ind["coverage"],
                "passes": "yes" if ind["share"] >= ind["needed"] and ind["coverage"] >= 0.95 else "no", next(c for c in pol.columns if c.startswith("moving")): ind["share"]}
        at = int((pol.block == "Sweden").sum())
        pol = pd.concat([pol.iloc[:at], pd.DataFrame([rate]), pol.iloc[at:]], ignore_index=True)
        note = (f" The policy rate was not a candidate. It would have failed: its monthly average moved in {ind['moved']} of those {ind['months']} months. "
                f"It became the indicator of the main model later, under the stability rule. Its row was computed from the files of {estimated.day(x['files_of'])}.")
    table(pol, GEN / "tab_policy_rule.tex", "Policy indicator test: coverage of 2001-02 to 2026-09 and share of months with a non-zero change in 2015-02 to 2022-04, with minimums of 95 and 80 per cent. The first candidate that passes is the indicator." + note,
          "tab:polrule", "lllllll", r"\scriptsize")
    figure_file(FIG / "sweden_favar_main.png", "sweden_favar_main.png", f"Sweden: responses to a 25 bp shock to {ind_label}, main run (selected under the stability rule).", "semain")

    def unstable(runs) -> str:
        bad = [f"{RUN_LABELS.get(k, k)} ({meta[k]['point_max_root']:.4f})" for k in runs if k in meta and meta[k]["point_max_root"] >= 1]
        return f"; {' and '.join(bad)} {'fail' if len(bad) > 1 else 'fails'} the stability rule (largest root in brackets) and {'are' if len(bad) > 1 else 'is'} shown only as a diagnosis" if bad else ""

    for i, t in ((1, "factors and lags" + unstable(["K5", "p4", "pAIC"])), (2, "12-month T-bill as indicator, and the sample from 2005" + unstable(["tb12m", "start2005"])),
                 (3, "foreign block" + unstable(["foreign_alt", "closed"])),
                 (4, "runs that fail the stability rule (the first main run with the 2-year yield, and the proxy FAVAR); their responses do not die out and are shown only as a diagnosis")):
        figure_file(FIG / f"sweden_favar_robustness{i}.png", f"sweden_favar_robustness{i}.png", f"Sweden, robustness: {t}.", f"serob{i}")
    irf = pd.read_csv(RES / "sweden_favar_irf.csv")
    key = [("GDP_IND", 24, "GDP, 24m"), ("GDP_IND", 48, "GDP, 48m"), ("CPIF", 24, "CPIF, 24m"), ("CPIF", 48, "CPIF, 48m"),
           ("KIX", 0, "KIX, impact"), ("KIX", 12, "KIX, 12m"), ("LFS_UNEMP_RATE", 24, "unempl., 24m")]
    order = ["main"] + [k for k in meta if k not in ("main", selected)]
    krows = []
    for sp in order:
        r = {"run": RUN_LABELS.get(sp, sp) + (" (stable)" if meta[sp]["point_max_root"] < 1 else " (not stable)")}
        for sid, h, lab in key:
            x = irf[(irf.spec == sp) & (irf.series == sid) & (irf.h == h)]
            if len(x):
                x = x.iloc[0]
                r[lab] = f"{x.point:+.2f}" + ("*" if (x.q05 > 0 or x.q95 < 0) else "")
        krows.append(r)
    table(pd.DataFrame(krows), GEN / "tab_se_keyresp.tex",
          "Key Swedish responses to a 25 basis point shock across runs (per cent; unemployment in percentage points; KIX up means a weaker krona). * the 90\\% band excludes zero. Runs that are not stable are shown for the diagnosis only."
          + (f" The lag length chosen by AIC is {meta['pAIC']['p']}, so ``4 lags'' and ``lags by AIC'' are the same model." if meta["pAIC"]["p"] == meta["p4"]["p"] else ""),
          "tab:sekeyresp", "lrrrrrrr", r"\scriptsize")
    stable_runs = [k for k in order if meta[k]["point_max_root"] < 1]
    mac("seAicLags", WORDS[meta["pAIC"]["p"]])
    mac("seStableRuns", len(stable_runs))
    mac("seStableModels", len({tuple(irf[irf.spec == k].sort_values(["series", "h"]).point) for k in stable_runs}))
    mac("seStarCount", sum(str(v).endswith("*") for r in krows if "(stable)" in r["run"] for k, v in r.items() if k != "run"))
    lpf = RES / "sweden_lp.csv"
    if lpf.exists():
        lp = pd.read_csv(lpf)
        names_lp = {"GDP_IND": "GDP indicator", "IP_BD": "industrial production", "LFS_UNEMP_RATE": "unemployment rate", "CPIF": "CPIF",
                    "KIX": "KIX", "HOUSE_PRICE": "house prices"}
        crow = []
        for sid, lab in names_lp.items():
            a = lp[(lp.spec == "lp_main") & (lp.series == sid)].set_index("h")
            b = irf[(irf.spec == "main") & (irf.series == sid)].set_index("h")[["point", "q05", "q95"]].rename(columns={"point": "v"})
            j = a.join(b, how="inner").dropna()
            if len(j):
                below, above = outside_zero(j.lower, j.upper)
                sides = "; ".join(f"{side}, {m}" for side, m in (("below", below), ("above", above)) if m != "none") or "none"
                crow.append({"series": lab, "horizons": len(j),
                             "FAVAR inside LP band": f"{((j.v >= j.lower) & (j.v <= j.upper)).mean():.2f}",
                             "LP band excludes 0, months": sides, "width, LP / FAVAR": f"{(j.upper - j.lower).mean() / (j.q95 - j.q05).mean():.2f}",
                             "LP point, 12m": f"{a.point.get(12, float('nan')):+.2f}", "FAVAR, 12m": f"{b.v.get(12, float('nan')):+.2f}",
                             "LP point, 36m": f"{a.point.get(36, float('nan')):+.2f}", "FAVAR, 36m": f"{b.v.get(36, float('nan')):+.2f}"})
                tag = {"GDP_IND": "Gdp", "IP_BD": "Ip", "LFS_UNEMP_RATE": "Unemp", "CPIF": "Cpif", "KIX": "Kix", "HOUSE_PRICE": "House"}[sid]
                mac("lpIn" + tag, f"{100 * ((j.v >= j.lower) & (j.v <= j.upper)).mean():.0f}\\%")
                if tag in ("Gdp", "Ip", "Kix"):
                    mac("lpBelow" + tag, int((j.upper < 0).sum()))
                if tag == "Cpif":
                    mac("lpAbove" + tag, int((j.lower > 0).sum()))
        table(pd.DataFrame(crow), GEN / "tab_se_lpcheck.tex",
              "Local projections against the main FAVAR (same recursive identification, 25 basis point shock): share of horizons 0 to 48 at which the FAVAR point estimate lies inside the 90\\% band of the local projection, months in which that band lies below or above zero, its mean width relative to the FAVAR's band, and the two point estimates at 12 and 36 months. "
              "The bands of the local projections are too narrow for their label (Appendix~\\ref{app:details}).",
              "tab:selpcheck", "lrrp{3.6cm}rrrrr", r"\scriptsize")
    lpm = RES / "sweden_lp_meta.json"
    if lpm.exists():
        figure_file(FIG / "sweden_lp_main.png", "sweden_lp_main.png", f"Sweden: local projections with the main identification ({ind_label} ordered last) against the main FAVAR.", "selpmain")
        figure_file(FIG / "sweden_lp_gvb2y.png", "sweden_lp_gvb2y.png", "Sweden, 2-year yield as indicator: local projections, recursive and with the Riksbank's 2-year swap surprises as instrument, against the explosive first main run. The instrument is weak (first-stage $F$ of \\seProxyF). Its projection is drawn without a band; the stored 90\\% band is wide: \\lpIvGdp{} per cent for GDP in month \\lpIvGdpMonth{} (estimate \\lpIvGdpPoint) and \\lpIvIp{} for industrial production in month \\lpIvIpMonth{} (estimate \\lpIvIpPoint).", "selpgvb")
        iv = lp[lp.spec == "lp_iv_gvb2y"]
        for tag, sid in (("Gdp", "GDP_IND"), ("Ip", "IP_BD")):
            w = iv[iv.series == sid].set_index("h")
            h = int(w.point.idxmin())
            mac(f"lpIv{tag}Month", h); mac(f"lpIv{tag}Point", f"{w.point[h]:.1f}")
            mac(f"lpIv{tag}", " to ".join(f"{v:+.1f}" for v in (w.lower[h], w.upper[h])))
    figure_file(FIG / "sweden_policy_indicators.png", "sweden_policy_indicators.png", "Policy indicator candidates.", "sepol")
    sub = RES / "sweden_favar_subsample_meta.json"
    if sub.exists():
        sm = json.loads(sub.read_text())
        if "post2015" in sm:
            mac("seSubPostRoot", f"{sm['post2015']['point_max_root']:.2f}")
        rows = [{"run": RUN_LABELS.get(k, k), "sample": f"{v['sample'][0]} to {v['sample'][1]}", "T": v["T"], "lags": v["p"],
                 "shock share": f"{v['policy_shock_share']:.2f}", "max root": f"{v['point_max_root']:.3f}",
                 "stable": "yes" if v["point_max_root"] < 1 else "no"} for k, v in sm.items()]
        table(pd.DataFrame(rows), GEN / "tab_se_subsample.tex", "The first main specification (2-year yield, 6 lags) estimated on 2001-02 to 2014-12 and 2015-01 to 2026-09; the policy rate went below zero in February 2015.", "tab:sesub", "llrrrrl")
        figure_file(FIG / "sweden_favar_subsample.png", "sweden_favar_subsample.png", "Sweden, 2-year yield as indicator: sub-samples before and after 2015 (point estimates) against the full-sample first main run. The post-2015 VAR is explosive.", "sesub")


# ------------------------------------------------------------------------------------ text
def text() -> None:
    s = pd.read_csv(SCORES / "speech_scores.csv", parse_dates=["speech_date"])
    mac("nSpeeches", len(s))
    for inst in ("riksbank", "ecb", "fed"):
        mac("nSp" + inst.capitalize(), int((s.institution == inst).sum()))
    mac("toneCoverage", round(100 * s.loc[s.english, "tone"].notna().mean(), 1), "{}\\%")
    v = json.loads((RES / "text_validation.json").read_text())
    rows = []
    for score, lab in (("hawk", "dictionary hawkishness"), ("tone", "FinBERT tone")):
        for key, which in (("", "first run"), ("_second150", "second run"), ("_300", "both")):
            if score + key in v:
                r = v[score + key]
                rows.append({"score": lab, "labels": which, "n": r["n"], "Spearman": r["spearman"], "p": r["spearman_p"],
                             "mean, dovish": r["mean_by_label"].get("dovish"), "mean, neutral": r["mean_by_label"].get("neutral"),
                             "mean, hawkish": r["mean_by_label"].get("hawkish"), "AUC hawk vs dove": r["auc_hawkish_vs_dovish"],
                             "tercile agreement": r["exact_agreement_terciles"]})
    l3 = v["labels_used"]
    mac("nLabelsUsed", sum(l3.values()))
    table(pd.DataFrame(rows), GEN / "tab_text_validation.tex",
          "Agreement of the speech scores with labels made by Claude from text excerpts, not by human annotators. "
          f"Of the 300 labelled speeches, {sum(l3.values())} are in the corpus: {l3.get('hawkish', 0)} hawkish, {l3.get('neutral', 0)} neutral, {l3.get('dovish', 0)} dovish. "
          "Tercile agreement uses the corpus terciles of each score; no threshold was tuned on the labels.", "tab:textval", "llrrrrrrrr", r"\scriptsize")
    mac("hawkSpearman", v["hawk"]["spearman"]); mac("hawkAuc", v["hawk"]["auc_hawkish_vs_dovish"])
    if "tone" in v:
        mac("toneSpearman", v["tone"]["spearman"]); mac("toneAuc", v["tone"]["auc_hawkish_vs_dovish"])
    if "hawk_300" in v:
        mac("hawkSpearmanAll", v["hawk_300"]["spearman"]); mac("toneSpearmanAll", v["tone_300"]["spearman"])
        mac("toneSpearmanAllP", v["tone_300"]["spearman_p"]); mac("hawkAucAll", v["hawk_300"]["auc_hawkish_vs_dovish"])
    if "second_pass" in v:
        sp = v["second_pass"]
        mac("labelKappa", sp["kappa"]); mac("labelAgree", round(100 * sp["agreement"]), "{}\\%"); mac("labelKappaN", sp["n"])
        t = sp["table"]
        kt = pd.DataFrame([{"first pass": r, **{f"second pass: {c}": t[r][c] for c in ("dovish", "neutral", "hawkish")}} for r in ("dovish", "neutral", "hawkish")])
        table(kt, GEN / "tab_text_kappa.tex", f"Two Claude passes over the same {sp['n']} excerpts. Agreement {sp['agreement']:.2f}, Cohen's kappa {sp['kappa']:.2f} (linearly weighted {sp['kappa_linear']:.2f}). This measures consistency between two passes of the same kind of labeller, not correctness.", "tab:textkappa", "lrrr")
    pv = RES / "text_policy_validity.json"
    if pv.exists():
        pol = json.loads(pv.read_text())
        names = {"riksbank": "Riksbank", "ecb": "ECB", "fed": "Federal Reserve", "pooled": "pooled"}
        rows = []
        for inst in ("riksbank", "ecb", "fed", "pooled"):
            r = pol[inst]; nd = r["next_decisions"]
            for sc, lab in (("hawk", "hawkishness"), ("tone", "tone")):
                ol = r[sc]["ordered_logit"]
                rows.append({"institution": names[inst], "score": lab, "months": r["n_months"],
                             "cut/hold/hike": f"{nd.get('cut', 0)}/{nd.get('hold', 0)}/{nd.get('hike', 0)}",
                             "AUC hike vs cut": r[sc]["auc"]["hike_vs_cut"], "AUC hike vs rest": r[sc]["auc"]["hike_vs_rest"],
                             "AUC cut vs rest": r[sc]["auc"]["cut_vs_rest"],
                             "logit coef. (s.e.)": f"{ol['coef']:.2f} ({ol['se']:.2f})" if "coef" in ol else "n/a",
                             "p": ol.get("p", "")})
        mt = pol["riksbank_meetings"]; nd = mt["next_decisions"]
        for sc, lab in (("hawk", "hawkishness"), ("tone", "tone")):
            rows.append({"institution": "Riksbank, meeting dates", "score": lab, "months": f"{mt['n_speeches']} speeches",
                         "cut/hold/hike": f"{nd.get('cut', 0)}/{nd.get('hold', 0)}/{nd.get('hike', 0)}",
                         "AUC hike vs cut": mt[sc]["hike_vs_cut"], "AUC hike vs rest": mt[sc]["hike_vs_rest"], "AUC cut vs rest": mt[sc]["cut_vs_rest"],
                         "logit coef. (s.e.)": "", "p": ""})
        table(pd.DataFrame(rows), GEN / "tab_text_policy.tex",
              "Policy validity: the score of the month's speeches and the institution's next policy decision (change in the policy rate from the end of the month to the end of the next month; hike or cut if at least 5 basis points). AUC 0.5 means no information. Ordered logit of the next decision on the standardised score, controlling for the decision in the speech month (pooled: also institution dummies). Last rows: Riksbank speeches against the next announcement in the Riksbank's event database.",
              "tab:textpolicy", "llllrrrlr", r"\scriptsize")
        for inst in ("riksbank", "ecb", "fed", "pooled"):
            tag = {"riksbank": "Rb", "ecb": "Ecb", "fed": "Fed", "pooled": "Pool"}[inst]
            mac("polAuc" + tag, pol[inst]["hawk"]["auc"]["hike_vs_cut"]); mac("polToneAuc" + tag, pol[inst]["tone"]["auc"]["hike_vs_cut"])
            mac("polP" + tag, pol[inst]["hawk"]["ordered_logit"].get("p")); mac("polCoef" + tag, pol[inst]["hawk"]["ordered_logit"].get("coef"))
        mac("polAucRbMeet", pol["riksbank_meetings"]["hawk"]["hike_vs_cut"])
        cf = pd.read_csv(RES / "text_policy_confusion.csv")
        cf = cf[cf.score == "hawk"].copy()
        cf["institution"] = cf.institution.map(names)
        cf = cf[["institution", "next decision", "cut", "hold", "hike"]].rename(columns={"cut": "predicted cut", "hold": "predicted hold", "hike": "predicted hike"})
        table(cf, GEN / "tab_text_policy_conf.tex", "Dictionary hawkishness, confusion table: the institution's score terciles (over its months with speeches) predict cut, hold and hike; rows are the actual next decision. Months.", "tab:textpolconf", "llrrr", r"\scriptsize")
    mv = RES / "text_market_validity.json"
    if mv.exists():
        mk = json.loads(mv.read_text())
        names = {"riksbank": "Sweden", "ecb": "euro area", "fed": "US"}
        rows = []
        for inst in ("riksbank", "ecb", "fed"):
            for sc, lab in (("hawk", "hawkishness"), ("tone", "tone")):
                mo = mk[inst]["monthly"][sc]; da = mk[inst]["speech_day"]["all"][sc]; ds = mk[inst]["speech_day"]["with_signal"][sc]
                rows.append({"yield": names[inst], "score": lab,
                             "month: n": mo["n"], "month: Spearman (p)": f"{mo['spearman']:.2f} ({mo['spearman_p']:.2f})",
                             "speech day: n": da["n"], "speech day: Spearman (p)": f"{da['spearman']:.2f} ({da['spearman_p']:.2f})",
                             "with signal: n": ds["n"], "with signal: Spearman (p)": f"{ds['spearman']:.2f} ({ds['spearman_p']:.2f})"})
        table(pd.DataFrame(rows), GEN / "tab_text_market.tex",
              "Market validity: rank correlation of the speech score with the change in the institution's 2-year government yield, over the speech month (monthly score) and from the trading day before to the trading day after the speech (speech score). With signal: speeches with at least one hawkish or dovish match. Euro area yields start in September 2004.",
              "tab:textmarket", "llrlrlrl", r"\scriptsize")
        mac("mktEcbMonth", mk["ecb"]["monthly"]["hawk"]["spearman"]); mac("mktEcbMonthP", mk["ecb"]["monthly"]["hawk"]["spearman_p"])
        mac("mktRbMonth", mk["riksbank"]["monthly"]["hawk"]["spearman"]); mac("mktFedMonth", mk["fed"]["monthly"]["hawk"]["spearman"])
    m = pd.read_csv(SCORES / "monthly_factors.csv", parse_dates=["month"])
    fig, axes = plt.subplots(3, 1, figsize=(11, 7.5), sharex=True)
    for ax, (inst, col) in zip(axes, (("riksbank", BLUE), ("ecb", ORANGE), ("fed", AQUA))):
        g = m[(m.institution == inst) & (m.month >= "1999-01")].set_index("month")
        ax.plot(g.index, g.hawk.rolling(6, min_periods=1).mean(), color=col, lw=1.5, label="6-month mean")
        ax.scatter(g.index[~g.carried_forward], g.hawk[~g.carried_forward], s=4, color=INK2, alpha=0.5, label="months with speeches")
        ax.axhline(0, color=INK2, lw=0.6)
        ax.set_title({"riksbank": "Riksbank", "ecb": "ECB", "fed": "Federal Reserve"}[inst] + f": speech hawkishness ({int(g.n_speeches.sum())} speeches)", loc="left")
    axes[0].legend(fontsize=10, loc="upper left")
    fig.text(0.01, 0.005, "Monthly mean of the dictionary score in [-1, 1]; months without speeches carry the last value forward. Source: BIS central bankers' speeches.", fontsize=10, color=INK2)
    fig.tight_layout(rect=(0, 0.02, 1, 1))
    fig.savefig(FIG / "text_factors.png", dpi=150)
    plt.close(fig)
    figure_file(FIG / "text_factors.png", "text_factors.png", "Monthly speech hawkishness factors.", "textfactors")
    comp = RES / "text_favar_shock_comparison.csv"
    if comp.exists():
        c = pd.read_csv(comp)
        c.columns = ["country", "model", "corr. with no-text shock", "months"]
        c["country"] = c["country"].map({"se": "Sweden", "us": "US"}).fillna(c["country"])
        c["model"] = c["model"].map(lambda m: RUN_LABELS.get(m, m))
        c["corr. with no-text shock"] = c["corr. with no-text shock"].map(lambda v: f"{v:.3f}")
        table(c, GEN / "tab_text_shock.tex", "Correlation of the identified policy shock with and without the speech factors (same sample, same specification otherwise).", "tab:textshock", "llrr")
        tm = json.loads((RES / "text_favar_meta.json").read_text())
        rows = [{"model": RUN_LABELS.get(k, k), "sample": f"{v['sample'][0][:7]} to {v['sample'][1][:7]}", "T": v["T"], "lags": v["p"],
                 "shock share": f"{v['policy_shock_share']:.2f}", "max root": f"{v['point_max_root']:.3f}"} for k, v in tm.items()]
        table(pd.DataFrame(rows), GEN / "tab_text_specs.tex", "FAVAR with and without speech factors: runs and diagnostics.", "tab:textspecs", "llrrrr")
        figure_file(FIG / "text_favar_sweden.png", "text_favar_sweden.png", "Sweden: responses with and without speech factors (main ordering: speech factor before the indicator).", "textse")
        figure_file(FIG / "text_favar_us.png", "text_favar_us.png", "US, 1997 to 2026, 1-year Treasury yield as indicator: responses with and without the Fed speech factor." + rise_after_tightening(), "textus")


# ------------------------------------------------------------------------------------ forecasts
def forecasts() -> None:
    f = RES / "forecast_summary.json"
    if not f.exists():
        return
    summ = json.loads(f.read_text())
    for name in ("tab_fc_rmse_sweden", "tab_fc_rmse_us", "tab_fc_rmse_us_2005", "tab_fc_tests_sweden", "tab_fc_tests_us", "tab_fc_tests_us_2005",
                 "tab_fc_mcs", "tab_fc_text_pair", "tab_fc_rolling"):
        src = RES / f"{name}.csv"
        if src.exists():
            df = pd.read_csv(src)
            if name == "tab_fc_mcs" and (RES / "forecast_mcs_long.csv").exists():
                lg = pd.read_csv(RES / "forecast_mcs_long.csv")
                df = lg.pivot_table(index=["country", "target", "h"], columns="model", values="in_mcs", aggfunc="first")
                df = df.map(lambda v: "in" if v is True or v == 1 else ("out" if v is False or v == 0 else "")).reset_index()
                df = df.sort_values(["country", "target", "h"])
            df = df.fillna("")
            cap = summ["captions"][name].replace("_", r"\_")   # model names in captions
            if name.startswith("tab_fc_rmse"):
                # units of the targets (src/report/target_units.py); the result files are not changed
                if "(AR RMSE in the target's units)" in cap:
                    cap = cap.replace("(AR RMSE in the target's units)", "(AR RMSE in the target's units; the other columns are ratios to it)")
                else:
                    cap += " AR RMSE is in the target's units; the other columns are ratios to it."
                cap += " " + target_units.caption_note()
            if name in ("tab_fc_rmse_sweden", "tab_fc_tests_sweden", "tab_fc_mcs", "tab_fc_text_pair", "tab_fc_rolling"):
                cap += " " + target_units.VINTAGE_NOTE + (" " + target_units.OUTCOME_NOTE if name == "tab_fc_rmse_sweden" else "")
            if name in ("tab_fc_rmse_us_2005", "tab_fc_tests_us_2005", "tab_fc_text_pair", "tab_fc_mcs") and (RES / "added_fc_pair.csv").exists():
                explode = " At the origins May and June 2020 the forecasts of the two US models on windows from 1997 explode for some targets; "
                cap += {"tab_fc_rmse_us_2005": explode + "Table~\\ref{tab:addfcpair} gives their ratios without these origins.",
                        "tab_fc_mcs": " Without the origins May and June 2020, at which several US forecasts are far off, \\addPairSets{} instead of \\addPairSetsAll{} of the \\addPairSetsN{} US sets keep every model."}.get(
                            name, explode + "Table~\\ref{tab:addfcpairtests} gives the ratio of the two and the p-value without these origins.")
            if name == "tab_fc_mcs":
                cap += (" Out: excluded from the set; blank: model not run for that country. The set keeps every model in \\mcsAllIn{} of the \\mcsSets{} "
                        "comparisons; with blocks of random length, which were used until 22 December 2026, it would do so in \\mcsAllInStationary{}. With nine other bootstrap seeds, tried on 22 December, "
                        "the first number is 16 or 17 and the second 17 to 19.")
            table(df, GEN / f"{name}.tex", cap, "tab:" + name.replace("_", ""), None, r"\scriptsize")
    for k, v in summ.get("macros", {}).items():
        mac(k, v)
    # compact summaries of the test tables for the results section; the full tables go to the appendix
    names = {"sweden": "Sweden", "us": "US"}
    for tag in ("sweden", "us"):
        src = RES / f"tab_fc_tests_{tag}.csv"
        if not src.exists():
            continue
        t = pd.read_csv(src)
        dm = t[t.test.str.startswith("DM")].copy()
        dm["cell"] = [f"{pv:.2f}" + ("+" if st > 0 else "-") for pv, st in zip(dm.p, dm.stat)]
        piv = dm.pivot_table(index=["target", "h"], columns="model", values="cell", aggfunc="first").reset_index()
        piv = piv.sort_values(["target", "h"])
        table(piv.fillna(""), GEN / f"tab_fc_dm_{tag}.tex",
              f"{names[tag]}: Diebold-Mariano test (with the Harvey-Leybourne-Newbold correction) of each model against the autoregression, two-sided p-values; + the model has the lower mean squared error, - the higher. Full test output in Appendix~\\ref{{app:fctests}}."
              + (" " + target_units.VINTAGE_NOTE if tag == "sweden" else ""),
              f"tab:fcdm{tag}", None, r"\small")
        cw = t[t.test == "Clark-West"].copy()
        piv = cw.pivot_table(index=["target", "h"], columns="model", values="p", aggfunc="first").reset_index().sort_values(["target", "h"])
        piv = piv.map(lambda v: f"{v:.3f}" if isinstance(v, float) else v)
        table(piv, GEN / f"tab_fc_cw_{tag}.tex",
              f"{names[tag]}: Clark-West test for nested pairs, one-sided p-values. A small value is evidence that the larger model's extra predictors would help if its coefficients were known. "
              "Its forecasts can still have the higher RMSE, because the coefficients are estimated." + (" " + target_units.VINTAGE_NOTE if tag == "sweden" else ""),
              f"tab:fccw{tag}", None, r"\small")


def longtable(df: pd.DataFrame, path: Path, caption: str, label: str, colspec: str) -> None:
    head = " & ".join(tex_escape(c) for c in df.columns) + r" \\"
    lines = [r"{\scriptsize\setlength{\tabcolsep}{3pt}", rf"\begin{{longtable}}{{{colspec}}}", rf"\caption{{{caption}}}\label{{{label}}}\\", r"\toprule", head,
             r"\midrule", r"\endfirsthead", r"\toprule", head, r"\midrule", r"\endhead"]
    for _, r in df.iterrows():
        lines.append(" & ".join(breakable(tex_escape(v)) for v in r.to_list()) + r" \\")
    lines += [r"\bottomrule", r"\end{longtable}", "}"]
    path.write_text("\n".join(lines) + "\n")


def appendix() -> None:
    m = pd.read_csv(RES / "sweden_panel_series.csv")
    def sa(r):
        if r.sa == "source":
            return "EC" if r.source == "eurostat" else "SCB"
        if r.sa == "none":
            return "none"
        return "STL" if r.stl_applied is True or r.stl_applied == "True" else "tested, none"
    m["SA"] = [sa(r) for r in m.itertuples()]
    m["in panel"] = np.where(m.in_panel, "yes", np.where(m.id == "GVB_2Y", "indicator", "no"))
    t = m[["id", "label", "group", "source", "tcode", "SA", "speed", "first_obs", "in panel"]]
    t.columns = ["id", "series", "group", "source", "tcode", "SA", "speed", "first", "in panel"]
    longtable(t, GEN / "app_series_sweden.tex", "Swedish series. Groups: 1 output, 2 labour, 3 housing, 4 consumption, orders and trade, 5 money and credit, 6 rates and exchange rates, 7 prices, 8 stock market, 9 surveys. The table describes the panel of the first main run, where the 2-year yield (GVB\\_2Y) is the indicator and the policy rate is one of the panel's series. In the main model the two change places.", "tab:seseries", "p{2.9cm}p{3.6cm}rp{1.3cm}rp{1.5cm}llp{1.5cm}")
    e = yaml.safe_load((REPO / "config" / "series_euro_area.yaml").read_text())["series"]
    et = pd.DataFrame([{"id": x["id"], "series": x["label"], "source": x["source"], "tcode": x["tcode"], "speed": x["speed"]} for x in e])
    longtable(et, GEN / "app_series_ea.tex", "Euro area series for the foreign block.", "tab:easeries", "lllrl")


# ---------------------------------------------------------------- corrections of 22 December 2026, and checks added after them
def corrections() -> None:
    """Old and new numbers side by side, from a file that is written once (src/report/corrections.py)."""
    src = RES / "corrections_2026-12-22.csv"
    if not src.exists():
        return
    t = pd.read_csv(src, dtype=str).fillna("")
    head = r"quantity & finding & published & old code, frozen data & corrected \\"
    lines = [r"{\scriptsize\setlength{\tabcolsep}{3pt}", r"\newcolumntype{R}[1]{>{\raggedright\arraybackslash}p{#1}}",
             r"\begin{longtable}{R{5.3cm}R{1.35cm}R{2.75cm}R{2.75cm}R{2.75cm}}",
             r"\caption{Numbers before and after the corrections of 22 December 2026. Published: the report as it stood before them. Old code, frozen data: the uncorrected code on the data files frozen that day, so its difference from the published numbers is the effect of revised data (in the one-step rows also of another processor, see the text). Corrected: the corrected code on the same files; bold where it differs from the old code. Finding: the corrections that touch the number. " + target_units.VINTAGE_NOTE + r"}\label{tab:corrections}\\",
             r"\toprule", head, r"\midrule", r"\endfirsthead", r"\toprule", head, r"\midrule", r"\endhead"]
    for part, g in t.groupby("part", sort=False):
        lines.append(rf"\multicolumn{{5}}{{l}}{{\textit{{{tex_escape(part)}}}}} \\*")
        for r in g.itertuples():
            new = tex_escape(r.corrected)
            lines.append(" & ".join([tex_escape(r.quantity), tex_escape(r.findings), tex_escape(r.published), tex_escape(r.old_code),
                                     rf"\textbf{{{new}}}" if r.corrected != r.old_code and new else new]) + r" \\")
        lines.append(r"\addlinespace")
    lines += [r"\bottomrule", r"\end{longtable}", "}"]
    (GEN / "tab_corrections.tex").write_text("\n".join(lines) + "\n")


def added() -> None:
    """Checks added after the results were known. Their files are written once and are not part of the daily run."""
    f = RES / "added_sweden_irf.csv"
    if f.exists():
        irf = pd.read_csv(f)
        meta = json.loads((RES / "added_sweden_meta.json").read_text())
        x = irf.set_index(["spec", "variant", "series", "h"]).sort_index()
        key = (("GDP_IND", "GDP"), ("CPIF", "CPIF"), ("KIX", "KIX"))
        order = [k.split("|")[0] for k in meta if k.endswith("|as_reported")]
        rows = []
        for k, variant, note in [("main", "fill3", ""), ("main", "fill3_sweden", ", Swedish panel only"), ("main", "fill3_euro", ", euro area panel only")] + [(k, "fill3", "") for k in order if k != "main"]:
            a, b = meta[f"{k}|as_reported"], meta[f"{k}|{variant}"]
            r = {"run": RUN_LABELS.get(k, k) + note, "largest root": f"{a['point_max_root']:.3f} / {b['point_max_root']:.3f}"}
            for sid, lab in key:
                for h in (24, 48):
                    r[f"{lab}, {h}m"] = " / ".join(f"{x.point[(k, v, sid, h)]:+.2f}" for v in ("as_reported", variant))
            rows.append(r)
        table(pd.DataFrame(rows), GEN / "tab_added_filling.tex",
              "Swedish FAVARs with another gap filling: as reported (eight factors in the filling step for the Swedish panel, four for the euro area panel) / three factors in both panels or, where the row says so, in one. Per cent after a 25 basis point shock.",
              "tab:addfilling", "llrrrrrr", r"\scriptsize\setlength{\tabcolsep}{3pt}")
        for tag, k in (("Rep", "as_reported"), ("Three", "fill3"), ("Euro", "fill3_euro")):
            mac("addGdp" + tag, f"{x.point[('main', k, 'GDP_IND', 24)]:+.2f}")
        stable = {v: [k for k in order if f"{k}|{v}" in meta and meta[f"{k}|{v}"]["point_max_root"] < 1] for v in ("as_reported", "fill3")}
        mac("seStableAsReported", WORDS[len(stable["as_reported"])])
        mac("addStableThree", WORDS[len(stable["fill3"])])
        for sid, tag in (("GDP_IND", "addGdpFour"), ("CPIF", "addCpifFour")):
            v = [x.point[(k, "fill3", sid, 48)] for k in stable["fill3"]]
            mac(tag + "Low", f"{min(v):+.2f}")
            mac(tag + "High", f"{max(v):+.2f}")
            if len({np.sign(x.point[(k, "as_reported", sid, 48)]) for k in stable["as_reported"]}) != 1:
                raise ValueError(f"{sid}: the appendix says that the stable runs agree on its sign after 48 months")
        cells = pd.read_csv(RES / "added_filled_cells.csv")
        mac("addCellsSe", int((cells.panel == "Sweden").sum()))
        mac("addCellsEa", int((cells.panel == "euro area").sum()))
        apr = cells[(cells.series == "EA_IP") & (cells.month == "2020-04")].iloc[0]
        mac("addIpOut", f"{abs(apr['taken out']):.1f}")
        mac("addIpRep", f"{apr['filled, configured']:.1f}")
        mac("addIpThree", f"{apr['filled, three']:.1f}")
        c = cells.assign(**{k: cells[k].map(lambda v: "gap in the source" if pd.isna(v) else f"{v:+.1f}") for k in ("taken out", "filled, configured", "filled, three")})
        c.columns = ["panel", "month", "series", "taken out", "filled in, as reported", "filled in, three factors"]
        table(c, GEN / "tab_added_cells.tex",
              "The empty cells in the two panels of the main Swedish run: the value the outlier rule took out and the values filled in, in standard deviations from the mean of the series' other months.",
              "tab:addcells", "lllrrr", r"\small")
        zero = lambda k, v, sid: int(((x.loc[(k, v, sid)].q05 > 0) | (x.loc[(k, v, sid)].q95 < 0)).sum())      # noqa: E731
        rows = []
        for k in order:
            if f"{k}|restricted" not in meta:
                continue
            a, b = meta[f"{k}|as_reported"], meta[f"{k}|restricted"]
            r = {"run": RUN_LABELS.get(k, k) + (" (stable)" if a["point_max_root"] < 1 else " (not stable)"),
                 "draws root>=1": f"{a['draws_max_root_above_1']:.2f} / {b['draws_max_root_above_1']:.2f}"}
            for sid, lab in (("GDP_IND", "GDP"), ("IP_BD", "IP"), ("CPIF", "CPIF"), ("KIX", "KIX")):
                r[lab] = f"{zero(k, 'as_reported', sid)} / {zero(k, 'restricted', sid)}"
            rows.append(r)
        table(pd.DataFrame(rows), GEN / "tab_added_bootstrap.tex",
              "Swedish FAVARs with another bootstrap: as reported / restricted, where the euro area series are rebuilt from the euro area states only. Share of draws with a root of at least 1, and number of horizons (of 49) at which the 90\\% band excludes zero. The point estimates are the same.",
              "tab:addbootstrap", "llrrrr", r"\scriptsize")
        cols = {"as_reported": "2001-02 to 2026-09", "pre2015": "2001-02 to 2014-12", "post2015": "2015-01 to 2026-09"}
        rows = [{"": lab, **{c: f"{meta['main|' + v][field]:{fmt}}" for v, c in cols.items()}}
                for lab, field, fmt in (("months", "T", "d"), ("largest root", "point_max_root", ".3f"), ("draws with a root of at least 1", "draws_max_root_above_1", ".2f"))]
        for sid, lab in key:
            for h in (12, 24, 48):
                r = {"": f"{lab}, {h}m"}
                for v, c in cols.items():
                    q = x.loc[("main", v, sid, h)]
                    r[c] = f"{q.point:+.2f} [{q.q05:+.2f}, {q.q95:+.2f}]"
                rows.append(r)
        mac("addExplRep", f"{100 * meta['main|as_reported']['draws_max_root_above_1']:.0f}\\%")
        mac("addExplRestr", f"{100 * meta['main|restricted']['draws_max_root_above_1']:.0f}\\%")
        mac("addPreRoot", f"{meta['main|pre2015']['point_max_root']:.3f}")
        mac("addPostRoot", f"{meta['main|post2015']['point_max_root']:.3f}")
        mac("addPreGdp", zero("main", "pre2015", "GDP_IND"))
        table(pd.DataFrame(rows), GEN / "tab_added_split.tex",
              "The main Swedish model on the full sample and before and after January 2015: response to a 25 basis point shock to the policy rate, with 90\\% bands. The model after 2015 is explosive, so its responses are shown only for completeness.",
              "tab:addsplit", "lrrr", r"\small")
        m = meta["main|as_reported"]
        lab = {t["id"]: t["label"] for t in yaml.safe_load((REPO / "config" / "sweden_favar.yaml").read_text())["targets"]}
        r2 = [(lab.get(k, k), f"{v:.2f}") for k, v in m["target_r2"].items()]
        n = -(-len(r2) // 3)
        blocks = [r2[i:i + n] + [("", "")] * (n - len(r2[i:i + n])) for i in range(0, len(r2), n)]
        lines = [r"\begin{table}[H]", r"\centering", r"\small", r"\begin{adjustbox}{max width=\linewidth}", r"\begin{tabular}{lrlrlr}", r"\toprule",
                 r"series & $R^2$ & series & $R^2$ & series & $R^2$ \\", r"\midrule"]
        lines += [" & ".join(f"{tex_escape(a)} & {b}" for a, b in row) + r" \\" for row in zip(*blocks)]
        bn, bf = m["bai_ng_domestic"], m["bai_ng_foreign"]
        three = lambda b: ", ".join(str(b[k]) for k in ("IC_p1", "IC_p2", "IC_p3"))      # noqa: E731
        lines += [r"\bottomrule", r"\end{tabular}", r"\end{adjustbox}",
                  rf"\caption{{Main Swedish model: share of each plotted series' variance explained by the states (euro area factors and indicator, Swedish factors, policy rate). The Bai-Ng criteria IC$_{{p1}}$, IC$_{{p2}}$ and IC$_{{p3}}$ pick {three(bn)} factors in the Swedish panel and {three(bf)} in the euro area panel, where 8 is the largest number considered; the model has {m['K']} and {m['Kf']}.}}",
                  r"\label{tab:addrtwo}", r"\end{table}"]
        (GEN / "tab_added_r2.tex").write_text("\n".join(lines) + "\n")
        mac("seRtwoLow", sum(v < 0.2 for v in m["target_r2"].values()))
        mac("seRtwoN", len(m["target_r2"]))
        mac("seRtwoKix", f"{m['target_r2']['KIX']:.2f}")
    f = RES / "added_us_extension_irfs.csv"
    if f.exists():
        x = pd.read_csv(f)
        meta = json.loads((RES / "added_us_extension_meta.json").read_text())
        rows = []
        for run in ("ext_gs1", "ext_wuxia"):
            for v, lab in (("as_reported", "eight (as reported)"), ("fill3", "three")):
                g = x[(x.run == run) & (x.variant == v)].set_index(["series", "horizon"]).sort_index()
                r = {"run": RUN_LABELS[run], "filling factors": lab, "largest root": f"{meta[f'{run}|{v}']['point_max_root']:.4f}"}
                for sid, l2 in (("INDPRO", "IP"), ("CPIAUCSL", "CPI")):
                    for h in (24, 48):
                        r[f"{l2}, {h}m"] = f"{g.point[(sid, h)]:+.2f}"
                r["IP band below zero, months"] = int((g.loc["INDPRO"].upper < 0).sum())
                if run == "ext_gs1":
                    mac("addUsIp" + ("Rep" if v == "as_reported" else "Three"), r["IP band below zero, months"])
                rows.append(r)
        table(pd.DataFrame(rows), GEN / "tab_added_us_filling.tex",
              "US extension with eight and with three factors in the gap filling: per cent after a 25 basis point shock, and number of horizons (of 49) at which the 90\\% band for industrial production lies below zero.",
              "tab:addusfilling", "llrrrrrr", r"\scriptsize")
    f = RES / "gibbs_irf.csv"
    gm = json.loads((RES / "gibbs_meta.json").read_text())
    if f.exists() and "us_gibbs_exact" in gm:
        g = pd.read_csv(f).set_index(["run", "series", "h"]).sort_index()
        rows = []
        for run, items in (("us_gibbs", (("FEDFUNDS", "US, federal funds rate"), ("INDPRO", "US, industrial production"), ("CPIAUCSL", "US, CPI"))),
                           ("se_gibbs_closed", (("POLICY_RATE", "Sweden, policy rate"), ("GDP_IND", "Sweden, GDP indicator"), ("CPIF", "Sweden, CPIF"), ("KIX", "Sweden, KIX")))):
            for sid, l2 in items:
                for h in (12, 24, 48):
                    a, b = g.loc[(run, sid, h)], g.loc[(run + "_exact", sid, h)]
                    rows.append({"response": f"{l2}, {h}m", "BBE's draw (main)": f"{a['median']:+.2f} [{a.q05:+.2f}, {a.q95:+.2f}]", "R-hat": f"{a.rhat:.2f}",
                                 "exact joint draw": f"{b['median']:+.2f} [{b.q05:+.2f}, {b.q95:+.2f}]", "R-hat ": f"{b.rhat:.2f}"})
        u, sx, sxe = gm["us_gibbs"], gm["se_gibbs_closed"], gm["se_gibbs_closed_exact"]
        long_run = f"in the Swedish run with the exact draw {sxe['n_iter']:,} iterations, the first {sxe['burn']:,} dropped and every {({2: 'second', 4: 'fourth'})[sxe['thin']]} one kept"
        table(pd.DataFrame(rows), GEN / "tab_added_gibbs.tex",
              f"One-step estimation: posterior medians with 90\\% bands under the backward draw of the factors that BBE describe and under the exact joint draw. {u['chains']} chains of {u['n_iter']} iterations each, the first {u['burn']} dropped, every second one kept; {long_run}. "
              "Split R-hat compares the chains: values above about 1.1 mean that they have not settled on the same distribution. The largest value over all responses and horizons is "
              f"{u['rhat_max']:.2f} for the US and {sx['rhat_max']:.2f} for Sweden under BBE's draw, and {gm['us_gibbs_exact']['rhat_max']:.2f} and {gm['se_gibbs_closed_exact']['rhat_max']:.2f} under the exact draw. All four are in the month of the shock, where the chains have not settled, so these values move a lot from run to run.",
              "tab:addgibbs", "lrrrr", r"\scriptsize")
        for tag, run in (("Us", "us_gibbs"), ("Se", "se_gibbs_closed")):
            a, b = g.loc[run], g.loc[run + "_exact"]
            wide = (b.q95 - b.q05) / (a.q95 - a.q05).where(a.q95 - a.q05 > 1e-9)      # the rate's own response on impact is fixed
            mac("gibbsWidth" + tag, f"{wide.median():.1f}")
            for t2, x in (("", a), ("Exact", b)):
                mac(f"gibbsRhatLast{tag}{t2}", int(x.index[x.rhat > 1.1].get_level_values("h").max()))
        for t2, x in (("Bbe", g.loc[("us_gibbs", "CPIAUCSL", 48)]["median"]), ("Exact", g.loc[("us_gibbs_exact", "CPIAUCSL", 48)]["median"]),
                      ("TwoStep", pd.read_csv(RES / "us_bbe_irfs.csv").query("run == 'main' and series == 'CPIAUCSL' and horizon == 48").point.iloc[0])):
            mac("gibbsUsCpi" + t2, f"{x:+.2f}")
        for t2, run in (("", "se_gibbs_closed"), ("Exact", "se_gibbs_closed_exact")):
            for tag, sid in (("Gdp", "GDP_IND"), ("Kix", "KIX"), ("Cpif", "CPIF")):
                x = g.loc[(run, sid)]
                mac(f"gibbs{tag}Out{t2}", int(((x.q05 > 0) | (x.q95 < 0)).sum()))
    f = RES / "text_policy_added.json"
    if f.exists():
        pol = json.loads(f.read_text())
        old = json.loads((RES / "text_policy_validity.json").read_text())
        ci = lambda b: (f"{b['auc']:.3f}", f"[{b['lo']:.3f}, {b['hi']:.3f}]")      # noqa: E731
        lines = ("months before a change in the rate", "next change has the sign of the last one", "AUC, sign of the last change", "", "AUC, dictionary score", "", "AUC, FinBERT tone", "",
                 "p-value of the dictionary score", "p-value with the last change added")
        cols = {"": lines}
        for inst, name in (("riksbank", "Riksbank"), ("ecb", "ECB"), ("fed", "Federal Reserve"), ("pooled", "pooled")):
            q = pol[inst]
            cols[name] = (q["months_before_a_change"], q["same_sign_as_last_change"], *ci(q["last_change"]["hike_vs_cut"]), *ci(q["hawk"]["hike_vs_cut"]), *ci(q["tone"]["hike_vs_cut"]),
                          f"{old[inst]['hawk']['ordered_logit']['p']:.4f}", f"{q['hawk']['logit_with_last_change']['p']:.4f}")
            tag = {"riksbank": "Rb", "ecb": "Ecb", "fed": "Fed", "pooled": "Pool"}[inst]
            mac("addLastAuc" + tag, f"{q['last_change']['hike_vs_cut']['auc']:.3f}")
            mac("addLastP" + tag, f"{q['hawk']['logit_with_last_change']['p']:.4f}")
            mac("addHawkLow" + tag, f"{q['hawk']['hike_vs_cut']['lo']:.2f}"); mac("addHawkHigh" + tag, f"{q['hawk']['hike_vs_cut']['hi']:.2f}")
        q = pol["riksbank_meetings"]
        cols["Riksbank, by meeting"] = ("", "", "", "", *ci(q["hawk"]["hike_vs_cut"]), *ci(q["tone"]["hike_vs_cut"]), "", "")
        table(pd.DataFrame(cols), GEN / "tab_added_policy.tex",
              "The policy test next to a rule that needs no speeches: the next change has the same sign as the last one of at least 5 basis points. AUC for hikes against cuts, with 95\\% intervals below them from a block bootstrap over calendar months (blocks of 24 months, 5,000 draws). "
              "The last two rows are p-values of the dictionary score in the ordered logit of Table~\\ref{tab:textpolicy}, as reported there and with the sign of the last change added.",
              "tab:addpolicy", "lrrrrr", r"\scriptsize")
    f = RES / "added_fc_splits.csv"
    if f.exists():
        d = pd.read_csv(f)
        names = {"sweden": "Sweden", "us": "US"}
        for c in ("sweden", "us"):
            g = d[(d.country == c) & (d["sample"] != "all")].dropna(axis=1, how="all").drop(columns="country")
            g = g[["target", "h", "sample"] + [k for k in g.columns if k not in ("target", "h", "sample")]]
            g = g.assign(o=g["sample"].map({"before 2020": 0, "from 2020": 1, "without the pandemic": 2})).sort_values(["target", "h", "o"]).drop(columns="o")
            g = g.assign(**{k: g[k].map(lambda v: "" if pd.isna(v) else f"{v:.3f}") for k in g.columns if k not in ("target", "h", "sample", "origins")})
            table(g, GEN / f"tab_added_fc_{c}.tex",
                  f"{names[c]}: RMSE relative to the autoregression (AR RMSE in the target's units), expanding window, for forecasts made before January 2020 and from January 2020"
                  + (", and without the targets that hold a month between March 2020 and June 2021" if c == "us" else "") + ". Below 1: more accurate than AR."
                  + (" " + target_units.VINTAGE_NOTE if c == "sweden" else ""),
                  f"tab:addfc{c}", "lrl" + "r" * (len(g.columns) - 3), r"\scriptsize", one_page=True)
        full = d[d["sample"] == "before 2020"].set_index(["country", "target", "h"])
        cells = [full.FAVAR[("sweden", t, h)] for t in ("inflation", "unemployment") for h in (1, 3, 6, 12)]
        above = sum(c > 1 for c in cells)
        mac("addSeBeforeAbove", "all eight of its ratios" if above == 8 else f"{above} of its eight ratios")
        q = pd.read_csv(RES / "added_fc_pair.csv")
        first, second, both = "without 2020-05", "without 2020-06", "without 2020-05 and 2020-06"
        samples = {k: q[q["sample"] == k].set_index(["target", "h"]) for k in ("all", first, both, "before 2020", "without the pandemic")}
        r3 = lambda x: f"{x:.3f}"      # noqa: E731
        tags = dict(zip(samples, ("", " (a)", " (b)", " (c)", " (d)")))
        cells = samples["all"].index
        what = "(a) without the origin May 2020, (b) without the origins May and June 2020"
        table(pd.DataFrame([{"target": k[0], "h": k[1], **{lab + tags[s_]: r3(samples[s_][m][k]) for s_ in ("all", first, both) for lab, m in (("without", "FAVAR_97"), ("with", "FAVAR_TEXT_97"))}}
                            for k in cells]), GEN / "tab_added_fc_pair.tex",
              f"US, the FAVAR on windows from 1997 without and with speeches, origins from 2005-01: RMSE relative to the autoregression. {what}.", "tab:addfcpair", "lrrrrrrr", r"\scriptsize")
        table(pd.DataFrame([{"target": k[0], "h": k[1], **{"ratio" + t: r3(samples[s_]["with over without"][k]) for s_, t in tags.items()},
                             **{"p" + t: f"{samples[s_]['Clark-West p'][k]:.4f}" for s_, t in tags.items()}} for k in cells]), GEN / "tab_added_fc_pair_tests.tex",
              f"US, what the speeches add to the FAVAR on windows from 1997, origins from 2005-01: RMSE of the model with speeches divided by that of the model without them, and one-sided Clark-West p-value. {what}, "
              "(c) origins before 2020, (d) without the targets that hold a month between March 2020 and June 2021. The columns without a letter are the preregistered comparison. The p-values are not adjusted for the number of tests.",
              "tab:addfcpairtests", "lrrrrrrrrrrr", r"\scriptsize\setlength{\tabcolsep}{4pt}")
        origin = lambda o, tg: pd.read_csv(RES / "forecasts" / "us" / f"{o}.csv").query(f"target == '{tg}' and h == 12 and window == 'expanding_from_1997'").set_index("model").forecast      # noqa: E731
        may, june = origin("2020-05", "inflation"), origin("2020-06", "unemployment")
        sets = json.loads((RES / "added_fc_pair_sets.json").read_text())
        long = pd.read_csv(RES / "forecast_mcs_long.csv").query("country == 'us'").groupby(["target", "h"]).in_mcs.all()
        rejected = {s_: list(x.index[x["Clark-West p"] < 0.05]) for s_, x in samples.items()}
        ip = [("IP", h) for h in (1, 3, 6)]
        if rejected["all"] or rejected["before 2020"] or rejected[both] != ip or rejected["without the pandemic"] != ip or rejected[first] != ip + [("unemployment", 3)]:
            raise ValueError("the appendix names other Clark-West tests of the US speech pair than the ones that reject")
        p_second = q[q["sample"] == second]["Clark-West p"]
        if p_second.min() < 0.10:
            raise ValueError("the texts say that without June 2020 alone no Clark-West test of the US speech pair rejects")
        mac("addPairJuneLowestP", f"{p_second.min():.4f}")
        out = sets[both]["dropped"]
        if len(out) != 5 or {k for k, v in out.items() if "FAVAR" in v} != {"IP 3", "IP 6", "IP 12"} or sorted(len({"FAVAR_97", "FAVAR_TEXT_97"} & set(v)) for v in out.values()) != [0, 0, 0, 0, 1]:
            raise ValueError("the appendix says that other models leave the US confidence sets without May and June 2020")
        three = lambda v: f"{v[0]}, {v[1]} and {v[2]}"      # noqa: E731
        ratio = samples[both]["with over without"]
        for k, v in {"addMayNo": f"{may['FAVAR_97']:,.0f}", "addMayWith": f"{may['FAVAR_TEXT_97']:,.0f}", "addJuneNo": f"{june['FAVAR_97']:.0f}", "addJuneWith": f"{june['FAVAR_TEXT_97']:.0f}",
                     "addPairLow": r3(ratio.min()), "addPairHigh": r3(ratio.max()), "addPairLowestP": f"{samples['all']['Clark-West p'].min():.4f}",
                     "addPairIpP": three([f"{samples[both]['Clark-West p'][k_]:.4f}" for k_ in ip]), "addPairIpRatio": three([r3(ratio[k_]) for k_ in ip]),
                     **{"addPairTen" + g: (WORDS[n_] if n_ else "none") for g, n_ in ((g, int((samples[s_]["Clark-West p"] < 0.10).sum())) for g, s_ in (("All", "all"), ("First", first), ("Both", both), ("Before", "before 2020")))},
                     "addPairSets": sets[both]["keep_every_model"], "addPairSetsFirst": sets[first]["keep_every_model"], "addPairSetsAll": int(long.sum()), "addPairSetsN": sets["sets"]}.items():
            mac(k, str(v))
        # the same comparison with other solutions of the gap filling (src.eval.added_filling)
        t = pd.read_csv(RES / "added_fc_filling_tests.csv").set_index(["filling", "sample", "target", "h"])
        fills = pd.read_csv(RES / "added_fc_filling.csv", dtype={"origin": str}).sort_values(["origin", "fit"])
        month = lambda o: pd.Timestamp(o + "-01").strftime("%B %Y")      # noqa: E731
        other = fills[fills.solution > 0].groupby("origin").fit.first()
        more = other.index
        best = fills.groupby("origin").first()
        own = fills[fills.solution == 0].set_index("origin").fit
        tags = {("the best fit", "all"): " (a)", ("the best of the others", "all"): " (b)", ("the best fit", both): " (c)", ("the best of the others", both): " (d)"}
        table(pd.DataFrame([{"target": k[0], "h": k[1], **{"ratio" + g: r3(t["with over without"][(*v, *k)]) for v, g in tags.items()},
                             **{"p" + g: f"{t['Clark-West p'][(*v, *k)]:.4f}" for v, g in tags.items()}} for k in cells]), GEN / "tab_added_fc_filling.tex",
              "US, what the speeches add to the FAVAR on windows from 1997 when the gap filling ends in another solution: RMSE of the model with speeches divided by that of the model without them, and one-sided Clark-West p-value. "
              f"(a) at every origin the solution that fits the observed values best, (b) at the {len(more)} origins up to {month(more.max())} another solution than the comparison's own that fits about as well or better, "
              "(c) and (d) the same without the origins May and June 2020. "
              "The comparison's own numbers are in Table~\\ref{tab:addfcpairtests}.",
              "tab:addfcfilling", "lrrrrrrrrr", r"\scriptsize")
        gap = own - best.fit
        lowest = min(t["Clark-West p"][v].loc["all"].min() for v in ("the best fit", "the best of the others"))
        if list(gap.index[gap > 0.01]) != ["2020-05", "2020-07", "2020-08"] or lowest < 0.05 or any(list(t["Clark-West p"][v].loc["all"].loc[lambda s_: s_ < 0.10].index) != [("unemployment", 1)] for v in ("the best fit", "the best of the others")) or (other - own[more]).max() > 0.005 or list(more) != sorted(own.index)[:len(more)]:
            raise ValueError("the appendix says something else about the solutions of the filling step or the tests with them")
        for k, v in {"addFillN": len(more), "addFillLast": month(more.max()), "addFillLooked": fills.origin.nunique(),
                     "addFillMayOwn": r3(own["2020-05"]), "addFillMayBest": r3(best.fit["2020-05"]),
                     **{"addFillIpP" + g: three([f"{t['Clark-West p'][(v, both, *k_)]:.4f}" for k_ in ip]) for g, v in (("Best", "the best fit"), ("Other", "the best of the others"))},
                     **{"addFillRejects" + g: WORDS[int((t["Clark-West p"][v].loc[both] < 0.05).sum())] for g, v in (("Best", "the best fit"), ("Other", "the best of the others"))},
                     "addFillLowestP": f"{lowest:.4f}",
                     "addFillInfOwn": f"{samples['all']['FAVAR_97'][('inflation', 12)]:,.0f}", "addFillInfBest": f"{t['FAVAR_97'][('the best fit', 'all', 'inflation', 12)]:.1f}",
                     "addFillMayInf": f"{best['FAVAR_97 inflation 12']['2020-05']:,.0f}", "addFillMayUn": f"{best['FAVAR_97 unemployment 12']['2020-05']:,.0f}"}.items():
            mac(k, str(v))
        n = pd.read_csv(RES / "added_fc_test_counts.csv")
        own_tests = n[(n.country == "sweden") & (n.model == "FAVAR") & n.target.isin(["inflation", "unemployment"])]
        mac("addCwSe", WORDS[int(own_tests.CW.sum())]); mac("addDmSe", WORDS[int(own_tests["DM better"].sum())])
        rows = []
        for (c, mdl), g in n.groupby(["country", "model"], sort=False):
            g = g.set_index("target")
            cell = lambda col: ", ".join("" if pd.isna(g[col][t]) else str(int(g[col][t])) for t in ("IP", "inflation", "unemployment")).replace(", , ", "")      # noqa: E731
            rows.append({"country": names[c], "model": mdl, "Clark-West": cell("CW"), "Diebold-Mariano: better": cell("DM better"), "worse": cell("DM worse"),
                         "Giacomini-White: better": cell("GW better"), "worse ": cell("GW worse")})
        table(pd.DataFrame(rows), GEN / "tab_added_fc_counts.tex",
              "How often each forecast test rejects at 5 per cent: number of horizons (of 4) for industrial production, inflation and unemployment, in that order. Clark-West: one-sided, against the autoregression, only for the models preregistered as nested pairs with it. "
              "Diebold-Mariano (with the Harvey-Leybourne-Newbold correction) and Giacomini-White (rolling windows, linear models) are two-sided, so their counts are split by which forecast had the lower error. " + target_units.VINTAGE_NOTE,
              "tab:addfccounts", "lllllll", r"\scriptsize")


def first_round() -> None:
    """The runs of 18 December 2026 with the 2-year yield and a root below one, then and with the corrected code (audit finding C1)."""
    if not (RES / "first_round_irf.csv").exists():
        return
    then, now = (json.loads((RES / f"first_round{k}_meta.json").read_text()) for k in ("_2026-12-18", ""))
    x = pd.concat([pd.read_csv(RES / "first_round_2026-12-18_irf.csv").assign(variant="then"), pd.read_csv(RES / "first_round_irf.csv")])
    x = x.set_index(["spec", "variant", "series", "h"]).sort_index()

    def months(run: str, variant: str, sid: str) -> tuple[str, int]:
        """Where the 90% band excludes zero, as text and as a number of months."""
        g = x.loc[(run, variant, sid)]
        sides = {"below": list(g.index[g.q95 < 0]), "above": list(g.index[g.q05 > 0])}
        return "; ".join(f"{side}, {month_ranges(h)}" for side, h in sides.items() if h) or "includes 0", sum(map(len, sides.values()))

    meta = lambda run, v: then[run] if v == "then" else now[f"{run}|{v}"]      # noqa: E731
    share = lambda m: f"{m['draws_max_root_above_1']:.2f}" if "draws_max_root_above_1" in m else "not kept"      # noqa: E731
    lines = [r"\begin{table}[H]", r"\centering", r"\scriptsize\setlength{\tabcolsep}{3pt}", r"\begin{adjustbox}{max width=\linewidth}", r"\begin{tabular}{lrrlrrlrrll}", r"\toprule",
             r" & \multicolumn{3}{c}{18 December} & \multicolumn{3}{c}{corrected} & \multicolumn{3}{c}{corrected, three filling factors} & restricted bootstrap \\",
             r"\cmidrule(lr){2-4}\cmidrule(lr){5-7}\cmidrule(lr){8-10}\cmidrule(lr){11-11}", "response" + r" & 12m & 24m & band" * 3 + r" & band \\"]
    for run, lab in (("first_round_p2", "2 lags, with the euro area block"), ("first_round_closed", "6 lags, without the euro area block"),
                     ("first_round_speeches", "6 lags, with the euro area block and speeches")):
        versions = [v for v in ("then", "corrected", "fill3", "restricted") if v == "then" or f"{run}|{v}" in now]
        lines += [r"\midrule", rf"\multicolumn{{11}}{{l}}{{\textit{{{lab}}}}} \\"]
        cells = [f"{meta(run, v)['point_max_root']:.4f}" for v in versions[:3]]
        lines.append("largest root" + "".join(rf" & \multicolumn{{3}}{{l}}{{{c}}}" for c in cells) + (f" & {meta(run, 'restricted')['point_max_root']:.4f}" if len(versions) > 3 else " & ") + r" \\")
        cells = [share(meta(run, v)) for v in versions]
        lines.append(r"draws with root $\geq 1$" + "".join(rf" & \multicolumn{{3}}{{l}}{{{c}}}" for c in cells[:3]) + f" & {cells[3] if len(cells) > 3 else ''}" + r" \\")
        for sid, name in (("GDP_IND", "GDP"), ("IP_BD", "industrial production"), ("CPIF", "CPIF"), ("KIX", "KIX"), ("FX_EUR", "SEK per EUR"), ("LFS_UNEMP_RATE", "unemployment")):
            row = [name]
            for v in versions[:3]:
                row += [f"{x.point[(run, v, sid, 12)]:+.2f}", f"{x.point[(run, v, sid, 24)]:+.2f}", months(run, v, sid)[0]]
            lines.append(" & ".join(row + [months(run, "restricted", sid)[0] if len(versions) > 3 else ""]) + r" \\")
    sp, after = "first_round_speeches", "first_round_speeches_after"
    if any(meta(after, v)["point_max_root"] != meta(sp, v)["point_max_root"] for v in ("then", "corrected", "fill3")):
        raise ValueError("the caption says that the roots of the first-round run with speeches do not depend on the place of the scores")
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{adjustbox}",
              r"\caption{First-round runs: the Swedish FAVARs with the 2-year yield that had a largest root below one on the full sample on 18 December 2026, before the stability rule was written. As computed then, with the corrected code on the data frozen on 22 December, and the same with three factors in the gap filling. "
              r"Response to a 25 basis point rise in the 2-year yield, per cent (unemployment: percentage points), and the months in which the 90\% band lies below or above zero. The restricted bootstrap changes the bands and the share of explosive draws, not the estimates, and was used for the first run alone. "
              rf"In the run with speeches the scores enter just before the policy indicators. With the scores after them the roots are the same, and with the corrected code the band for KIX lies below zero in {months(after, 'corrected', 'KIX')[1]} months instead of {months(sp, 'corrected', 'KIX')[1]}.}}",
              r"\label{tab:firstround}", r"\end{table}"]
    (GEN / "tab_first_round.tex").write_text("\n".join(lines) + "\n")
    mac("frTwoRoot", f"{now['first_round_p2|corrected']['point_max_root']:.4f}")
    mac("frClosedRoot", f"{now['first_round_closed|corrected']['point_max_root']:.4f}")
    mac("frTwoExpl", f"{100 * now['first_round_p2|corrected']['draws_max_root_above_1']:.0f} per cent")
    for tag, h in (("Year", 12), ("TwoYears", 24)):
        mac("frTwoKix" + tag, f"{x.point[('first_round_p2', 'corrected', 'KIX', h)]:+.2f}")
    for tag, v in (("Then", "then"), ("", "corrected"), ("Three", "fill3")):
        mac("frSpeechRoot" + tag, f"{meta(sp, v)['point_max_root']:.4f}")
        mac("frSpeechKixN" + tag, months(sp, v, "KIX")[1])
    mac("frSpeechExpl", f"{100 * meta(sp, 'corrected')['draws_max_root_above_1']:.0f} per cent")
    for tag, h in (("Year", 12), ("TwoYears", 24)):
        mac("frSpeechKix" + tag, f"{x.point[(sp, 'corrected', 'KIX', h)]:+.2f}")
    if meta(sp, "corrected")["point_max_root"] < 1 or meta(sp, "fill3")["point_max_root"] >= 1 or any(not months(sp, v, "KIX")[0].startswith("below") for v in ("then", "corrected", "fill3")):
        raise ValueError("the text says something else about the root of the first-round run with speeches or about its krona response")
    n = {months("first_round_p2", v, "KIX") for v in ("then", "corrected", "fill3", "restricted")}
    m = {months("first_round_closed", v, s) for v in ("then", "corrected", "fill3") for s in ("GDP_IND", "IP_BD")}
    if len(n) != 1 or len(m) != 1 or not next(iter(n))[0].startswith("below") or not next(iter(m))[0].startswith("above"):
        raise ValueError("the text says that the bands of the first-round runs exclude zero in the same months in every version")
    (kix, _), (out, _) = n.pop(), m.pop()
    mac("frTwoKixMonths", kix.split(", ", 1)[1]); mac("frClosedMonths", out.split(", ", 1)[1])


BANKS = {"riksbank": ("Rb", "Riksbank"), "ecb": ("Ecb", "ECB"), "fed": ("Fed", "Federal Reserve")}


def counts() -> None:
    """Counts behind what the texts say about the speeches, the US vintages and the bands of the local projections, from a
    file that is written once (src/report/disclosures.py), so they belong to the data of one day. That day is printed with them."""
    f = RES / "disclosures.json"
    if not f.exists():
        return
    d = json.loads(f.read_text())
    s, vin, bands = d["speeches"], d["vintages"], d["bands"]
    pct = lambda x: f"{100 * x:.0f}\\%"      # noqa: E731
    mac("cntDay", estimated.day(d["files_of"]))
    # what the BIS calls speeches (D8)
    rows = []
    for inst, (tag, name) in BANKS.items():
        k, n = s["kinds"][inst], s["items"][inst]
        rand = s["auc_without_as_many_at_random"][inst]
        rows.append({"": name, "items": f"{n:,}", "speeches": f"{k['speech']:,}", "press conf.": k["press conference"], "interviews": k["interview"], "hearings": k["hearing"], "articles": k["article"],
                     "AUC, all": f"{s['auc_all'][inst]:.3f}", "speeches only": f"{s['auc_speeches_only'][inst]:.3f}", "as many left out at random": f"{rand['mean']:.3f} ({rand['p05']:.3f})",
                     "with a match": f"{s['auc_with_a_match'][inst]:.3f}"})
        mac("spOtherShare" + tag, pct(1 - k["speech"] / n)); mac("spAucSpeech" + tag, f"{s['auc_speeches_only'][inst]:.3f}")
        if inst != "riksbank":
            mac("spAucAll" + tag, f"{s['auc_all'][inst]:.3f}")
    table(pd.DataFrame(rows), GEN / "tab_text_items.tex",
          f"What the corpus holds, on {estimated.day(d['files_of'])}. The kind of each item is read from its title and the BIS description. Hearings: testimony and statements before a parliament or one of its committees. "
          "AUC: hikes against cuts in the policy test of Table~\\ref{tab:textpolicy}, with all items, with speeches only, with as many items left out at random as there are other items (mean and, in brackets, 5th percentile of 500 draws), and with only the items that have a match in the dictionary.",
          "tab:textitems", "lrrrrrrrrrr", r"\scriptsize\setlength{\tabcolsep}{4pt}")
    mac("spPressMonths", pct(s["ecb_months_with_press_conference"]))
    # what the scores rest on (D3, D10)
    mac("spEnglish", f"{s['english']:,}"); mac("spNoConcept", s["english_without_concept_sentence"]); mac("spNoMatchShare", pct(s["no_match"] / s["in_monthly_means"]))
    mac("spNoTone", f"; {s['english_without_tone']:,} of the English ones are new and have no tone yet" if s["english_without_tone"] else "")
    if set(s["no_match_labels"]) != {"neutral"}:
        raise ValueError("the texts say that every labelled speech without a match has the label neutral")
    exploding = {(o, tg, m) for o, x in d["pair_roots"].items() for tg, y in x.items() for m, root in y.items() if root >= 1}
    if exploding != {("2020-05", tg, "FAVAR_97") for tg in ("ip", "inflation", "unemployment")} | {("2020-05", "inflation", "FAVAR_TEXT_97"), ("2020-06", "unemployment", "FAVAR_97"), ("2020-06", "unemployment", "FAVAR_TEXT_97")}:
        raise ValueError("the appendix names other US forecasts that explode in May and June 2020 than the ones that do")
    mac("spFull", f"{s['score_of_one']:,}")
    mac("spLater", pct(s["published_in_a_later_month"]))
    for c, tag in (("sweden", "Se"), ("us", "Us")):
        mac("spLater" + tag, s["origins_whose_factor_changes"][c]["changed"]); mac("spLaterOf" + tag, s["origins_whose_factor_changes"][c]["origins"])
    mac("spTwiceCorr", f"{s['correlation_when_counted_once']:.3f}")
    # orders and inventories as fast series in the US replication (E2)
    o = d["orders_as_fast"]
    mac("oiMost", f"{o['largest_change']:.3f}"); mac("oiIp", f"{o['by_series']['INDPRO']:.3f}")
    # series that old FRED-MD vintages lose (A12)
    mac("vinN", vin["vintages"]); mac("vinLeft", vin["with_series_left_out"]); mac("vinLeftMost", vin["most_left_out"])
    mac("vinLeftLast", pd.Timestamp(vin["last_with_series_left_out"] + "-01").strftime("%B %Y"))
    # how often the 90 per cent bands of the local projections hold the true response (C6)
    mac("lpCoverSamples", bands["samples"]); mac("lpCover", pct(bands["mean"])); mac("lpCoverEnd", pct(bands["at_48"]))


def rise_after_tightening() -> str:
    """A sentence for the caption of the US speech figure while its shock raises output, which a tightening should not do (E4)."""
    x = pd.read_csv(RES / "text_favar_irf.csv").query("series == 'INDPRO'").sort_values("h")
    above = [outside_zero(g.q05, g.q95)[1] for g in (x[x.spec == s] for s in ("us_no_text", "us_text_before"))]
    if "none" in above:
        return ""
    return (f" In both models the 90\\% band for industrial production lies above zero after the tightening, in months {above[0]} without speeches and {above[1]} with them, "
            "so this shock does not behave like a tightening (Section~\\ref{sec:limitations}).")


def speech_model_us() -> None:
    """The US model from 1997 without speeches: output rises after its tightening (E4). And the forecasts of the pair against the autoregression (A11)."""
    x = pd.read_csv(RES / "text_favar_irf.csv").query("spec == 'us_no_text'").set_index(["series", "h"]).sort_index()
    ip = x.loc["INDPRO"]
    mac("ustxIpYear", f"{ip.point[12]:+.2f}"); mac("ustxUnYear", f"{x.loc['UNRATE'].point[12]:+.2f}"); mac("ustxIpAbove", outside_zero(ip.q05, ip.q95)[1])
    q = pd.read_csv(RES / "added_fc_pair.csv")
    both = next(k for k in q["sample"].unique() if k.startswith("without 20") and " and " in k)
    for tag, sample in (("", "all"), ("Without", both)):
        g = q[q["sample"] == sample]
        mac("pairCells", len(g)); mac("pairAbove" + tag, int((g.FAVAR_97 > 1).sum())); mac("pairTextAbove" + tag, int((g.FAVAR_TEXT_97 > 1).sum()))


def two_origins_of_2020() -> None:
    """What the corrected filling did to the ratios of the main US FAVAR, with every origin, without May 2020 and without May and
    June 2020, from the stored forecasts before and after the corrections."""
    old = RES / "before_corrections_2026-12-22" / "published" / "forecasts" / "us"
    if not old.exists():
        return

    def ratio(folder: Path, drop: tuple = ()) -> pd.Series:
        x = pd.concat([pd.read_csv(f, dtype={"origin": str}) for f in sorted(folder.glob("*.csv"))])
        x = x[(x.window == "expanding") & x.model.isin(["AR", "FAVAR"]) & x.truth.notna() & ~x.origin.isin(drop)]
        e = ((x.forecast - x.truth) ** 2).groupby([x.target, x.h, x.model]).mean().unstack() ** 0.5
        return e.FAVAR / e.AR

    for tag, drop in (("", ()), ("May", ("2020-05",)), ("Cut", ("2020-05", "2020-06"))):
        then, now = ratio(old, drop), ratio(RES / "forecasts" / "us", drop)
        mac("fcUsUnThen" + tag, f"{then[('unemployment', 12)]:.3f}"); mac("fcUsUnNow" + tag, f"{now[('unemployment', 12)]:.3f}")
        if tag != "Cut":
            mac("fcUsInfRise" + tag, f"{(now - then)['inflation'].max():.3f}")
        moved = (now - then).abs()[["ip", "unemployment"]]
        if tag and moved.max() > 0.03 or not tag and moved.min() < 0.05:
            raise ValueError("the appendix says that the origin May 2020 accounts for nearly all of what the corrected filling does to the main US FAVAR")


def quoted() -> None:
    """Numbers that the 13 interpretation paragraphs quote from the tables; quoted_more() has the others. The counts of the claims
    that src/report/claims.py checks are among them."""
    se = pd.read_csv(RES / "sweden_favar_irf.csv")
    main_run = se[se.spec == "main"].set_index(["series", "h"]).point
    for name, sid, h in (("seGdpTwoYears", "GDP_IND", 24), ("seGdpFourYears", "GDP_IND", 48), ("seCpifThreeYears", "CPIF", 36), ("seCpifFourYears", "CPIF", 48),
                         ("seKixYear", "KIX", 12), ("seKixThreeYears", "KIX", 36)):
        mac(name, f"{main_run[(sid, h)]:+.2f}")
    lp = pd.read_csv(RES / "sweden_lp.csv").query("spec == 'lp_main'").set_index(["series", "h"]).point
    mac("lpCpifThreeYears", f"{lp[('CPIF', 36)]:+.2f}"); mac("lpKixThreeYears", f"{lp[('KIX', 36)]:+.2f}")
    meta = json.loads((RES / "sweden_favar_meta.json").read_text())
    stable = se[se.spec.isin([k for k, v in meta.items() if v["point_max_root"] < 1 and k != meta["main"].get("selected_candidate")])]
    outside = stable[(stable.q05 > 0) | (stable.q95 < 0)]
    mac("seSentimentRuns", WORDS[outside[outside.series == "SURV_ESI"].spec.nunique()]); mac("seSharesRuns", WORDS[outside[outside.series == "SHARE_PRICES"].spec.nunique()])
    ext = json.loads((RES / "us_extension_meta.json").read_text())
    mac("usxTreasuryRoot", f"{ext['ext_gs1']['point_max_root']:.4f}"); mac("usxShadowRoot", f"{ext['ext_wuxia']['point_max_root']:.4f}")
    c = pd.read_csv(RES / "text_favar_shock_comparison.csv")
    for tag, k in (("Se", "se"), ("Us", "us")):
        mac("textCorr" + tag, " and ".join(sorted({f"{v:.2f}" for v in c[c.country == k].corr_with_no_text_shock})))
    r = pd.read_csv(RES / "tab_fc_rmse_sweden.csv").set_index(["target", "h"])
    for tag, t in (("Inf", "inflation"), ("Un", "unemployment")):
        mac(f"fcSe{tag}Low", f"{r.FAVAR[t].min():.2f}"); mac(f"fcSe{tag}High", f"{r.FAVAR[t].max():.2f}")
    mac("fcSeInfQuarter", f"{r.FAVAR[('inflation', 3)]:.3f}"); mac("fcSeTextInfQuarter", f"{r.FAVAR_TEXT[('inflation', 3)]:.3f}")
    mac("fcUsForestInfYear", f"{pd.read_csv(RES / 'tab_fc_rmse_us.csv').set_index(['target', 'h']).RF[('inflation', 12)]:.2f}")
    pair = pd.read_csv(RES / "tab_fc_text_pair.csv").set_index("country")["rel RMSE"]
    for tag, k in (("Se", "sweden"), ("Us", "us")):
        mac(f"fcPair{tag}Low", f"{pair[k].min():.3f}"); mac(f"fcPair{tag}High", f"{pair[k].max():.3f}")


def quoted_more() -> None:
    """The rest of the numbers in the 13 interpretation paragraphs. Those on the Swedish runs, the local projections and the models
    with speeches follow the monthly estimation, so nothing here may stop when a claim of a paragraph no longer holds: the
    dashboard says so then (src/report/claims.py)."""
    se = pd.read_csv(RES / "sweden_favar_irf.csv")
    runs = claims.stable_runs(json.loads((RES / "sweden_favar_meta.json").read_text()))
    mac("seStablePolicy", claims.word(len(runs)))
    for name, series, written in (("seSameSigns", ("GDP_IND", "CPIF"), 10), ("seSameSignKix", ("KIX",), 16)):
        month = claims.agree_from(se, runs, series)
        mac(name, written if month is None else month)      # no common sign any more: the month of 22 December 2026 stays, and the dashboard has the notice
    five = se[se.spec == "K5"].set_index(["series", "h"]).point
    mac("seFiveCpifFourYears", f"{five[('CPIF', 48)]:+.2f}"); mac("seFiveKixYear", f"{five[('KIX', 12)]:+.2f}")
    # the local projections of the main model against the FAVAR
    lp = pd.read_csv(RES / "sweden_lp.csv").query("spec == 'lp_main'").set_index(["series", "h"]).sort_index()
    favar = se[se.spec == "main"].set_index(["series", "h"]).point
    names = {"GDP_IND": "Gdp", "CPIF": "Cpif", "KIX": "Kix", "IP_BD": "Ip", "LFS_UNEMP_RATE": "Unemp", "HOUSE_PRICE": "House"}
    share = {}
    for sid, tag in names.items():
        x = lp.loc[sid]
        v = favar[sid].reindex(x.index)
        share[tag] = 100 * float(((v >= x.lower) & (v <= x.upper)).mean())
        if tag in ("Gdp", "Cpif", "Kix"):
            n = int(((x.lower > 0) | (x.upper < 0)).sum())
            mac("lpShare" + tag, f"{share[tag]:.0f}"); mac("lpOut" + tag, str(n) if tag == "Gdp" else claims.word(n))
    mac("lpShareOthers", int(min(share[t] for t in ("Ip", "Unemp", "House"))))      # "at least", so rounded down
    # the US extension
    x = pd.read_csv(RES / "us_extension_irfs.csv").query("series == 'INDPRO'").sort_values("horizon")
    treasury, shadow = (x[x.run == k] for k in ("ext_gs1", "ext_wuxia"))
    mac("usxTreasuryIpAbove", outside_zero(treasury.lower, treasury.upper)[1]); mac("usxShadowIpBelow", int((shadow.upper < 0).sum()))
    # one-step against two-step estimates, before and after the correction of the sampler. The one-step runs are not part of the
    # monthly estimation, so the Swedish two-step run next to them is the copy of the same day.
    old = RES / "before_corrections_2026-12-22" / "published"
    one = lambda folder, run: pd.read_csv(folder / "gibbs_irf.csv").query("run == @run").set_index(["series", "h"]).sort_index()      # noqa: E731
    two_us = lambda folder: pd.read_csv(folder / "us_bbe_irfs.csv").query("run == 'main'").set_index(["series", "horizon"]).point      # noqa: E731
    us, now_us = one(RES, "us_gibbs")["median"], two_us(RES)
    rate = us["FEDFUNDS"].sort_index()
    below, above = rate.index[rate < 0], rate.index[rate >= 0]
    mac("gibbsUsGapThen", f"{abs(one(old, 'us_gibbs')['median'][('FEDFUNDS', 12)] - two_us(old)[('FEDFUNDS', 12)]):.2f}")
    mac("gibbsUsGap", f"{abs(rate[12] - now_us[('FEDFUNDS', 12)]):.2f}")
    mac("gibbsUsDipMonth", int(below[0])); mac("gibbsUsDip", f"{rate[below[0]]:+.2f}"); mac("gibbsUsRateYear", f"{rate[12]:+.2f}"); mac("gibbsUsNegFrom", int(above[-1]) + 1)
    mac("gibbsUsIpYear", f"{us[('INDPRO', 12)]:+.2f}"); mac("gibbsUsIpYearTwoStep", f"{now_us[('INDPRO', 12)]:+.2f}")
    closed = pd.read_csv(RES / "added_sweden_irf.csv").query("spec == 'closed' and variant == 'as_reported'").set_index(["series", "h"])
    closed_then = pd.read_csv(old / "sweden_favar_irf.csv").query("spec == 'closed'").set_index(["series", "h"])
    sw = one(RES, "se_gibbs_closed")
    mac("gibbsSeGapThen", f"{abs(one(old, 'se_gibbs_closed')['median'][('POLICY_RATE', 12)] - closed_then.point[('POLICY_RATE', 12)]):.2f}")
    a, b = sw["median"][("POLICY_RATE", 12)], closed.point[("POLICY_RATE", 12)]
    mac("gibbsSeGap", f"{np.ceil(100 * abs(a - b)) / 100:.2f}"); mac("gibbsSeRateYear", f"{a:+.2f}"); mac("gibbsSeRateYearTwoStep", f"{b:+.2f}")      # "within", so rounded up
    wide, two = sw.loc[("GDP_IND", 24)], closed.loc[("GDP_IND", 24)]
    mac("gibbsSeGdpWidth", f"{wide.q95 - wide.q05:.2f}"); mac("gibbsSeGdpWidthTwoStep", f"{two.q95 - two.q05:.2f}")
    # speeches
    mac("nLabelsFirst", json.loads((RES / "text_validation.json").read_text())["hawk"]["n"])
    ip = pd.read_csv(RES / "text_favar_irf.csv").query("spec == 'us_no_text' and series == 'INDPRO' and h == 12").point.iloc[0]
    mac("ustxIpYearSize", f"{ip:.2f}")
    # forecasts
    splits = pd.read_csv(RES / "added_fc_splits.csv").query("country == 'sweden' and target in ('inflation', 'unemployment')")
    for tag, sample in (("Before", "before 2020"), ("From", "from 2020")):
        x = splits[splits["sample"] == sample].set_index(["target", "h"]).FAVAR
        mac(f"fcSe{tag}Low", f"{x.min():.2f}"); mac(f"fcSe{tag}High", f"{x.max():.2f}"); mac(f"fcSeInfQuarter{tag}", f"{x[('inflation', 3)]:.3f}")
    t = pd.read_csv(RES / "tab_fc_tests_sweden.csv").query("test == 'Clark-West' and model == 'FAVAR vs AR'").set_index(["target", "h"]).p
    mac("fcSeInfMonthP", f"{t[('inflation', 1)]:.4f}")
    n = pd.read_csv(RES / "added_fc_test_counts.csv").query("country == 'sweden' and model == 'FAVAR' and target in ('inflation', 'unemployment')")
    count = int(n["GW better"].sum() + n["GW worse"].sum())
    mac("addGwSe", claims.word(count) if count else "none")
    pair = pd.read_csv(RES / "tab_fc_text_pair.csv").query("country == 'us' and target == 'unemployment' and h == 12").iloc[0]
    mac("fcPairUsUnYear", f"{pair['rel RMSE']:.3f}"); mac("fcPairUsUnYearP", f"{pair['CW p']:.4f}")
    q = pd.read_csv(RES / "added_fc_pair.csv").query("sample == 'without 2020-05'")["Clark-West p"]
    mac("addPairFiveFirst", claims.word(int((q < 0.05).sum())))
    # the main model and the panels as they were on 22 December 2026 (the tables next to these numbers are of that day too)
    r2 = json.loads((RES / "added_sweden_meta.json").read_text())["main|as_reported"]["target_r2"]["KIX"]
    mac("seRtwoKixShare", f"{100 * r2:.0f}")
    mac("addCellsEaWord", claims.word(int((pd.read_csv(RES / "added_filled_cells.csv").panel == "euro area").sum())))
    mac("lpCoverShare", f"{100 * json.loads((RES / 'disclosures.json').read_text())['bands']['mean']:.0f}")


def results_log() -> None:
    log = GEN / "results_log.tex"
    state_file = GEN / ".inputs.json"
    inputs = sorted([p for p in RES.glob("*") if p.is_file()] + [SCORES / "monthly_factors.csv", SCORES / "speech_scores.csv"])
    new = {p.relative_to(REPO).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs if p.exists()}
    old = json.loads(state_file.read_text()) if state_file.exists() else {}
    today = dt.date.today().isoformat()
    lines = log.read_text().splitlines() if log.exists() else [r"\begin{itemize}"]
    if lines and lines[-1] == r"\end{itemize}":
        lines = lines[:-1]
    changed = [k for k in new if old.get(k) != new[k]]
    sel_file = RES / "sweden_favar_selection.json"
    if sel_file.exists():
        new["__selected__"] = json.loads(sel_file.read_text()).get("selected")
        if old.get("__selected__") and old["__selected__"] != new["__selected__"]:
            lines.append(rf"\item {today}: the stability rule selected a new main Swedish specification: " + tex_escape(f"{new['__selected__']} (was {old['__selected__']})") + ".")
    if changed:
        lines.append(rf"\item {today}: {len(changed)} result files updated (" + breakable(tex_escape(", ".join(Path(c).name for c in changed[:6]))) + (", ..." if len(changed) > 6 else "") + ").")
    if len(lines) == 1:
        lines.append(rf"\item {today}: no result files changed.")
    lines.append(r"\end{itemize}")
    log.write_text("\n".join(lines) + "\n")
    state_file.write_text(json.dumps(new, indent=1))


def main() -> None:
    GEN.mkdir(parents=True, exist_ok=True)
    us_replication()
    sweden()
    text()
    forecasts()
    corrections()
    added()
    first_round()
    counts()
    speech_model_us()
    two_origins_of_2020()
    quoted()
    quoted_more()
    appendix()
    dates = json.loads(estimated.FILE.read_text())
    mac("estimatedOn", estimated.main_date(dates)); mac("estimatedList", estimated.sentence(dates))
    mac("fcEvaluated", estimated.day(json.loads((RES / "forecast_summary.json").read_text())["evaluated"]))
    hf = RES / "forecast_preregistration_hash.txt"
    if hf.exists():
        mac("preregHash", hf.read_text().split("preregistration commit: ")[1].split()[0][:12])
    ea = json.loads((REPO / "data" / "processed" / "euro_area_fetch_info.json").read_text()) if (REPO / "data" / "processed" / "euro_area_fetch_info.json").exists() else {}
    import yaml
    ecfg = yaml.safe_load((REPO / "config" / "series_euro_area.yaml").read_text())
    mac("eaNseries", len(ecfg["series"]))
    mac("fcOrigins", sum(len(list((RES / "forecasts" / c).glob("*.csv"))) for c in ("sweden", "us")))
    mac("usMatched", len(yaml.safe_load((REPO / "config" / "bbe_reference.yaml").read_text())["series_map"]))
    mac("eaNpanel", json.loads((RES / "sweden_favar_meta.json").read_text())["main"]["N_foreign"])
    scfg = yaml.safe_load((REPO / "config" / "series_sweden.yaml").read_text())
    mac("seNconsidered", len(scfg["series"]))
    (GEN / "numbers.tex").write_text("% Generated by src/report/generate.py. Do not edit.\n" +
                                     "".join(rf"\newcommand{{\{k}}}{{{v}}}" + "\n" for k, v in sorted(macros.items())))
    results_log()
    print(f"{len(macros)} macros, files: {sorted(p.name for p in GEN.iterdir())}")


if __name__ == "__main__":
    main()
