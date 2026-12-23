"""The counts behind the report's statements about the data and the bands (src/report/disclosures.py)."""

import numpy as np
import pandas as pd
import pytest

from src.report import disclosures as D
from src.text import score


@pytest.mark.parametrize("title, description, expected", [
    ("European Central Bank: Press conference - introductory statement", "Introductory statement by Mr A, President of the European Central Bank, Frankfurt am Main, 5 February 2004.", "press conference"),
    ("Regional economy", "Remarks by Mr B, President of the Federal Reserve Bank of New York, at the Quarterly Regional Economic Press Briefing, New York, 6 May 2011.", "press conference"),
    ("Interview with a newspaper", "Interview with Ms C, Member of the Executive Board of the European Central Bank, conducted on 9 April 2018.", "interview"),
    ("The economic outlook", "Testimony by Mr D, Chairman of the Board of Governors of the US Federal Reserve System, before the Joint Economic Committee, US Congress, 8 November 2007.", "hearing"),
    ("Introduction on monetary policy", "Speech by Mr E, Governor of the Sveriges Riksbank, at the Riksdag Committee on Finance, Stockholm, 23 February 2006.", "hearing"),
    ("Hearing before the Economic and Monetary Affairs Committee", "Introductory remarks by Mr F, President of the European Central Bank, Brussels, 30 March 2009.", "hearing"),
    ("In defence of monetary policy", "Opinion piece by Mr G, Vice-President of the European Central Bank, 11 March 2016.", "article"),
    # things that look like one of the above and are speeches
    ("Priorities for the Basel Committee", "Keynote address by Mr H, Governor of the Sveriges Riksbank and Chairman of the Basel Committee on Banking Supervision, Cape Town, 24 January 2013.", "speech"),
    ("Developments in the exchange market", "Remarks by Mr I, before the 39th International Congress of the Association Cambiste International, Toronto, 30/5/97.", "speech"),
    ("Mortgage lending", "Remarks by Mr J, Member of the Board of Governors of the US Federal Reserve System, at the public hearing under the Home Ownership and Equity Protection Act, 14 June 2007.", "speech"),
    ("The euro at ten", "Speech by Mr K, Member of the Executive Board of the European Central Bank, at the Interparliamentary Conference, Rome, 2014.", "speech"),
])
def test_kind_of_item(title, description, expected):
    assert D.kind(title, description) == expected


def test_each_stretch_of_text_counts_once():
    low = "the market expects rate cuts and no rate hikes"
    assert D.phrase_counts(low, once=False) == (2, 2)      # "rate cuts" is also "rate cut", as in the score
    assert D.phrase_counts(low, once=True) == (1, 1)
    # "withdraw stimulus" is hawkish and holds the dovish "stimulus"
    assert D.phrase_counts("we should withdraw stimulus", once=False) == (1, 1)
    assert D.phrase_counts("we should withdraw stimulus", once=True) == (1, 0)


def test_phrases_as_counted_are_those_of_the_score():
    text = ("The Governing Council discussed rate cuts and the asset purchases of the past year. "
            "Nobody argued for a rate hike or for a monetary policy tightening at this point.")
    c = D.text_counts(text)
    h, d = score.hawk_counts(text)
    assert (c["h_all"], c["d_all"]) == (h, d) == (2, 3)     # no concept with a direction word in this text
    assert (c["h_once"], c["d_once"]) == (2, 2)
    assert not c["concept"]
    assert D.text_counts("We expect that inflation will be close to the target next year.")["concept"]


def test_factor_from_what_the_bis_had_published():
    m = lambda x: pd.Period(x, "M")                                                    # noqa: E731
    s = pd.DataFrame({"month": [m("2020-01"), m("2020-02"), m("2020-02")], "published": [m("2020-01"), m("2020-02"), m("2020-03")],
                      "hawk": [1.0, 0.5, -0.5]})
    assert D.factor_as_published(s, m("2020-02"), m("2020-02")) == 0.5
    assert D.factor_as_published(s, m("2020-02"), m("2020-03")) == 0.0
    assert D.factor_as_published(s[s.published != m("2020-02")], m("2020-02"), m("2020-02")) == 1.0      # carried forward


def test_random_removal_keeps_the_number_of_items_per_bank():
    months = pd.period_range("2000-01", periods=40, freq="M")
    items = pd.concat([pd.DataFrame({"institution": b, "month": months, "hawk": np.linspace(-1, 1, 40)}) for b in D.BANKS], ignore_index=True)
    moves = {b: pd.Series([-1] * 20 + [1] * 20, index=months) for b in D.BANKS}
    assert set(D.aucs(items, moves).values()) == {1.0}
    r = D.aucs_without_as_many(items, moves, pd.Series([True] * 5 + [False] * 115), draws=3)
    assert r["riksbank"] == {"mean": 1.0, "p05": 1.0}


def toy_model(T):
    rng = np.random.default_rng(3)
    S = np.zeros((T, 2))
    for t in range(1, T):
        S[t] = S[t - 1] @ np.array([[0.5, 0.1], [0.0, 0.6]]) + rng.normal(size=2)
    x = np.column_stack([S @ [0.3, -0.2], S @ [0.1, 0.4]]) + rng.normal(size=(T, 2))
    return D.truth_and_samples(S, 1, 0, x, np.array([True, False]), p=1, impact=0.25)


def test_true_response_of_a_growth_series_is_a_level_in_per_cent():
    m = toy_model(300)
    states = m["var"].cholesky_irf(D.HORIZON, shock=1, impact=0.25)
    np.testing.assert_allclose(m["response"][:, 0], 100 * np.cumsum(states @ m["L"][0]))
    np.testing.assert_allclose(m["response"][:, 1], states @ m["L"][1])


def test_bands_cover_better_in_a_long_sample():
    """With little data the bands of the local projections are too narrow; the count must show that and approach 0.9 with more."""
    short, long = (D.covered(toy_model(T), 1, n)[[24, 48]].mean() / n for T, n in ((130, 25), (2500, 8)))
    assert short < long
    assert long > 0.75


def test_root_is_counted_on_the_var_that_makes_the_forecast():
    from src.eval import models as M
    rng = np.random.default_rng(3)
    X, x, R, txt = rng.standard_normal((120, 12)), rng.standard_normal(120), rng.standard_normal(120), rng.standard_normal(120)
    for speech in (None, txt):
        S, p = M.favar_states(x, X, R, txt=speech)
        assert S.shape == (120, 5 if speech is None else 6)
        assert M.favar_iterated(x, X, R, 6, "growth", txt=speech) == M.cumulate(M.var_forecast(S, p, 6)[:, 3], "growth")
