"""Swedish open-economy FAVAR: main run and robustness runs (Phase 3).

    python -m src.models.run_sweden_favar [--quick]

Reads data/processed/sweden_levels.csv and euro_area_levels.csv (run the fetchers first), the
series configs and config/sweden_favar.yaml. Writes reports/results/sweden_favar_*.csv|json and
reports/figures/sweden_favar_*.png. --quick uses 20 bootstrap draws (for development only).
"""

from __future__ import annotations

import argparse
import copy
import json
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import yaml  # noqa: E402

from src.models.factors import bai_ng  # noqa: E402
from src.models.open_favar import open_favar_irf, standardize_cols  # noqa: E402
from src.models.plots_us_bbe import AQUA, BAND, BLUE, INK, INK2, MAGENTA, ORANGE, PAPER, YELLOW  # noqa: E402
from src.panel.sweden_panel import build_sweden_panel  # noqa: E402
from src.report import estimated  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
RESULTS = REPO / "reports" / "results"
FIGURES = REPO / "reports" / "figures"
PROC = REPO / "data" / "processed"


def load_configs() -> tuple[dict, dict, dict]:
    return tuple(yaml.safe_load((REPO / "config" / f"{n}.yaml").read_text()) for n in ("series_sweden", "series_euro_area", "sweden_favar"))


def load_inputs():
    scfg, ecfg, fcfg = load_configs()
    lv = pd.read_csv(PROC / "sweden_levels.csv", index_col=0, parse_dates=True)
    ea = pd.read_csv(PROC / "euro_area_levels.csv", index_col=0, parse_dates=True)
    return scfg, ecfg, fcfg, lv, ea


def foreign_rule(ea: pd.DataFrame, ecfg: dict, start: str, end: str) -> pd.DataFrame:
    fp = ecfg["foreign_policy"]
    full = pd.date_range(start, end, freq="MS")
    a, b = fp["window"]
    rows = []
    for c in fp["candidates"]:
        x = ea[c].dropna()
        ch = x.diff().reindex(pd.date_range(a, b, freq="MS"))
        cov = float(x.reindex(full).notna().mean())
        mov = float((ch.abs() > 1e-9).sum() / len(ch))
        rows.append({"candidate": c, "first_obs": x.index.min().strftime("%Y-%m"), "last_obs": x.index.max().strftime("%Y-%m"),
                     "coverage": round(cov, 4), f"moving share {a} to {b}": round(mov, 4),
                     "passes": bool(cov >= fp["min_coverage"] and mov >= fp["min_moving_share"])})
    out = pd.DataFrame(rows)
    passing = list(out.loc[out.passes, "candidate"])
    out["role"] = ["main" if c == (passing[0] if passing else None) else
                   ("robustness" if len(passing) > 1 and c == passing[1] else "") for c in out.candidate]
    return out


def tb12m() -> pd.Series:
    from src.fetch import riksbank
    return riksbank.fetch_series("SETB12MBENCH", start="1990-01-01")[1]


