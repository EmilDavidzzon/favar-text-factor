import numpy as np
import pandas as pd
import pytest

from src.panel import transforms as tr

IDX = pd.period_range("2000-01", periods=5, freq="M").to_timestamp()
X = pd.Series([100.0, 102.0, 101.0, 105.0, 110.0], index=IDX, name="x")


def _nan(n):
    return [np.nan] * n


@pytest.mark.parametrize(
    "tcode, expected",
    [
        (1, [100.0, 102.0, 101.0, 105.0, 110.0]),
        (2, _nan(1) + [2.0, -1.0, 4.0, 5.0]),
        (3, _nan(2) + [-3.0, 5.0, 1.0]),
        (4, list(np.log([100.0, 102.0, 101.0, 105.0, 110.0]))),
        (5, _nan(1) + list(np.diff(np.log([100.0, 102.0, 101.0, 105.0, 110.0])))),
        (6, _nan(2) + list(np.diff(np.log([100.0, 102.0, 101.0, 105.0, 110.0]), n=2))),
        (7, _nan(2) + [101 / 102 - 102 / 100, 105 / 101 - 101 / 102, 110 / 105 - 105 / 101]),
    ],
)
def test_transform_series_matches_hand_calculation(tcode, expected):
    out = tr.transform_series(X, tcode)
    np.testing.assert_allclose(out.to_numpy(), expected, rtol=1e-12, equal_nan=True)
    assert out.index.equals(X.index)
    assert out.name == "x"


def test_unknown_tcode_raises():
    with pytest.raises(ValueError):
        tr.transform_series(X, 8)


def test_log_of_nonpositive_values_is_nan_with_warning():
    s = pd.Series([1.0, 0.0, -2.0, 4.0], name="bad")
    with pytest.warns(RuntimeWarning, match="non-positive"):
        out = tr.transform_series(s, 4)
    assert out.isna().tolist() == [False, True, True, False]


def test_transform_panel_uses_each_columns_tcode():
    data = pd.DataFrame({"a": X, "b": X * 2})
    tcodes = pd.Series({"a": 2, "b": 5})
    out = tr.transform_panel(data, tcodes)
    pd.testing.assert_series_equal(out["a"], tr.transform_series(data["a"], 2))
    pd.testing.assert_series_equal(out["b"], tr.transform_series(data["b"], 5))


def test_transform_panel_requires_tcode_for_every_column():
    with pytest.raises(KeyError):
        tr.transform_panel(pd.DataFrame({"a": X, "c": X}), pd.Series({"a": 1}))


def test_outlier_rule_flags_only_extreme_points():
    rng = np.random.default_rng(0)
    panel = pd.DataFrame(rng.standard_normal((300, 3)), columns=list("abc"))
    panel.iloc[50, 1] = 100.0  # far beyond 10 IQR (IQR of N(0,1) is about 1.35)
    panel.iloc[60, 2] = np.nan
    cleaned, mask = tr.remove_outliers(panel)
    assert mask.to_numpy().sum() == 1
    assert mask.iloc[50, 1]
    assert np.isnan(cleaned.iloc[50, 1])
    assert not mask.iloc[60, 2]  # missing values are not counted as outliers
    pd.testing.assert_frame_equal(cleaned.drop(index=50), panel.drop(index=50))


@pytest.mark.parametrize("tcode", [1, 2, 3, 4, 5, 6])
def test_cumulate_to_level_inverts_the_transformation(tcode):
    """Cumulating the transformed path recovers the (log) level up to the initial conditions."""
    rng = np.random.default_rng(tcode)
    level = pd.Series(100 * np.exp(np.cumsum(0.01 * rng.standard_normal(60))), name="x")
    target = np.log(level) if tcode in tr.LOG_TCODES else level
    d = tr.n_differences(tcode)
    z = tr.transform_series(level, tcode).to_numpy()[d:]
    rebuilt = tr.cumulate_to_level(z, tcode)
    # Changes relative to the last pre-sample (log) level, with the pre-sample trend for d = 2.
    t = target.to_numpy()
    if d == 0:
        expected = t
    elif d == 1:
        expected = t[1:] - t[0]
    else:
        slope = t[1] - t[0]
        expected = t[2:] - t[1] - slope * np.arange(1, len(t) - 1)
    np.testing.assert_allclose(rebuilt, expected, atol=1e-10)


def test_n_differences():
    assert [tr.n_differences(c) for c in range(1, 8)] == [0, 1, 2, 0, 1, 2, 2]
