"""The check of the main claims in the 13 interpretation paragraphs (src/report/claims.py).

The result files here are made up. No test asks whether the claims hold in the real ones: the daily job runs the tests before
it commits, and a claim that no longer holds must give a notice on the page and not stop the update.
"""

import json
import re
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.report import claims as C

REPO = Path(__file__).resolve().parents[1]
SECTIONS = REPO / "report" / "sections"
SIX = ("main", "K5", "p4", "pAIC", "foreign_alt", "closed")
TEXT = {n: next(line for line in (SECTIONS / f"{file}.tex").read_text().split("\n") if line.startswith(first))
        for n, (_, file, first) in C.PARAGRAPHS.items()}


@pytest.fixture
def results(tmp_path, monkeypatch):
    """Result files in which every claim holds, and a function that changes one of them."""
    meta = {k: {"indicator": "POLICY_RATE", "point_max_root": 0.98} for k in SIX}
    meta["main"]["selected_candidate"] = "cand_b_policy_rate"
    meta["cand_b_policy_rate"] = dict(meta["main"])                                   # the main run under its other name
    meta["start2005"] = {"indicator": "POLICY_RATE", "point_max_root": 1.01}          # not stable
    meta["first_main_gvb2y"] = {"indicator": "GVB_2Y", "point_max_root": 0.99}        # stable, but not with the policy rate
    rows = []
    for k in meta:
        for sid, sign in {"GDP_IND": -1, "IP_BD": -1, "CPIF": -1, "KIX": 1}.items():
            for h in range(49):
                point = -sign * 0.1 if h < 10 or (sid == "KIX" and h < 16) else sign * 0.5
                rows.append({"spec": k, "series": sid, "h": h, "point": point, "q05": point - 1, "q95": point + 1})
    irf = pd.DataFrame(rows)
    irf.loc[irf.spec.isin(["start2005", "first_main_gvb2y"]), ["point", "q05", "q95"]] = 9.0     # everything is wrong in the runs that do not count
    tests = pd.DataFrame([{"test": t, "model": m, "target": y, "h": h, "p": 0.0745 if (y, h) == ("inflation", 1) else 0.01}
                          for t in ("Clark-West", "Diebold-Mariano") for m in ("FAVAR vs AR", "BVAR vs AR") for y in ("ip", "inflation", "unemployment") for h in (1, 3, 6, 12)])
    pair = pd.DataFrame({"country": ["sweden"] * 12 + ["us"] * 12, "CW p": np.linspace(0.13, 0.9, 24)})

    def write():
        (tmp_path / "sweden_favar_meta.json").write_text(json.dumps(meta))
        irf.to_csv(tmp_path / "sweden_favar_irf.csv", index=False)
        tests.to_csv(tmp_path / "tab_fc_tests_sweden.csv", index=False)
        pair.to_csv(tmp_path / "tab_fc_text_pair.csv", index=False)
    write()
    monkeypatch.setattr(C, "RES", tmp_path)

    def change(fn):
        fn(meta, irf, tests, pair)
        write()
    return change


def state() -> list:
    return [c["holds"] for c in C.check()["claims"]]


def test_no_notice_as_long_as_every_claim_holds(results):
    out = C.check()
    assert state() == [True] * 6 and out["notices"] == [] and out["written_for"] == "22 December 2026"
    assert json.loads(json.dumps(out)) == out


def one_more_stable(meta, irf, tests, pair):
    meta["start2005"]["point_max_root"] = 0.99
    irf.loc[irf.spec == "start2005", ["point", "q05", "q95"]] = irf.loc[irf.spec == "main", ["point", "q05", "q95"]].to_numpy()


def one_explosive(meta, irf, tests, pair):
    meta["closed"]["point_max_root"] = 1.0


def sign_flips(meta, irf, tests, pair):
    irf.loc[(irf.spec == "K5") & (irf.series == "CPIF") & (irf.h > 40), "point"] = 0.2


def krona_band(meta, irf, tests, pair):
    irf.loc[(irf.spec == "K5") & (irf.series == "KIX") & (irf.h == 30), "q05"] = 0.01


def industry_band(meta, irf, tests, pair):
    irf.loc[(irf.spec == "main") & (irf.series == "IP_BD") & (irf.h == 5), "q95"] = -0.01


def one_test_fewer(meta, irf, tests, pair):
    tests.loc[(tests.test == "Clark-West") & (tests.model == "FAVAR vs AR") & (tests.target == "unemployment") & (tests.h == 12), "p"] = 0.06


