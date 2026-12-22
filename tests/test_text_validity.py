import numpy as np
import pandas as pd
import pytest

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


def test_a_change_that_takes_effect_later_counts_for_its_announcement(monkeypatch):
    """D2: the hike announced on 20 December 2018 took effect on 9 January 2019, 20 days later."""
    from src.text import validity as V
    ann = pd.to_datetime(["2018-10-24", "2018-12-20", "2019-02-13", "2019-04-25"])
    monkeypatch.setattr(V, "fetch_events", lambda: pd.DataFrame({"Date": ann, "Type of announcement": "Announcement"}))
    monkeypatch.setattr(V, "fetch_implementation_dates", lambda: pd.Series(
        pd.to_datetime(["2018-10-31", "2019-01-09", "2019-02-20", "2019-05-02"]), index=ann), raising=False)
    days = pd.bdate_range("2018-09-03", "2019-05-31")
    rate = pd.Series(np.where(days < "2019-01-09", -0.50, -0.25), index=days)
    sc = pd.DataFrame({"institution": "riksbank", "date_source": "date field", "english": True, "tone": [0.1, 0.2, 0.3, 0.4],
                       "speech_date": ["2018-11-15", "2018-12-03", "2019-01-22", "2019-03-06"], "hawk": [2.0, 1.0, 0.0, 0.5]})
    r = V.policy_meetings_riksbank(sc, rate)
    assert r["next_decisions"] == {"hold": 2, "hike": 2}


def _three_rates(last_day):
    days = pd.bdate_range("2023-01-02", last_day)
    steps = pd.Series(0.0, index=days)
    for i, day in enumerate(pd.bdate_range("2023-02-15", last_day, freq="65B")):
        steps[day] = [0.25, 0.25, -0.25][i % 3]
    return {k: 2 + steps.cumsum() for k in ("riksbank", "ecb", "fed")}


def _monthly_scores(first="2023-02", last="2026-12"):
    months = pd.period_range(first, last, freq="M").to_timestamp()
    rng = np.random.default_rng(0)
    return pd.concat([pd.DataFrame({"month": months.strftime("%Y-%m-%d"), "institution": k, "carried_forward": False,
                                    "hawk": rng.standard_normal(len(months)), "tone": rng.standard_normal(len(months))})
                      for k in ("riksbank", "ecb", "fed")], ignore_index=True)


@pytest.mark.parametrize("last_day,last_month", [("2026-12-18", "2026-10"), ("2026-12-30", "2026-10"), ("2026-12-31", "2026-11")])
def test_a_month_counts_only_when_the_next_one_is_over(last_day, last_month):
    """D9: on 18 December the decision of December is not known, so November has no outcome yet."""
    from src.text.validity import policy_monthly
    res, _, d = policy_monthly(_monthly_scores(), _three_rates(last_day))
    assert d.groupby("institution").period.max().astype(str).unique().tolist() == [last_month]
    assert res["pooled"]["sample"][1] == last_month


@pytest.mark.parametrize("series,row", [("GDP_IND", "GDP indicator: timing"), ("CPIF", "CPIF: timing"), ("LFS_UNEMP_RATE", "Unemployment rate")])
@pytest.mark.parametrize("sign", [-1, 1])
def test_a_band_excludes_zero_on_either_side(series, row, sign):
    """E1: unemployment falls on impact with a band from -0.129 to -0.032, and the table said the band includes zero."""
    from src.models.run_sweden_favar import external_check
    h = np.arange(49)
    frames = []
    for s in ("GDP_IND", "CPIF", "KIX", "FX_EUR", "LFS_UNEMP_RATE"):
        point = np.zeros(49)
        half = np.ones(49)
        if s == series:
            point[0], half[0] = sign * 0.08, 0.05      # significant on impact only
        frames.append(pd.DataFrame({"spec": "main", "series": s, "h": h, "point": point, "q05": point - half, "q95": point + half}))
    ext = external_check(pd.concat(frames)).set_index("item")
    assert ext.band_excludes_zero[row] and ext.band_excludes_zero.sum() == 1
    assert ext["where"][row] == ("below" if sign < 0 else "above") + " zero at h=0" and (ext["where"].drop(row) == "").all()


