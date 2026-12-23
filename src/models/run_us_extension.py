"""The US FAVAR on the full sample, with an indicator that kept moving when the funds rate was at zero.

    python -m src.models.run_us_extension

Main-spec panel (BBE appendix codes, K = 3, 13 lags, 500 draws) on 1959:03 to 2026:09 with the
1-year Treasury yield (GS1) as the policy indicator. Robustness: the Wu-Xia shadow federal funds
rate (Atlanta Fed; the funds rate outside the lower bound) on 1960:01 to 2022:02, its coverage.
"""

from __future__ import annotations

import argparse
import copy
import json
import warnings

import pandas as pd
import yaml

from src.fetch import fred_md, wu_xia
from src.models import plots_us_bbe
from src.models.run_us_bbe import BBE_REFERENCE, CONFIG, FIGURES, RESULTS, apply_transform_variant, run_favar
from src.panel.us_panel import build_us_panel
from src.report import estimated

RUNS = {
    "ext_gs1": {"policy": "GS1", "label": "1-year Treasury yield", "start": "1959-03", "end": "2026-09"},
    "ext_wuxia": {"policy": "WUXIA", "label": "Wu-Xia shadow rate", "start": "1960-01", "end": "2022-02"},
}


def estimate(fill_factors: int | None = None, vintage: str | None = None) -> tuple[pd.DataFrame, dict]:
    """Both runs; fill_factors replaces the number of factors in the gap filling (sensitivity check)."""
    warnings.simplefilter("ignore", RuntimeWarning)
    cfg0 = yaml.safe_load(CONFIG.read_text())
    if fill_factors:
        cfg0["panel"]["em_factors"] = fill_factors
    ref = yaml.safe_load(BBE_REFERENCE.read_text())
    data, tcodes = fred_md.load_current(vintage=vintage)
    appendix = fred_md.match_appendix(data.columns, fred_md.load_appendix())
    tc, _ = apply_transform_variant(tcodes, appendix, cfg0["transforms"]["bbe_appendix"], ref["series_map"])
    wx = wu_xia.fetch_series()
    data = data.copy()
    data["WUXIA"] = wx.reindex(data.index)
    tc = tc.copy()
    tc["WUXIA"] = 1
    frames, metas = [], {}
    for name, r in RUNS.items():
        cfg = copy.deepcopy(cfg0)
        cfg["samples"]["ext"] = {"start": r["start"], "end": r["end"]}
        cfg["policy"] = {"series": r["policy"], "in_panel": False}
        cfg["irf_variables"] = [{"series": r["policy"], "label": r["label"]}] + [v for v in cfg0["irf_variables"] if v["series"] != r["policy"]]
        panel = build_us_panel(data, tc, appendix, cfg, "ext")
        df, meta = run_favar(name, panel, cfg, 3, 13, "bbe_appendix")
        frames.append(df)
        metas[name] = meta
        print(name, meta["sample"], meta["p"], meta["policy_shock_share"], meta["point_max_root"], flush=True)
    return pd.concat(frames, ignore_index=True), metas


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    fred_md.add_vintage_option(ap)
    irf, metas = estimate(vintage=ap.parse_args(argv).vintage)
    irf.round(5).to_csv(RESULTS / "us_extension_irfs.csv", index=False)
    (RESULTS / "us_extension_meta.json").write_text(json.dumps(metas, indent=2, default=str) + "\n")
    estimated.note("us_extension")
    show = ["GS1", "WUXIA", "FEDFUNDS", "INDPRO", "CPIAUCSL", "UNRATE", "PAYEMS", "TB3MS", "GS5", "M2SL", "EXJPUSx", "HOUST"]
    for name in RUNS:
        vars_ = [v for v in show if not irf[(irf.run == name) & (irf.series == v)].empty]
        plots_us_bbe.grid_figure(irf, vars_, name, [(name, plots_us_bbe.BLUE, "-")],
                                 f"US extension: {RUNS[name]['label']} as indicator, {RUNS[name]['start']} to {RUNS[name]['end']}",
                                 "25 bp shock to the indicator; K = 3, 13 lags, 90% bands, 500 draws",
                                 "BBE's codes for the series that match theirs.", FIGURES / f"us_{name}.png", ncols=4)


if __name__ == "__main__":
    main()
