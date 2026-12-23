"""FAVAR runs added after the results were known (decisions log, 2026-12-22, point 7). They replace nothing.

    python -m src.models.run_added [--jobs 4]

For the main Swedish run and every run around it:
  fill3        three factors in the gap filling (the configs have eight for Sweden, four for the euro area); for the
               main run also in one panel at a time: fill3_sweden, fill3_euro
  restricted   a bootstrap that rebuilds the euro area series from the euro area states only (bands change, the
               point estimate does not)
For the main Swedish model: pre2015 and post2015, 2001-02 to 2014-12 and 2015-01 to 2026-09.
For the US extension: three factors in the gap filling (the config has eight).
The runs they are compared with are copied into the same files as "as_reported", because the daily run moves
sweden_favar_irf.csv on to newer data and these files stay as they are.

Writes reports/results/added_sweden_irf.csv, added_sweden_meta.json, added_us_extension_irfs.csv,
added_us_extension_meta.json and added_filled_cells.csv. Not part of the daily run.
"""

from __future__ import annotations

import argparse
import copy
import json
import warnings
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from src.fetch.fred_md import add_vintage_option
from src.models import run_sweden_favar as sw
from src.models import run_us_extension as us
from src.models.run_subsample import SPLITS
from src.panel.sweden_panel import build_sweden_panel
from src.report import estimated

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


def added_specs(fcfg: dict, selection: dict, configured: tuple[int, int]) -> dict[str, dict]:
    """configured: factors in the gap filling of the Swedish and of the euro area panel in the configs."""
    specs = swedish_specs(fcfg, selection)
    out = {}
    for name, s in specs.items():
        out[f"{name}|fill3"] = {**s, "fill_factors": (FILL, FILL)}
        if not s.get("no_foreign"):
            out[f"{name}|restricted"] = {**s, "restricted_bootstrap": True}
    out["main|fill3_sweden"] = {**specs["main"], "fill_factors": (FILL, configured[1])}
    out["main|fill3_euro"] = {**specs["main"], "fill_factors": (configured[0], FILL)}
    for name, window in SPLITS.items():
        out[f"main|{name}"] = {**specs["main"], **window, "note": f"main model, {window['start']} to {window['end']}"}
    return out


def one(job: tuple[str, dict]) -> tuple[pd.DataFrame, dict]:
    name, spec = job
    warnings.simplefilter("ignore", RuntimeWarning)
    if name == "us_extension":
        return us.estimate(fill_factors=FILL, vintage=spec.get("vintage"))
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


def filled_cells(inputs) -> pd.DataFrame:
    """The empty cells in the two panels of the main run: the value that the outlier rule took out and the values the filling step puts in,
    with the factors of the configs and with three, in standard deviations from the mean of the series' other months."""
    scfg, ecfg, fcfg, lv, ea = inputs
    frule = sw.foreign_rule(ea, ecfg, scfg["sample"]["start"], scfg["sample"]["end"])
    foreign = frule.loc[frule.passes, "candidate"].iloc[0]
    rows = []
    for name, levels, cfg, own in (("Sweden", lv, scfg, sw.selected_main_spec(fcfg)["indicator"]), ("euro area", ea, ecfg, foreign)):
        panels = {}
        for key, r in (("configured", cfg["panel"]["em_factors"]), ("three", FILL)):
            c = copy.deepcopy(cfg)
            c["sample"].update(scfg["sample"])
            c["policy"] = {**c.get("policy", {}), "exclude_from_panel": [own]}
            c["panel"]["em_factors"] = r
            panels[key] = build_sweden_panel(levels, c)
        P = panels["configured"]
        seen = P.transformed[P.X.columns].loc[P.X.index]
        value = P.outliers.set_index(["date", "series"]).value
        for month, sid in seen.isna().stack().loc[lambda x: x].index:
            z = lambda v: round(float((v - seen[sid].mean()) / seen[sid].std()), 2)      # noqa: B023, E731
            rows.append({"panel": name, "month": month.strftime("%Y-%m"), "series": sid,
                         "taken out": z(value[(month, sid)]) if (month, sid) in value.index else None,      # None: a gap in the source
                         **{f"filled, {k}": z(q.X.loc[month, sid]) for k, q in panels.items()}})
    return pd.DataFrame(rows)


def reported(names: list[str]) -> tuple[pd.DataFrame, dict]:
    """The stored runs the variants are compared with."""
    irf = pd.read_csv(sw.RESULTS / "sweden_favar_irf.csv")
    meta = json.loads((sw.RESULTS / "sweden_favar_meta.json").read_text())
    return (irf[irf.spec.isin(names)].assign(variant="as_reported"),
            {f"{k}|as_reported": {**meta[k], "spec": k, "variant": "as_reported"} for k in names})


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=1)
    add_vintage_option(ap)
    a = ap.parse_args(argv)
    inputs = sw.load_inputs()
    scfg, ecfg, fcfg = inputs[:3]
    filled_cells(inputs).to_csv(sw.RESULTS / "added_filled_cells.csv", index=False)
    selection = json.loads((sw.RESULTS / "sweden_favar_selection.json").read_text())
    jobs = [("us_extension", {"vintage": a.vintage})] + list(added_specs(fcfg, selection, (scfg["panel"]["em_factors"], ecfg["panel"]["em_factors"])).items())
    if a.jobs > 1:
        with ProcessPoolExecutor(a.jobs) as pool:
            done = list(pool.map(one, jobs))
    else:
        done = [one(j) for j in jobs]
    irf_us, meta_us = done[0]
    irf = pd.concat([d[0] for d in done[1:]], ignore_index=True)
    print("largest gap between the restricted runs' point estimates and the stored ones:", check_same_point(irf))
    main_irf, main_meta = reported(list(swedish_specs(fcfg, selection)))
    irf = pd.concat([main_irf, irf], ignore_index=True)
    num = irf.select_dtypes(np.number).columns.difference(["h"])
    irf[num] = irf[num].round(6)
    irf[["spec", "variant"] + [c for c in irf.columns if c not in ("spec", "variant")]].to_csv(sw.RESULTS / "added_sweden_irf.csv", index=False)
    meta = {**main_meta, **{f"{m['spec']}|{m['variant']}": m for _, m in done[1:]}}
    (sw.RESULTS / "added_sweden_meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    stored = pd.read_csv(sw.RESULTS / "us_extension_irfs.csv").assign(variant="as_reported")
    pd.concat([stored, irf_us.assign(variant="fill3")], ignore_index=True).round(5).to_csv(sw.RESULTS / "added_us_extension_irfs.csv", index=False)
    meta_us = {**{f"{k}|as_reported": v for k, v in json.loads((sw.RESULTS / "us_extension_meta.json").read_text()).items()},
               **{f"{k}|fill3": v for k, v in meta_us.items()}}
    (sw.RESULTS / "added_us_extension_meta.json").write_text(json.dumps(meta_us, indent=2, default=str) + "\n")
    estimated.note("added")


if __name__ == "__main__":
    main()
