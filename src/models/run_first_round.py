"""Two runs of the first round with the 2-year yield, with the corrected code (decisions log, 2026-12-23, audit finding C1).

    python -m src.models.run_first_round [--jobs 4]

On 18 December 2026 two Swedish runs with the 2-year yield had a largest root below one: the one with lags chosen
by the AIC, which took 2, and the one without the euro area block. The robustness runs of the next day use the
policy rate and replaced both. Here they are estimated again with both fillings of empty cells, the first also with
the restricted bootstrap (see run_added.py). The main model does not depend on them.

The numbers of 18 December are in reports/results/first_round_2026-12-18_irf.csv and _meta.json, taken from commit
8b7b13a. Writes reports/results/first_round_irf.csv and first_round_meta.json. Not part of the daily run.
"""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from src.models import run_sweden_favar as sw
from src.models.open_favar import build_states, select_lag_block
from src.models.run_added import FILL, one
from src.report import estimated


def first_round_specs(fcfg: dict) -> dict[str, dict]:
    """The runs with every variant, named "run|variant" as in run_added.py."""
    base = {**fcfg["main"], "targets": fcfg["targets"]}
    out = {}
    for r in fcfg["first_round"]:
        spec = {**base, **{k: v for k, v in r.items() if k != "name"}}
        out[f"{r['name']}|corrected"] = spec
        out[f"{r['name']}|fill3"] = {**spec, "fill_factors": (FILL, FILL)}
        if not spec.get("no_foreign"):
            out[f"{r['name']}|restricted"] = {**spec, "restricted_bootstrap": True}
    return out


def aic_choice(spec: dict, inputs) -> tuple[int, list[float]]:
    """The number of lags the AIC picks from 1 to 6, the way the run of 18 December got its two."""
    scfg, ecfg, _, lv, ea = inputs
    frule = sw.foreign_rule(ea, ecfg, scfg["sample"]["start"], scfg["sample"]["end"])
    d = sw.prepare(spec, scfg, ecfg, lv, ea, frule)
    st = build_states(d["Zd"], d["slow"], d["Y"], d["Zf"], d["Yf"], spec["K"], spec["Kf"])
    p, crit = select_lag_block(st.S, 6, st.n_foreign, "aic")
    return p, [round(float(v), 4) for v in crit]


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=1)
    a = ap.parse_args(argv)
    inputs = sw.load_inputs()
    jobs = first_round_specs(inputs[2])
    aic = {}
    for name in ("first_round_p2|corrected", "first_round_p2|fill3"):
        aic[name] = aic_choice(jobs[name], inputs)
        p = aic[name][0]
        if p != jobs[name]["p"]:      # the run as it was specified on 18 December has the lags of the AIC, so it is reported as well
            jobs[name.replace("_p2", "_aic")] = {**jobs[name], "p": p, "note": f"first round: 2-year yield, {p} lags (chosen by AIC now)"}
    with ProcessPoolExecutor(a.jobs) as pool:
        done = list(pool.map(one, jobs.items()))
    irf = pd.concat([d[0] for d in done], ignore_index=True)
    num = irf.select_dtypes(np.number).columns.difference(["h"])
    irf[num] = irf[num].round(6)
    irf[["spec", "variant"] + [c for c in irf.columns if c not in ("spec", "variant")]].to_csv(sw.RESULTS / "first_round_irf.csv", index=False)
    meta = {name: m for name, (_, m) in zip(jobs, done)}
    for name, (p, crit) in aic.items():
        meta[name].update({"aic_choice": p, "aic": crit})
    (sw.RESULTS / "first_round_meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    estimated.note("first_round")


if __name__ == "__main__":
    main()
