"""Numbers that the report's texts take from the result files (src/report/generate.py) and the dates of the estimates."""

import json
import re

import numpy as np
import pandas as pd
import pytest
import yaml

from src.report import estimated, generate as G


@pytest.fixture
def gen(tmp_path, monkeypatch):
    """The generator writing into an empty folder, with an empty list of macros."""
    monkeypatch.setattr(G, "GEN", tmp_path)
    monkeypatch.setattr(G, "macros", {})
    return tmp_path


# ---------------------------------------------------------------------------- numbers in the texts
@pytest.mark.parametrize("value, printed", [
    ("-0.41", r"\ensuremath{-}0.41"),
    ("+0.41", "+0.41"),
    ("-0.45 to -0.03", r"\ensuremath{-}0.45 to \ensuremath{-}0.03"),
    ("$-$61,243", "$-$61,243"),                      # already set as a minus sign
    ("2013-01", "2013-01"), ("e7ffea97-2921", "e7ffea97-2921"),
    ("Bai-Ng 2-year", "Bai-Ng 2-year"),
])
def test_a_negative_number_gets_a_minus_sign_and_a_hyphen_stays(gen, value, printed):
    G.mac("someNumber", value)
    assert G.macros["someNumber"] == printed


def test_macro_names_are_letters_only(gen):
    with pytest.raises(ValueError):
        G.mac("two2", 1)


def test_months_in_which_a_band_excludes_zero():
    lower = [-1, 0.1, 0.2, -1, -3, -3]
    upper = [1, 1, 1, 0, -1, -2]
    assert G.outside_zero(lower, upper) == ("4 to 5", "1 to 2")        # a band that ends at zero contains it
    assert G.outside_zero([-1, -1], [1, 1]) == ("none", "none")


# ---------------------------------------------------------------------------- the published US figure
def test_figure_readings_cover_the_comparable_series():
    ref = yaml.safe_load((G.REPO / "config" / "bbe_reference.yaml").read_text())
    comparable = {s for s, v in ref["variables"].items() if v["same_transformation"]} - {"FEDFUNDS"}
    assert set(ref["figure1"]) == comparable
    for s, b in ref["figure1"].items():
        assert 0 <= b["month"] <= 48 and b["lowest"] <= b["after_48"], s
        for a, z in b["below"] + b["above"]:
            assert 0 <= a <= z <= 48, s


def months_in(text: str) -> list[int]:
    """"0, 2 to 4" as the months 0, 2, 3 and 4."""
    parts = [] if text == "none" else [p.split(" to ") for p in text.split(", ")]
    return [h for p in parts for h in range(int(p[0]), int(p[-1]) + 1)]


def test_table_of_bands_uses_our_response_in_their_units(gen):
    meta = json.loads((G.RES / "us_bbe_meta.json").read_text())
    r2, irf = pd.read_csv(G.RES / "us_bbe_r2.csv"), pd.read_csv(G.RES / "us_bbe_irfs.csv")
    G.us_figure_one(meta, r2, irf)
    x = irf[(irf.run == "main") & (irf.series == "INDPRO")].sort_values("horizon")
    sd = meta["sd_units"]["INDPRO"]
    minus = lambda s: s.replace(r"\ensuremath{-}", "-")      # noqa: E731
    assert float(minus(G.macros["usIpSd"])) == pytest.approx(x.point.min() * sd, abs=0.005)
    assert G.macros["usIpSdMonth"] == str(x.point.to_numpy().argmin())
    assert months_in(G.macros["usIpBelow"]) == [h for h, up in zip(x.horizon, x.upper) if up < 0]
    assert G.macros["bbeIpBelow"] == "2 to 23" and G.macros["bbeCpiBelow"] == "none"
    assert (gen / "tab_us_bands.tex").exists()


# ---------------------------------------------------------------------------- counts behind the data section
def test_counts_are_those_of_the_file(gen):
    d = json.loads((G.RES / "disclosures.json").read_text())
    G.counts()
    s, rows = d["speeches"], (gen / "tab_text_items.tex").read_text().splitlines()
    share = lambda x: f"{100 * x:.0f}"      # noqa: E731
    printed = lambda name: G.macros[name].split("\\")[0].split()[0]      # noqa: E731
    for inst, (tag, _) in G.BANKS.items():
        kinds = s["kinds"][inst]
        n = sum(kinds.values())
        assert n == s["items"][inst]
        assert any(f"{n:,}" in r and f"{kinds['speech']:,}" in r for r in rows), inst
        assert printed("spOtherShare" + tag) == share(1 - kinds["speech"] / n)
    assert printed("spNoMatchShare") == share(s["no_match"] / s["in_monthly_means"])
    assert printed("lpCover") == share(d["bands"]["mean"])


def counts_from(changed: dict, tmp_path, monkeypatch) -> None:
    res = tmp_path / "results"
    res.mkdir()
    (res / "disclosures.json").write_text(json.dumps(changed))
    monkeypatch.setattr(G, "RES", res)
    G.counts()


