"""FAVAR runs added after the results were known (decisions log, 2026-12-22, point 7). They replace nothing.

    python -m src.models.run_added [--jobs 4]

For the main Swedish run and every run around it:
  fill3        three factors in the gap filling (the configs have eight for Sweden, four for the euro area)
  restricted   a bootstrap that rebuilds the euro area series from the euro area states only (bands change, the
               point estimate does not)
For the main Swedish model: pre2015 and post2015, 2001-02 to 2014-12 and 2015-01 to 2026-09.
For the US extension: three factors in the gap filling (the config has eight).

Writes reports/results/added_sweden_irf.csv, added_sweden_meta.json, added_us_extension_irfs.csv and
added_us_extension_meta.json. Not part of the daily run.
"""

from __future__ import annotations

import argparse
import json
import warnings
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from src.models import run_sweden_favar as sw
from src.models import run_us_extension as us
from src.models.run_subsample import SPLITS

FILL = 3


def swedish_specs(fcfg: dict, selection: dict) -> dict[str, dict]:
    """The runs of run_sweden_favar.main under the names they have there."""
    base = {**fcfg["main"], "targets": fcfg["targets"]}
    main = sw.selected_main_spec(fcfg)
    out = {"main": main}
    ran = [c["candidate"] for c in selection["candidates"] if c["candidate"] != selection["selected"]]
    for c in [c for c in fcfg["main_candidates"] if c["name"] in ran] + [fcfg["original"]]:
        out[c["name"]] = {**base, **{k: v for k, v in c.items() if k != "name"}}
    for r in fcfg["robustness"]:
        spec = {**main, **{k: v for k, v in r.items() if k != "name"}}
        if r.get("fixed_indicator"):
            spec.pop("instrument", None)
        out[r["name"]] = spec
    return out


def added_specs(fcfg: dict, selection: dict) -> dict[str, dict]:
    specs = swedish_specs(fcfg, selection)
    out = {}
    for name, s in specs.items():
        out[f"{name}|fill3"] = {**s, "fill_factors": FILL}
        if not s.get("no_foreign"):
            out[f"{name}|restricted"] = {**s, "restricted_bootstrap": True}
    for name, window in SPLITS.items():
        out[f"main|{name}"] = {**specs["main"], **window, "note": f"main model, {window['start']} to {window['end']}"}
    return out


def one(job: tuple[str, dict]) -> tuple[pd.DataFrame, dict]:
    name, spec = job
    warnings.simplefilter("ignore", RuntimeWarning)
    if name == "us_extension":
        return us.estimate(fill_factors=FILL)
    inputs = sw.load_inputs()
    scfg, ecfg = inputs[0], inputs[1]
    frule = sw.foreign_rule(inputs[4], ecfg, scfg["sample"]["start"], scfg["sample"]["end"])
    irf, meta = sw.run_spec(name, spec, inputs, frule, spec["n_boot"])
    run, variant = name.split("|")
    print(f"{name}: root {meta['point_max_root']} explosive draws {meta['draws_max_root_above_1']:.2f}", flush=True)
    return irf.assign(spec=run, variant=variant), {**meta, "spec": run, "variant": variant}


def check_same_point(irf: pd.DataFrame) -> float:
    """The restricted bootstrap must leave every point estimate where run_sweden_favar has it."""
    key = ["spec", "series", "h"]
    stored = pd.read_csv(sw.RESULTS / "sweden_favar_irf.csv").set_index(key).point
    new = irf[irf.variant == "restricted"].set_index(key).point
    gap = float((new - stored.reindex(new.index)).abs().max())
    if not gap < 1e-5:
        raise RuntimeError(f"the restricted runs do not reproduce the stored point estimates (largest gap {gap:.2g})")
    return gap


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=1)
    a = ap.parse_args(argv)
    fcfg = sw.load_inputs()[2]
    selection = json.loads((sw.RESULTS / "sweden_favar_selection.json").read_text())
    jobs = [("us_extension", {})] + list(added_specs(fcfg, selection).items())
    if a.jobs > 1:
        with ProcessPoolExecutor(a.jobs) as pool:
            done = list(pool.map(one, jobs))
    else:
        done = [one(j) for j in jobs]
    irf_us, meta_us = done[0]
    irf = pd.concat([d[0] for d in done[1:]], ignore_index=True)
    print("largest gap between the restricted runs' point estimates and the stored ones:", check_same_point(irf))
    num = irf.select_dtypes(np.number).columns.difference(["h"])
    irf[num] = irf[num].round(6)
    irf[["spec", "variant"] + [c for c in irf.columns if c not in ("spec", "variant")]].to_csv(sw.RESULTS / "added_sweden_irf.csv", index=False)
    (sw.RESULTS / "added_sweden_meta.json").write_text(json.dumps({f"{m['spec']}|{m['variant']}": m for _, m in done[1:]}, indent=2) + "\n")
    irf_us.round(5).to_csv(sw.RESULTS / "added_us_extension_irfs.csv", index=False)
    (sw.RESULTS / "added_us_extension_meta.json").write_text(json.dumps(meta_us, indent=2, default=str) + "\n")


if __name__ == "__main__":
    main()