def prepare(spec: dict, scfg, ecfg, lv, ea, frule):
    """Panels, observables and targets for one specification."""
    indicator = spec.get("indicator", scfg["policy"]["indicator"])
    start = spec.get("start", scfg["sample"]["start"])
    end = spec.get("end", scfg["sample"]["end"])
    if spec.get("fill_factors"):      # sensitivity check: numbers of factors in the gap filling (Swedish, euro area panel) other than in the configs
        scfg, ecfg = ({**c, "panel": {**c["panel"], "em_factors": r}} for c, r in zip((scfg, ecfg), spec["fill_factors"]))
    s2 = copy.deepcopy(scfg)
    s2["sample"].update({"start": start, "end": end})
    ids = {s["id"] for s in scfg["series"]}
    s2.setdefault("policy", {})["exclude_from_panel"] = [indicator] if indicator in ids else []
    panel = build_sweden_panel(lv, s2)
    X = panel.X
    idx = X.index
    Zd = standardize_cols(X.to_numpy())
    speed = {s["id"]: s["speed"] for s in scfg["series"]}
    slow = np.array([speed[c] == "slow" for c in X.columns])
    yser = (lv[indicator] if indicator in lv else tb12m()).reindex(idx)
    if yser.isna().any():
        raise ValueError(f"{indicator} has gaps in {start} to {end}")
    Zf = Yf = None
    fname = None
    if not spec.get("no_foreign"):
        passing = list(frule.loc[frule.passes, "candidate"])
        fname = passing[1] if spec.get("foreign_alt") else passing[0]
        e2 = copy.deepcopy(ecfg)
        e2["sample"].update({"start": start, "end": end})
        e2["policy"] = {"exclude_from_panel": [fname]}
        epanel = build_sweden_panel(ea, e2)
        Zf = standardize_cols(epanel.X.reindex(idx).to_numpy())
        Yf = ea[fname].reindex(idx)
        if Yf.isna().any() or np.isnan(Zf).any():
            raise ValueError("foreign block has gaps")
        Yf = Yf.to_numpy()
    tcode = {s["id"]: s["tcode"] for s in scfg["series"]}
    tg_ids = [t["id"] for t in spec["targets"] if t["id"] != indicator]
    targets = panel.transformed.reindex(idx)[tg_ids]
    z = None
    if spec.get("instrument"):
        from src.fetch.riksbank_events import fetch_events, monthly_instrument
        z = monthly_instrument(fetch_events(), spec["instrument"]).reindex(idx).to_numpy()
    return dict(indicator=indicator, foreign=fname, start=start, end=end, X=X, Zd=Zd, slow=slow, Y=yser.to_numpy(),
                Zf=Zf, Yf=Yf, targets=targets, tcode=tcode, n_panel=X.shape[1], n_foreign_panel=0 if Zf is None else Zf.shape[1],
                instrument=z)


def to_levels(arr: np.ndarray, codes: list[int]) -> np.ndarray:
    """Cumulate log-difference responses (tcode 5) into percent level responses; leave tcode 1."""
    out = np.array(arr, dtype=float, copy=True)
    for j, c in enumerate(codes):
        if c == 5:      # log difference -> percent level
            out[..., j] = 100 * np.cumsum(out[..., j], axis=-1)
        elif c == 4:    # log level -> percent
            out[..., j] = 100 * out[..., j]
        elif c == 2:    # difference -> level
            out[..., j] = np.cumsum(out[..., j], axis=-1)
        elif c == 6:    # second log difference -> percent level
            out[..., j] = 100 * np.cumsum(np.cumsum(out[..., j], axis=-1), axis=-1)
        elif c == 3:
            out[..., j] = np.cumsum(np.cumsum(out[..., j], axis=-1), axis=-1)
        elif c != 1:
            raise ValueError(f"tcode {c} not handled")
    return out


