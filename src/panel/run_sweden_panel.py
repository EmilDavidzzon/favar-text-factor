"""Phase 2: build the Swedish panel and write the material for the panel report.

Outputs:
  data/processed/sweden_panel_X.csv              complete transformed panel (gitignored)
  reports/results/sweden_panel_series.csv        one row per series: source, adjustment, tcode, coverage
  reports/results/sweden_policy_indicators.csv   statistics behind the policy indicator proposal
  reports/sweden_panel_summary.md                generated numbers (the judgment calls are in panel_report.md)
  reports/figures/sweden_panel_group*.png        every transformed series, by group
  reports/figures/sweden_policy_indicators.png   policy rate, T-bill and 2-year yield

Usage: python -m src.panel.run_sweden_panel   (fetches first if the levels file is missing)
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import yaml  # noqa: E402

from src.fetch import sweden as fetch  # noqa: E402
from src.models.plots_us_bbe import BAND, BASELINE, BLUE, INK, INK2, LOW_BG, ORANGE, AQUA, PAPER  # noqa: E402
from src.panel.sweden_panel import build_sweden_panel  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
RESULTS = REPO / "reports" / "results"
FIGURES = REPO / "reports" / "figures"
GROUPS = {1: "Output and income", 2: "Labour market", 3: "Housing", 4: "Consumption, orders and trade",
          5: "Money and credit", 6: "Interest and exchange rates", 7: "Prices", 8: "Stock market",
          9: "Business and consumer surveys"}
# Riksbank asset purchases, from "The Riksbank's asset purchases 2015-2022" (Riksbank Study 2022:2):
# government bond purchases began in February 2015, net purchases ran through 2017; the pandemic
# programme ran from March 2020 to the end of December 2021.
QE_PERIODS = [("2015-02-01", "2017-12-31", "QE 2015-2017"), ("2020-03-01", "2021-12-31", "QE 2020-2021")]


def policy_statistics(levels: pd.DataFrame) -> pd.DataFrame:
    d = levels[["POLICY_RATE", "TB_3M", "GVB_2Y"]].loc["2001-01":]
    d = d[d.index < levels["POLICY_RATE"].dropna().index.max() + pd.offsets.MonthBegin(1)]
    dd = d.diff()
    regimes = {"2001-02 to 2008-08": ("2001-02", "2008-08"), "2008-09 to 2014-12": ("2008-09", "2014-12"),
               "2015-01 to 2019-12": ("2015-01", "2019-12"), "2020-01 to 2021-12": ("2020-01", "2021-12"),
               "2022-01 onwards": ("2022-01", None)}
    rows = []
    for name, (a, b) in regimes.items():
        x = dd.loc[a:b]
        lv = d.loc[a:b]
        rows.append({"period": name, "months": len(x),
                     "months the policy rate's monthly average moved": int((x.POLICY_RATE.abs() > 0.02).sum()),
                     "sd monthly change, policy rate": round(x.POLICY_RATE.std(), 3),
                     "sd monthly change, 3m T-bill": round(x.TB_3M.std(), 3),
                     "sd monthly change, 2y government bond": round(x.GVB_2Y.std(), 3),
                     "corr of changes, policy rate and 3m T-bill": round(x.POLICY_RATE.corr(x.TB_3M), 2),
                     "corr of changes, policy rate and 2y bond": round(x.POLICY_RATE.corr(x.GVB_2Y), 2),
                     "mean 2y bond minus policy rate": round((lv.GVB_2Y - lv.POLICY_RATE).mean(), 2)})
    return pd.DataFrame(rows)


def group_figure(panel, cfg, group: int, path: Path) -> None:
    ids = [s["id"] for s in cfg["series"] if s["group"] == group]
    if not ids:
        return
    ncols = 4
    nrows = int(np.ceil(len(ids) / ncols))
    fig, axes = plt.subplots(nrows, ncols, figsize=(13, 1.9 * nrows + 1.0), squeeze=False)
    start, end = cfg["sample"]["start"], cfg["sample"]["end"]
    out = panel.outliers
    for ax, sid in zip(axes.ravel(), ids):
        m = panel.meta.loc[sid]
        y = panel.transformed[sid]
        raw = y.copy()
        ol = out[out.series == sid]
        ax.set_facecolor(PAPER if m.in_panel else LOW_BG)
        ax.plot(y.index, y.to_numpy(), color=BLUE if m.in_panel else INK2, linewidth=1.0)
        if len(ol):
            ax.scatter(pd.to_datetime(ol.date), ol.value, color=ORANGE, s=14, zorder=3)
        ax.axhline(0, color=BASELINE, linewidth=0.6)
        ax.set_xlim(pd.Timestamp(start), pd.Timestamp(end))
        sa = {"source": "SA by " + {"eurostat": "the EC"}.get(m.source, "SCB"), "none": "not adjusted"}.get(
            m.sa, "STL" if m.stl_applied else "no seasonality found")
        ax.set_title(f"{sid}", loc="left", fontsize=8.5, fontweight="bold", color=INK, pad=2)
        ax.annotate(f"tcode {m.tcode}, {sa}, {m.speed}", xy=(1, 1), xycoords="axes fraction", ha="right", va="bottom",
                    fontsize=6.5, color=INK2)
        if not m.in_panel:
            reason = panel.dropped.loc[sid, "reason"] if sid in panel.dropped.index else ""
            ax.annotate(f"dropped: {m.missing_share:.0%} missing" if "missing" in str(reason) else f"dropped: {reason}",
                        xy=(0.02, 0.04), xycoords="axes fraction", fontsize=7, color=INK, fontweight="bold")
        ax.tick_params(labelsize=6.5)
        ax.grid(True, color="#dde1dc", linewidth=0.5)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
        del raw
    for ax in axes.ravel()[len(ids):]:
        ax.axis("off")
    fig.suptitle(f"Swedish panel, group {group}: {GROUPS[group]} (transformed, {start} to {end})", x=0.01, ha="left",
                 fontsize=11, fontweight="bold", color=INK)
    fig.text(0.01, 0.005, "Darker panels: dropped from the factor panel. Orange dots: outliers (ten IQR from the median), "
             "replaced by EM in the panel.", fontsize=7, color=INK2)
    fig.tight_layout(rect=(0, 0.02, 1, 0.96))
    fig.savefig(path, dpi=130)
    plt.close(fig)


def policy_figure(levels: pd.DataFrame, path: Path) -> None:
    d = levels[["POLICY_RATE", "TB_3M", "GVB_2Y"]].loc["2001-01":].dropna(how="all")
    fig, ax = plt.subplots(figsize=(11, 4.2))
    for a, b, lab in QE_PERIODS:
        ax.axvspan(pd.Timestamp(a), pd.Timestamp(b), color=BAND, alpha=0.6, linewidth=0)
        ax.annotate(lab, xy=(pd.Timestamp(a), 1.0), xycoords=("data", "axes fraction"), va="top", fontsize=7.5, color=INK2)
    ax.axhline(0, color=BASELINE, linewidth=0.8)
    ax.plot(d.index, d.POLICY_RATE, color=BLUE, linewidth=2, label="policy rate")
    ax.plot(d.index, d.TB_3M, color=ORANGE, linewidth=1.4, linestyle="--", label="3-month T-bill")
    ax.plot(d.index, d.GVB_2Y, color=AQUA, linewidth=1.4, linestyle="-.", label="2-year government bond")
    ax.set_ylabel("percent", color=INK2)
    ax.legend(loc="upper right", frameon=False, fontsize=8.5)
    ax.set_title("Policy indicator candidates, monthly averages of daily data (Riksbank)", loc="left", fontsize=11,
                 fontweight="bold", color=INK)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    ax.grid(True, color="#dde1dc", linewidth=0.5)
    fig.text(0.01, 0.01, "Shaded: Riksbank asset purchase programmes (Riksbank Study 2022:2). "
             "The 12-month T-bill and a 1-year government yield are not available for the whole sample.",
             fontsize=7.5, color=INK2)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(path, dpi=150)
    plt.close(fig)


def md_table(df: pd.DataFrame) -> str:
    rows = ["| " + " | ".join(map(str, df.columns)) + " |", "|" + "---|" * len(df.columns)]
    rows += ["| " + " | ".join("" if (isinstance(v, float) and np.isnan(v)) else str(v) for v in r) + " |"
             for r in df.itertuples(index=False)]
    return "\n".join(rows)


def policy_rule_check(levels: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """The rule for the policy indicator: coverage of the sample and share of moving months in the lower-bound window."""
    from src.fetch import riksbank
    rc = cfg["policy"]["rule_check"]
    series = {"TB_12M": None, **{c: levels[c] for c in rc["candidates"] if c in levels}}
    rob = {r["indicator"]: r for r in cfg["policy"]["robustness"]}
    if "TB_12M" in rob:
        series["TB_12M"] = riksbank.fetch_series(rob["TB_12M"]["series"], start="1990-01-01")[1]
    full = pd.date_range(cfg["sample"]["start"], cfg["sample"]["end"], freq="MS")
    a, b = rc["window"]
    rows = []
    for name in rc["candidates"]:
        x = series[name]
        cov = float(x.reindex(full).notna().mean())
        ch = x.diff().reindex(pd.date_range(a, b, freq="MS"))
        moving = float((ch.abs() > 1e-9).sum() / len(ch))
        rows.append({"candidate": name, "first_obs": x.dropna().index.min().strftime("%Y-%m"),
                     "last_obs": x.dropna().index.max().strftime("%Y-%m"), "coverage": round(cov, 4),
                     f"moving share {a} to {b}": round(moving, 4),
                     "passes": bool(cov >= rc["min_coverage"] and moving >= rc["min_moving_share"])})
    out = pd.DataFrame(rows)
    first = out.loc[out.passes, "candidate"]
    out["chosen"] = out.candidate == (first.iloc[0] if len(first) else None)
    return out


def freeze_record(cfg_path: Path, files: list[Path]) -> dict:
    import hashlib
    rec = {"config": cfg_path.relative_to(REPO).as_posix(),
           "config_sha256": hashlib.sha256(cfg_path.read_bytes()).hexdigest()}
    for f in files:
        rec[f.relative_to(REPO).as_posix()] = hashlib.sha256(f.read_bytes()).hexdigest()
    return rec


def keep_record(rec: dict, folder: Path) -> Path:
    """Keep the record of a panel under the day its data were fetched. The newest record is overwritten with every new
    month; these are written once, so the hashes behind an older result can still be found."""
    path = folder / f"{rec['fetched']}.json"
    if not path.exists():
        folder.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(rec, indent=2) + "\n")
    return path


def main() -> None:
    cfg = yaml.safe_load(fetch.CONFIG.read_text())
    if not fetch.OUT.exists() or not fetch.INFO.exists():
        fetch.main()
    levels = pd.read_csv(fetch.OUT, index_col=0, parse_dates=True)
    info = json.loads(fetch.INFO.read_text())
    panel = build_sweden_panel(levels, cfg)

    RESULTS.mkdir(parents=True, exist_ok=True)
    FIGURES.mkdir(parents=True, exist_ok=True)
    panel.X.to_csv(REPO / "data" / "processed" / "sweden_panel_X.csv")
    meta = panel.meta.copy()
    for c in ("first_obs", "last_obs"):
        meta[c] = pd.to_datetime(meta[c]).dt.strftime("%Y-%m")
    meta.round(3).to_csv(RESULTS / "sweden_panel_series.csv")
    pol = policy_statistics(levels)
    pol.to_csv(RESULTS / "sweden_policy_indicators.csv", index=False)
    rule = policy_rule_check(levels, cfg)
    rule.to_csv(RESULTS / "sweden_policy_rule.csv", index=False)
    if not rule.chosen.any() or rule.loc[rule.chosen, "candidate"].iloc[0] != cfg["policy"]["indicator"]:
        raise SystemExit("the policy indicator in the config is not the one the rule gives")

    cfg_rob = {**cfg, "sample": {**cfg["sample"], "start": cfg["sample"]["robustness_start"]}}
    panel_rob = build_sweden_panel(levels, cfg_rob)
    panel_rob.X.to_csv(REPO / "data" / "processed" / "sweden_panel_X_2005.csv")
    freeze = freeze_record(fetch.CONFIG, [fetch.OUT, REPO / "data" / "processed" / "sweden_panel_X.csv",
                                          REPO / "data" / "processed" / "sweden_panel_X_2005.csv"])
    freeze.update({"fetched": info.get("fetched"), "panel_shape": list(panel.X.shape),
                   "panel_2005_shape": list(panel_rob.X.shape), "indicator": cfg["policy"]["indicator"],
                   "note": "processed files are gitignored; a later fetch can differ through data revisions"})
    (RESULTS / "sweden_panel_freeze.json").write_text(json.dumps(freeze, indent=2) + "\n")
    keep_record(freeze, RESULTS / "sweden_panel_freezes")

    for g in GROUPS:
        group_figure(panel, cfg, g, FIGURES / f"sweden_panel_group{g}.png")
    policy_figure(levels, FIGURES / "sweden_policy_indicators.png")

    m = meta
    L = ["# Swedish panel: generated summary", "",
         f"Generated by `python -m src.panel.run_sweden_panel` from data fetched on {info.get('fetched')}. "
         "Numbers only; the judgment calls are in `panel_report.md`.", "",
         f"- Series considered: {len(m)}; in the factor panel: {int(m.in_panel.sum())} "
         f"({int((m.in_panel & (m.speed == 'slow')).sum())} slow, {int((m.in_panel & (m.speed == 'fast')).sum())} fast)",
         f"- Window: {cfg['sample']['start']} to {cfg['sample']['end']}, {len(panel.X)} months",
         f"- Cells filled by EM: {panel.n_filled}, of which outliers: {len(panel.outliers)}",
         f"- Policy indicator: {cfg['policy']['indicator']} (kept out of the factor panel)",
         f"- Robustness panel from {cfg['sample']['robustness_start']}: {panel_rob.X.shape[1]} series, {len(panel_rob.X)} months", "",
         "## Series in the panel by group", "",
         md_table(m[m.in_panel].groupby("group").size().rename("series").reset_index().assign(
             name=lambda x: x.group.map(GROUPS))[["group", "name", "series"]]), "",
         "## Dropped series", "", md_table(panel.dropped.reset_index().assign(
             first_obs=lambda x: pd.to_datetime(x.first_obs).dt.strftime("%Y-%m"),
             last_obs=lambda x: pd.to_datetime(x.last_obs).dt.strftime("%Y-%m"))[
             ["id", "label", "first_obs", "last_obs", "missing_share", "reason"]]), "",
         "## Outliers (set to missing, then EM-filled)", "",
         md_table(panel.outliers.assign(date=panel.outliers.date.dt.strftime("%Y-%m"), value=panel.outliers.value.round(4))), "",
         "## Seasonal adjustment", "",
         "Stable-seasonality F-test (one-way ANOVA of monthly log growth by calendar month, as in X-11/X-13). "
         f"STL is applied if the test rejects at {cfg['panel']['stl']['seasonality_test_alpha']}; the test is rerun after "
         "adjustment to flag residual seasonality, including in series SCB adjusts. STL strength is shown for reference only.", "",
         md_table(m.loc[m.sa == "stl", ["label", "seasonal_F_before", "seasonal_p_before", "stl_applied", "seasonal_F_after",
                                         "seasonal_p_after"]].round(4).reset_index()), "",
         "Series flagged for residual seasonality after adjustment:", "",
         md_table(m.loc[m.residual_seasonality_flag == True, ["label", "sa", "seasonal_F_after", "seasonal_p_after"]]
                  .round(5).reset_index()), "",
         "## Splices", "", md_table(pd.DataFrame(info["splices"]).T.reset_index().rename(columns={"index": "id"})), "",
         "## Policy indicator statistics", "", md_table(pol), "",
         "## Policy indicator rule", "", md_table(rule), ""]
    (REPO / "reports" / "sweden_panel_summary.md").write_text("\n".join(L) + "\n")
    print(f"panel {panel.X.shape}, dropped {len(panel.dropped)}, outliers {len(panel.outliers)}")


if __name__ == "__main__":
    main()
