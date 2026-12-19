"""Backlog: one-step Bayesian FAVAR (Gibbs sampling) as a robustness check on the two-step results.

    python -m src.models.run_gibbs

US: BBE sample and main specification (K = 3, 13 lags), funds rate as indicator.
Sweden: the main Swedish specification (the one selected by the stability rule) without the foreign block,
compared with the two-step "closed" robustness run, since the sampler has no block-exogenous
foreign block. 2000 iterations, the first 1000 burned, every second kept (500 draws).
"""

from __future__ import annotations

import json
import warnings

import numpy as np
import pandas as pd
import yaml

from src.models import run_sweden_favar as sw
from src.models.gibbs_favar import gibbs_favar
from src.models.open_favar import standardize_cols

N_ITER, BURN, THIN, SEED = 2000, 1000, 2, 20261218


def summarise(run, names, codes, res, horizon_irf_pol, bands=(0.05, 0.5, 0.95)):
    dr = sw.to_levels(res.irf_draws, codes)
    rows = []
    for j, c in enumerate(names + ["__policy__"]):
        d = dr[:, :, j] if j < len(names) else res.policy_draws
        q = np.quantile(d, bands, axis=0)
        for h in range(d.shape[1]):
            rows.append({"run": run, "series": c, "h": h, "q05": q[0, h], "median": q[1, h], "q95": q[2, h]})
    return pd.DataFrame(rows)


def us():
    from src.fetch import fred_md
    from src.models.run_us_bbe import BBE_REFERENCE, CONFIG, apply_transform_variant
    from src.panel.us_panel import build_us_panel
    cfg = yaml.safe_load(CONFIG.read_text())
    ref = yaml.safe_load(BBE_REFERENCE.read_text())
    data, tcodes = fred_md.load_current()
    appendix = fred_md.match_appendix(data.columns, fred_md.load_appendix())
    tc, _ = apply_transform_variant(tcodes, appendix, cfg["transforms"]["bbe_appendix"], ref["series_map"])
    P = build_us_panel(data, tc, appendix, cfg, "bbe")
    names = [v["series"] for v in cfg["irf_variables"] if v["series"] != "FEDFUNDS"]
    tg = P.transformed[names].reindex(P.X.index)
    res = gibbs_favar(standardize_cols(P.X.to_numpy()), P.slow.reindex(P.X.columns).to_numpy(), P.policy.to_numpy(), tg,
                      K=3, p=13, n_iter=N_ITER, burn=BURN, thin=THIN, seed=SEED)
    out = summarise("us_gibbs", names, [int(tc[n]) for n in names], res, None)
    out.loc[out.series == "__policy__", "series"] = "FEDFUNDS"
    return out, {"draws": res.n_draws, "explosive_kept": res.explosive_kept, "T": len(P.X), "N": P.X.shape[1]}


def sweden():
    inputs = sw.load_inputs()
    scfg, ecfg, fcfg, lv, ea = inputs
    frule = sw.foreign_rule(ea, ecfg, scfg["sample"]["start"], scfg["sample"]["end"])
    spec = {**sw.selected_main_spec(fcfg), "no_foreign": True}   # main specification under the stability rule
    spec.pop("instrument", None)
    d = sw.prepare(spec, scfg, ecfg, lv, ea, frule)
    names = list(d["targets"].columns)
    res = gibbs_favar(d["Zd"], d["slow"], d["Y"], d["targets"], K=3, p=6, n_iter=N_ITER, burn=BURN, thin=THIN, seed=SEED)
    out = summarise("se_gibbs_closed", names, [d["tcode"][c] for c in names], res, None)
    out.loc[out.series == "__policy__", "series"] = d["indicator"]
    return out, {"draws": res.n_draws, "explosive_kept": res.explosive_kept, "T": len(d["X"]), "N": d["X"].shape[1],
                 "indicator": d["indicator"]}