def run_spec(name: str, spec: dict, inputs, frule, n_boot: int) -> tuple[pd.DataFrame, dict]:
    scfg, ecfg, fcfg, lv, ea = inputs
    d = prepare(spec, scfg, ecfg, lv, ea, frule)
    t0 = time.time()
    out = open_favar_irf(d["Zd"], d["slow"], d["Y"], d["Zf"], d["Yf"], d["targets"], K=spec["K"],
                         Kf=0 if d["Zf"] is None else spec["Kf"], p=spec.get("p"), max_lags=spec.get("max_lags", 6),
                         lag_criterion="aic", horizon=spec["horizon"], impact=spec["impact"], n_boot=n_boot,
                         seed=spec["seed"], yd_names=[d["indicator"]], yf_names=[d["foreign"]] if d["foreign"] else None,
                         instrument=d["instrument"], restricted_bootstrap=spec.get("restricted_bootstrap", False))
    codes = [d["tcode"][c] for c in out.names]
    pt = to_levels(out.point, codes)
    dr = to_levels(out.draws, codes)
    ind_pt = out.state_point[:, out.info["shock_index"]]
    ind_dr = out.state_draws[:, :, out.info["shock_index"]]
    qs = spec["bands"]
    rows = []
    for j, c in enumerate(out.names + [d["indicator"]]):
        p_ = pt[:, j] if j < len(codes) else ind_pt
        q = np.quantile(dr[:, :, j] if j < len(codes) else ind_dr, qs, axis=0)
        for h in range(len(p_)):
            rows.append({"spec": name, "series": c, "h": h, "point": p_[h], **{f"q{int(round(100 * a)):02d}": q[i, h] for i, a in enumerate(qs)}})
    irf = pd.DataFrame(rows)
    bn_d = bai_ng(d["Zd"], kmax=8).selected
    bn_f = bai_ng(d["Zf"], kmax=8).selected if d["Zf"] is not None else {}
    meta = {"spec": name, "note": spec.get("note", "main specification"), "indicator": d["indicator"], "foreign_indicator": d["foreign"],
            "sample": [d["start"], d["end"]], "T": out.info["T"], "N_domestic": d["n_panel"], "N_foreign": d["n_foreign_panel"],
            "n_slow": out.info["n_slow"], "K": spec["K"], "Kf": out.info["Kf"], "p": out.p,
            "lag_criterion": None if out.lag_crit is None else [round(float(v), 4) for v in out.lag_crit],
            "n_boot": n_boot, "seed": spec["seed"], "policy_shock_share": round(out.info["policy_shock_share"], 4),
            "point_max_root": round(out.point_max_root, 4), "draws_max_root_above_1": float(np.mean(out.max_roots >= 1)),
            "foreign_response_max_abs": out.info["foreign_response_max_abs"], "bai_ng_domestic": bn_d, "bai_ng_foreign": bn_f,
            "target_r2": {c: round(float(r), 3) for c, r in zip(out.names, out.target_r2)}, "seconds": round(time.time() - t0, 1),
            "state_names": out.state_names, "identification": out.info.get("identification", "recursive"),
            **{k: round(out.info[k], 2) if isinstance(out.info[k], float) else out.info[k]
               for k in ("first_stage_F", "first_stage_F_robust", "instrument_months") if k in out.info}}
    if meta["identification"] != "recursive":
        meta["policy_shock_share"] = None   # a Cholesky share has no meaning under external-instrument identification
    return irf, meta


def selected_main_spec(fcfg: dict) -> dict:
    """The main specification chosen by the stability rule (reads sweden_favar_selection.json)."""
    sel = json.loads((RESULTS / "sweden_favar_selection.json").read_text())["selected"]
    c = next(x for x in fcfg["main_candidates"] if x["name"] == sel)
    return {**fcfg["main"], "targets": fcfg["targets"], **{k: v for k, v in c.items() if k not in ("name", "note")}}


def month_ranges(months) -> str:
    """Sorted month numbers as text: "0, 8 to 21"."""
    runs = []
    for h in months:
        if runs and h == runs[-1][1] + 1:
            runs[-1][1] = h
        else:
            runs.append([h, h])
    return ", ".join(str(a) if a == b else f"{a} to {b}" for a, b in runs)


