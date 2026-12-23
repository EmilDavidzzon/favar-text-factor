"""One-step Bayesian FAVAR (Gibbs sampling) as a robustness check on the two-step results.

    python -m src.models.run_gibbs [--only sweden|us] [--jobs 4]

US: BBE sample and main specification (K = 3, 13 lags), funds rate as indicator.
Sweden: the main Swedish specification (the one selected by the stability rule) without the foreign block,
compared with the two-step "closed" robustness run, since the sampler has no block-exogenous
foreign block.

Four chains per model, each 2000 iterations, the first 1000 burned, every second kept (500 draws), pooled.
The main runs (us_gibbs, se_gibbs_closed) use the backward draw that BBE describe; the runs that end in
"_exact" use the exact joint draw of the factors and are a check (src/models/gibbs_favar.py). The split R-hat
of every response is in gibbs_irf.csv. Decisions log, 2026-12-22, point 3 (B1). With the exact draw the Swedish
chains need more iterations (LONGER; decisions log of the same day). --jobs runs chains side by side and changes
no number: every chain has its own seed.
"""

from __future__ import annotations

import json
import warnings
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
import yaml

from src.models import run_sweden_favar as sw
from src.models.gibbs_favar import gibbs_favar
from src.models.open_favar import standardize_cols
from src.report import estimated

N_ITER, BURN, THIN, SEED, CHAINS = 2000, 1000, 2, 20261218, 4
# iterations, burn-in and thinning of runs whose chains had not settled on one distribution after N_ITER iterations
LONGER = {"se_gibbs_closed_exact": (10000, 2000, 4)}


def split_rhat(draws: np.ndarray) -> np.ndarray:
    """Gelman-Rubin R-hat of chains x draws (x anything), every chain split into two halves."""
    n = draws.shape[1] // 2
    x = np.concatenate([draws[:, :n], draws[:, n:2 * n]])
    within = x.var(axis=1, ddof=1).mean(axis=0)
    between = x.mean(axis=1).var(axis=0, ddof=1)      # B / n
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.sqrt((n - 1) / n + between / within)


def summarise(run, names, levels, policy, bands=(0.05, 0.5, 0.95)):
    """levels: chains x draws x (H+1) x series; policy: chains x draws x (H+1). Quantiles of the pooled draws."""
    rows = []
    for j, c in enumerate(names + ["__policy__"]):
        d = levels[..., j] if j < len(names) else policy
        q = np.quantile(d.reshape(-1, d.shape[-1]), bands, axis=0)
        rhat = split_rhat(d)
        for h in range(d.shape[-1]):
            rows.append({"run": run, "series": c, "h": h, "q05": q[0, h], "median": q[1, h], "q95": q[2, h], "rhat": rhat[h]})
    return pd.DataFrame(rows)


def us_data(vintage: str | None = None) -> dict:
    from src.fetch import fred_md
    from src.models.run_us_bbe import BBE_REFERENCE, CONFIG, apply_transform_variant
    from src.panel.us_panel import build_us_panel
    cfg = yaml.safe_load(CONFIG.read_text())
    ref = yaml.safe_load(BBE_REFERENCE.read_text())
    data, tcodes = fred_md.load_current(vintage=vintage)
    appendix = fred_md.match_appendix(data.columns, fred_md.load_appendix())
    tc, _ = apply_transform_variant(tcodes, appendix, cfg["transforms"]["bbe_appendix"], ref["series_map"])
    P = build_us_panel(data, tc, appendix, cfg, "bbe")
    names = [v["series"] for v in cfg["irf_variables"] if v["series"] != "FEDFUNDS"]
    return {"Z": standardize_cols(P.X.to_numpy()), "slow": P.slow.reindex(P.X.columns).to_numpy(), "Y": P.policy.to_numpy(),
            "targets": P.transformed[names].reindex(P.X.index).to_numpy(float), "K": 3, "p": 13, "names": names,
            "codes": [int(tc[n]) for n in names], "indicator": "FEDFUNDS"}


def sweden_data() -> dict:
    inputs = sw.load_inputs()
    scfg, ecfg, fcfg, lv, ea = inputs
    frule = sw.foreign_rule(ea, ecfg, scfg["sample"]["start"], scfg["sample"]["end"])
    spec = {**sw.selected_main_spec(fcfg), "no_foreign": True}   # main specification under the stability rule
    spec.pop("instrument", None)
    d = sw.prepare(spec, scfg, ecfg, lv, ea, frule)
    names = list(d["targets"].columns)
    return {"Z": d["Zd"], "slow": d["slow"], "Y": d["Y"], "targets": np.asarray(d["targets"], float), "K": 3, "p": 6, "names": names,
            "codes": [d["tcode"][c] for c in names], "indicator": d["indicator"]}