def main(argv=None) -> None:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=["sweden", "us"])
    a = ap.parse_args(argv)
    warnings.simplefilter("ignore", RuntimeWarning)
    old = pd.read_csv(sw.RESULTS / "gibbs_irf.csv") if (a.only and (sw.RESULTS / "gibbs_irf.csv").exists()) else pd.DataFrame()
    meta = json.loads((sw.RESULTS / "gibbs_meta.json").read_text()) if (a.only and (sw.RESULTS / "gibbs_meta.json").exists()) else {}
    frames = []
    for name, fn, key in (("se_gibbs_closed", sweden, "sweden"), ("us_gibbs", us, "us")):
        if a.only and a.only != key:
            if len(old):
                frames.append(old[old.run == name])
            continue
        df, m = fn()
        frames.append(df)
        meta[name] = {**m, "n_iter": N_ITER, "burn": BURN, "thin": THIN, "seed": SEED}
        print(name, m, flush=True)
    pd.concat(frames, ignore_index=True).round(6).to_csv(sw.RESULTS / "gibbs_irf.csv", index=False)
    (sw.RESULTS / "gibbs_meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    figure()



def figure() -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from src.models.plots_us_bbe import BAND, BLUE, INK, INK2, ORANGE
    g = pd.read_csv(sw.RESULTS / "gibbs_irf.csv")
    us = pd.read_csv(sw.RESULTS / "us_bbe_irfs.csv")
    se = pd.read_csv(sw.RESULTS / "sweden_favar_irf.csv")
    panels = [("us_gibbs", "FEDFUNDS", "US: funds rate, pp"), ("us_gibbs", "INDPRO", "US: industrial production, %"),
              ("us_gibbs", "CPIAUCSL", "US: CPI, %"), ("us_gibbs", "UNRATE", "US: unemployment, pp"),
              ("se_gibbs_closed", "POLICY_RATE", "Sweden: policy rate, pp"), ("se_gibbs_closed", "GDP_IND", "Sweden: GDP indicator, %"),
              ("se_gibbs_closed", "CPIF", "Sweden: CPIF, %"), ("se_gibbs_closed", "LFS_UNEMP_RATE", "Sweden: unemployment, pp")]
    fig, axes = plt.subplots(2, 4, figsize=(13, 6))
    for ax, (run, s, lab) in zip(axes.flat, panels):
        x = g[(g.run == run) & (g.series == s)].set_index("h")
        ax.fill_between(x.index, x.q05, x.q95, color=BAND, alpha=0.7, linewidth=0)
        ax.plot(x.index, x["median"], color=BLUE, lw=1.7, label="one-step (Gibbs), median and 90%")
        if run == "us_gibbs":
            t = us[(us.run == "main") & (us.series == s)].set_index("horizon")
            ax.plot(t.index, t.point, color=ORANGE, lw=1.4, linestyle=(0, (5, 2)), label="two-step, point")
        else:
            t = se[(se.spec == "closed") & (se.series == s)].set_index("h")
            ax.plot(t.index, t.point, color=ORANGE, lw=1.4, linestyle=(0, (5, 2)), label="two-step, point")
        ax.axhline(0, color=INK2, lw=0.7)
        ax.set_title(lab, loc="left")
        ax.set_xticks([0, 12, 24, 36, 48])
    h, l = axes.flat[0].get_legend_handles_labels()
    fig.legend(h, l, loc="upper right", ncol=2, fontsize=8)
    fig.suptitle("One-step Bayesian FAVAR against the two-step estimates", x=0.01, ha="left", fontweight="bold", color=INK)
    fig.text(0.01, 0.005, "US: BBE sample, K = 3, 13 lags. Sweden: no foreign block, compared with the two-step 'closed' run. 500 kept draws of 2000.",
             fontsize=7.5, color=INK2)
    fig.tight_layout(rect=(0, 0.02, 1, 0.93))
    fig.savefig(sw.FIGURES / "gibbs_vs_two_step.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    main()
