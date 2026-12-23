"""Phase 1: estimate the BBE two-step FAVAR on US FRED-MD data and write results.

The runs are defined in config/us_bbe.yaml under `runs`. Every run uses a
25 bp funds rate shock, 500 bootstrap draws and 90% percentile bands. A
three-variable VAR (IP growth, CPI inflation, funds rate) is added as the
price puzzle benchmark, and a grid of point estimates over K, lag length and
transformation set shows what drives the CPI response.

Outputs: reports/results/us_bbe_irfs.csv, reports/results/us_bbe_meta.json,
reports/results/us_bbe_grid.csv, reports/us_bbe_run_summary.md and figures in
reports/figures/.

Usage: python -m src.models.run_us_bbe
"""

from __future__ import annotations

import argparse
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
from src.report import estimated

REPO = Path(__file__).resolve().parents[2]
CONFIG = REPO / "config" / "us_bbe.yaml"
BBE_REFERENCE = REPO / "config" / "bbe_reference.yaml"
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
    frames = [
        pd.DataFrame({
            "run": run, "series": name, "label": labels[j], "units": units[j],
            "horizon": np.arange(H), "point": point[:, j],
            "lower": lo[:, j], "median": med[:, j], "upper": hi[:, j],
        })
        for j, name in enumerate(names)
    ]
    return pd.concat(frames, ignore_index=True)


def apply_transform_variant(tcodes: pd.Series, appendix: pd.DataFrame, rules: list[dict],
                            series_map: dict | None = None) -> tuple[pd.Series, dict]:
    """Change tcodes according to config rules. Returns (new tcodes, {series: (old, new)}).

    A rule with `codes_from: series_map` sets every series in `series_map` (FRED-MD
    name -> {"tcode": BBE code, ...}) to that code. Any other rule applies to series
    whose current tcode is `from_tcode` and, if given, whose FRED-MD group is `group`
    and whose name is in `series`.
    """
    out = tcodes.copy()
    changed = {}
    for rule in rules or []:
        if rule.get("codes_from") == "series_map":
            if series_map is None:
                raise ValueError("Rule needs the BBE series map")
            for c, entry in series_map.items():
                if c in out.index and int(out[c]) != int(entry["tcode"]):
                    changed[c] = (int(tcodes[c]), int(entry["tcode"]))
                    out[c] = int(entry["tcode"])
            continue
        names = set(rule.get("series", []))
        for c in out.index:
            if int(tcodes[c]) != rule["from_tcode"]:
                continue
            if "group" in rule and appendix.loc[c, "group"] != rule["group"]:
                continue
            if names and c not in names:
                continue
            changed[c] = (int(tcodes[c]), rule["to_tcode"])
            out[c] = rule["to_tcode"]
    return out, changed


def _seed(cfg: dict, name: str) -> int:
    return cfg["irf"]["seed"] + int(hashlib.sha256(name.encode()).hexdigest()[:6], 16)


