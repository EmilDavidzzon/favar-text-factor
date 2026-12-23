"""The runs of 18 December 2026 with the 2-year yield and a root below one (audit finding C1)."""

import json

import pandas as pd

from src.models import run_first_round as F
from src.models import run_sweden_favar as sw


def stored():
    return (pd.read_csv(sw.RESULTS / "first_round_2026-12-18_irf.csv"),
            json.loads((sw.RESULTS / "first_round_2026-12-18_meta.json").read_text()))


def test_the_settings_are_those_of_18_december():
    scfg, _, fcfg = sw.load_configs()
    _, then = stored()
    specs = F.first_round_specs(fcfg)
    assert set(then) == {r["name"] for r in fcfg["first_round"]} | set(F.SPEECHES.values())
    for name, old in then.items():
        if name in F.SPEECHES.values():
            continue
        s = specs[f"{name}|corrected"]
        assert {k: s[k] for k in ("indicator", "K", "Kf", "p", "n_boot", "seed")} == {k: old[k] for k in ("indicator", "K", "Kf", "p", "n_boot", "seed")}
        assert [s.get("start", scfg["sample"]["start"]), s.get("end", scfg["sample"]["end"])] == old["sample"]
        assert bool(s.get("no_foreign")) == (old["foreign_indicator"] is None)


def test_both_fillings_and_the_restricted_bootstrap_only_with_a_euro_area_block():
    specs = F.first_round_specs(sw.load_configs()[2])
    assert set(specs) == {"first_round_p2|corrected", "first_round_p2|fill3", "first_round_p2|restricted",
                          "first_round_closed|corrected", "first_round_closed|fill3"}
    for name, s in specs.items():
        assert s.get("fill_factors") == ((3, 3) if name.endswith("fill3") else None)
        assert bool(s.get("restricted_bootstrap")) == name.endswith("restricted")


def test_the_runs_with_speeches_have_the_settings_of_18_december():
    _, then = stored()
    now = json.loads((sw.RESULTS / "first_round_meta.json").read_text())
    for name in F.SPEECHES.values():
        for variant in ("corrected", "fill3"):
            m = now[f"{name}|{variant}"]
            assert {k: m[k] for k in ("indicator", "state_names", "T", "p", "n_boot", "seed", "sample")} == {k: then[name][k] for k in ("indicator", "state_names", "T", "p", "n_boot", "seed", "sample")}
        assert then[name]["indicator"] == "GVB_2Y" and "TEXT_RIKSBANK" in then[name]["state_names"]


def test_they_are_not_candidates_and_not_in_the_daily_run():
    fcfg = sw.load_configs()[2]
    names = {r["name"] for r in fcfg["first_round"]}
    assert not names & {c["name"] for c in fcfg["main_candidates"] + [fcfg["original"]] + fcfg["robustness"]}
    assert "first_round" not in (sw.REPO / "src" / "automation" / "daily.py").read_text()


def test_the_numbers_of_18_december_are_the_ones_quoted():
    irf, meta = stored()
    assert {k: m["point_max_root"] for k, m in meta.items()} == {"first_round_p2": 0.9936, "first_round_closed": 0.9755,
                                                                 "first_round_speeches": 0.9974, "first_round_speeches_after": 0.9974}
    x = irf.set_index(["spec", "series", "h"]).sort_index()
    kix = x.loc[("first_round_p2", "KIX")]
    assert kix.index[kix.q95 < 0].tolist() == list(range(1, 49)) and round(kix.point[12], 2) == -1.39 and round(kix.point[24], 2) == -2.69
    for s in ("GDP_IND", "IP_BD"):
        y = x.loc[("first_round_closed", s)]
        assert y.index[y.q05 > 0].tolist() == [1, 2, 3, 4, 5] and not (y.q95 < 0).any()
    text = x.loc[("first_round_speeches", "KIX")]
    assert text.index[text.q95 < 0].tolist() == list(range(6, 49))
