"""Bulk rows that hold a whole BIS web page (bis.page_dump_text, bis.clean_page_dumps, bis.dedupe).

The dump below is made up in the shape of the rows in speeches-2026.zip: site navigation, the title
block, the description, the speech, the BIS disclaimer and the footer. No real speech text.
"""

import datetime as dt
import io
import zipfile

import pandas as pd

from src.text import bis, bis_listing as L

NAV = ("#### [About the BIS](/about)\n\n[The BIS supports central banks' pursuit of monetary and financial stability.](/about)\n\n"
       "- [Governance &amp; organisation](/about/organisation/overview)\n- [Inflation statistics](/statistics)\n\nBack\n\n"
       "###### Statistics &amp; glossary\n\n- [Statistics](/committees/cpmi/payment)\n\nSearch\n\nSubmit search\n\n"
       "1. [Home](/)\n2. [Speeches](/speeches)")
FOOTER = ("The views expressed in this speech are those of the speaker and do not necessarily reflect those of the BIS.\n\n"
          "## Authors\n\n##### [Ann Author](/author/ann-author)\n\n##### About\n\n- [Careers](/about/careers/overview)")
DESC = "Speech by Ms Ann Author, Member of the Board of Governors of the Federal Reserve System, at a conference, Washington DC, 28 September 2026."
PARAS = ["Thank you for the invitation. Inflation has come down but remains above our target, and wage growth is still strong.",
         "We will keep policy restrictive for some time. The labour market is tight and demand remains firm across the economy."]


def dump(title="An update", desc=DESC, paras=PARAS, author="Ann Author"):
    meta = (f"# {title}\n\nBy\n\n[{author}](/author/ann-author)\n\n###### Type\n\nSpeech\n\n###### Subtype\n\nCentral banker's speech\n\n"
            "###### Date delivered\n\n29 September 2026\n\n###### Country\n\nUnited States\n\n###### Topics\n\nInflation\n\nMonetary policy")
    return "\n\n".join([NAV, meta, desc, *paras, FOOTER])


def test_page_dump_text_keeps_only_the_speech():
    t = bis.page_dump_text(dump(), "An update", DESC, "Ann Author")
    assert t.split("\n\n") == ["## Ann Author: An update", DESC, "* * *", *PARAS]
    assert "About the BIS" not in t and "views expressed" not in t and "Careers" not in t
    assert bis.is_english(t)


def test_page_dump_text_matches_the_web_page():
    # the same speech as markdown in the bulk file and as HTML on the website gives the same text
    md = ['Growth was firm in the third quarter. [1](#footnote-1-abc) Prices rose "  [faster than expected](https://x.org/a)  ," as *The Survey* , Issue 2, notes.',
          "### 2 Outlook", "- Rates will stay high.", "3 Footnotes",
          "| [1](#footnoteref-1-abc)   | See the survey.                  |\n|---|---|"]
    html = ['Growth was firm in the third quarter.<sup>1</sup> Prices rose "<a href="https://x.org/a">faster than expected</a>," as <em>The Survey</em>, Issue 2, notes.',
            "2 Outlook", "Rates will stay high.", "Footnotes", "1", "See the survey."]
    url = "https://www.bis.org/speeches/20260929-an-update"
    page = (f'<html><head><meta name="description" content="{DESC}" /><meta name="citation_title" content="An update" />'
            f'<meta name="citation_author" content="Ann Author" /></head><body><div class="text__component">'
            + "".join(f"<p>{p}</p>" for p in html) + "</div></body></html>")
    from_page = L.parse_speech(page, url)["text"]
    from_dump = bis.page_dump_text(dump(paras=md), "An update", DESC, "Ann Author")
    assert from_dump == from_page


def test_page_dump_text_leaves_other_text_alone():
    assert bis.page_dump_text("## Ann Author: A title\n\n" + DESC + "\n\n* * *\n\n" + PARAS[0], "A title", DESC, "Ann Author") is None
    # a dump whose description cannot be found is not cut on a guess
    assert bis.page_dump_text(dump(), "An update", "Some other description, 1 May 2026.", "Ann Author") is None


