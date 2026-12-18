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