def external_check(irf: pd.DataFrame) -> pd.DataFrame:
    """Signs and timing against the description of the target-factor shock in Riksbank WP 445."""
    m = irf[irf.spec == "main"]
    def s(c):
        return m[m.series == c].set_index("h")
    def excludes_zero(x, months):
        """Whether the 90% band lies entirely above or entirely below zero in at least one of the months, and in which."""
        b = x.loc[list(months)]
        sides = {"below": b.index[b.q95 < 0], "above": b.index[b.q05 > 0]}
        text = ", ".join(f"{side} zero at h={month_ranges(h)}" for side, h in sides.items() if len(h))
        return {"band_excludes_zero": bool(text), "where": text}
    rows = []
    for c, label in [("KIX", "KIX"), ("FX_EUR", "SEK per EUR")]:
        x = s(c)
        rows.append({"item": f"Krona on impact ({label})", "wp445": "appreciates at once (the index falls)",
                     "ours": f"{x.point[0]:+.3f}% at h=0; 90% band [{x.q05[0]:+.3f}, {x.q95[0]:+.3f}]",
                     "agrees": bool(x.point[0] < 0), **excludes_zero(x, [0])})
        rows.append({"item": f"Krona after 12 months ({label})", "wp445": "appreciation persists",
                     "ours": f"{x.point[12]:+.3f}% at h=12; 90% band [{x.q05[12]:+.3f}, {x.q95[12]:+.3f}]",
                     "agrees": bool(x.point[12] < 0), **excludes_zero(x, [12])})
    # trough window as each description says: more than two years for output, about two years (18 to 36 months) for CPIF
    for c, label, wp, lo, hi in [("GDP_IND", "GDP indicator", "close to zero at first, trough after more than two years", 25, 48),
                                 ("CPIF", "CPIF", "slow to react, falls until about two years after the shock", 18, 36)]:
        x = s(c)
        trough_h = int(x.point.idxmin())
        rows.append({"item": f"{label}: timing", "wp445": wp,
                     "ours": f"h=0: {x.point[0]:+.3f}%; trough {x.point.min():+.3f}% at h={trough_h}",
                     "agrees": bool(x.point.min() < 0 and lo <= trough_h <= hi), **excludes_zero(x, range(49))})
    x = s("LFS_UNEMP_RATE")
    rows.append({"item": "Unemployment rate", "wp445": "rises somewhat in the first months, elevated for about two years",
                 "ours": f"mean h=1 to 6: {x.point[1:7].mean():+.3f} pp; h=24: {x.point[24]:+.3f} pp; max {x.point.max():+.3f} pp at h={int(x.point.idxmax())}",
                 # rises in the first months (mean over h = 1..6 above zero) and is still up after two years
                 "agrees": bool(x.point[1:7].mean() > 0 and x.point[24] > 0), **excludes_zero(x, range(25))})
    return pd.DataFrame(rows)


# readable names for runs and indicators in figures and tables
RUN_LABELS = {"main": "main", "K5": "5 factors", "p4": "4 lags", "pAIC": "lags by AIC", "tb12m": "12-month T-bill",
              "start2005": "sample from 2005", "foreign_alt": "3-month Euribor (foreign)", "closed": "no foreign block",
              "first_main_gvb2y": "first run (2-year yield)", "cand_a_proxy": "proxy FAVAR (a)", "cand_b_policy_rate": "policy rate (b)",
              "cand_c_gvb2y_pre2015": "2-year yield to 2014-12 (c)", "cand_d_gvb2y_p4": "2-year yield, 4 lags (d)",
              "pre2015": "2001-02 to 2014-12", "post2015": "2015-01 to 2026-09"}
INDICATOR_LABELS = {"POLICY_RATE": "policy rate", "GVB_2Y": "2-year government bond yield", "TB_12M": "12-month T-bill"}


def grid_figure(irf: pd.DataFrame, spec_name: str, targets: list[dict], indicator: str, meta: dict, path: Path) -> None:
    items = [{"id": indicator, "label": f"Indicator: {INDICATOR_LABELS.get(indicator, indicator)}", "unit": "pp"}] + [t for t in targets if t["id"] != indicator]
    n = len(items)
    ncols = 5
    nrows = int(np.ceil(n / ncols))
    fig, axes = plt.subplots(nrows, ncols, figsize=(13, 2.15 * nrows + 0.9), squeeze=False)
    for ax, t in zip(axes.flat, items):
        x = irf[(irf.spec == spec_name) & (irf.series == t["id"])].set_index("h")
        ax.fill_between(x.index, x.q05, x.q95, color=BAND, alpha=0.55, linewidth=0)
        ax.fill_between(x.index, x.q16, x.q84, color=BAND, alpha=0.95, linewidth=0)
        ax.plot(x.index, x.point, color=BLUE, lw=1.6)
        ax.axhline(0, color=INK2, lw=0.7)
        ax.set_title(f"{t['label']}, {t['unit']}", loc="left", fontsize=11)
        ax.set_xticks([0, 12, 24, 36, 48])
    for ax in list(axes.flat)[n:]:
        ax.set_visible(False)
    fig.suptitle(f"Sweden: responses to a 25 bp policy shock ({spec_name}), months on the x-axis", x=0.01, ha="left",
                 fontweight="bold", color=INK, fontsize=13)
    fig.text(0.01, 0.005, f"Indicator: {INDICATOR_LABELS.get(meta['indicator'], meta['indicator'])}; foreign block: 12-month Euribor"
             f" and {meta['Kf']} euro area factors; K = {meta['K']}, {meta['p']} lags, {meta['sample'][0]} to {meta['sample'][1]}.\n"
             f"Bands: 68% and 90%, {meta['n_boot']} bootstrap draws with the factors re-estimated. Per cent: cumulated log responses times 100.",
             fontsize=10, color=INK2)
    fig.tight_layout(rect=(0, 0.035, 1, 0.97))
    fig.savefig(path, dpi=150)
    plt.close(fig)