def another_exception(meta, irf, tests, pair):      # still seven of eight, but not the seven of the text
    cw = (tests.test == "Clark-West") & (tests.model == "FAVAR vs AR") & (tests.target == "inflation")
    tests.loc[cw & (tests.h == 1), "p"] = 0.04
    tests.loc[cw & (tests.h == 3), "p"] = 0.07


def speeches_help(meta, irf, tests, pair):
    pair.loc[3, "CW p"] = 0.099


@pytest.mark.parametrize("fn, claim, says, paragraphs", [
    (one_more_stable, 0, "Seven of the Swedish models with the policy rate in the report's main tables are stable (", (1, 2, 3, 10, 13)),
    (one_explosive, 0, "Five of the Swedish models with the policy rate in the report's main tables are stable (main, 5 factors, 4 lags, lags by AIC, 3-month Euribor (foreign)); when the text was written it was six.", (1, 2, 3, 10, 13)),
    (sign_flips, 1, "no longer all show lower CPIF from two years after the shock on.", (3, 13)),
    (krona_band, 2, "Of the six stable models with the policy rate in the report's main tables, some now have a 90 per cent band that excludes zero at some horizon: for the krona index KIX in one (5 factors).", (1, 2, 3, 10, 13)),
    (industry_band, 3, "at some horizon: for industrial production in one (main).", (3,)),
    (one_test_fewer, 4, "in six of eight comparisons, all but inflation one month ahead and unemployment twelve months ahead.", (9, 12)),
    (another_exception, 4, "in seven of eight comparisons, all but inflation three months ahead.", (9, 12)),
    (speeches_help, 5, "In one of the 24 preregistered tests the gain from speeches is now significant at 10 per cent", (1, 2, 9, 11, 13)),
])
def test_a_claim_that_no_longer_holds_gives_a_notice_with_its_paragraphs(results, fn, claim, says, paragraphs):
    results(fn)
    out = C.check()
    assert [c["holds"] for c in out["claims"]] == [i != claim for i in range(6)]
    lead, notice = out["notices"]
    assert "written for the estimates of 22 December 2026" in lead
    assert says in notice and notice.endswith(f"Paragraphs to read with this in mind: {'; '.join(C.PARAGRAPHS[n][0] for n in paragraphs)}.")
    assert out["claims"][claim]["paragraphs"] == [C.PARAGRAPHS[n][0] for n in paragraphs] and "\\" not in notice and "\u2014" not in notice


def test_several_claims_at_once_and_no_stable_model_at_all(results):
    def all_explosive(meta, irf, tests, pair):
        for v in meta.values():
            v["point_max_root"] = 1.01
        pair["CW p"] = 0.01
    results(all_explosive)
    out = C.check()
    assert [c["holds"] for c in out["claims"]] == [False, False, False, False, True, False] and len(out["notices"]) == 6
    assert out["notices"][1].startswith("None of the Swedish models with the policy rate in the report's main tables are stable; when the text was written it was six.")
    assert "no signs to compare" in out["notices"][2] and "no such bands" in out["notices"][3]
    assert "In 24 of the 24" in out["notices"][5]


def test_a_missing_or_broken_file_never_stops_the_check(results, tmp_path):
    (tmp_path / "sweden_favar_irf.csv").unlink()
    assert state() == [True, None, None, None, True, True]
    (tmp_path / "sweden_favar_meta.json").write_text("not json")
    (tmp_path / "tab_fc_text_pair.csv").write_text("a,b\n1,2\n")
    out = C.check()
    assert [c["holds"] for c in out["claims"]] == [None, None, None, None, True, None]
    assert len(out["notices"]) == 5 and all("could not check" in n and "Paragraphs that make it: " in n for n in out["notices"])
    assert "Error" in out["claims"][0]["error"] and not any("Error" in n for n in out["notices"])


def test_a_gap_in_the_responses_does_not_pass_for_a_band_with_zero(results):
    results(lambda meta, irf, tests, pair: irf.__setitem__("q05", irf.q05.where(~((irf.spec == "K5") & (irf.h == 48)))))
    assert state() == [True, None, None, None, True, True]


def test_the_month_from_which_the_runs_agree(results):
    irf, runs = C.swedish()
    assert runs == list(SIX)
    assert C.agree_from(irf, runs, ("GDP_IND", "CPIF")) == 10 and C.agree_from(irf, runs, ("KIX",)) == 16
    late = irf.copy()
    late.loc[(late.spec == "p4") & (late.series == "KIX") & (late.h == 24), "point"] = -0.1
    assert C.agree_from(late, runs, ("KIX",)) == 25 and C.agree_from(late, runs, ("GDP_IND",)) == 10
    late.loc[(late.spec == "p4") & (late.series == "KIX") & (late.h == 48), "point"] = -0.1
    assert C.agree_from(late, runs, ("KIX",)) is None and C.agree_from(late, [], ("KIX",)) is None


