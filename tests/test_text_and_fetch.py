import io
import datetime as dt

import numpy as np
import pandas as pd
import pytest

from src.text import bis, score


def test_publication_date_formats():
    assert bis.publication_date("https://www.bis.org/review/r240109a.htm") == pd.Timestamp("2024-01-09")
    assert bis.publication_date("https://www.bis.org/review/r970108b.pdf") == pd.Timestamp("1997-01-08")
    assert bis.publication_date("https://www.bis.org/speeches/20260630-introductory-remarks") == pd.Timestamp("2026-06-30")
    assert bis.publication_date("https://www.bis.org/review/odd.htm") is None


def test_speech_date_rule():
    ok = {"url": "https://www.bis.org/review/r240109a.htm", "date": "2024-01-08 00:00:00"}
    bad = {"url": "https://www.bis.org/review/r240109a.htm", "date": "2024-12-08 00:00:00"}  # after publication
    assert bis.speech_date(ok) == (pd.Timestamp("2024-01-08"), "date field")
    d, src = bis.speech_date(bad)
    assert d == pd.Timestamp("2024-01-09") and src.startswith("publication date")


def test_institution_tagging():
    assert bis.institution("Speech by Mr Stefan Ingves, Governor of Sveriges Riksbank, at ...") == "riksbank"
    assert bis.institution("Speech by Ms Christine Lagarde, President of the European Central Bank, at ...") == "ecb"
    assert bis.institution("Remarks by Mr Jerome H Powell, Chair of the Board of Governors of the Federal Reserve System") == "fed"
    assert bis.institution("Speech by Mr X, Governor of the Bank of England") is None


def test_hawk_score_signs():
    assert score.dictionary_scores("Inflation is rising and growth is strong.")["hawk"] == 1.0
    assert score.dictionary_scores("Inflation is falling and growth is weak.")["hawk"] == -1.0
    assert score.dictionary_scores("Unemployment is rising.")["hawk"] == -1.0
    d = score.dictionary_scores("The weather was pleasant.")
    assert d["no_signal"] and d["hawk"] == 0.0


def test_finbert_sentence_selection():
    text = "The weather was fine today in town. Inflation has risen faster than expected. " * 3
    s = score.finbert_sentences(text, 2)
    assert len(s) == 2 and all("Inflation" in x for x in s)


def test_ecb_daily_to_monthly(tmp_path, monkeypatch):
    from src.fetch import ecb
    csv = "KEY,FREQ,TIME_PERIOD,OBS_VALUE\nk,D,2026-10-01,1.0\nk,D,2026-10-02,3.0\nk,D,2026-11-03,5.0\nk,D,2026-12-01,7.0\n"
    class R:
        status_code = 200
        text = csv
        content = csv.encode()
        url = "https://example.invalid"
    monkeypatch.setattr(ecb.requests, "get", lambda *a, **k: R())
    s = ecb.fetch_series("FM/D.TEST", today=dt.date(2026, 12, 18), raw_root=tmp_path)
    assert list(s.index.strftime("%Y-%m")) == ["2026-10", "2026-11"]   # current month dropped
    assert s.iloc[0] == 2.0 and s.iloc[1] == 5.0


def test_wu_xia_combines_shadow_and_funds_rate(tmp_path, monkeypatch):
    openpyxl = pytest.importorskip("openpyxl")
    from src.fetch import wu_xia
    df = pd.DataFrame({"date": pd.to_datetime(["2008-11-01", "2008-12-01", "2009-01-01"]), "ffr": [0.5, 0.1, 0.1], "wx": [None, -0.5, -1.0]})
    buf = io.BytesIO()
    with pd.ExcelWriter(buf) as w:
        pd.DataFrame([["", "Effective federal funds rate", "Wu-Xia shadow federal funds rate"]] + df.values.tolist()).to_excel(w, header=False, index=False)
    content = buf.getvalue()
    class R:
        def raise_for_status(self): pass
    r = R(); r.content = content
    monkeypatch.setattr(wu_xia.requests, "get", lambda *a, **k: r)
    s = wu_xia.fetch_series(today=dt.date(2026, 12, 18), raw_root=tmp_path)
    assert s.tolist() == [0.5, -0.5, -1.0]


def test_ledger_append_and_hash(tmp_path, monkeypatch):
    from src.eval import live
    monkeypatch.setattr(live, "LIVE", tmp_path)
    monkeypatch.setattr(live, "FCST", tmp_path / "forecasts.csv")
    monkeypatch.setattr(live, "HASH", tmp_path / "forecasts.sha256")
    row = {k: "1" for k in live.FIELDS}
    live.append([row, {**row, "model": "AR"}])
    led = live.read_ledger()
    assert len(led) == 2 and len((tmp_path / "forecasts.sha256").read_text().split()) == 2
    h = (tmp_path / "forecasts.sha256").read_text().split()
    assert live.row_hash({k: str(led.iloc[1][k]) for k in live.FIELDS}) == h[1]
