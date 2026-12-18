"""Phase 1: estimate the BBE two-step FAVAR on US FRED-MD data and write results.

Runs (all with a 25 bp funds rate shock, 500 bootstrap draws, 90% percentile bands):

    main          BBE sample, K from Bai-Ng IC_p2, lags by BIC (cap 13)
    K3, K5, K7    BBE sample, fixed K, lags by BIC
    paper         BBE sample, K = 3, 13 lags (the paper's setup)
    pre_zlb       1959:03-2007:12, K from Bai-Ng IC_p2, lags by BIC
    bbe_tc        as main (same K, lags by BIC), with the "bbe_style" transformations from the config
    bbe_tc_paper  as paper, with the "bbe_style" transformations
    var3          plain VAR in IP growth, CPI inflation and the funds rate, 13 lags

All runs except bbe_tc and bbe_tc_paper use the published FRED-MD tcodes.

Outputs: reports/results/us_bbe_irfs.csv, reports/results/us_bbe_meta.json,
reports/us_bbe_run_summary.md and figures in reports/figures/.

Usage: python -m src.models.run_us_bbe
"""

from __future__ import annotations

import hashlib
import json
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from src.fetch import fred_md
from src.models.factors import bai_ng, pca, standardize
from src.models.favar import favar_irf, var_irf
from src.panel.transforms import LOG_TCODES, cumulate_to_level, transform_series
from src.panel.us_panel import build_us_panel

REPO = Path(__file__).resolve().parents[2]
CONFIG = REPO / "config" / "us_bbe.yaml"
RESULTS = REPO / "reports" / "results"
FIGURES = REPO / "reports" / "figures"


def level_responses(raw: np.ndarray, tcodes: list[int], scale_logs: bool = True) -> np.ndarray:
    """Cumulate responses of transformed series to (log) levels; log levels in percent.

    raw has shape (..., H + 1, m) with horizon on axis -2.
    """
    out = np.empty_like(raw, dtype=float)
    for j, tc in enumerate(tcodes):
        r = cumulate_to_level(raw[..., j], tc, axis=-1)
        out[..., j] = r * (100.0 if (scale_logs and tc in LOG_TCODES) else 1.0)
    return out


def summarise(run: str, names, labels, units, point, draws, band) -> pd.DataFrame:
    lo_q, hi_q = 50 * (1 - band), 50 * (1 + band)
    lo, med, hi = np.percentile(draws, [lo_q, 50, hi_q], axis=0)
    H = point.shape[0]
    frames = []
    for j, name in enumerate(names):
        frames.append(
            pd.DataFrame(
                {
                    "run": run,
                    "series": name,
                    "label": labels[j],
                    "units": units[j],
                    "horizon": np.arange(H),
                    "point": point[:, j],
                    "lower": lo[:, j],
                    "median": med[:, j],
                    "upper": hi[:, j],
                }
            )
        )
    return pd.concat(frames, ignore_index=True)


