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
    runs = [
        ("var3", "Plain VAR", "IP growth, CPI inflation, funds rate; 13 lags"),
        ("paper", "FAVAR, BBE setup", "K = 3, 13 lags; FRED-MD transformations"),
        ("main", "FAVAR, main", f"K = {r['main']['K']} (Bai-Ng), {_lags(r['main']['p'])} (BIC); FRED-MD transformations"),
        ("bbe_tc_paper", "FAVAR, BBE setup", "K = 3, 13 lags; BBE-style transformations"),
        ("bbe_tc", "FAVAR, main K", f"K = {r['bbe_tc']['K']}, {_lags(r['bbe_tc']['p'])} (BIC); BBE-style transformations"),
    ]
    cols = ["FEDFUNDS", "INDPRO", "CPIAUCSL"]
    height = 2.05 * len(runs) + 1.2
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
                  "BBE sample 1959:03-2001:08. Rows differ in model and transformations (right margin). "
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
    m, t, tp, z = r["main"], r["bbe_tc"], r["bbe_tc_paper"], r["pre_zlb"]
    grid_figure(
        irfs, variables, "main", [("main", BLUE, "-")],
        "US FAVAR, BBE two-step: responses to a monetary policy shock",
        f"FRED-MD {vintage} with its published transformations, sample {m['sample'][0][:7]} to "
        f"{m['sample'][1][:7]}, K = {m['K']} factors (Bai-Ng IC_p2) plus the funds rate, {_lags(m['p'])} (BIC)",
        common.format(n=m["n_boot"]),
        outdir / "us_bbe_main.png",
    )
    grid_figure(
        irfs, variables, "bbe_tc", [("bbe_tc", BLUE, "-"), ("main", ORANGE, "--")],
        "Same model, BBE-style transformations",
        f"Interest rates in levels; prices, money, credit and wages in log first differences. "
        f"K = {t['K']} as in the main run, {_lags(t['p'])} (BIC), sample {t['sample'][0][:7]} to {t['sample'][1][:7]}",
        common.format(n=t["n_boot"]),
        outdir / "us_bbe_transform_comparison.png",
        legend=[f"BBE-style transformations (K = {t['K']})", f"FRED-MD transformations, main run (K = {m['K']})",
                "90% band, BBE-style"],
    )
    grid_figure(
        irfs, variables, "bbe_tc_paper", [("bbe_tc_paper", BLUE, "-")],
        "Closest to the paper: K = 3 factors, 13 lags, BBE-style transformations",
        f"FRED-MD {vintage}, sample {tp['sample'][0][:7]} to {tp['sample'][1][:7]}",
        common.format(n=tp["n_boot"]),
        outdir / "us_bbe_paper_setup.png",
    )
    grid_figure(
        irfs, variables, "pre_zlb", [("pre_zlb", BLUE, "-"), ("main", ORANGE, "--")],
        "Longer sample, stopping before the zero lower bound",
        f"FRED-MD transformations, sample {z['sample'][0][:7]} to {z['sample'][1][:7]}, "
        f"K = {z['K']} (Bai-Ng IC_p2), {_lags(z['p'])} (BIC)",
        common.format(n=z["n_boot"]),
        outdir / "us_bbe_pre_zlb.png",
        legend=[f"to 2007:12 (K = {z['K']})", f"to 2001:08, main run (K = {m['K']})", "90% band, to 2007:12"],
    )
    key = ["FEDFUNDS", "INDPRO", "CPIAUCSL", "UNRATE", "M2SL", "GS5"]
    grid_figure(
        irfs, key, "main",
        [("main", BLUE, "-"), ("K3", ORANGE, "--"), ("K5", AQUA, "-."), ("K7", YELLOW, ":")],
        "Sensitivity to the number of factors",
        f"FRED-MD transformations, BBE sample, lags by BIC in each run (K=3: {r['K3']['p']}, "
        f"K=5: {r['K5']['p']}, K={m['K']}: {m['p']}, K=7: {r['K7']['p']})",
        "Shaded: 90% bootstrap band of the main run only.",
        outdir / "us_bbe_factor_sensitivity.png",
        legend=[f"K = {m['K']} (main)", "K = 3", "K = 5", "K = 7", f"90% band, K = {m['K']}"],
        ncols=3,
    )
    price_puzzle_figure(irfs, meta, outdir / "us_price_puzzle.png")
