"""Backlog: one-step Bayesian FAVAR (Gibbs sampling) as a robustness check on the two-step results.

    python -m src.models.run_gibbs

US: BBE sample and main specification (K = 3, 13 lags), funds rate as indicator.
Sweden: the main Swedish specification without the foreign block (K = 3, 6 lags, 2-year yield),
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
    spec = {**fcfg["main"], "targets": fcfg["targets"], "no_foreign": True}
    d = sw.prepare(spec, scfg, ecfg, lv, ea, frule)
    names = list(d["targets"].columns)
    res = gibbs_favar(d["Zd"], d["slow"], d["Y"], d["targets"], K=3, p=6, n_iter=N_ITER, burn=BURN, thin=THIN, seed=SEED)
    out = summarise("se_gibbs_closed", names, [d["tcode"][c] for c in names], res, None)
    out.loc[out.series == "__policy__", "series"] = d["indicator"]
    return out, {"draws": res.n_draws, "explosive_kept": res.explosive_kept, "T": len(d["X"]), "N": d["X"].shape[1]}


def main() -> None:
    warnings.simplefilter("ignore", RuntimeWarning)
    frames, meta = [], {}
    for name, fn in (("se_gibbs_closed", sweden), ("us_gibbs", us)):
        df, m = fn()
        frames.append(df)
        meta[name] = {**m, "n_iter": N_ITER, "burn": BURN, "thin": THIN, "seed": SEED}
        print(name, m, flush=True)
    pd.concat(frames, ignore_index=True).round(6).to_csv(sw.RESULTS / "gibbs_irf.csv", index=False)
    (sw.RESULTS / "gibbs_meta.json").write_text(json.dumps(meta, indent=2) + "\n")


if __name__ == "__main__":
    main()
