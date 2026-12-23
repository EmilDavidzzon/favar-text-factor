"""What "How to reproduce" in README.md promises: stored forecasts are reused and the run says so, a US result can be
computed on the FRED-MD vintage it came from, and the hashes behind each Swedish panel are kept (audit findings F2, F5, E2, E4)."""
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from src.eval import run_forecasts as R
from src.fetch import fred_md
from src.models import run_added, run_gibbs, run_text_favar, run_us_bbe, run_us_extension
from src.panel.run_sweden_panel import keep_record
from src.report import disclosures
from src.report import generate as G

REPO = Path(__file__).resolve().parents[1]


# ------------------------------------------------------------------------------ F2: stored forecasts
@pytest.fixture
def three_origins(tmp_path, monkeypatch):
    """A Swedish backtest of three origins, one target and one horizon, without data or models."""
    asked = []

    class Data:
        targets = {"ip": "IP_BD"}

        def __init__(self, prereg):
            pass

        def origins(self):
            return list(pd.date_range("2013-01", periods=3, freq="MS"))

        def at(self, o):
            asked.append(o.strftime("%Y-%m"))
            return {"idx": range(100), "date": o}

        def truth(self, date, target, h):
            return 1.0

    monkeypatch.setattr(R, "SwedenData", Data)
    monkeypatch.setattr(R, "OUTDIR", tmp_path)
    monkeypatch.setattr(R, "PREREG", tmp_path / "prereg.yaml")
    (tmp_path / "prereg.yaml").write_text("horizons: [1]\n")
    monkeypatch.setattr(R, "select_hp", lambda d, target, h: {})
    monkeypatch.setattr(R, "forecasts", lambda d, target, h, hp, models, rolling=None: dict.fromkeys(models, 2.0))
    (tmp_path / "sweden").mkdir()
    return SimpleNamespace(folder=tmp_path / "sweden", asked=asked)


def test_stored_forecasts_are_not_computed_again_and_the_run_says_so(three_origins, capsys):
    for m in ("2013-01", "2013-02", "2013-03"):
        (three_origins.folder / f"{m}.csv").write_text("stored\n")
    R.main(["--country", "sweden"])
    assert three_origins.asked == []
    assert all(f.read_text() == "stored\n" for f in three_origins.folder.iterdir())
    assert "sweden: 0 origins computed; 3 already had a file" in capsys.readouterr().out


def test_an_origin_without_its_file_is_computed_again(three_origins, capsys):
    for m in ("2013-01", "2013-03"):
        (three_origins.folder / f"{m}.csv").write_text("stored\n")
    R.main(["--country", "sweden"])
    assert set(pd.read_csv(three_origins.folder / "2013-02.csv").forecast) == {2.0}
    assert (three_origins.folder / "2013-01.csv").read_text() == "stored\n"
    assert "sweden: 1 origins computed; 2 already had a file" in capsys.readouterr().out


# ------------------------------------------------------------------------------ F5: the vintage behind a US result
class Loaded(Exception):
    """The script asked for its data; nothing after that is needed."""


@pytest.mark.parametrize("script, args", [(run_us_bbe, []), (run_us_extension, []), (run_gibbs, ["--only", "us"]), (run_text_favar, [])],
                         ids=lambda x: getattr(x, "__name__", ""))
def test_every_us_script_can_use_an_older_vintage(script, args, monkeypatch):
    asked = []

    def load(*a, vintage=None):
        asked.append(vintage)
        raise Loaded

    monkeypatch.setattr(fred_md, "load_current", load)
    monkeypatch.setattr(run_text_favar, "sweden_runs", lambda cfg, n: (None, {"run": {"state_names": ["POLICY_RATE"]}}, None))
    for more in ([], ["--vintage", "2026-11"]):
        with pytest.raises(Loaded):
            script.main(args + more)
    assert asked == [None, "2026-11"]


def test_the_added_us_checks_pass_the_vintage_on(monkeypatch):
    asked = []

    def load(*a, vintage=None):
        asked.append(vintage)
        raise Loaded

    monkeypatch.setattr(fred_md, "load_current", load)
    for run in (lambda: run_added.one(("us_extension", {"vintage": "2026-11"})), lambda: disclosures.orders_as_fast("2026-11")):
        with pytest.raises(Loaded):
            run()
    assert asked == ["2026-11", "2026-11"]


def test_load_current_reads_the_vintage_asked_for(monkeypatch):
    monkeypatch.setattr(fred_md, "latest_current_path", lambda root: "newest file")
    monkeypatch.setattr(fred_md, "read_fred_md_csv", lambda path: path)
    monkeypatch.setattr(fred_md, "load_vintage", lambda v, root: f"vintage {v}")
    assert fred_md.load_current() == "newest file"
    assert fred_md.load_current(vintage="2026-11") == "vintage 2026-11"


