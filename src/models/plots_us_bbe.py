"""Static figures for the US BBE FAVAR runs.

Colours follow the portfolio identity (paper #f2f4f1, ink #18202b). Series
colours are the first slots of the validated default categorical order (blue,
orange, aqua, yellow, magenta), checked for colour-vision separation on the paper
surface. All but blue are below 3:1 contrast on that surface, so
comparison lines also differ by dash pattern and carry a legend, and every
number is in reports/results/us_bbe_irfs.csv.

Panels for variables that the factors and the funds rate explain poorly (R2
below the config threshold) get a darker background and a "low R2" label, so
the mark does not rely on colour alone.
"""

from __future__ import annotations

import textwrap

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
BLUE, ORANGE, AQUA, YELLOW, MAGENTA = "#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"
DASH_DOT_DOT = (0, (6, 1.5, 1.5, 1.5, 1.5, 1.5))
TRANSFORM_NAMES = {"bbe_appendix": "BBE appendix codes", "hybrid": "hybrid codes", "fred_md": "FRED-MD codes"}
STEP_NAMES = {"K+M": "K+M PCs reduced to K", "K": "K PCs", "K+M_full": "K+M PCs, all kept"}
BAND = "#b6d5f8"
LOW_BG = "#e3e6e1"

plt.rcParams.update({
    "figure.facecolor": PAPER,
    "axes.facecolor": PAPER,
    "savefig.facecolor": PAPER,
    "text.color": INK,
    "axes.labelcolor": INK2,
    "axes.edgecolor": BASELINE,
    "xtick.color": INK2,
    "ytick.color": INK2,
    "font.size": 12,
    "axes.titlesize": 12,
    "xtick.labelsize": 11,
    "ytick.labelsize": 11,
    "legend.fontsize": 11,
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


def _panel(ax, irfs, series, band_run, lines, title=None, scale=1.0, unit=None, note=None, low=False):
    g = _series(irfs, band_run, series)
    if low:
        ax.set_facecolor(LOW_BG)
    ax.fill_between(g["horizon"], g["lower"] * scale, g["upper"] * scale, color=BAND, alpha=0.75, linewidth=0)
    ax.axhline(0, color=BASELINE, linewidth=0.9, zorder=1)
    for run, color, ls in lines:
        h = _series(irfs, run, series)
        ax.plot(h["horizon"], h["point"] * scale, color=color, linewidth=2, linestyle=ls, zorder=3)
    name, u = title or g["label"].iloc[0], unit if unit is not None else g["units"].iloc[0]
    text = f"{name}, {u}" if u else name
    ax.set_title(text, loc="left", pad=4, fontsize=11 if len(text) <= 26 else 9.5)
    ax.set_xticks([0, 12, 24, 36, 48])
    ax.set_xlim(0, 48)
    if note:
        ax.annotate(note, xy=(0.02, 0.03), xycoords="axes fraction", ha="left", va="bottom", fontsize=10,
                    color=INK, fontweight="bold" if low else "normal",
                    bbox=dict(boxstyle="round,pad=0.2", facecolor=PAPER, edgecolor="none", alpha=0.8))


def r2_notes(meta: dict, run: str) -> dict:
    """series -> (note text, low flag) from the run's R2 and the out-of-panel list."""
    out = {}
    low = meta["low_r2"]
    for name, r2 in meta["runs"][run]["r2"].items():
        text = f"$R^2$ {r2:.2f}" + ("  low $R^2$" if r2 < low else "")
        if name in meta.get("out_of_panel", {}):
            text += "\nnot in factor panel"
        out[name] = (text, r2 < low)
    return out


def footnote(fig, text: str) -> None:
    """Footnote at the bottom left, wrapped to the figure width."""
    fig.text(0.01, 0.005, textwrap.fill(text, width=int(fig.get_figwidth() * 15)), ha="left", va="bottom", fontsize=10, color=INK2)


def _lags(p: int) -> str:
    return f"{p} lag" if p == 1 else f"{p} lags"


def _header(fig, height_in, title, subtitle, handles=None, labels=None):
    """Title, subtitle and optional legend in a fixed-height header; returns the top of the plot area."""
    fig.text(0.01, 1 - 0.12 / height_in, title, ha="left", va="top", fontsize=13, fontweight="bold", color=INK)
    fig.text(0.01, 1 - 0.42 / height_in, subtitle, ha="left", va="top", fontsize=12, color=INK2)
    header = 0.72
    if handles:
        fig.legend(handles, labels, loc="upper left", ncol=len(labels), fontsize=11,
                   bbox_to_anchor=(0.005, 1 - 0.62 / height_in), handlelength=2.6)
        header = 0.98
    return 1 - header / height_in


def grid_figure(irfs, variables, band_run, lines, title, subtitle, note, path, legend=None, ncols=4, notes=None):
    n = len(variables)
    nrows = int(np.ceil(n / ncols))
    height = 2.35 * nrows + 1.25
    fig, axes = plt.subplots(nrows, ncols, figsize=(3.6 * ncols, height))
    axes = np.atleast_1d(axes).ravel()
    for ax, v in zip(axes, variables):
        text, low = (notes or {}).get(v, (None, False))
        _panel(ax, irfs, v, band_run, lines, note=text, low=low)
    for ax in axes[n:]:
        ax.axis("off")
    for ax in axes[max(0, n - ncols):n]:
        ax.set_xlabel("months after shock")
    handles = None
    if legend:
        handles = [plt.Line2D([], [], color=c, linestyle=ls, linewidth=2) for _, c, ls in lines]
        handles.append(plt.Rectangle((0, 0), 1, 1, color=BAND, alpha=0.75))
    top = _header(fig, height, title, subtitle, handles, legend)
    footnote(fig, note)
    fig.tight_layout(rect=(0, 0.5 / height, 1, top))
    fig.savefig(path, dpi=150)
    plt.close(fig)


def price_puzzle_figure(irfs, meta, path):
    r = meta["runs"]

    def desc(run):
        m = r[run]
        lags = f"{_lags(m['p'])}{' (BIC)' if m['p_rule'] != 'fixed' else ''}"
        return f"K = {m['K']}, {lags}, {STEP_NAMES[m['first_step']]}; {TRANSFORM_NAMES[m['transforms']]}"

    runs = [
        ("var3", "Plain VAR", "IP growth, CPI inflation, funds rate; 13 lags"),
        ("main", "FAVAR, main", desc("main")),
        ("step_KM", "FAVAR, K+M PCs", desc("step_KM")),
        ("bic_lags", "FAVAR, BIC lags", desc("bic_lags")),
        ("hybrid", "FAVAR, hybrid", desc("hybrid")),
        ("fred_md", "FAVAR, FRED-MD", desc("fred_md")),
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
        axes[i, 0].set_ylabel(f"{name}\n{detail.split(';')[0].split(', K+M')[0].split(', K PCs')[0]}", color=INK, fontsize=11)
        axes[i, 2].annotate(detail.split("; ")[-1], xy=(1.02, 0.5), xycoords="axes fraction", rotation=270,
                            ha="left", va="center", fontsize=10, color=INK2)
    for j in range(3):
        axes[-1, j].set_xlabel("months after shock")
    top = _header(fig, height, "Price puzzle check: CPI after a 25 bp funds rate shock",
                  "BBE sample 1959:03-2001:08. Rows differ in model, lags and transformations (right margin). "
                  "Funds rate and IP columns share a y-scale; each CPI panel has its own.")
    footnote(fig, "Line: point estimate. Shaded: 90% bootstrap band, 500 draws. CPI and IP in percent "
             "(log level), funds rate in percentage points.")
    fig.tight_layout(rect=(0, 0.5 / height, 0.98, top))
    fig.savefig(path, dpi=150)
    plt.close(fig)


def bbe_layout_figure(irfs, meta, cfg, ref, run, path, title, subtitle):
    """Our responses in the layout and units of BBE's QJE Figures II and III (standard deviation units).

    QJE Figures II and III show, by eye, the same estimates as Figures 1 and 3 of the FEDS working paper,
    which use a 4 x 5 grid; the panel order is the same.

    Variables marked `bbe_layout: growth` in the reference file are plotted as uncumulated
    monthly growth, because that is what BBE's panel appears to show (units inferred).
    """
    variables = list(ref["variables"])
    proxies = {v["series"] for v in cfg["irf_variables"] if v.get("proxy")}
    r2 = meta["runs"][run]["r2"]
    low = meta["low_r2"]
    nrows, ncols = 5, 4
    height = 2.3 * nrows + 1.25
    fig, axes = plt.subplots(nrows, ncols, figsize=(3.6 * ncols, height))
    for ax, name in zip(axes.ravel(), variables):
        rv = ref["variables"][name]
        note = f"$R^2$ {r2[name]:.2f}, BBE {rv['bbe_r2']:.2f}" + ("  low" if r2[name] < low else "")
        if name in meta.get("out_of_panel", {}):
            note += "\nnot in factor panel"
        growth = rv.get("bbe_layout") == "growth"
        panel_title = rv["bbe_label"] + (" (proxy)" if name in proxies else "") + (" (growth)" if growth else "")
        if growth:
            note += "\nBBE units inferred"
        _panel(ax, irfs, f"{name}:growth" if growth else name, run, [(run, BLUE, "-")],
               scale=meta["sd_units"][name], title=panel_title, unit="", note=note, low=r2[name] < low)
    for ax in axes[-1]:
        ax.set_xlabel("months after shock")
    top = _header(fig, height, title, subtitle)
    fig.text(0.01, 0.005, textwrap.fill(
        "Responses divided by the standard deviation of each series as BBE transform it (BBE report their figures "
        "in standard deviation units, QJE p. 405), so magnitudes compare with their figures. Shaded: 90% bootstrap "
        "band, 500 draws. R2: ours on [1, factors, funds rate]; BBE: their Table I (the same values as Table 1 of "
        "the working paper).", width=int(fig.get_figwidth() * 12)), ha="left", va="bottom", fontsize=10, color=INK2)
    fig.tight_layout(rect=(0, 0.5 / height, 1, top))
    fig.savefig(path, dpi=150)
    plt.close(fig)


def make_all(irfs: pd.DataFrame, meta: dict, cfg: dict, ref: dict, outdir: Path) -> None:
    outdir = Path(outdir)
    variables = [v["series"] for v in cfg["irf_variables"]]
    r = meta["runs"]
    vintage = meta["data"]["file"].split("/")[-1]
    common = ("Line: point estimate. Shaded: 90% bootstrap band ({n} draws, factors re-estimated in each draw). "
              "Responses to a 25 bp funds rate shock, cumulated to levels: % for log series, pp for rates. "
              "Darker panels: R2 on factors and funds rate below {low}.")
    m, z, f1 = r["main"], r["pre_zlb"], r["fred_md_first"]
    grid_figure(
        irfs, variables, "main", [("main", BLUE, "-")],
        "US FAVAR, BBE two-step: responses to a monetary policy shock",
        f"FRED-MD {vintage}, sample {m['sample'][0][:7]} to {m['sample'][1][:7]}, K = {m['K']} factors plus the "
        f"funds rate, {_lags(m['p'])}. BBE's appendix transformation codes; K principal components in the first step.",
        common.format(n=m["n_boot"], low=meta["low_r2"]),
        outdir / "us_bbe_main.png",
        notes=r2_notes(meta, "main"),
    )
    for run, fig, out in (("main", "Figure II", "us_bbe_main_bbe_layout.png"),
                          ("step_KM", "Figure II", "us_bbe_step_KM_bbe_layout.png"),
                          ("step_K1", "Figure II", "us_bbe_step_K1_bbe_layout.png"),
                          ("K5", "Figure III", "us_bbe_K5_bbe_layout.png")):
        rr = r[run]
        bbe_layout_figure(
            irfs, meta, cfg, ref, run, outdir / out,
            f"Run '{run}' in the layout and units of BBE's {fig} (QJE 2005)",
            f"SD units. Ours: two-step, K = {rr['K']}, {_lags(rr['p'])}, first step {STEP_NAMES[rr['first_step']]}, "
            f"{rr['sample'][0][:7]} to {rr['sample'][1][:7]}. BBE: two-step, K = {3 if fig == 'Figure II' else 5}, "
            "13 lags, 1959:01 to 2001:08.",
        )
    key = ["FEDFUNDS", "INDPRO", "CPIAUCSL", "TB3MS", "GS5", "UNRATE", "M2SL", "EXJPUSx", "WPSID62"]
    grid_figure(
        irfs, key, "main",
        [("main", BLUE, "-"), ("step_KM", ORANGE, "--"), ("step_K1", AQUA, "-.")],
        "Robustness: the first step",
        f"K = {m['K']}, {_lags(m['p'])}, BBE's appendix codes. Main: K principal components. "
        "K+M reduced to K keeps the K purged directions with the most variance.",
        "Shaded: 90% bootstrap band of the main run only; R2 is the main run's.",
        outdir / "us_bbe_robustness_first_step.png",
        legend=["main: K PCs", "K+M PCs reduced to K", "K+M PCs, all kept in the VAR", "90% band, main"],
        ncols=3,
        notes=r2_notes(meta, "main"),
    )
    grid_figure(
        irfs, key, "main",
        [("main", BLUE, "-"), ("K5", ORANGE, "--"), ("bic_lags", AQUA, "-."), ("hybrid", YELLOW, ":"),
         ("fred_md", MAGENTA, DASH_DOT_DOT)],
        "Robustness: K, lag length and transformation codes",
        f"Each line changes one thing from the main run (K = {m['K']}, {_lags(m['p'])}, BBE's appendix codes, "
        f"K principal components). BIC picks {_lags(r['bic_lags']['p'])}.",
        "Shaded: 90% bootstrap band of the main run only; R2 is the main run's. Bands for every run are in "
        "reports/results/us_bbe_irfs.csv.",
        outdir / "us_bbe_robustness.png",
        legend=["main", "K = 5", f"BIC lags ({r['bic_lags']['p']})", "hybrid codes", "FRED-MD codes", "90% band, main"],
        ncols=3,
        notes=r2_notes(meta, "main"),
    )
    grid_figure(
        irfs, variables, "pre_zlb", [("pre_zlb", BLUE, "-"), ("main", ORANGE, "--")],
        "Main specification on a longer sample, stopping before the zero lower bound",
        f"Sample {z['sample'][0][:7]} to {z['sample'][1][:7]}, K = {z['K']}, {_lags(z['p'])}, BBE's appendix codes",
        common.format(n=z["n_boot"], low=meta["low_r2"]),
        outdir / "us_bbe_pre_zlb.png",
        legend=["to 2007:12", "to 2001:08 (main)", "90% band, to 2007:12"],
        notes=r2_notes(meta, "pre_zlb"),
    )
    grid_figure(
        irfs, variables, "fred_md_first", [("fred_md_first", BLUE, "-")],
        "Robustness: the first Phase 1 run, with FRED-MD transformations",
        f"Published FRED-MD tcodes, K = {f1['K']} (Bai-Ng IC_p2), {_lags(f1['p'])} (BIC), K principal components, "
        f"sample {f1['sample'][0][:7]} to {f1['sample'][1][:7]}. Superseded at the Phase 1 checkpoint.",
        common.format(n=f1["n_boot"], low=meta["low_r2"]),
        outdir / "us_bbe_fred_md_first.png",
        notes=r2_notes(meta, "fred_md_first"),
    )
    price_puzzle_figure(irfs, meta, outdir / "us_price_puzzle.png")