def test_the_table_says_in_which_months_a_band_excludes_zero():
    from src.models.run_sweden_favar import external_check
    h = np.arange(49)
    frames = []
    for s in ("GDP_IND", "CPIF", "KIX", "FX_EUR", "LFS_UNEMP_RATE"):
        point = np.zeros(49)
        if s == "GDP_IND":
            point[[0, *range(8, 22)]], point[30:] = -2.0, 2.0
        if s == "KIX":
            point[12] = 2.0
        frames.append(pd.DataFrame({"spec": "main", "series": s, "h": h, "point": point, "q05": point - 1, "q95": point + 1}))
    where = external_check(pd.concat(frames)).set_index("item")["where"]
    assert where["GDP indicator: timing"] == "below zero at h=0, 8 to 21, above zero at h=30 to 48"
    assert where["Krona after 12 months (KIX)"] == "above zero at h=12" and where["Krona on impact (KIX)"] == ""


def test_every_change_belongs_to_the_announcement_that_decided_it():
    """The cases that need more than "the next change after the announcement", with the real dates."""
    from src.text.validity import riksbank_decisions
    d = pd.to_datetime
    changes = {"2008-10-15": -0.50,     # decided on 8 October; an announcement on liquidity on the 13th
               "2008-10-29": -0.50,     # decided on 23 October, by the implementation date
               "2015-03-25": -0.15,     # extra announcement of 18 March, not in the list of implementation dates
               "2025-10-01": -0.25,     # announced on 23 September; the database has 24 September, a day without a change
               "2026-11-11": 0.25}      # after the end of the database: belongs to no announcement in it
    ann = pd.DatetimeIndex(d(["2008-09-04", "2008-10-08", "2008-10-13", "2008-10-23", "2015-02-12", "2015-03-18", "2015-04-29",
                              "2025-08-20", "2025-09-23", "2025-11-05"]))
    implemented = pd.Series(d(["2008-09-10", "2008-10-29", "2015-02-18", "2015-05-06", "2025-08-27", "2025-09-24", "2025-11-12"]),
                            index=d(["2008-09-04", "2008-10-23", "2015-02-12", "2015-04-29", "2025-08-20", "2025-09-23", "2025-11-05"]))
    days = pd.bdate_range("2008-09-01", "2026-12-18")
    rate = pd.Series(4.75, index=days)
    for day, size in changes.items():
        rate[days >= day] += size
    got = riksbank_decisions(rate, ann, implemented)
    want = {"2008-10-08": -0.50, "2008-10-23": -0.50, "2015-03-18": -0.15, "2025-09-23": -0.25}
    assert {str(k.date()): round(v, 2) for k, v in got[got.abs() > 1e-9].items()} == want


# ----------------------------------------------------------------- added after the results: benchmark and intervals
def test_sign_of_the_last_change():
    from src.text.policy_added import last_change_sign
    me = pd.Series([2.0, 2.0, 2.25, 2.25, 2.21, 2.21, 1.75, 1.75], index=pd.period_range("2020-01", periods=8, freq="M"))
    assert last_change_sign(me).tolist() == [0, 0, 1, 1, 1, 1, -1, -1]      # a move of 0.04 points is not a change


def test_month_counts_draw_whole_blocks():
    from src.text.policy_added import month_counts
    c = month_counts(60, block=24, draws=200, seed=1)
    assert c.shape == (200, 60) and (c.sum(axis=1) == 60).all()
    assert np.allclose(c.mean(axis=0), 1, atol=0.35)
    one = month_counts(24, block=24, draws=50, seed=1)       # one block as long as the calendar: every month once
    assert (one == 1).all()


def test_auc_interval():
    from src.text.policy_added import interval
    from src.text.validity import aucs
    rng = np.random.default_rng(4)
    y = np.repeat([1, 0, -1, 0], 30)
    s = y + rng.standard_normal(120)
    month = np.arange(120)
    once = np.ones((3, 120), int)
    for kind, want in aucs(s, y).items():
        r = interval(s, y, month, once, kind)
        assert r["auc"] == want and r["lo"] == r["hi"] == want         # every month once gives the AUC itself
    # by hand: month 0 (a hike with score 1) twice, month 1 (hike, 3) once; cuts with scores 2 and 0 once each
    r = interval(np.array([1.0, 3, 2, 0]), np.array([1, 1, -1, -1]), np.arange(4), np.array([[2, 1, 1, 1]]), "hike_vs_cut")
    assert r["auc"] == 0.75 and r["lo"] == round((2 * 1 + 1 * 2) / 6, 3)