# ------------------------------------------------------------------------------ F5: the hashes behind a Swedish panel
def test_the_record_of_a_panel_is_kept_and_never_overwritten(tmp_path):
    first = keep_record({"fetched": "2026-12-22", "files": {"a": "1"}}, tmp_path / "freezes")
    keep_record({"fetched": "2027-01-15", "files": {"a": "2"}}, tmp_path / "freezes")
    keep_record({"fetched": "2026-12-22", "files": {"a": "3"}}, tmp_path / "freezes")
    assert first.name == "2026-12-22.json" and json.loads(first.read_text())["files"] == {"a": "1"}
    assert len(list((tmp_path / "freezes").iterdir())) == 2


def test_the_newest_record_is_also_kept_under_its_day():
    newest = json.loads((G.RES / "sweden_panel_freeze.json").read_text())
    assert (G.RES / "sweden_panel_freezes" / f"{newest['fetched']}.json").exists()


# ------------------------------------------------------------------------------ F5: running on the frozen files
def test_a_partial_copy_of_the_frozen_files_runs_and_a_changed_file_does_not(tmp_path):
    """tools/frozen.py in a small repository of its own: two files are listed, one of them is there."""
    there = tmp_path / "data" / "raw" / "scb" / "2026-12-22" / "a.json"
    for folder in (there.parent, tmp_path / "tools", tmp_path / "src"):
        folder.mkdir(parents=True)
    there.write_text("as frozen")
    (tmp_path / "data" / "frozen_2026-12-22.sha256").write_text(
        f"{hashlib.sha256(b'as frozen').hexdigest()}  raw/scb/2026-12-22/a.json\n{'0' * 64}  raw/bis/2026-12-22/speeches.zip\n")
    (tmp_path / "tools" / "frozen.py").write_text((REPO / "tools" / "frozen.py").read_text())
    (tmp_path / "src" / "model.py").write_text("import sys\n\n\ndef main():\n    print('ran with', sys.argv[1:])\n")
    (tmp_path / "src" / "download.py").write_text("import socket\n\n\ndef main():\n    socket.create_connection(('127.0.0.1', 9))\n")

    def run(*args):
        r = subprocess.run([sys.executable, "tools/frozen.py", *args], cwd=tmp_path, capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    code, out = run("src.model")
    assert code and "missing: raw/bis/2026-12-22/speeches.zip" in out and "ran with" not in out
    code, out = run("--partial", "src.model", "--only", "us")
    assert not code and "1 files, all hashes match, 1 missing" in out and "ran with ['--only', 'us']" in out
    code, out = run("--partial", "src.download")          # what a module does when it does not find its file
    assert code and "no network in a frozen run" in out
    there.write_text("something else")
    code, out = run("--partial", "src.model")
    assert code and "changed: raw/scb/2026-12-22/a.json" in out and "ran with" not in out


# ------------------------------------------------------------------------------ E2 and E4: sentences that lean on a count
def test_notes_on_orders_and_inventories_quote_the_count():
    count = json.loads((G.RES / "disclosures.json").read_text())["orders_as_fast"]
    most, ip = f"{count['largest_change']:.3f}", f"{count['by_series']['INDPRO']:.3f}"
    phase1 = (REPO / "reports" / "us_bbe_phase1.md").read_text()
    assert f"by more than {most}, and industrial production by {ip} at most" in phase1
    assert f"by at most {most}" in (REPO / "reports" / "panel_report.md").read_text()


def test_the_caption_says_when_output_rises_after_the_us_tightening(tmp_path, monkeypatch):
    monkeypatch.setattr(G, "RES", tmp_path)
    h = np.arange(5)

    def write(q05):
        pd.concat([pd.DataFrame({"spec": s, "series": "INDPRO", "h": h, "q05": q05, "q95": 1.0}) for s in ("us_no_text", "us_text_before")]).to_csv(
            tmp_path / "text_favar_irf.csv", index=False)

    write([-1, 1, 1, 1, -1])
    assert "in months 1 to 3 without speeches and 1 to 3 with them" in G.rise_after_tightening()
    write([-1, -1, -1, -1, -1])
    assert G.rise_after_tightening() == ""


# ------------------------------------------------------------------------------ the PDF
def test_the_pdf_carries_no_time_stamp():
    """The daily job builds the PDF every day. Without these lines it would commit a new file each time."""
    main = (REPO / "report" / "main.tex").read_text()
    for line in (r"\pdfinfoomitdate=1", r"\pdftrailerid{}", r"\pdfsuppressptexinfo=-1"):
        assert re.search("^" + re.escape(line), main, re.M), line