def run_favar(name, panel, cfg, K, p, targets_cfg, panel_variant):
    icfg, vcfg = cfg["irf"], cfg["var"]
    policy = cfg["policy"]["series"]
    tvars = [v for v in targets_cfg if v["series"] != policy]
    names = [v["series"] for v in tvars]
    Z, *_ = standardize(panel.X.to_numpy())
    seed = icfg["seed"] + int(hashlib.sha256(name.encode()).hexdigest()[:6], 16)
    res = favar_irf(
        Z,
        panel.slow.to_numpy(),
        panel.policy.to_numpy(),
        panel.transformed[names],
        K=K,
        p=p,
        max_lags=vcfg["max_lags"],
        horizon=icfg["horizon"],
        impact=icfg["impact"],
        n_boot=icfg["n_boot"],
        seed=seed,
    )
    tcodes = [int(panel.tcodes[n]) for n in names]
    point = level_responses(res.point, tcodes)
    draws = level_responses(res.draws, tcodes)
    # Policy rate (levels) first, then the other variables in config order.
    point = np.column_stack([res.policy_point, point])
    draws = np.concatenate([res.policy_draws[..., None], draws], axis=-1)
    all_vars = [next(v for v in targets_cfg if v["series"] == policy)] + tvars
    units = [v.get("units", "%" if (v["series"] != policy and int(panel.tcodes[v["series"]]) in LOG_TCODES) else "pp")
             for v in all_vars]
    df = summarise(name, [v["series"] for v in all_vars], [v["label"] for v in all_vars], units,
                   point, draws, icfg["band"])
    meta = {
        "K": K,
        "p": res.p,
        "p_rule": "fixed" if p is not None else f"BIC, cap {vcfg['max_lags']}",
        "bic": None if res.bic is None else [round(float(b), 4) for b in res.bic],
        "T": res.info["T"],
        "N": res.info["N"],
        "n_slow": res.info["n_slow"],
        "sample": [str(panel.X.index[0].date()), str(panel.X.index[-1].date())],
        "point_max_root": round(res.point_max_root, 4),
        "share_draws_root_ge_1": round(float((res.max_roots >= 1).mean()), 4),
        "policy_shock_share": round(res.info["policy_shock_share"], 3),
        "r2_dY_on_factors": round(res.info["r2_dY_on_factors"], 3),
        "transforms": panel_variant,
        "n_boot": icfg["n_boot"],
        "seed": seed,
    }
    return df, meta


def apply_transform_variant(tcodes: pd.Series, appendix: pd.DataFrame, rules: list[dict]) -> tuple[pd.Series, dict]:
    """Change tcodes according to config rules. Returns (new tcodes, {series: (old, new)})."""
    out = tcodes.copy()
    changed = {}
    for rule in rules or []:
        for c in out.index:
            if int(tcodes[c]) != rule["from_tcode"]:
                continue
            if "group" in rule and appendix.loc[c, "group"] != rule["group"]:
                continue
            changed[c] = (int(tcodes[c]), rule["to_tcode"])
            out[c] = rule["to_tcode"]
    return out, changed


def run_var3(panel_window, data, cfg):
    icfg = cfg["irf"]
    start, end = cfg["samples"][panel_window]["start"], cfg["samples"][panel_window]["end"]
    ip = transform_series(data["INDPRO"], 5).loc[start:end]
    cpi = transform_series(data["CPIAUCSL"], 5).loc[start:end]  # inflation, not FRED-MD's tcode 6
    ffr = data["FEDFUNDS"].loc[start:end]
    S = np.column_stack([ip, cpi, ffr])
    seed = icfg["seed"] + 3
    point, draws, p = var_irf(S, p=cfg["var"]["paper_lags"], horizon=icfg["horizon"],
                              impact=icfg["impact"], n_boot=icfg["n_boot"], seed=seed)
    point = np.column_stack([point[:, 2], level_responses(point[:, :2], [5, 5])])
    draws = np.concatenate([draws[..., 2:3], level_responses(draws[..., :2], [5, 5])], axis=-1)
    df = summarise("var3", ["FEDFUNDS", "INDPRO", "CPIAUCSL"],
                   ["Federal funds rate", "Industrial production", "CPI"], ["pp", "%", "%"],
                   point, draws, icfg["band"])
    return df, {"p": p, "variables": ["dlog INDPRO", "dlog CPIAUCSL", "FEDFUNDS"], "seed": seed,
                "sample": [start, end], "n_boot": icfg["n_boot"]}


