"""Other solutions of the gap filling in the US speech comparison (src/eval/added_filling.py)."""

import numpy as np
import pandas as pd
import pytest

from src.eval import added, added_filling as AF, evaluate as E


def panel_with_two_solutions():
    rng = np.random.default_rng(8)
    X = rng.standard_normal((80, 2)) @ rng.standard_normal((2, 20)) + rng.standard_normal((80, 20))
    X[40, :6] = 8 * rng.standard_normal(6)
    X[40, 6:] = np.nan
    X = (X - np.nanmean(X, axis=0)) / np.nanstd(X, axis=0)
    return pd.DataFrame(X, pd.date_range("2014-01-01", periods=80, freq="MS"), [f"s{i}" for i in range(20)])


def test_solutions_are_counted_once_and_the_one_from_the_means_comes_first():
    Z = panel_with_two_solutions()
    rng = np.random.default_rng(0)
    away = {f"random {i}": pd.DataFrame(3 * rng.standard_normal(Z.shape), Z.index, Z.columns) for i in range(3)}
    s = AF.solutions(Z, away, r=3)
    assert s[0]["start"] == "means" and s[0]["distance"] == 0 and len(s) > 1
    assert min(x["distance"] for x in s[1:]) > AF.SAME
    known = pd.DataFrame(s[0]["filled"], Z.index, Z.columns).where(Z.isna())
    assert len(AF.solutions(Z, {"again": known}, r=3)) == 1           # the same solution from another start
    assert len(AF.solutions(Z, away, r=3, enough=2)) == 2
    # the fit is measured on the observed cells only, and every solution keeps them
    seen = Z.notna().to_numpy()
    for x in s:
        np.testing.assert_allclose(x["filled"][seen], Z.to_numpy()[seen])
        assert 0 < x["fit"] < 1


def test_a_start_that_does_not_converge_is_left_out_but_the_means_have_to(monkeypatch):
    Z = panel_with_two_solutions()
    real = AF.em_impute

    def em(X, r, max_iter, start=None):
        if start is not None:
            raise RuntimeError("did not converge")
        return real(X, r=r, max_iter=max_iter)
    monkeypatch.setattr(AF, "em_impute", em)
    assert [x["start"] for x in AF.solutions(Z, {"far": Z.fillna(9)}, r=3)] == ["means"]
    monkeypatch.setattr(AF, "em_impute", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("did not converge")))
    with pytest.raises(RuntimeError):
        AF.solutions(Z, {}, r=3)


def small_table():
    cells = [f"{m} {tg} {h}" for m in added.PAIR for tg in added.TARGETS for h in (1, 3, 6, 12)]
    rows = [("2020-05", 0, 0.42), ("2020-05", 1, 0.40), ("2020-05", 2, 0.41), ("2020-06", 0, 0.40), ("2020-06", 1, 0.43), ("2026-11", 0, 0.41)]
    return pd.DataFrame([{"origin": o, "solution": s, "fit": f, **dict.fromkeys(cells, 100.0 * s + 1)} for o, s, f in rows])


def test_the_best_fit_and_the_best_of_the_others_are_picked_by_origin():
    pick = AF.choose(small_table())
    assert pick["the comparison's own"].to_dict() == {"2020-05": 0, "2020-06": 0, "2026-11": 0}
    assert pick["the best fit"].to_dict() == {"2020-05": 1, "2020-06": 0, "2026-11": 0}
    assert pick["the best of the others"].to_dict() == {"2020-05": 1, "2020-06": 1}


def test_only_the_two_models_of_the_comparison_get_other_forecasts():
    t = small_table()
    d = pd.DataFrame([{"origin": o, "model": m, "target": tg, "h": h, "forecast": 1.0}
                      for o in ("2020-04", "2020-05", "2020-06", "2026-11") for m in ("AR", "FAVAR", *added.PAIR) for tg in added.TARGETS for h in (1, 3, 6, 12)])
    new = AF.replaced(d, t, AF.choose(t)["the best of the others"])
    changed = new[new.forecast != 1.0]
    assert set(changed.model) == set(added.PAIR) and set(changed.origin) == {"2020-05", "2020-06"}
    assert len(changed) == 2 * 2 * 12 and (changed.forecast == 101.0).all()
    assert (d.forecast == 1.0).all()                                   # the stored forecasts are not touched


def test_the_stored_table_starts_from_the_published_comparison():
    """The rows of the comparison's own solution are those of added_fc_pair.csv, so the variants differ from it only by the filling."""
    t = pd.read_csv(AF.TESTS)
    own = t[t.filling == "the comparison's own"].drop(columns="filling").reset_index(drop=True)
    pd.testing.assert_frame_equal(own, pd.read_csv(E.RES / "added_fc_pair.csv"), check_dtype=False)
    f = pd.read_csv(AF.OUT, dtype={"origin": str})
    assert not f.duplicated(["origin", "solution"]).any() and f.groupby("origin").solution.min().eq(0).all()
    assert f.origin.nunique() == 79 and f.origin.min() == "2020-05" and f.origin.max() == "2026-11"
