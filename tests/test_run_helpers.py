import numpy as np
import pandas as pd

from src.models.run_us_bbe import apply_transform_variant, level_responses
from src.panel.us_panel import classify_speed


def test_apply_transform_variant_respects_group_filter():
    tcodes = pd.Series({"TB3MS": 2, "UNRATE": 2, "CPIAUCSL": 6, "M2SL": 6, "INDPRO": 5})
    appendix = pd.DataFrame({"group": {"TB3MS": 6, "UNRATE": 2, "CPIAUCSL": 7, "M2SL": 5, "INDPRO": 1}})
    rules = [{"group": 6, "from_tcode": 2, "to_tcode": 1}, {"from_tcode": 6, "to_tcode": 5}]
    new, changed = apply_transform_variant(tcodes, appendix, rules)
    assert new.to_dict() == {"TB3MS": 1, "UNRATE": 2, "CPIAUCSL": 5, "M2SL": 5, "INDPRO": 5}
    assert set(changed) == {"TB3MS", "CPIAUCSL", "M2SL"}
    assert tcodes["TB3MS"] == 2  # input left unchanged


def test_apply_transform_variant_empty_rules():
    tcodes = pd.Series({"a": 2})
    new, changed = apply_transform_variant(tcodes, pd.DataFrame({"group": {"a": 6}}), [])
    assert new.equals(tcodes) and changed == {}


def test_level_responses_cumulates_and_scales_by_tcode():
    raw = np.ones((4, 3))  # constant response of the transformed series
    out = level_responses(raw, [2, 5, 6])
    np.testing.assert_allclose(out[:, 0], [1, 2, 3, 4])  # rate: cumulate once, pp
    np.testing.assert_allclose(out[:, 1], [100, 200, 300, 400])  # log diff: cumulate once, percent
    np.testing.assert_allclose(out[:, 2], [100, 300, 600, 1000])  # second log diff: twice, percent


def test_level_responses_works_on_bootstrap_draws():
    draws = np.ones((5, 4, 2))
    out = level_responses(draws, [4, 1])
    np.testing.assert_allclose(out[:, :, 0], 100.0)
    np.testing.assert_allclose(out[:, :, 1], 1.0)


def test_classify_speed_with_override():
    groups = pd.Series({"INDPRO": 1, "HOUST": 3, "UMCSENTx": 4, "CPIAUCSL": 7})
    speed = classify_speed(list(groups.index), groups, [1, 2, 4, 7], {"UMCSENTx": "fast"})
    assert speed.to_dict() == {"INDPRO": True, "HOUST": False, "UMCSENTx": False, "CPIAUCSL": True}


def test_apply_transform_variant_series_list_and_credit_untouched():
    tcodes = pd.Series({"M2SL": 6, "BUSLOANS": 6, "CES0600000008": 6, "CPIAUCSL": 6})
    appendix = pd.DataFrame({"group": {"M2SL": 5, "BUSLOANS": 5, "CES0600000008": 2, "CPIAUCSL": 7}})
    rules = [
        {"group": 7, "from_tcode": 6, "to_tcode": 5},
        {"series": ["CES0600000008"], "from_tcode": 6, "to_tcode": 5},
        {"series": ["M2SL"], "from_tcode": 6, "to_tcode": 5},
    ]
    new, changed = apply_transform_variant(tcodes, appendix, rules)
    assert new.to_dict() == {"M2SL": 5, "BUSLOANS": 6, "CES0600000008": 5, "CPIAUCSL": 5}
    assert "BUSLOANS" not in changed