def run_favar(name: str, panel, cfg: dict, K: int, p: int | None, transforms: str, n_boot: int | None = None,
              first_step: str = "K", growth: tuple = ()):
    """One FAVAR run. `growth`: series whose uncumulated response is also stored, as '<series>:growth'."""
    icfg, vcfg = cfg["irf"], cfg["var"]
    targets_cfg = cfg["irf_variables"]
    policy = cfg["policy"]["series"]
    tvars = [v for v in targets_cfg if v["series"] != policy]
    names = [v["series"] for v in tvars]
    Z, *_ = standardize(panel.X.to_numpy())
    seed = _seed(cfg, name)
    res = favar_irf(
        Z, panel.slow.to_numpy(), panel.policy.to_numpy(), panel.transformed[names],
        K=K, p=p, max_lags=vcfg["max_lags"], horizon=icfg["horizon"], impact=icfg["impact"],
        n_boot=icfg["n_boot"] if n_boot is None else n_boot, seed=seed, first_step=first_step,
    )
    tcodes = [int(panel.tcodes[n]) for n in names]
    point = np.column_stack([res.policy_point, level_responses(res.point, tcodes)])
    draws = np.concatenate([res.policy_draws[..., None], level_responses(res.draws, tcodes)], axis=-1)
    all_vars = [next(v for v in targets_cfg if v["series"] == policy)] + tvars
    units = [v.get("units", "%" if (v["series"] != policy and int(panel.tcodes[v["series"]]) in LOG_TCODES) else "pp")
             for v in all_vars]
    # Uncumulated responses (percent per month for log series) for the BBE-layout comparison.
    g_idx = [names.index(g) for g in growth if g in names]
    if g_idx:
        g_codes = [4 if int(panel.tcodes[names[i]]) in LOG_TCODES else 1 for i in g_idx]
        point = np.column_stack([point, level_responses(res.point[:, g_idx], g_codes)])
        draws = np.concatenate([draws, level_responses(res.draws[..., g_idx], g_codes)], axis=-1)
        lab = {v["series"]: v["label"] for v in targets_cfg}
        all_vars = all_vars + [{"series": f"{names[i]}:growth", "label": f"{lab[names[i]]}, monthly growth"} for i in g_idx]
        units = units + ["% per month" if c == 4 else "pp per month" for c in g_codes]
    meta = {
        "K": K,
        "first_step": first_step,
        "dropped_share": round(res.info["dropped_share"], 4),
        "p": res.p,
        "p_rule": "fixed" if p is not None else f"BIC, cap {vcfg['max_lags']}",
        "bic": None if res.bic is None else [round(float(b), 4) for b in res.bic],
        "T": res.info["T"], "N": res.info["N"], "n_slow": res.info["n_slow"],
        "sample": [str(panel.X.index[0].date()), str(panel.X.index[-1].date())],
        "transforms": transforms,
        "point_max_root": round(res.point_max_root, 4),
        "share_draws_root_ge_1": round(float((res.max_roots >= 1).mean()), 4) if len(res.max_roots) else None,
        "policy_shock_share": round(res.info["policy_shock_share"], 3),
        "r2_dY_on_factors": round(res.info["r2_dY_on_factors"], 3),
        "n_boot": int(res.draws.shape[0]),
        "seed": seed,
        "r2": {policy: 1.0} | {n: round(float(r), 4) for n, r in zip(names, res.target_r2)},
        "nobs": {policy: int(res.info["T"])} | {n: int(k) for n, k in zip(names, res.target_nobs)},
    }
    if res.draws.shape[0] == 0:
        return point, meta
    df = summarise(name, [v["series"] for v in all_vars], [v["label"] for v in all_vars], units,
                   point, draws, icfg["band"])
    return df, meta


def run_var3(window: str, data: pd.DataFrame, cfg: dict):
    icfg = cfg["irf"]
    start, end = cfg["samples"][window]["start"], cfg["samples"][window]["end"]
    ip = transform_series(data["INDPRO"], 5).loc[start:end]
    cpi = transform_series(data["CPIAUCSL"], 5).loc[start:end]  # inflation
    ffr = data["FEDFUNDS"].loc[start:end]
    S = np.column_stack([ip, cpi, ffr])
    seed = _seed(cfg, "var3")
    point, draws, p = var_irf(S, p=cfg["var"]["var3_lags"], horizon=icfg["horizon"],
                              impact=icfg["impact"], n_boot=icfg["n_boot"], seed=seed)
    point = np.column_stack([point[:, 2], level_responses(point[:, :2], [5, 5])])
    draws = np.concatenate([draws[..., 2:3], level_responses(draws[..., :2], [5, 5])], axis=-1)
    df = summarise("var3", ["FEDFUNDS", "INDPRO", "CPIAUCSL"],
                   ["Federal funds rate", "Industrial production", "CPI"], ["pp", "%", "%"],
                   point, draws, icfg["band"])
    return df, {"p": p, "variables": ["dlog INDPRO", "dlog CPIAUCSL", "FEDFUNDS"], "seed": seed,
                "sample": [start, end], "n_boot": icfg["n_boot"], "role": "benchmark"}


