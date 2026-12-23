"""Backlog: sub-sample stability of the Swedish responses, before and after 2015.

    python -m src.models.run_subsample

Same specification as the main Swedish run (RUNBOOK section 5), estimated separately on
2001-02 to 2014-12 and 2015-01 to 2026-09. Split at January 2015; the policy rate went below zero in February 2015.
Short samples: 6 lags with 7 states leave about 90 to 120 degrees of freedom per equation.
"""

from __future__ import annotations

import json
import warnings

import pandas as pd

from src.models import run_sweden_favar as sw
from src.report import estimated

SPLITS = {"pre2015": {"start": "2001-02", "end": "2014-12"}, "post2015": {"start": "2015-01", "end": "2026-09"}}


def main() -> None:
    warnings.simplefilter("ignore", RuntimeWarning)
    inputs = sw.load_inputs()
    scfg, ecfg, fcfg, lv, ea = inputs
    frule = sw.foreign_rule(ea, ecfg, scfg["sample"]["start"], scfg["sample"]["end"])
    base = {**fcfg["main"], "targets": fcfg["targets"]}
    frames, metas = [], {}
    for name, s in SPLITS.items():
        irf, meta = sw.run_spec(name, {**base, **s, "note": f"sub-sample {s['start']} to {s['end']}"}, inputs, frule, base["n_boot"])
        frames.append(irf)
        metas[name] = meta
        print(name, meta["T"], meta["p"], meta["policy_shock_share"], meta["point_max_root"], flush=True)
    main_irf = pd.read_csv(sw.RESULTS / "sweden_favar_irf.csv")
    # compare with the first main run (2-year yield), the specification the sub-samples belong to
    ref = main_irf[main_irf.spec == "first_main_gvb2y"].assign(spec="main")
    irf = pd.concat([ref] + frames, ignore_index=True)
    irf[irf.spec != "main"].round(6).to_csv(sw.RESULTS / "sweden_favar_subsample_irf.csv", index=False)
    (sw.RESULTS / "sweden_favar_subsample_meta.json").write_text(json.dumps(metas, indent=2) + "\n")
    estimated.note("sub_samples")
    sw.robustness_figure(irf, list(SPLITS), {k: sw.RUN_LABELS.get(k, k) for k in SPLITS}, sw.FIGURES / "sweden_favar_subsample.png",
                         "Sweden, 2-year yield as indicator: sub-samples before and after 2015", main_label="first run, full sample")


if __name__ == "__main__":
    main()