# ----------------------------------------------------------------------------------- the page data and the page
def test_the_page_data_are_written_even_if_no_claim_can_be_checked(tmp_path, monkeypatch, capsys):
    from src.report import site_data as S
    monkeypatch.setattr(C, "RES", tmp_path / "nothing")
    monkeypatch.setattr(S, "OUT", tmp_path / "data")
    for name in ("irfs", "leaderboard", "leaderboard_dates"):
        monkeypatch.setattr(S, name, dict)
    monkeypatch.setattr(S, "text", lambda: {"last_speech": "2026-12-16"})
    S.main()
    assert {p.name for p in (tmp_path / "data").iterdir()} == {"irf.json", "text.json", "leaderboard.json", "claims.json", "updated.json"}
    assert len(json.loads((tmp_path / "data" / "claims.json").read_text())["notices"]) == 6
    assert capsys.readouterr().out.count("could not check") == 6


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
def test_the_page_shows_the_notices_after_those_on_the_update():
    src = (REPO / "site" / "index.html").read_text()
    fn = re.search(r"^function notices\(.*?^}", src, re.S | re.M).group(0)
    ok, bad = ({"run_at": "2026-12-19T11:39Z", "steps": {"pdf": {"ok": v}}} for v in (True, False))
    calls = [(ok, {"notices": ["A", "B"]}), (bad, {"notices": ["A"]}), (None, {"notices": ["A"]}), (ok, {"notices": []}), (ok, None), (ok, {})]
    code = f"{fn}\nconst t = Date.parse('2026-12-20T11:39Z');\nconsole.log(JSON.stringify({json.dumps(calls)}.map(([s, c]) => notices(s, t, c))));"
    got = json.loads(subprocess.run(["node", "-e", code], check=True, capture_output=True, text=True).stdout)
    assert got[0] == ["A", "B"] and got[1][1:] == ["A"] and "report PDF" in got[1][0] and got[2] == ["A"] and got[3:] == [[], [], []]
    assert '"data/claims.json"' in src


# ----------------------------------------------------------------------------------- the claims against the text
def test_the_notices_name_paragraphs_that_exist_and_make_the_claim():
    """Reads only the text of the report, which no automatic update changes."""
    for n, (place, file, first) in C.PARAGRAPHS.items():
        source = (SECTIONS / f"{file}.tex").read_text()
        assert len(re.findall("^" + re.escape(first), source, re.M)) == 1, place
        for heading in re.findall(r'(?:Results|Discussion), "([^"]+)"', place):
            assert re.search(r"\\subsection\{" + re.escape(heading) + r"\}", source), place
        above = source[:source.index(TEXT[n])]
        if '"' in place and "starts" not in place:       # the only paragraph below its heading
            assert not [line for line in above.rsplit("\\subsection", 1)[1].split("\n")[1:] if line and not line.startswith("\\")], place
    needs = [r"\\seStablePolicy\{\} stable", r"weaker krona", r"include zero", r"industrial production", r"\\addCwSe\{\} of eight comparisons", r"significant gain"]
    for (claim, numbers, _), words in zip(C.CLAIMS, needs):
        assert all(re.search(words, TEXT[n]) for n in numbers), claim


def test_the_numbers_in_the_text_are_written_whatever_the_models_say(tmp_path, monkeypatch):
    """The generator runs before the check. Here it gets the committed results, but with no stable model and every sign turned round."""
    from src.report import generate as G
    for p in G.RES.iterdir():
        (tmp_path / p.name).symlink_to(p)
    meta = json.loads((G.RES / "sweden_favar_meta.json").read_text())
    irf = pd.read_csv(G.RES / "sweden_favar_irf.csv")
    for v in meta.values():
        v["point_max_root"] = 1.01
    irf["point"] = -irf.point
    for name in ("sweden_favar_meta.json", "sweden_favar_irf.csv"):
        (tmp_path / name).unlink()              # the link, not the file
    (tmp_path / "sweden_favar_meta.json").write_text(json.dumps(meta))
    irf.to_csv(tmp_path / "sweden_favar_irf.csv", index=False)
    monkeypatch.setattr(G, "RES", tmp_path)
    monkeypatch.setattr(G, "macros", {})
    G.quoted_more()
    assert G.macros["seStablePolicy"] == "no"
    assert (G.macros["seSameSigns"], G.macros["seSameSignKix"]) == ("10", "16")      # no such months any more: those of 22 December stay
