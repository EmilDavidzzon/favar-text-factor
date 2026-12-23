"""The dashboard: what its charts draw, and what its notes and data files say (audit findings A7, D3, H4, H7, H8).

The chart function is taken out of the page and run in node with a stand-in for the browser's document.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pandas as pd
import pytest

from src.report import site_data

REPO = Path(__file__).resolve().parents[1]
PAGE = (REPO / "site" / "index.html").read_text()
BANKS = ("riksbank", "ecb", "fed")
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="needs node")

STUB = """
const document = { createElementNS: (ns, tag) => ({ tag, attrs: {}, kids: [], setAttribute(k, v) { this.attrs[k] = v; }, appendChild(c) { this.kids.push(c); } }) };
"""


def draw(width: int, xs: list, series: list, opts: dict) -> tuple[dict, list]:
    """The chart's own attributes and its elements, for a box of this many pixels on the screen."""
    parts = [re.search(p, PAGE, re.S | re.M).group(0) for p in
             (r"^const C = .*?;$", r"^const NS = .*?;$", r"^function el\(.*?}$", r"^function niceTicks\(.*?}$", r"^function lineChart\(.*?^}")]
    code = (STUB + "\n".join(parts) + f"\nconst box = {{ clientWidth: {width}, kids: [], appendChild(c) {{ this.kids.push(c); }} }};\n"
            f"lineChart(box, {json.dumps(xs)}, {json.dumps(series)}, {json.dumps(opts)});\n"
            "console.log(JSON.stringify(box.kids[0]));")
    svg = json.loads(subprocess.run(["node", "-e", code], check=True, capture_output=True, text=True).stdout)
    return svg["attrs"], svg["kids"]


@needs_node
@pytest.mark.parametrize("width", [307, 700, 1012])
def test_a_chart_is_as_wide_as_its_box_and_shows_every_month(width):
    """At a fixed drawing width the text shrank to 3 pixels on a phone, and a range from the 6-month mean cut off months."""
    y, dots = [0.1, 0.0, -0.1], [1, 0, -1]
    attrs, kids = draw(width, [2000, 2001, 2002], [{"y": y, "dots": dots}], {"height": 300, "range": [-1, 1]})
    assert attrs["viewBox"] == f"0 0 {width} 300"
    cy = [k["attrs"]["cy"] for k in kids if k["tag"] == "circle"]
    assert len(cy) == 3 and all(10 <= v <= 300 - 26 for v in cy)


@needs_node
@pytest.mark.parametrize("width", [700, 1012])
@pytest.mark.parametrize("bank", BANKS)
def test_event_labels_do_not_overlap(width, bank):
    events = [{"x": int(e["date"][:4]) + (int(e["date"][5:]) - 1) / 12, "label": e["label"]} for e in site_data.EVENTS if e.get("bank", bank) == bank]
    _, kids = draw(width, [1999, 2027], [{"y": [0, 0]}], {"height": 300, "range": [-1, 1], "events": events})
    boxes = []
    for k in kids:
        if k["attrs"].get("class") == "event":
            w, x = 6 * len(next(e["label"] for e in events if abs(e["x"] - at(k, width)) < 0.02)), k["attrs"]["x"]
            boxes.append((k["attrs"]["y"], *((x - w, x) if k["attrs"]["text-anchor"] == "end" else (x, x + w))))
    assert len(boxes) == len(events) >= 4
    for i, (y1, a1, b1) in enumerate(boxes):
        assert a1 >= 0 and b1 <= width
        for y2, a2, b2 in boxes[:i]:
            assert y1 != y2 or b1 < a2 or b2 < a1, "two labels touch"


def at(label: dict, width: int) -> float:
    """The time on the axis of the line that a label belongs to."""
    x = label["attrs"]["x"] + (3 if label["attrs"]["text-anchor"] == "end" else -3)
    return 1999 + (x - 44) / (width - 54) * 28


def test_each_bank_has_its_own_events_and_every_event_a_source():
    for e in site_data.EVENTS:
        assert e["source"] and re.fullmatch(r"\d{4}-\d{2}", e["date"])
        named = [b for b, n in (("riksbank", "Riksbank"), ("ecb", "ECB"), ("fed", "Fed")) if n in e["label"]]
        assert named == ([e["bank"]] if "bank" in e else [])
    assert all(any(e.get("bank") == b for e in site_data.EVENTS) for b in BANKS)
    assert "text.events.filter(e => !e.bank || e.bank === s.value)" in PAGE


def test_the_page_says_what_its_numbers_mean():
    text = re.sub(r"\s+", " ", PAGE)
    assert "Tone is n/a when" not in text and "n/a for speeches that are not in English" in text
    assert '"No match" means that the list found nothing, which counts as 0 in the monthly mean' in text
    assert "A star does not mean significant" in text and "cannot be ruled out as the best one" in text
    assert text.count(".innerHTML = LOST") == 3 and "could not be loaded" in text
    assert text.count('class="hint" hidden') == 2


def test_the_latest_speeches_come_with_their_matches():
    rows = site_data.text()["latest"]
    assert len(rows) == 25
    for r in rows:
        n = r["hawkish"] + r["dovish"]
        assert r["hawk"] == (round((r["hawkish"] - r["dovish"]) / n, 3) if n else 0)


def test_the_note_on_the_swedish_chart_follows_the_bands():
    def bands(**significant):
        return pd.DataFrame([{"series": s, "q05": 0.1 if s in significant and h == 5 else -1, "q95": 1} for s in ("GDP_IND", "IP_BD", "CPIF", "KIX") for h in range(49)])
    assert "are not significant" in site_data.significance(bands())
    one = site_data.significance(bands(KIX=1))
    assert "excludes zero at some horizon for the krona index (KIX), but not for GDP, industrial production and CPIF." in one
    assert site_data.significance(bands(GDP_IND=1, IP_BD=1, CPIF=1, KIX=1)).endswith("CPIF and the krona index (KIX).")


def test_the_swedish_table_says_that_its_data_are_not_real_time():
    assert "final-vintage" in site_data.leaderboard()["units"]["sweden"] and "lb.units.sweden" in PAGE