def price_puzzle_stats(irfs: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for run, g in irfs[irfs["series"] == "CPIAUCSL"].groupby("run", sort=False):
        g = g.set_index("horizon")
        first24 = g.loc[0:24]
        peak_h = int(first24["point"].idxmax())
        sig_pos = first24.index[first24["lower"] > 0].tolist()
        neg = g.index[g["point"] < 0].tolist()
        sig_neg = g.index[g["upper"] < 0].tolist()
        rows.append({
            "run": run,
            "max_point_0_24": round(float(first24["point"].max()), 3),
            "at_horizon": peak_h,
            "months_band_above_zero_0_24": len(sig_pos),
            "first_negative_point": int(neg[0]) if neg else "none",
            "first_band_below_zero": int(sig_neg[0]) if sig_neg else "none",
            "point_h48": round(float(g.loc[48, "point"]), 3),
        })
    return pd.DataFrame(rows)


def markdown_table(df: pd.DataFrame) -> str:
    rows = ["| " + " | ".join(map(str, df.columns)) + " |", "|" + "---|" * len(df.columns)]
    rows += ["| " + " | ".join("" if pd.isna(v) else str(v) for v in r) + " |" for r in df.itertuples(index=False)]
    return "\n".join(rows)


def write_summary(meta: dict, irfs: pd.DataFrame, path: Path) -> None:
    L = ["# US BBE FAVAR: run summary", "",
         "Generated by `python -m src.models.run_us_bbe`. Numbers only; the discussion is in `us_bbe_phase1.md`.", "",
         f"- FRED-MD file: `{meta['data']['file']}` (sha256 `{meta['data']['sha256'][:12]}...`)",
         f"- Policy rate: {meta['data']['policy']} in levels, 25 bp impact shock, "
         f"{meta['runs']['main']['n_boot']} bootstrap draws, 90% percentile bands", "",
         "## Transformation sets", ""]
    for variant, t in meta["transforms"].items():
        if not t["changed"]:
            L.append(f"- `{variant}`: published FRED-MD tcodes")
            continue
        L.append(f"- `{variant}`: " + "; ".join(r["reason"] for r in t["rules"]))
        L.append("  - changed: " + ", ".join(f"{k} ({a} to {b})" for k, (a, b) in t["changed"].items()))
    L.append("")
    for w, info in meta["panels"].items():
        L += [f"## Panel: {w} ({info['sample'][0]} to {info['sample'][1]})", "",
              f"- T = {info['T']}, N = {info['N']} ({info['n_slow']} slow, {info['N'] - info['n_slow']} fast)",
              f"- Dropped from the factor panel (more than 5% missing): {', '.join(info['dropped']) or 'none'}",
              f"- Cells filled by EM (gaps plus outliers): {info['n_filled']}, of which outliers: {info['n_outliers']}",
              f"- Bai-Ng selection (kmax {info['bai_ng_kmax']}): " + ", ".join(f"{k} = {v}" for k, v in info["bai_ng"].items()),
              f"- Variance share of first 8 PCs: {info['pc_shares']}", ""]
    L += ["## Runs", "",
          "policy shock share: share of the funds rate's VAR innovation variance left for the policy shock. "
          "R2(dFFR | F): how much of the month's funds-rate change the rotated factors explain.", "",
          "| run | transforms | sample | K | lags | lag rule | policy shock share | R2(dFFR given F) | max root | draws with root >= 1 |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for r, m in meta["runs"].items():
        L.append(f"| {r} | {m.get('transforms', '-')} | {m['sample'][0][:7]} to {m['sample'][1][:7]} | {m.get('K', '-')} | "
                 f"{m['p']} | {m.get('p_rule', 'fixed')} | {m.get('policy_shock_share', '-')} | "
                 f"{m.get('r2_dY_on_factors', '-')} | {m.get('point_max_root', '-')} | {m.get('share_draws_root_ge_1', '-')} |")
    L += ["", "## CPI response (price puzzle check)", "",
          "Percent, cumulated to the log level. 'band above zero' counts months in 0-24 where the 90% band is entirely positive.", "",
          markdown_table(price_puzzle_stats(irfs)), ""]
    path.write_text("\n".join(L) + "\n")


def main() -> None:
    warnings.simplefilter("ignore", RuntimeWarning)
    cfg = yaml.safe_load(CONFIG.read_text())
    data, tcodes = fred_md.load_current()
    appendix = fred_md.match_appendix(data.columns, fred_md.load_appendix())
    cur = fred_md.latest_current_path()
    RESULTS.mkdir(parents=True, exist_ok=True)
    FIGURES.mkdir(parents=True, exist_ok=True)

    meta = {
        "data": {
            "file": cur.relative_to(REPO).as_posix(),
            "sha256": hashlib.sha256(cur.read_bytes()).hexdigest(),
            "policy": cfg["policy"]["series"],
        },
        "panels": {},
        "runs": {},
    }
    panels, kbn = {}, {}
    meta["transforms"] = {}
    for variant, rules in cfg["transforms"].items():
        tc, changed = apply_transform_variant(tcodes, appendix, rules)
        meta["transforms"][variant] = {"rules": rules, "changed": {k: list(v) for k, v in changed.items()}}
        for w in cfg["samples"]:
            if variant != "fred_md" and w != "bbe":
                continue
            key = w if variant == "fred_md" else f"{w}/{variant}"
            P = build_us_panel(data, tc, appendix, cfg, w)
            Z, *_ = standardize(P.X.to_numpy())
            bn = bai_ng(Z, cfg["factors"]["bai_ng_kmax"])
            panels[key], kbn[key] = P, bn.selected[cfg["factors"]["criterion"]]
            meta["panels"][key] = _panel_meta(P, Z, bn, cfg)

    specs = [("main", "bbe", kbn["bbe"], None)]
    specs += [(f"K{k}", "bbe", k, None) for k in cfg["factors"]["sensitivity"]]
    specs += [("paper", "bbe", 3, cfg["var"]["paper_lags"]), ("pre_zlb", "pre_zlb", kbn["pre_zlb"], None)]
    # Same K as the main run so only the transformations differ. Bai-Ng on the BBE-style panel is
    # reported in the summary but not used: rates in levels are near unit root and the criteria
    # assume stationary data.
    specs += [("bbe_tc", "bbe/bbe_style", kbn["bbe"], None),
              ("bbe_tc_paper", "bbe/bbe_style", 3, cfg["var"]["paper_lags"])]

    frames = []
    for name, w, K, p in specs:
        variant = w.split("/")[1] if "/" in w else "fred_md"
        df, m = run_favar(name, panels[w], cfg, K, p, cfg["irf_variables"], variant)
        print(f"{name:13s} K={K} p={m['p']} root={m['point_max_root']} explosive draws={m['share_draws_root_ge_1']} "
              f"shock share={m['policy_shock_share']} R2(dFFR|F)={m['r2_dY_on_factors']}")
        frames.append(df)
        meta["runs"][name] = m
    df, m = run_var3("bbe", data, cfg)
    frames.append(df)
    meta["runs"]["var3"] = m
    irfs = pd.concat(frames, ignore_index=True)

    irfs.round(5).to_csv(RESULTS / "us_bbe_irfs.csv", index=False)
    (RESULTS / "us_bbe_meta.json").write_text(json.dumps(meta, indent=2, default=str) + "\n")
    write_summary(meta, irfs, REPO / "reports" / "us_bbe_run_summary.md")

    from src.models import plots_us_bbe

    plots_us_bbe.make_all(irfs, meta, cfg, FIGURES)
    print("done")


def _panel_meta(P, Z, bn, cfg) -> dict:
    return {
        "sample": [str(P.X.index[0].date()), str(P.X.index[-1].date())],
        "T": len(P.X), "N": P.X.shape[1], "n_slow": int(P.slow.sum()),
        "dropped": P.dropped.index.tolist(), "n_filled": P.n_filled, "n_outliers": len(P.outliers),
        "outliers_by_series": P.outliers["series"].value_counts().to_dict(),
        "bai_ng_kmax": cfg["factors"]["bai_ng_kmax"], "bai_ng": bn.selected,
        "bai_ng_table": bn.ic.round(5).to_dict(orient="list"),
        "pc_shares": [round(float(s), 3) for s in pca(Z, 8).share_explained()[:8]],
        "slow_series": P.slow[P.slow].index.tolist(),
        "fast_series": P.slow[~P.slow].index.tolist(),
    }


if __name__ == "__main__":
    main()