def test_config_hybrid_keeps_credit_and_moves_dividend_yield_to_levels():
    import yaml

    from src.models.run_us_bbe import CONFIG

    cfg = yaml.safe_load(CONFIG.read_text())
    credit = ["BUSLOANS", "REALLN", "NONREVSL", "DTCOLNVHFNM", "DTCTHFNM", "INVEST"]
    tcodes = pd.Series({c: 6 for c in credit} | {"TB3MS": 2, "S&P div yield": 2})
    appendix = pd.DataFrame({"group": {c: 5 for c in credit} | {"TB3MS": 6, "S&P div yield": 8}})
    new, changed = apply_transform_variant(tcodes, appendix, cfg["transforms"]["hybrid"])
    assert set(changed) == {"TB3MS", "S&P div yield"}
    assert new["S&P div yield"] == 1


def test_config_bbe_appendix_uses_series_map_only():
    import yaml

    from src.models.run_us_bbe import BBE_REFERENCE, CONFIG

    cfg = yaml.safe_load(CONFIG.read_text())
    ref = yaml.safe_load(BBE_REFERENCE.read_text())
    tcodes = pd.Series({"UNRATE": 2, "BUSLOANS": 6, "REALLN": 6, "OILPRICEx": 6, "CP3Mx": 2,
                        "UMCSENTx": 2, "CPIAUCSL": 6, "CES3000000008": 6, "CES0600000008": 6})
    appendix = pd.DataFrame({"group": {k: 0 for k in tcodes.index}})
    new, changed = apply_transform_variant(tcodes, appendix, cfg["transforms"]["bbe_appendix"], ref["series_map"])
    # Matched series take BBE's code ...
    assert new[["UNRATE", "BUSLOANS", "CPIAUCSL", "CES3000000008"]].tolist() == [1, 5, 5, 5]
    # ... series BBE do not have keep their FRED-MD code.
    assert new[["REALLN", "OILPRICEx", "CP3Mx", "UMCSENTx", "CES0600000008"]].tolist() == [6, 6, 2, 2, 6]
    assert set(changed) == {"UNRATE", "BUSLOANS", "CPIAUCSL", "CES3000000008"}


def test_series_map_rule_requires_the_map():
    import pytest

    with pytest.raises(ValueError):
        apply_transform_variant(pd.Series({"UNRATE": 2}), pd.DataFrame({"group": {"UNRATE": 2}}),
                                [{"codes_from": "series_map"}])


def test_check_plotted_in_panel_requires_a_reason():
    import pytest

    from src.models.run_us_bbe import check_plotted_in_panel

    class P:
        X = pd.DataFrame(columns=["INDPRO"])

    cfg = {"policy": {"series": "FEDFUNDS"},
           "irf_variables": [{"series": "FEDFUNDS"}, {"series": "INDPRO"}, {"series": "UMCSENTx"}]}
    with pytest.raises(ValueError, match="UMCSENTx"):
        check_plotted_in_panel(P, cfg)
    cfg["irf_variables"][2]["out_of_panel"] = "gaps before 1978"
    assert check_plotted_in_panel(P, cfg) == {"UMCSENTx": "gaps before 1978"}


def test_sd_unit_factors():
    from src.models.run_us_bbe import sd_unit_factors

    idx = pd.period_range("2000-01", periods=60, freq="M").to_timestamp()
    rng = np.random.default_rng(0)
    data = pd.DataFrame({"INDPRO": 100 * np.exp(np.cumsum(0.01 * rng.standard_normal(60))),
                         "UNRATE": 5 + rng.standard_normal(60)}, index=idx)
    cfg = {"samples": {"w": {"start": "2000-03", "end": "2004-12"}}}
    ref = {"variables": {"INDPRO": {"sd_tcode": 5}, "UNRATE": {"sd_tcode": 1}}}
    f = sd_unit_factors(data, cfg, ref, "w")
    sd_ip = np.log(data["INDPRO"]).diff().loc["2000-03":].std()
    assert f["INDPRO"] == pytest_approx(0.01 / sd_ip)  # percent response -> log points -> sd units
    assert f["UNRATE"] == pytest_approx(1 / data["UNRATE"].loc["2000-03":].std())


def pytest_approx(x):
    import pytest

    return pytest.approx(x, rel=1e-12)