def one_chain(d: dict, seed: int, backward: str, n_iter: int = N_ITER, burn: int = BURN, thin: int = THIN):
    warnings.simplefilter("ignore", RuntimeWarning)
    r = gibbs_favar(d["Z"], d["slow"], d["Y"], d["targets"], K=d["K"], p=d["p"], n_iter=n_iter, burn=burn, thin=thin,
                    seed=seed, backward=backward)
    return sw.to_levels(r.irf_draws, d["codes"]), r.policy_draws, r.explosive_kept


def main(argv=None) -> None:
    import argparse

    from src.fetch.fred_md import add_vintage_option
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=["sweden", "us"])
    ap.add_argument("--jobs", type=int, default=1)
    add_vintage_option(ap)
    a = ap.parse_args(argv)
    warnings.simplefilter("ignore", RuntimeWarning)
    old = pd.read_csv(sw.RESULTS / "gibbs_irf.csv") if (a.only and (sw.RESULTS / "gibbs_irf.csv").exists()) else pd.DataFrame()
    meta = json.loads((sw.RESULTS / "gibbs_meta.json").read_text()) if (a.only and (sw.RESULTS / "gibbs_meta.json").exists()) else {}
    seeds = [SEED + i for i in range(CHAINS)]
    frames = []
    with ProcessPoolExecutor(a.jobs) as pool:
        for name, data, key in (("se_gibbs_closed", sweden_data, "sweden"), ("us_gibbs", us_data, "us")):
            runs = {name: "bbe", name + "_exact": "exact"}
            if a.only and a.only != key:
                if len(old):
                    frames.append(old[old.run.isin(runs)])
                continue
            d = data(a.vintage) if key == "us" else data()
            length = {r: LONGER.get(r, (N_ITER, BURN, THIN)) for r in runs}
            jobs = {r: [pool.submit(one_chain, d, s, how, *length[r]) for s in seeds] for r, how in runs.items()}
            for r, how in runs.items():
                res = [j.result() for j in jobs[r]]
                df = summarise(r, d["names"], np.stack([x[0] for x in res]), np.stack([x[1] for x in res]))
                df.loc[df.series == "__policy__", "series"] = d["indicator"]
                frames.append(df)
                rh = df.rhat.dropna()     # the policy rate's own response on impact is fixed at 0.25, so it has no R-hat
                meta[r] = {"draws": int(sum(x[0].shape[0] for x in res)), "explosive_kept": int(sum(x[2] for x in res)),
                           "T": len(d["Z"]), "N": d["Z"].shape[1], "indicator": d["indicator"], "backward_draw": how,
                           "chains": CHAINS, "seeds": seeds, **dict(zip(("n_iter", "burn", "thin"), length[r])),
                           "rhat_max": round(float(rh.max()), 3), "rhat_share_above_1.1": round(float((rh > 1.1).mean()), 3)}
                print(r, meta[r], flush=True)
    pd.concat(frames, ignore_index=True).round(6).to_csv(sw.RESULTS / "gibbs_irf.csv", index=False)
    (sw.RESULTS / "gibbs_meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    estimated.note("one_step")
    figure()


def figure() -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from src.models.plots_us_bbe import AQUA, BAND, BLUE, INK, INK2, ORANGE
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
        e = g[(g.run == run + "_exact") & (g.series == s)].set_index("h")
        ax.plot(e.index, e["median"], color=AQUA, lw=1.4, linestyle=(0, (1.5, 1.5)), label="one-step, exact draw, median")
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
    fig.legend(h, l, loc="upper left", bbox_to_anchor=(0.003, 0.955), ncol=3, fontsize=10, frameon=False)
    fig.suptitle("One-step Bayesian FAVAR against the two-step estimates", x=0.01, ha="left", fontweight="bold", color=INK)
    fig.text(0.01, 0.005, "US: BBE sample, K = 3, 13 lags. Sweden: no foreign block, compared with the two-step 'closed' run. "
             "Four chains per run.",
             fontsize=10, color=INK2)
    fig.tight_layout(rect=(0, 0.02, 0.995, 0.97))
    fig.savefig(sw.FIGURES / "gibbs_vs_two_step.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    main()
