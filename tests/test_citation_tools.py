"""Tests for the citation tools (report/refs/verify.py) and the first-step check against BBE's Figure II."""

import importlib.util
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from src.models import check_first_step as C

REPO = Path(__file__).resolve().parents[1]


def _verify():
    spec = importlib.util.spec_from_file_location("verify", REPO / "report" / "refs" / "verify.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RECORD = {"type": "journal-article", "title": ["A Title"], "container-title": ["A Journal"], "volume": "1",
          "page": "1-10", "DOI": "10.1/x", "author": [{"family": "Doe", "given": "Jane"}],
          "published-print": {"date-parts": [[2001]]}}


def test_bib_entry_names_the_working_paper_read():
    v = _verify()
    with_note = v.bib_from_crossref("doe2001", RECORD, "NBER Working Paper 1 (2000)")
    assert "note = {Claims checked against NBER Working Paper 1 (2000)}" in with_note
    assert "note" not in v.bib_from_crossref("doe2001", RECORD)


def test_author_override_replaces_crossref_names_and_keeps_doi():
    v = _verify()
    entry = v.bib_from_crossref("doe2001", RECORD, author_override="Doe Smith, Jane")
    assert "author = {Doe Smith, Jane}" in entry and "Doe, Jane" not in entry
    assert "doi = {10.1/x}" in entry


def _synthetic_figure(start, end):
    """A 5 x 4 grid of panel frames like QJE Figure II, with one sloped solid line in the IP panel."""
    W, H = 1000, 1400
    im = Image.new("L", (W, H), 255)
    d = ImageDraw.Draw(im)
    lefts, tops = [100, 330, 560, 790], [100, 360, 620, 880, 1140]
    for t in tops:
        for lft in lefts:
            d.rectangle([lft, t, lft + 180, t + 200], outline=0, width=2)
    # IP panel (row 0, column 1): y from -1 to 1.5; a line from `start` at month 0 to `end` at month 48
    lo, hi = C.YLIMS[0][1]
    def y(v):
        return 100 + 200 - 200 * (v - lo) / (hi - lo)
    d.line([(330, y(start)), (330 + 180, y(end))], fill=0, width=5)
    return im, (tops, [t + 200 for t in tops], lefts, [lft + 180 for lft in lefts])


def test_frames_found_in_a_five_by_four_grid():
    im, expected = _synthetic_figure(-0.2, -0.7)
    tops, bots, lefts, rights = C.frames(np.asarray(im).astype(int))
    for got, want in zip((tops, bots, lefts, rights), expected):
        assert np.allclose(got, want, atol=2)


def test_trace_follows_a_line_from_its_seed():
    im, _ = _synthetic_figure(-0.2, -0.7)
    names = ["FEDFUNDS", "INDPRO"]
    old = C.TRACE
    C.TRACE = {"INDPRO": (False, [(24, -0.45)])}
    try:
        res = C.trace(im, names)
    finally:
        C.TRACE = old
    assert set(res) == {"INDPRO"}
    want = -0.2 - 0.5 * np.arange(49) / 48
    assert np.allclose(res["INDPRO"][2:47], want[2:47], atol=0.03)