def test_clean_page_dumps_changes_only_dumps(capsys):
    df = pd.DataFrame([
        {"url": "u1", "title": "An update", "description": DESC, "date": "2026-09-28", "text": dump(), "author": "Ann Author"},
        {"url": "u2", "title": "Old format", "description": DESC, "date": "2026-09-28", "text": "## Ann Author: Old format\n\n" + PARAS[0], "author": "Ann Author"},
        {"url": "u3", "title": "Unknown", "description": "No match, 1 May 2026.", "date": "2026-05-01", "text": dump(), "author": "Ann Author"}])
    out = bis.clean_page_dumps(df)
    assert out.text[0].startswith("## Ann Author: An update")
    assert out.text[1] == df.text[1] and out.text[2] == df.text[2]
    assert "1 cleaned, 1 left as they are" in capsys.readouterr().out
    assert df.text[0] == dump()   # the input frame is not changed


def test_dedupe_does_not_match_speeches_by_their_navigation():
    base = {"institution": "fed", "speech_date": pd.Timestamp("2026-09-28"), "title": "t", "description": DESC}
    rows = pd.DataFrame([
        # two different speeches still holding the whole page (the cleaner could not reduce them): kept apart
        {**base, "url": "https://www.bis.org/speeches/20260928-a", "text": dump(paras=PARAS[:1])},
        {**base, "url": "https://www.bis.org/speeches/20260929-b", "text": dump(paras=PARAS[1:])},
        # identical cleaned text at two URLs: one speech, kept at its first publication
        {**base, "url": "https://www.bis.org/speeches/20260930-c", "text": "## X\n\n" + PARAS[0]},
        {**base, "url": "https://www.bis.org/speeches/20261005-c-again", "text": "## X\n\n" + PARAS[0], "speech_date": pd.Timestamp("2026-10-01")}])
    out = bis.dedupe(rows)
    assert out.speech_id.tolist() == ["20260928-a", "20260929-b", "20260930-c"]


def test_load_corpus_keeps_two_speeches_that_share_the_page_layout(tmp_path):
    today = dt.date(2026, 12, 19)
    rows = [{"url": "https://www.bis.org/speeches/20260928-a", "title": "A", "description": DESC, "date": "2026-09-22 00:00:00",
             "text": dump("A", paras=PARAS[:1] * 3), "author": "Ann Author"},
            {"url": "https://www.bis.org/speeches/20260929-b", "title": "B", "description": DESC.replace("28 September", "27 September"),
             "date": "2026-09-27 00:00:00", "text": dump("B", DESC.replace("28 September", "27 September"), PARAS[1:] * 3), "author": "Ann Author"}]
    d = tmp_path / "bis" / today.isoformat()
    d.mkdir(parents=True)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("speeches_2026.csv", pd.DataFrame(rows).to_csv(index=False))
    (d / "speeches-2026.zip").write_bytes(buf.getvalue())
    c = bis.load_corpus(years=[2026], today=today, raw_root=tmp_path)
    assert c.speech_id.tolist() == ["20260928-a", "20260929-b"]
    assert c.english.all() and c.text.str.startswith("## Ann Author").all()


class FakeModel:
    def __init__(self):
        self.ids = []

    def tone(self, sents):
        self.ids.append(sents[0][:12])
        return 0.25, len(sents)


def test_finbert_scores_again_a_speech_whose_text_became_english(tmp_path, monkeypatch):
    from src.text import run_text
    monkeypatch.setattr(run_text, "FB", tmp_path)
    pd.DataFrame({"speech_id": ["fixed", "still-foreign", "scored"], "tone": [None, None, 0.7], "n_sent": [0, 0, 5]}) \
        .to_csv(tmp_path / "2026.csv", index=False)
    text = " ".join(PARAS)
    c = pd.DataFrame({"speech_id": ["fixed", "still-foreign", "scored"], "source": "bulk", "file_year": 2026,
                      "english": [True, False, True], "text": text})
    m = FakeModel()
    run_text.finbert_year(c, 2026, m)
    out = pd.read_csv(tmp_path / "2026.csv").set_index("speech_id")
    assert len(m.ids) == 1
    assert out.loc["fixed", "tone"] == 0.25 and out.loc["fixed", "n_sent"] > 0
    assert pd.isna(out.loc["still-foreign", "tone"]) and out.loc["scored", "tone"] == 0.7
