"""Local projections for Sweden (decisions log, 2026-12-19, point 6).

    python -m src.models.run_lp

Runs (all with the same states as the corresponding FAVAR, 6 lags, horizons 0 to 48, 90% bands):
  lp_main            the selected main specification, recursive (indicator ordered last)
  lp_first_main      the first main run's specification (2-year yield), recursive
  lp_iv_gvb2y        2-year yield instrumented by the Riksbank's 2-year swap surprises (2004-08 to 2025-11)
"""

from __future__ import annotations

import json
import warnings

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from src.fetch.riksbank_events import fetch_events, monthly_instrument  # noqa: E402
from src.models import run_sweden_favar as sw  # noqa: E402
from src.models.local_projections import local_projection  # noqa: E402
from src.models.open_favar import build_states  # noqa: E402
from src.models.plots_us_bbe import AQUA, BAND, BLUE, INK, INK2, ORANGE  # noqa: E402
from src.report import estimated  # noqa: E402

P_LAGS, HORIZON = 6, 48


def run_lp(name, spec, inputs, frule, instrument=None):
    scfg, ecfg, fcfg, lv, ea = inputs
    d = sw.prepare(spec, scfg, ecfg, lv, ea, frule)
    st = build_states(d["Zd"], d["slow"], d["Y"], d["Zf"], d["Yf"], spec["K"], 0 if d["Zf"] is None else spec["Kf"])
    z = None
    if instrument:
        z = monthly_instrument(fetch_events(), instrument).reindex(d["X"].index).to_numpy()
    rows = []
    series = [(t["id"], t["unit"]) for t in spec["targets"] if t["id"] != d["indicator"]] + [(d["indicator"], "pp")]
    for sid, unit in series:
        if sid == d["indicator"]:
            x = pd.Series(d["Y"], index=d["X"].index).diff().to_numpy()
            level = d["Y"]
        else:
            xs = d["X"][sid] if sid in d["X"] else d["targets"][sid]
            x = xs.to_numpy()
            level = 100 * np.cumsum(np.nan_to_num(x)) if d["tcode"][sid] == 5 else x
            if d["tcode"][sid] == 5 and np.isnan(x).any():
                level = np.where(np.isnan(x), np.nan, level)
        out = local_projection(level, x, st.S, st.shock, p=P_LAGS, horizon=HORIZON, impact=spec["impact"], instrument=z)
        for h in range(HORIZON + 1):
            rows.append({"spec": name, "series": sid, "h": h, "point": out["point"][h], "lower": out["lower"][h],
                         "upper": out["upper"][h], "nobs": out["nobs"][h]})
    return pd.DataFrame(rows), {"indicator": d["indicator"], "sample": [d["start"], d["end"]], "T": len(d["X"]),
                                "instrument": instrument, "lags": P_LAGS}


LP_LABELS = {"lp_main": "local projection", "lp_first_main": "local projection, recursive",
             "lp_iv_gvb2y": "local projection, instrumented"}
MAIN_TITLE = "Sweden: local projections against the main FAVAR ({ind} as indicator)"
GVB_TITLE = "Sweden, 2-year yield as indicator: local projections against the explosive first run"


def figure(lp, var, path, specs, var_spec, title):
    show = [("GDP_IND", "GDP indicator, %"), ("IP_BD", "Industrial production, %"), ("LFS_UNEMP_RATE", "Unemployment rate, pp"),
            ("CPIF", "CPIF, %"), ("KIX", "KIX (up = weaker krona), %"), ("HOUSE_PRICE", "House prices, %")]
    colors = [ORANGE, AQUA]
    fig, axes = plt.subplots(2, 3, figsize=(12, 6.8))
    for ax, (c, lab) in zip(axes.flat, show):
        v = var[(var.spec == var_spec) & (var.series == c)].set_index("h")
        if len(v):
            ax.plot(v.index, v.point, color=BLUE, lw=1.8, label="FAVAR, " + sw.RUN_LABELS.get(var_spec, var_spec))
        for i, s in enumerate(specs):
            x = lp[(lp.spec == s) & (lp.series == c)].set_index("h")
            if i == 0:
                ax.fill_between(x.index, x.lower, x.upper, color=BAND, alpha=0.6, linewidth=0)
            ax.plot(x.index, x.point, color=colors[i], lw=1.4, linestyle=(0, (5, 2)) if i == 0 else (0, (1.5, 1.5)), label=LP_LABELS.get(s, s))
        ax.axhline(0, color=INK2, lw=0.7)
        ax.set_title(lab, loc="left")
        ax.set_xticks([0, 12, 24, 36, 48])
    h, l = axes.flat[0].get_legend_handles_labels()
    fig.suptitle(title, x=0.01, y=0.995, ha="left", fontweight="bold", color=INK, fontsize=13)
    fig.legend(h, l, loc="upper left", bbox_to_anchor=(0.01, 0.955), ncol=len(l), fontsize=11)
    fig.text(0.01, 0.005, "Local projections with Newey-West 90% band (first local projection listed); FAVAR point estimate. 25 bp shock. Months on the x-axis.",
             fontsize=10, color=INK2)
    fig.tight_layout(rect=(0, 0.02, 1, 0.89))
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main() -> None:
    warnings.simplefilter("ignore", RuntimeWarning)
    inputs = sw.load_inputs()
    scfg, ecfg, fcfg, lv, ea = inputs
    frule = sw.foreign_rule(ea, ecfg, scfg["sample"]["start"], scfg["sample"]["end"])
    main_spec = sw.selected_main_spec(fcfg)
    main_spec.pop("instrument", None)
    base = {**fcfg["main"], "targets": fcfg["targets"]}
    first = {**base, "indicator": fcfg["original"]["indicator"]}
    frames, meta = [], {}
    for name, spec, inst in (("lp_main", main_spec, None), ("lp_first_main", first, None), ("lp_iv_gvb2y", first, "2yr")):
        df, m = run_lp(name, spec, inputs, frule, inst)
        frames.append(df)
        meta[name] = m
        print(name, m, flush=True)
    lp = pd.concat(frames, ignore_index=True)
    lp.round(6).to_csv(sw.RESULTS / "sweden_lp.csv", index=False)
    (sw.RESULTS / "sweden_lp_meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    estimated.note("local_projections")
    var = pd.read_csv(sw.RESULTS / "sweden_favar_irf.csv")
    figures(lp, var, meta)


def figures(lp, var, meta) -> None:
    ind = sw.INDICATOR_LABELS.get(meta["lp_main"]["indicator"], meta["lp_main"]["indicator"])
    figure(lp, var, sw.FIGURES / "sweden_lp_main.png", ["lp_main"], "main", MAIN_TITLE.format(ind=ind))
    figure(lp, var, sw.FIGURES / "sweden_lp_gvb2y.png", ["lp_first_main", "lp_iv_gvb2y"], "first_main_gvb2y", GVB_TITLE)


if __name__ == "__main__":
    main()
