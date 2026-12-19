"""Redraw every report figure from the saved result files, without re-estimating anything.

    python -m src.report.rerender

Use after a change to the figure style. Each call repeats the figure call at the end of the module
that estimated the model, with the same inputs read back from reports/results/.
"""

from __future__ import annotations

import json
import warnings

import pandas as pd
import yaml

from src.models import plots_us_bbe, run_gibbs, run_lp, run_text_favar, run_us_bbe
from src.models import run_sweden_favar as sw
from src.models import run_us_extension as ext

RES = sw.RESULTS


def sweden() -> None:
    irf = pd.read_csv(RES / "sweden_favar_irf.csv")
    metas = json.loads((RES / "sweden_favar_meta.json").read_text())
    sel = json.loads((RES / "sweden_favar_selection.json").read_text())
    fcfg = yaml.safe_load((sw.REPO / "config" / "sweden_favar.yaml").read_text())
    sw.grid_figure(irf, "main", fcfg["targets"], metas["main"]["indicator"], metas["main"], sw.FIGURES / "sweden_favar_main.png")
    labels = {k: sw.RUN_LABELS.get(k, k) for k in metas}
    failing = [x for x in ["first_main_gvb2y"] + [c["candidate"] for c in sel["candidates"]] if x != sel["selected"]]
    groups = [(["K5", "p4", "pAIC"], "Sweden, robustness: factors and lags"),
              (["tb12m", "start2005"], "Sweden, robustness: indicator and sample"),
              (["foreign_alt", "closed"], "Sweden, robustness: foreign block"),
              (failing, "Sweden: runs that fail the stability rule (largest root of 1 or more; responses not valid)")]
    for i, (g, title) in enumerate(groups, 1):
        sw.robustness_figure(irf, [x for x in g if x in metas], labels, sw.FIGURES / f"sweden_favar_robustness{i}.png", title)
    sub = pd.read_csv(RES / "sweden_favar_subsample_irf.csv")
    main_irf = irf[irf.spec == "first_main_gvb2y"].assign(spec="main")
    both = pd.concat([main_irf, sub], ignore_index=True)
    sw.robustness_figure(both, ["pre2015", "post2015"], {k: sw.RUN_LABELS.get(k, k) for k in ["pre2015", "post2015"]},
                         sw.FIGURES / "sweden_favar_subsample.png",
                         "Sweden, 2-year yield as indicator: sub-samples before and after 2015", main_label="first run, full sample")
    lp = pd.read_csv(RES / "sweden_lp.csv")
    run_lp.figures(lp, irf, json.loads((RES / "sweden_lp_meta.json").read_text()))


def text() -> None:
    irf = pd.read_csv(RES / "text_favar_irf.csv")
    cfg = yaml.safe_load(run_text_favar.CFG.read_text())
    se_ind = json.loads((RES / "sweden_favar_meta.json").read_text())["main"]["indicator"]
    ind_label = {"POLICY_RATE": "Policy rate", "GVB_2Y": "2-year yield"}.get(se_ind, se_ind)
    se_show = [(se_ind, f"{ind_label} (indicator), pp"), ("GDP_IND", "GDP indicator, %"), ("LFS_UNEMP_RATE", "Unemployment rate, pp"),
               ("CPIF", "CPIF, %"), ("KIX", "KIX (up = weaker krona), %"), ("HOUSE_PRICE", "House prices, %"),
               ("TEXT_RIKSBANK", "Riksbank speech hawkishness"), ("TEXT_ECB", "ECB speech hawkishness")]
    run_text_favar.figure(irf, ["se_no_text", "se_text_before", "se_text_after"], se_show, run_text_favar.FIGURES / "text_favar_sweden.png",
                          "Sweden: FAVAR with and without speech factors")
    us_show = [(cfg["us"]["indicator"], "1-year Treasury (indicator), pp"), ("INDPRO", "Industrial production, %"),
               ("UNRATE", "Unemployment rate, pp"), ("CPIAUCSL", "CPI, %"), ("PAYEMS", "Payroll employment, %"),
               ("FEDFUNDS", "Federal funds rate, pp"), ("S&P 500", "S&P 500, %"), ("TEXT_FED", "Fed speech hawkishness")]
    run_text_favar.figure(irf, ["us_no_text", "us_text_before", "us_text_after"], us_show, run_text_favar.FIGURES / "text_favar_us.png",
                          "US, 1997 to 2026: FAVAR with and without the Fed speech factor")


def us() -> None:
    irfs = pd.read_csv(RES / "us_bbe_irfs.csv")
    meta = json.loads((RES / "us_bbe_meta.json").read_text())
    cfg = yaml.safe_load(run_us_bbe.CONFIG.read_text())
    ref = yaml.safe_load(run_us_bbe.BBE_REFERENCE.read_text())
    plots_us_bbe.make_all(irfs, meta, cfg, ref, run_us_bbe.FIGURES)
    irf = pd.read_csv(RES / "us_extension_irfs.csv")
    show = ["GS1", "WUXIA", "FEDFUNDS", "INDPRO", "CPIAUCSL", "UNRATE", "PAYEMS", "TB3MS", "GS5", "M2SL", "EXJPUSx", "HOUST"]
    for name in ext.RUNS:
        vars_ = [v for v in show if not irf[(irf.run == name) & (irf.series == v)].empty]
        plots_us_bbe.grid_figure(irf, vars_, name, [(name, plots_us_bbe.BLUE, "-")],
                                 f"US extension: {ext.RUNS[name]['label']} as indicator, {ext.RUNS[name]['start']} to {ext.RUNS[name]['end']}",
                                 "25 bp shock to the indicator; K = 3, 13 lags, 90% bands, 500 draws",
                                 "Backlog run; BBE appendix codes for matched series.", run_us_bbe.FIGURES / f"us_{name}.png", ncols=4)


def main() -> None:
    warnings.simplefilter("ignore")
    sweden()
    text()
    us()
    run_gibbs.figure()
    print("figures redrawn")


if __name__ == "__main__":
    main()
