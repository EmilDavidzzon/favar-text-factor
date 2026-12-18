"""Static figures for the US BBE FAVAR runs.

Colours follow the portfolio identity (paper #f2f4f1, ink #18202b). Series
colours are the first slots of the validated default categorical order (blue,
orange, aqua, yellow), checked for colour-vision separation on the paper
surface. Orange, aqua and yellow are below 3:1 contrast on that surface, so
comparison lines also differ by dash pattern and carry a legend, and every
number is in reports/results/us_bbe_irfs.csv.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

PAPER = "#f2f4f1"
INK = "#18202b"
INK2 = "#59616b"
GRID = "#dde1dc"
BASELINE = "#a9b0a8"
BLUE, ORANGE, AQUA, YELLOW = "#257de0", "#f47230", "#00b894", "#f2a600"
BAND = "#b6d5f8"

plt.rcParams.update({
    "figure.facecolor": PAPER,
    "axes.facecolor": PAPER,
    "savefig.facecolor": PAPER,
    "text.color": INK,
    "axes.labelcolor": INK2,
    "axes.edgecolor": BASELINE,
    "xtick.color": INK2,
    "ytick.color": INK2,
    "font.size": 9,
    "axes.titlesize": 9.5,
    "axes.titleweight": "bold",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.color": GRID,
    "grid.linewidth": 0.6,
    "legend.frameon": False,
})


def _series(irfs: pd.DataFrame, run: str, series: str) -> pd.DataFrame:
    g = irfs[(irfs["run"] == run) & (irfs["series"] == series)]
    if g.empty:
        raise KeyError(f"No IRF for run={run}, series={series}")
    return g.sort_values("horizon")


def _panel(ax, irfs, series, band_run, lines, title=None):
    g = _series(irfs, band_run, series)
    ax.fill_between(g["horizon"], g["lower"], g["upper"], color=BAND, alpha=0.75, linewidth=0)
    ax.axhline(0, color=BASELINE, linewidth=0.9, zorder=1)
    for run, color, ls in lines:
        h = _series(irfs, run, series)
        ax.plot(h["horizon"], h["point"], color=color, linewidth=2, linestyle=ls, zorder=3)
    unit = g["units"].iloc[0]
    ax.set_title(title or f"{g['label'].iloc[0]}", loc="left", pad=4)
    ax.set_xticks([0, 12, 24, 36, 48])
    ax.set_xlim(0, 48)
    ax.annotate(unit, xy=(1.0, 1.0), xycoords="axes fraction", ha="right", va="bottom", fontsize=7.5, color=INK2)


def _lags(p: int) -> str:
    return f"{p} lag" if p == 1 else f"{p} lags"


def _header(fig, height_in, title, subtitle, handles=None, labels=None):
    """Title, subtitle and optional legend in a fixed-height header; returns the top of the plot area."""
    fig.text(0.01, 1 - 0.12 / height_in, title, ha="left", va="top", fontsize=13, fontweight="bold", color=INK)
    fig.text(0.01, 1 - 0.42 / height_in, subtitle, ha="left", va="top", fontsize=9.5, color=INK2)
    header = 0.72
    if handles:
        fig.legend(handles, labels, loc="upper left", ncol=len(labels), fontsize=8.5,
                   bbox_to_anchor=(0.005, 1 - 0.62 / height_in), handlelength=2.6)
        header = 0.98
    return 1 - header / height_in


def grid_figure(irfs, variables, band_run, lines, title, subtitle, note, path, legend=None, ncols=4):
    n = len(variables)
    nrows = int(np.ceil(n / ncols))
    height = 2.35 * nrows + 1.25
    fig, axes = plt.subplots(nrows, ncols, figsize=(3.2 * ncols, height))
    axes = np.atleast_1d(axes).ravel()
    for ax, v in zip(axes, variables):
        _panel(ax, irfs, v, band_run, lines)
    for ax in axes[n:]:
        ax.axis("off")
    for ax in axes[max(0, n - ncols):n]:
        ax.set_xlabel("months after shock")
    handles = None
    if legend:
        handles = [plt.Line2D([], [], color=c, linestyle=ls, linewidth=2) for _, c, ls in lines]
        handles.append(plt.Rectangle((0, 0), 1, 1, color=BAND, alpha=0.75))
    top = _header(fig, height, title, subtitle, handles, legend)
    fig.text(0.01, 0.005, note, ha="left", va="bottom", fontsize=7.5, color=INK2)
    fig.tight_layout(rect=(0, 0.3 / height, 1, top))
    fig.savefig(path, dpi=150)
    plt.close(fig)


def price_puzzle_figure(irfs, meta, path):
    r = meta["runs"]

    def desc(run):
        m = r[run]
        tf = "BBE-style transformations" if m["transforms"] == "bbe_style" else "FRED-MD transformations"
        return f"K = {m['K']}, {_lags(m['p'])}{' (BIC)' if m['p_rule'] != 'fixed' else ''}; {tf}"

    runs = [
        ("var3", "Plain VAR", "IP growth, CPI inflation, funds rate; 13 lags"),
        ("main", "FAVAR, main", desc("main")),
        ("K5", "FAVAR, K = 5", desc("K5")),
        ("bic_lags", "FAVAR, BIC lags", desc("bic_lags")),
        ("fred_md", "FAVAR, FRED-MD", desc("fred_md")),
        ("fred_md_first", "FAVAR, first run", desc("fred_md_first")),
    ]
    cols = ["FEDFUNDS", "INDPRO", "CPIAUCSL"]
    height = 2.0 * len(runs) + 1.2
    fig, axes = plt.subplots(len(runs), 3, figsize=(12, height), sharex=True)
    for j, s in enumerate(cols):
        for i, (run, _, _) in enumerate(runs):
            _panel(axes[i, j], irfs, s, run, [(run, BLUE, "-")])
        if s == "CPIAUCSL":
            continue  # own scale per panel so small early responses stay visible
        lo = min(axes[i, j].get_ylim()[0] for i in range(len(runs)))
        hi = max(axes[i, j].get_ylim()[1] for i in range(len(runs)))
        for i in range(len(runs)):
            axes[i, j].set_ylim(lo, hi)
    for i, (_, name, detail) in enumerate(runs):
        axes[i, 0].set_ylabel(f"{name}\n{detail.split(';')[0]}", color=INK, fontsize=8.5)
        axes[i, 2].annotate(detail.split("; ")[-1], xy=(1.02, 0.5), xycoords="axes fraction", rotation=270,
                            ha="left", va="center", fontsize=7.5, color=INK2)
    for j in range(3):
        axes[-1, j].set_xlabel("months after shock")
    top = _header(fig, height, "Price puzzle check: CPI after a 25 bp funds rate shock",
                  "BBE sample 1959:03-2001:08. Rows differ in model, lags and transformations (right margin). "
                  "Funds rate and IP columns share a y-scale; each CPI panel has its own.")
    fig.text(0.01, 0.005, "Line: point estimate. Shaded: 90% bootstrap band, 500 draws. CPI and IP in percent "
             "(log level), funds rate in percentage points.", ha="left", va="bottom", fontsize=7.5, color=INK2)
    fig.tight_layout(rect=(0, 0.3 / height, 0.98, top))
    fig.savefig(path, dpi=150)
    plt.close(fig)


def make_all(irfs: pd.DataFrame, meta: dict, cfg: dict, outdir: Path) -> None:
    outdir = Path(outdir)
    variables = [v["series"] for v in cfg["irf_variables"]]
    r = meta["runs"]
    vintage = meta["data"]["file"].split("/")[-1]
    common = ("Line: point estimate. Shaded: 90% bootstrap band ({n} draws, factors re-estimated in each draw). "
              "Responses to a 25 bp funds rate shock, cumulated to levels: % for log series, pp for rates.")
    m, z, f1 = r["main"], r["pre_zlb"], r["fred_md_first"]
    grid_figure(
        irfs, variables, "main", [("main", BLUE, "-")],
        "US FAVAR, BBE two-step: responses to a monetary policy shock",
        f"FRED-MD {vintage}, sample {m['sample'][0][:7]} to {m['sample'][1][:7]}, K = {m['K']} factors plus the "
        f"funds rate, {_lags(m['p'])}. Rates in levels; prices, wages and money in log first differences.",
        common.format(n=m["n_boot"]),
        outdir / "us_bbe_main.png",
    )
    key = ["FEDFUNDS", "INDPRO", "CPIAUCSL", "TB3MS", "GS5", "UNRATE", "M2SL", "EXJPUSx", "WPSID62"]
    grid_figure(
        irfs, key, "main",
        [("main", BLUE, "-"), ("K5", ORANGE, "--"), ("bic_lags", AQUA, "-."), ("fred_md", YELLOW, ":")],
        "Robustness of the main specification",
        f"Each line changes one thing from the main run (K = {m['K']}, {_lags(m['p'])}, BBE-style transformations). "
        f"BIC picks {_lags(r['bic_lags']['p'])}.",
        f"Shaded: 90% bootstrap band of the main run only. Bands for every run are in reports/results/us_bbe_irfs.csv.",
        outdir / "us_bbe_robustness.png",
        legend=["main", "K = 5", f"BIC lags ({r['bic_lags']['p']})", "FRED-MD transformations", "90% band, main"],
        ncols=3,
    )
    grid_figure(
        irfs, variables, "pre_zlb", [("pre_zlb", BLUE, "-"), ("main", ORANGE, "--")],
        "Main specification on a longer sample, stopping before the zero lower bound",
        f"Sample {z['sample'][0][:7]} to {z['sample'][1][:7]}, K = {z['K']}, {_lags(z['p'])}, BBE-style transformations",
        common.format(n=z["n_boot"]),
        outdir / "us_bbe_pre_zlb.png",
        legend=["to 2007:12", "to 2001:08 (main)", "90% band, to 2007:12"],
    )
    grid_figure(
        irfs, variables, "fred_md_first", [("fred_md_first", BLUE, "-")],
        "Robustness: the first Phase 1 run, with FRED-MD transformations",
        f"Published FRED-MD tcodes, K = {f1['K']} (Bai-Ng IC_p2), {_lags(f1['p'])} (BIC), "
        f"sample {f1['sample'][0][:7]} to {f1['sample'][1][:7]}. Superseded at the Phase 1 checkpoint.",
        common.format(n=f1["n_boot"]),
        outdir / "us_bbe_fred_md_first.png",
    )
    price_puzzle_figure(irfs, meta, outdir / "us_price_puzzle.png")
