"""Do the main claims of the 13 interpretation paragraphs still hold?

    python -m src.report.claims

Emil wrote the paragraphs for the estimates of 22 December 2026. Most of their numbers are macros and follow the results; the
wording does not. check() tests the claims that most of the paragraphs rest on against the result files. For a claim that no
longer holds the dashboard shows a notice that names the paragraphs which make it (site/data/claims.json).

The check runs with the page data in every daily job, so also right after the monthly estimation. It never stops the job: a
claim that cannot be checked gets a notice of its own, and the update goes on. The last two claims rest on the forecast
comparison, which the daily job does not run again; they can only change when someone runs it by hand.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from src.models.run_sweden_favar import RUN_LABELS
from src.report import estimated
from src.report.estimated import join

RES = Path(__file__).resolve().parents[2] / "reports" / "results"
WRITTEN_FOR = "2026-12-22"
WORDS = ("no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve")

# The paragraphs by their number in the order of the report: where a reader finds them, the file, and their first words.
PARAGRAPHS = {
    1: ("Abstract", "abstract", "At the ECB and the Riksbank,"),
    2: ('Introduction (the paragraph that starts "The dictionary score helps")', "introduction", "The dictionary score helps"),
    3: ('Results, "Sweden: policy shocks" (the paragraph that starts "Under the main imputation")', "results", "Under the main imputation"),
    9: ('Results, "Forecasts"', "results", "Before 2020, the autoregression"),
    10: ('Discussion, "Swedish policy shocks"', "discussion", "Our main estimates differ most"),
    11: ('Discussion, "The speech factor"', "discussion", "A simple rule that repeats"),
    12: ('Discussion, "Forecasts"', "discussion", "For Swedish inflation three months ahead"),
    13: ("Conclusion", "discussion", "The dictionary score helps predict the direction"),
}

# The signs in the text, what they mean, and the names of the series.
SIGNS = {"GDP_IND": -1, "CPIF": -1, "KIX": 1}
EFFECTS = {"GDP_IND": "lower GDP", "CPIF": "lower CPIF", "KIX": "a weaker krona"}
NAMES = {"GDP_IND": "GDP", "IP_BD": "industrial production", "CPIF": "CPIF", "KIX": "the krona index KIX"}
LONGER = 24                                       # "at longer horizons" is read as: from two years after the shock on, at the latest
STABLE, CW_REJECTIONS, SPEECH_TESTS = 6, 7, 24    # what the paragraphs say


def word(n: int) -> str:
    return WORDS[n] if 0 <= n < len(WORDS) else str(n)


def stable_runs(meta: dict) -> list[str]:
    """The Swedish runs with the policy rate whose largest root is below one. The main run is also stored under the name of the
    candidate that it was picked from and counts once."""
    twin = meta.get("main", {}).get("selected_candidate")
    return [k for k, v in meta.items() if k != twin and v["indicator"] == "POLICY_RATE" and v["point_max_root"] < 1]


def agree_from(irf: pd.DataFrame, runs: list[str], series: tuple[str, ...]) -> int | None:
    """The first month from which on every run has the sign in the text for all of the series; None if there is none."""
    x = irf[irf.spec.isin(runs) & irf.series.isin(series)]
    if x.empty:
        return None
    ok = (np.sign(x.point) == x.series.map(SIGNS)).groupby(x.h).all().sort_index()
    wrong = ok.index[~ok]
    if not len(wrong):
        return int(ok.index[0])
    return int(wrong[-1]) + 1 if wrong[-1] < ok.index[-1] else None


def current_runs() -> list[str]:
    return stable_runs(json.loads((RES / "sweden_favar_meta.json").read_text()))


def swedish() -> tuple[pd.DataFrame, list[str]]:
    """The Swedish responses and the names of the stable runs. A gap in the responses would pass for a band that includes zero."""
    runs = current_runs()
    irf = pd.read_csv(RES / "sweden_favar_irf.csv")
    x = irf[irf.spec.isin(runs) & irf.series.isin(list(NAMES))]
    if len(x) != len(runs) * len(NAMES) * irf.h.nunique() or x[["point", "q05", "q95"]].isna().any(axis=None):
        raise ValueError("values are missing in sweden_favar_irf.csv")
    return irf, runs


def labels(runs) -> str:
    return ", ".join(RUN_LABELS.get(k, k) for k in runs)


# Every claim returns whether it holds, and what the results say now, for the notice.
def stable() -> tuple[bool, str]:
    runs = current_runs()
    n = len(runs)
    return n == STABLE, (f"{word(n).capitalize() if n else 'None'} of the Swedish models with the policy rate in the report's main tables "
                         f"{'is' if n == 1 else 'are'} stable" + (f" ({labels(runs)})" if runs else "") + f"; when the text was written it was {word(STABLE)}.")


def same_signs() -> tuple[bool, str]:
    irf, runs = swedish()
    if not runs:
        return False, "No Swedish model with the policy rate in the report's main tables is stable, so there are no signs to compare."
    bad = [sid for sid in SIGNS if (month := agree_from(irf, runs, (sid,))) is None or month > LONGER]
    if not bad:
        return True, ""
    return False, (f"The stable models with the policy rate in the report's main tables no longer all show {join([EFFECTS[s] for s in bad])} "
                   "from two years after the shock on.")


def bands_include_zero(*series: str) -> tuple[bool, str]:
    irf, runs = swedish()
    if not runs:
        return False, "No Swedish model with the policy rate in the report's main tables is stable, so there are no such bands."
    out = irf[irf.spec.isin(runs) & ((irf.q05 > 0) | (irf.q95 < 0))]
    hits = {sid: [k for k in runs if ((out.series == sid) & (out.spec == k)).any()] for sid in series}
    where = [f"for {NAMES[sid]} in {word(len(h))} ({labels(h)})" for sid, h in hits.items() if h]
    return not where, (f"Of the {word(len(runs))} stable models with the policy rate in the report's main tables, some now have a 90 per cent band "
                       f"that excludes zero at some horizon: {join(where)}.") if where else ""


def clark_west() -> tuple[bool, str]:
    t = pd.read_csv(RES / "tab_fc_tests_sweden.csv")
    t = t[(t.test == "Clark-West") & (t.model == "FAVAR vs AR") & t.target.isin(["inflation", "unemployment"])]
    if len(t) != 8 or t.p.isna().any():
        raise ValueError("values are missing in tab_fc_tests_sweden.csv")
    misses = [(r.target, int(r.h)) for r in t.itertuples() if r.p >= 0.05]
    n = len(t) - len(misses)
    now = f"The Clark-West test now favours the Swedish FAVAR at 5 per cent in {word(n)} of eight comparisons"
    if misses:
        now += f", all but {join([f'{target} {word(h)} month' + ('s' if h > 1 else '') + ' ahead' for target, h in misses])}"
    return (n, misses) == (CW_REJECTIONS, [("inflation", 1)]), now + "."


def speech_tests() -> tuple[bool, str]:
    p = pd.read_csv(RES / "tab_fc_text_pair.csv")["CW p"]
    if len(p) != SPEECH_TESTS or p.isna().any():
        raise ValueError("values are missing in tab_fc_text_pair.csv")
    n = int((p < 0.10).sum())
    return n == 0, f"In {word(n)} of the {len(p)} preregistered tests the gain from speeches is now significant at 10 per cent; when the text was written it was none."


CLAIMS = (
    ("six Swedish models with the policy rate and without speeches are stable in the report's main tables", (1, 2, 3, 10, 13), stable),
    ("the stable models with the policy rate in the report's main tables all show lower GDP, lower CPIF and a weaker krona at longer horizons", (3, 13),
     same_signs),
    ("in the report's main tables the 90 per cent bands for GDP, CPIF and the krona include zero in all stable models with the policy rate", (1, 2, 3, 10, 13),
     lambda: bands_include_zero("GDP_IND", "CPIF", "KIX")),
    ("in the report's main tables the 90 per cent band for industrial production includes zero in all stable models with the policy rate", (3,),
     lambda: bands_include_zero("IP_BD")),
    ("the Clark-West test favours the Swedish FAVAR in seven of eight comparisons, all but inflation one month ahead", (9, 12), clark_west),
    ("none of the 24 preregistered tests shows a significant gain from speeches at 10 per cent", (1, 2, 9, 11, 13), speech_tests),
)


def check() -> dict:
    """Every claim with its state, and the sentences for the page: none as long as all claims hold."""
    day = estimated.day(WRITTEN_FOR)
    rows, gone, unknown = [], [], []
    for claim, numbers, test in CLAIMS:
        names = [PARAGRAPHS[n][0] for n in numbers]
        row = {"claim": claim, "holds": None, "paragraphs": names}
        rows.append(row)
        try:
            holds, now = test()
            row["holds"] = bool(holds)
            if not holds:
                row["now"] = now
                gone.append(f"{now} Paragraphs to read with this in mind: {'; '.join(names)}.")
        except Exception as e:      # noqa: BLE001 - the page says so, and the update goes on
            row["error"] = f"{type(e).__name__}: {e}"[:300]
            unknown.append(f"The last update could not check a claim in the report's text: {claim}. Paragraphs that make it: {'; '.join(names)}.")
    if gone:
        gone.insert(0, f"The interpretation in the report was written for the estimates of {day}. Some of it no longer fits the latest results.")
    return {"written_for": day, "claims": rows, "notices": gone + unknown}


if __name__ == "__main__":
    print(json.dumps(check(), indent=1))