def test_counts_stop_when_a_sentence_would_no_longer_be_true(gen, tmp_path, monkeypatch):
    d = json.loads((G.RES / "disclosures.json").read_text())
    d["speeches"]["no_match_labels"] = {"neutral": 46, "hawkish": 1}
    with pytest.raises(ValueError, match="neutral"):
        counts_from(d, tmp_path, monkeypatch)


def test_counts_stop_when_other_forecasting_models_explode(gen, tmp_path, monkeypatch):
    """The appendix names, for May and June 2020, the targets for which each US model of the pair has a root above 1."""
    d = json.loads((G.RES / "disclosures.json").read_text())
    d["pair_roots"]["2020-06"]["inflation"]["FAVAR_97"] = 1.02
    with pytest.raises(ValueError, match="explode"):
        counts_from(d, tmp_path, monkeypatch)


def test_new_speeches_without_a_tone_are_counted_and_do_not_stop_the_report(gen, tmp_path, monkeypatch):
    """README tells readers to run the speech step with --no-finbert, which leaves speeches of recent days without a tone."""
    G.counts()
    assert G.macros["spNoTone"] == ""
    d = json.loads((G.RES / "disclosures.json").read_text())
    d["speeches"]["english_without_tone"] = 3
    counts_from(d, tmp_path, monkeypatch)
    assert "3 of the English ones" in G.macros["spNoTone"]


# ---------------------------------------------------------------------------- when the models were estimated
def test_note_writes_the_real_day_and_keeps_the_others(tmp_path):
    f = tmp_path / "estimated.json"
    f.write_text(json.dumps({"us_replication": "2026-12-01", "sweden_favar": "2026-12-01"}))
    estimated.note("sweden_favar", f)
    dates = json.loads(f.read_text())
    assert dates["us_replication"] == "2026-12-01"
    assert dates["sweden_favar"] == pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%d")
    with pytest.raises(ValueError):
        estimated.note("no such part", f)


def test_a_model_script_run_by_a_test_leaves_the_committed_dates_alone():
    committed = G.REPO / "reports" / "results" / "estimated.json"
    before = committed.read_text()
    estimated.note("one_step")
    assert committed.read_text() == before
    assert json.loads(estimated.FILE.read_text())["one_step"] == pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%d")


def test_the_frozen_runner_does_not_change_the_recorded_day():
    """tools/frozen.py sets the date of every module that asks for dt.date.today(). The day of an estimation must be the
    real one, so this module may not contain that call."""
    src = (G.REPO / "src" / "report" / "estimated.py").read_text()
    assert "date.today" not in src


def test_sentence_names_every_group_once_oldest_day_first():
    dates = {p: "2026-12-22" for p in estimated.PARTS} | {"sweden_favar": "2027-01-15", "us_replication": "2026-12-30"}
    s = estimated.sentence(dates)
    for name in estimated.PARTS.values():
        assert s.count(name) == 1
    assert s.index("22 December 2026") < s.index("30 December 2026") < s.index("15 January 2027")
    assert estimated.main_date(dates) == "15 January 2027"
    with pytest.raises(ValueError, match="differ"):
        estimated.sentence({k: v for k, v in dates.items() if k != "one_step"})


def test_every_model_script_records_its_day():
    """A script that writes model results without a note would leave an old date in the report."""
    scripts = {"us_replication": "run_us_bbe", "sweden_favar": "run_sweden_favar", "local_projections": "run_lp", "speech_favar": "run_text_favar",
               "us_extension": "run_us_extension", "one_step": "run_gibbs", "sub_samples": "run_subsample", "first_round": "run_first_round", "added": "run_added"}
    assert set(scripts) == set(estimated.PARTS)
    for part, script in scripts.items():
        src = (G.REPO / "src" / "models" / f"{script}.py").read_text()
        assert len(re.findall(rf"estimated\.note\(\"{part}\"\)", src)) == 1, script


def test_committed_dates_cover_every_part():
    dates = json.loads(estimated.FILE.read_text())
    assert estimated.sentence(dates)


# ---------------------------------------------------------------------------- the US model with speeches
def test_us_speech_model_macros_match_the_file(gen):
    G.speech_model_us()
    x = pd.read_csv(G.RES / "text_favar_irf.csv").query("spec == 'us_no_text' and series == 'INDPRO'").sort_values("h")
    assert float(G.macros["ustxIpYear"].replace(r"\ensuremath{-}", "-")) == pytest.approx(x.point.iloc[12], abs=0.005)      # its sign may change
    q = pd.read_csv(G.RES / "added_fc_pair.csv")
    cells = q[q["sample"] == "all"]
    assert G.macros["pairAbove"] == str(int((cells.FAVAR_97 > 1).sum())) and G.macros["pairCells"] == str(len(cells))
    assert np.isfinite(cells.FAVAR_97).all()