def robustness_figure(irf: pd.DataFrame, group: list[str], labels: dict, path: Path, title: str, main_label: str = "main") -> None:
    show = [("GDP_IND", "GDP indicator, %"), ("IP_BD", "Industrial production, %"), ("LFS_UNEMP_RATE", "Unemployment rate, pp"),
            ("CPIF", "CPIF, %"), ("KIX", "KIX (up = weaker krona), %"), ("HOUSE_PRICE", "House prices, %")]
    colors = [ORANGE, AQUA, MAGENTA, YELLOW]
    dashes = [(0, (5, 2)), (0, (1.5, 1.5)), (0, (6, 1.5, 1.5, 1.5)), (0, (3, 1))]
    fig, axes = plt.subplots(2, 3, figsize=(12, 6.8))
    off_scale = set()
    for ax, (c, lab) in zip(axes.flat, show):
        x = irf[(irf.spec == "main") & (irf.series == c)].set_index("h")
        ax.fill_between(x.index, x.q05, x.q95, color=BAND, alpha=0.7, linewidth=0)
        ax.plot(x.index, x.point, color=BLUE, lw=1.8, label=main_label)
        lo, hi = float(min(x.q05.min(), x.point.min())), float(max(x.q95.max(), x.point.max()))
        span = max(hi - lo, 1e-9)
        for i, g in enumerate(group):
            y = irf[(irf.spec == g) & (irf.series == c)].set_index("h")
            if len(y):
                ax.plot(y.index, y.point, color=colors[i % 4], lw=1.3, linestyle=dashes[i % 4], label=labels.get(g, g))
                if y.point.max() > hi + 2 * span or y.point.min() < lo - 2 * span:
                    off_scale.add(labels.get(g, g))
        if any(True for g in group):
            ymin = min([lo] + [float(irf[(irf.spec == g) & (irf.series == c)].point.min()) for g in group if labels.get(g, g) not in off_scale])
            ymax = max([hi] + [float(irf[(irf.spec == g) & (irf.series == c)].point.max()) for g in group if labels.get(g, g) not in off_scale])
            pad = 0.08 * (ymax - ymin)
            ax.set_ylim(ymin - pad, ymax + pad)
        ax.axhline(0, color=INK2, lw=0.7)
        ax.set_title(lab, loc="left")
        ax.set_xticks([0, 12, 24, 36, 48])
    h, l = axes.flat[0].get_legend_handles_labels()
    l = [x + (" (leaves the plotted range)" if x in off_scale else "") for x in l]
    fig.suptitle(title, x=0.01, y=0.995, ha="left", fontweight="bold", color=INK, fontsize=13)
    fig.legend(h, l, loc="upper left", bbox_to_anchor=(0.01, 0.955), ncol=len(l), fontsize=11)
    fig.text(0.01, 0.005, "Main point estimate with its 90% band; robustness runs as point estimates. Months on the x-axis."
             + (" The y-axis is set by the runs that stay in range." if off_scale else ""), fontsize=10, color=INK2)
    fig.tight_layout(rect=(0, 0.02, 1, 0.89))
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    a = ap.parse_args(argv)
    inputs = load_inputs()
    scfg, ecfg, fcfg, lv, ea = inputs
    RESULTS.mkdir(parents=True, exist_ok=True)
    FIGURES.mkdir(parents=True, exist_ok=True)
    frule = foreign_rule(ea, ecfg, scfg["sample"]["start"], scfg["sample"]["end"])
    frule.to_csv(RESULTS / "sweden_foreign_rule.csv", index=False)
    base = {**fcfg["main"], "targets": fcfg["targets"]}
    n_boot = 20 if a.quick else base["n_boot"]
    all_irf, metas = [], {}

    def run(name, spec):
        irf_, meta_ = run_spec(name, spec, inputs, frule, n_boot)
        all_irf.append(irf_)
        metas[name] = meta_
        print(f"{name}: {meta_['indicator']} {meta_['identification']} p={meta_['p']} max root={meta_['point_max_root']} "
              f"T={meta_['T']} N={meta_['N_domestic']}+{meta_['N_foreign']} {meta_['seconds']}s", flush=True)
        return irf_, meta_

    # 1. main result: the first candidate whose largest root is below the rule's bound (decisions log, 2026-12-19)
    bound = fcfg["stability_rule"]["max_root"]
    selection, chosen = [], None
    for c in fcfg["main_candidates"]:
        spec = {**base, **{k: v for k, v in c.items() if k != "name"}}
        irf_c, meta_c = run(c["name"], spec)
        ok = meta_c["point_max_root"] < bound
        selection.append({"candidate": c["name"], "note": c["note"], "indicator": meta_c["indicator"],
                          "largest_root": meta_c["point_max_root"], "passes": bool(ok),
                          **{k: meta_c[k] for k in ("first_stage_F", "first_stage_F_robust") if k in meta_c}})
        if ok:
            chosen = (c, spec)
            break
    if chosen is None:
        raise SystemExit("no candidate passes the stability rule")
    c, main_spec = chosen
    all_irf.append(irf_c.assign(spec="main"))
    metas["main"] = {**meta_c, "spec": "main", "selected_candidate": c["name"], "note": c["note"]}
    for sel in selection:
        sel["role"] = "main" if sel["candidate"] == c["name"] else "fails the rule; reported as robustness"
    (RESULTS / f"sweden_favar_selection{'_quick' if a.quick else ''}.json").write_text(json.dumps(
        {"rule": f"largest companion root of the point estimate below {bound}", "candidates": selection,
         "selected": c["name"], "not_run": [x["name"] for x in fcfg["main_candidates"][len(selection):]]}, indent=2) + "\n")

    # 2. the first main run, kept as a reported robustness result
    o = fcfg["original"]
    run(o["name"], {**base, **{k: v for k, v in o.items() if k != "name"}})
    # 3. robustness runs around the selected main specification
    for r in fcfg["robustness"]:
        spec = {**main_spec, **{k: v for k, v in r.items() if k != "name"}}
        if r.get("fixed_indicator"):
            spec.pop("instrument", None)
        run(r["name"], spec)
    irf = pd.concat(all_irf, ignore_index=True)
    suffix = "_quick" if a.quick else ""
    irf.round(6).to_csv(RESULTS / f"sweden_favar_irf{suffix}.csv", index=False)
    (RESULTS / f"sweden_favar_meta{suffix}.json").write_text(json.dumps(metas, indent=2) + "\n")
    if not a.quick:
        estimated.note("sweden_favar")
    if "main" in metas:
        ext = external_check(irf)
        ext.to_csv(RESULTS / f"sweden_favar_wp445_check{suffix}.csv", index=False)
        grid_figure(irf, "main", fcfg["targets"], metas["main"]["indicator"], metas["main"], FIGURES / f"sweden_favar_main{suffix}.png")
        labels = {k: RUN_LABELS.get(k, k) for k in metas}
        groups = [(["K5", "p4", "pAIC"], "Sweden, robustness: factors and lags"),
                  (["tb12m", "start2005"], "Sweden, robustness: indicator and sample"),
                  (["foreign_alt", "closed"], "Sweden, robustness: foreign block"),
                  ([x for x in ["first_main_gvb2y"] + [s_["candidate"] for s_ in selection] if x != c["name"]],
                   "Sweden: runs that fail the stability rule (largest root of 1 or more; responses not valid)")]
        for i, (g, title) in enumerate(groups, 1):
            if any(x in metas for x in g):
                robustness_figure(irf, [x for x in g if x in metas], labels, FIGURES / f"sweden_favar_robustness{i}{suffix}.png", title)


if __name__ == "__main__":
    main()
