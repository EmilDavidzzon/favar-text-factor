import numpy as np
import pandas as pd

from src.text.label_sample import allocate, excerpt
from src.text.validate import kappa
from src.text.validity import aucs, direction, month_end


def test_kappa_perfect_and_chance():
    a = pd.Series(["hawkish", "neutral", "dovish"] * 10)
    assert abs(kappa(a, a) - 1) < 1e-12
    assert abs(kappa(a, a, weighted=True) - 1) < 1e-12
    b = pd.Series(["hawkish", "neutral", "dovish"] * 10).sample(frac=1, random_state=1).reset_index(drop=True)
    assert kappa(a, b) < 0.5


def test_direction_threshold():
    d = direction(pd.Series([0.25, 0.04, -0.05, -0.5, 0.0]))
    assert d.tolist() == [1, 0, -1, -1, 0]


def test_month_end_takes_last_observation():
    idx = pd.to_datetime(["2020-01-02", "2020-01-31", "2020-02-03", "2020-02-27"])
    m = month_end(pd.Series([1.0, 2.0, 3.0, 4.0], index=idx))
    assert m.tolist() == [2.0, 4.0]


def test_aucs_orientation():
    y = np.array([1, 1, 0, 0, -1, -1])
    s = np.array([3.0, 2.0, 0.5, 0.4, -1.0, -2.0])
    r = aucs(s, y)
    assert r["hike_vs_cut"] == 1.0 and r["hike_vs_rest"] == 1.0 and r["cut_vs_rest"] == 1.0


def test_allocate_one_per_year_then_proportional():
    counts = pd.Series({2000: 1, 2001: 10, 2002: 30})
    t = allocate(counts, 10)
    assert t.sum() == 10 and (t >= 1).all() and t[2000] == 1 and t[2002] > t[2001]


def test_excerpt_prefers_policy_paragraphs_and_caps_length():
    text = "Welcome to the meeting.\n\n" + "Inflation is high and the policy rate must rise. " * 300 + "\n\nThanks."
    e = excerpt(text)
    assert len(e.split()) <= 1100 and e.startswith("Inflation")


def test_wp445_criteria_follow_their_descriptions():
    from src.models.run_sweden_favar import external_check
    h = np.arange(49)
    def rows(series, point):
        return pd.DataFrame({"spec": "main", "series": series, "h": h, "point": point, "q05": point - 1, "q95": point + 1})
    gdp = -np.sin(np.pi * h / 60)                    # trough at h = 30: more than two years
    cpif = np.where(h <= 24, -h / 24, -1 + (h - 24) / 48)   # trough at h = 24
    kix = -np.ones(49)
    unemp_late = np.where(h < 16, -0.02, 0.02)       # falls first, rises only later
    irf = pd.concat([rows("GDP_IND", gdp), rows("CPIF", cpif), rows("KIX", kix), rows("FX_EUR", kix), rows("LFS_UNEMP_RATE", unemp_late)])
    ext = external_check(irf).set_index("item")
    assert ext.loc["GDP indicator: timing", "agrees"] and ext.loc["CPIF: timing", "agrees"]
    assert not ext.loc["Unemployment rate", "agrees"]