def diagnostic_grid(panels: dict, cfg: dict) -> pd.DataFrame:
    """Point estimates (no bootstrap) over transformation set x K x lag rule on the BBE sample."""
    names = [v["series"] for v in cfg["irf_variables"]]
    i_cpi, i_ip = names.index("CPIAUCSL"), names.index("INDPRO")
    rows = []
    for transforms in cfg["transforms"]:
        panel = panels[("bbe", transforms)]
        for K in cfg["diagnostic_grid"]["K"]:
            for lag in cfg["diagnostic_grid"]["lags"]:
                p = None if lag == "bic" else int(lag)
                point, m = run_favar(f"grid-{transforms}-{K}-{lag}", panel, cfg, K, p, transforms, n_boot=0,
                                     first_step=cfg["diagnostic_grid"]["first_step"])
                cpi, ip = point[:, i_cpi], point[:, i_ip]
                rows.append({
                    "transforms": transforms, "K": K, "lag_rule": lag, "p": m["p"],
                    "cpi_max_0_24": round(float(cpi[:25].max()), 3),
                    "cpi_h24": round(float(cpi[24]), 3), "cpi_h48": round(float(cpi[48]), 3),
                    "ip_min": round(float(ip.min()), 3),
                    "policy_shock_share": m["policy_shock_share"], "r2_dY_on_factors": m["r2_dY_on_factors"],
                })
    return pd.DataFrame(rows)


def price_puzzle_stats(irfs: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for run, g in irfs[irfs["series"] == "CPIAUCSL"].groupby("run", sort=False):
        g = g.set_index("horizon")
        first24 = g.loc[0:24]
        neg = g.index[g["point"] < 0].tolist()
        sig_neg = g.index[g["upper"] < 0].tolist()
        rows.append({
            "run": run,
            "max_point_0_24": round(float(first24["point"].max()), 3),
            "at_horizon": int(first24["point"].idxmax()),
            "months_band_above_zero_0_24": int((first24["lower"] > 0).sum()),
            "first_negative_point": int(neg[0]) if neg else "none",
            "first_band_below_zero": int(sig_neg[0]) if sig_neg else "none",
            "point_h48": round(float(g.loc[48, "point"]), 3),
        })
    return pd.DataFrame(rows)


def markdown_table(df: pd.DataFrame) -> str:
    rows = ["| " + " | ".join(map(str, df.columns)) + " |", "|" + "---|" * len(df.columns)]
    rows += ["| " + " | ".join("" if pd.isna(v) else str(v) for v in r) + " |" for r in df.itertuples(index=False)]
    return "\n".join(rows)


def check_plotted_in_panel(panel, cfg: dict) -> dict:
    """Every plotted variable must be in the factor panel unless the config says why not."""
    policy = cfg["policy"]["series"]
    out = {}
    for v in cfg["irf_variables"]:
        name = v["series"]
        if name == policy or name in panel.X.columns:
            continue
        if not v.get("out_of_panel"):
            raise ValueError(f"{name} is plotted but not in the factor panel, and the config gives no reason")
        out[name] = v["out_of_panel"]
    return out


def sd_unit_factors(data: pd.DataFrame, cfg: dict, ref: dict, window: str) -> dict:
    """Multipliers that turn our level responses into BBE's standard deviation units.

    BBE (footnote 12) report responses in standard deviation units. We divide the
    level response, in natural units (log points for log series), by the standard
    deviation over the sample of the series transformed with the code BBE use for it
    (or for the closest series in their panel).
    """
    start, end = cfg["samples"][window]["start"], cfg["samples"][window]["end"]
    out = {}
    for name, r in ref["variables"].items():
        sd = float(transform_series(data[name], r["sd_tcode"]).loc[start:end].std())
        pct = r["sd_tcode"] in LOG_TCODES  # our responses for log series are in percent
        out[name] = (0.01 if pct else 1.0) / sd
    return out


def r2_table(meta: dict, cfg: dict, ref: dict) -> pd.DataFrame:
    rows = []
    labels = {v["series"]: v["label"] for v in cfg["irf_variables"]}
    for run in ("main", "step_KM", "K5", "hybrid", "fred_md"):
        m = meta["runs"][run]
        for name in labels:
            rv = ref["variables"][name]
            rows.append({
                "run": run, "series": name, "label": labels[name],
                "r2": m["r2"][name], "months": m["nobs"][name],
                "in_factor_panel": name not in meta["out_of_panel"],
                "bbe_label": rv["bbe_label"], "bbe_r2": rv["bbe_r2"],
                "same_transformation_as_bbe": rv["same_transformation"] if m["transforms"] == "bbe_appendix" else None,
                "low_r2": m["r2"][name] < cfg["irf"]["low_r2"],
            })
    return pd.DataFrame(rows)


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


def write_summary(meta: dict, irfs: pd.DataFrame, grid: pd.DataFrame, r2: pd.DataFrame, path: Path,
                  grid_step: str = "K") -> None:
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
        L.append(f"- `{variant}`:")
        if any(r.get("codes_from") for r in t["rules"]):
            L.append("  - BBE's Appendix B codes (config/bbe_reference.yaml, series_map); changed from FRED-MD: "
                     + ", ".join(f"{k} ({a} to {b})" for k, (a, b) in t["changed"].items()))
            continue
        for r in t["rules"]:
            hit = [k for k, (a, b) in t["changed"].items() if a == r["from_tcode"] and b == r["to_tcode"]
                   and (not r.get("series") or k in r["series"])
                   and ("group" not in r or k in t["by_group"].get(str(r["group"]), []))]
            L.append(f"  - {r['reason']}: {', '.join(hit)} (tcode {r['from_tcode']} to {r['to_tcode']})")
    L.append("")
    for key, info in meta["panels"].items():
        L += [f"## Panel: {key} ({info['sample'][0]} to {info['sample'][1]})", "",
              f"- T = {info['T']}, N = {info['N']} ({info['n_slow']} slow, {info['N'] - info['n_slow']} fast)",
              f"- Dropped from the factor panel (more than 5% missing): {', '.join(info['dropped']) or 'none'}",
              f"- Cells filled by EM (gaps plus outliers): {info['n_filled']}, of which outliers: {info['n_outliers']}",
              f"- Bai-Ng selection (kmax {info['bai_ng_kmax']}, reported only): "
              + ", ".join(f"{k} = {v}" for k, v in info["bai_ng"].items()),
              f"- Variance share of first 8 PCs: {info['pc_shares']}", ""]
    L += ["## Runs", "",
          "policy shock share: share of the funds rate's VAR innovation variance left for the policy shock. "
          "R2(dFFR given F): how much of the month's funds-rate change the rotated factors explain.", "",
          "| run | role | transforms | first step | sample | K | lags | variance dropped in step 3b | policy shock share | R2(dFFR given F) | max root | draws with root >= 1 |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r, m in meta["runs"].items():
        lags = f"{m['p']} ({m.get('p_rule', 'fixed')})"
        L.append(f"| {r} | {m.get('role', '-')} | {m.get('transforms', '-')} | {m.get('first_step', '-')} | "
                 f"{m['sample'][0][:7]} to {m['sample'][1][:7]} | {m.get('K', '-')} | {lags} | {m.get('dropped_share', '-')} | "
                 f"{m.get('policy_shock_share', '-')} | {m.get('r2_dY_on_factors', '-')} | "
                 f"{m.get('point_max_root', '-')} | {m.get('share_draws_root_ge_1', '-')} |")
    L += ["", "## CPI response (price puzzle check)", "",
          "Percent, cumulated to the log level. 'band above zero' counts months in 0-24 where the 90% band is entirely positive.", "",
          markdown_table(price_puzzle_stats(irfs)), "",
          "## R2 on the factors and the funds rate (plotted variables)", "",
          f"Share of each transformed series' variance explained by [1, factors, funds rate], over the months it is "
          f"observed. Marked low below {meta['low_r2']}. BBE's value is Table 1 of the working paper (two-step, K = 3).", "",
          markdown_table(r2[r2.run == "main"].drop(columns=["run"]).round(3)), "",
          "## Diagnostic grid (point estimates, BBE sample)", "",
          f"CPI and IP in percent. First step {grid_step}. Same panels as the runs above; only K, lags and transformations change.", "",
          markdown_table(grid), ""]
    path.write_text("\n".join(L) + "\n")


def check_series(columns, last: Path = RESULTS / "us_bbe_meta.json") -> None:
    """Stop if the FRED-MD file has lost, or renamed, a series that the last run had. The panel would shrink without a word."""
    if not last.exists():
        return
    had = {s for p in json.loads(last.read_text())["panels"].values() for k in ("slow_series", "fast_series", "dropped") for s in p[k]}
    gone = sorted(had - set(columns))
    if gone:
        raise ValueError(f"series that the last run had are not in the FRED-MD file (dropped or renamed at the source): {', '.join(gone)}. "
                         "To go on without them, run src.models.run_us_bbe with --vintage and the month of the file; the series it uses are the ones asked for from then on.")


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    fred_md.add_vintage_option(ap)
    vintage = ap.parse_args(argv).vintage
    warnings.simplefilter("ignore", RuntimeWarning)
    cfg = yaml.safe_load(CONFIG.read_text())
    ref = yaml.safe_load(BBE_REFERENCE.read_text())
    data, tcodes = fred_md.load_current(vintage=vintage)
    if vintage is None:
        check_series(data.columns)
    appendix = fred_md.match_appendix(data.columns, fred_md.load_appendix())
    cur = fred_md.list_vintages()[vintage][0] if vintage else fred_md.latest_current_path()
    RESULTS.mkdir(parents=True, exist_ok=True)
    FIGURES.mkdir(parents=True, exist_ok=True)

    meta = {
        "data": {"file": cur.relative_to(REPO).as_posix(),
                 "sha256": hashlib.sha256(cur.read_bytes()).hexdigest(),
                 "policy": cfg["policy"]["series"]},
        "transforms": {}, "panels": {}, "runs": {},
    }
    tcode_sets = {}
    for variant, rules in cfg["transforms"].items():
        tc, changed = apply_transform_variant(tcodes, appendix, rules, ref["series_map"])
        tcode_sets[variant] = tc
        by_group = {}
        for k in changed:
            by_group.setdefault(str(int(appendix.loc[k, "group"])), []).append(k)
        meta["transforms"][variant] = {"rules": rules, "changed": {k: list(v) for k, v in changed.items()},
                                       "by_group": by_group}

    needed = {(r["sample"], r["transforms"]) for r in cfg["runs"].values()}
    needed |= {("bbe", t) for t in cfg["transforms"]}  # the grid uses every set on the BBE sample
    panels, kbn = {}, {}
    for window, variant in sorted(needed):
        P = build_us_panel(data, tcode_sets[variant], appendix, cfg, window)
        Z, *_ = standardize(P.X.to_numpy())
        bn = bai_ng(Z, cfg["factors"]["bai_ng_kmax"])
        panels[(window, variant)] = P
        kbn[(window, variant)] = bn.selected[cfg["factors"]["criterion"]]
        meta["panels"][f"{window}/{variant}"] = _panel_meta(P, Z, bn, cfg)

    meta["out_of_panel"] = check_plotted_in_panel(panels[("bbe", "bbe_appendix")], cfg)
    growth = tuple(k for k, v in ref["variables"].items() if v.get("bbe_layout") == "growth")
    meta["sd_units"] = sd_unit_factors(data, cfg, ref, "bbe")
    meta["low_r2"] = cfg["irf"]["low_r2"]

    frames = []
    for name, spec in cfg["runs"].items():
        key = (spec["sample"], spec["transforms"])
        K = kbn[key] if spec["K"] == "bai_ng" else int(spec["K"])
        p = None if spec["lags"] == "bic" else int(spec["lags"])
        df, m = run_favar(name, panels[key], cfg, K, p, spec["transforms"], first_step=spec["first_step"],
                          growth=growth)
        m["role"] = spec["role"]
        if "note" in spec:
            m["note"] = spec["note"]
        print(f"{name:14s} {spec['transforms']:12s} {spec['first_step']:8s} K={K} p={m['p']} "
              f"dropped={m['dropped_share']} shock share={m['policy_shock_share']} "
              f"R2(dFFR|F)={m['r2_dY_on_factors']} explosive draws={m['share_draws_root_ge_1']}")
        frames.append(df)
        meta["runs"][name] = m
    df, m = run_var3("bbe", data, cfg)
    frames.append(df)
    meta["runs"]["var3"] = m
    irfs = pd.concat(frames, ignore_index=True)

    grid = diagnostic_grid(panels, cfg)
    print(grid.to_string(index=False))

    irfs.round(5).to_csv(RESULTS / "us_bbe_irfs.csv", index=False)
    grid.to_csv(RESULTS / "us_bbe_grid.csv", index=False)
    r2 = r2_table(meta, cfg, ref)
    r2.to_csv(RESULTS / "us_bbe_r2.csv", index=False)
    (RESULTS / "us_bbe_meta.json").write_text(json.dumps(meta, indent=2, default=str) + "\n")
    estimated.note("us_replication")
    write_summary(meta, irfs, grid, r2, REPO / "reports" / "us_bbe_run_summary.md", cfg["diagnostic_grid"]["first_step"])

    from src.models import plots_us_bbe

    plots_us_bbe.make_all(irfs, meta, cfg, ref, FIGURES)
    print("done")


if __name__ == "__main__":
    main()
