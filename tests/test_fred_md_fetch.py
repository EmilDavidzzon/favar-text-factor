"""Offline tests for the FRED-MD page parser, archive naming and CSV reader."""

import io
import zipfile

import pandas as pd
import pytest

from src.fetch import fred_md as f

PAGE = """
<html><body>
<a href="/-/media/project/frbstl/stlouisfed/research/fred-md/fred-md_appendix0324.zip?sc_lang=en&amp;hash=AB">FRED-MD Appendix (.zip)</a>
<a href="/-/media/project/frbstl/stlouisfed/research/fred-md/historical_fred-md.zip?sc_lang=en&amp;hash=CD">Historical Vintages of FRED-MD 1999-08 to 2014-12 (.zip 45 MB)</a>
<a href="/-/media/project/frbstl/stlouisfed/research/fred-md/historical-vintages-of-fred-md-2015-01-to-2025-12.zip">Historical Vintages of FRED-MD 2015-01 to 2025-12</a>
<a href="/-/media/project/frbstl/stlouisfed/research/fred-md/historical-vintages-of-fred-qd-2018-05-to-2025-12.zip">FRED-QD vintages</a>
<a href="/-/media/project/frbstl/stlouisfed/research/fred-md/monthly/2026-11-md.csv">current.csv</a>
<a href="/-/media/project/frbstl/stlouisfed/research/fred-md/monthly/2026-11-md.csv">2026-11.csv</a>
<a href="/-/media/project/frbstl/stlouisfed/research/fred-md/monthly/2026-rev-08-md.csv">2026-08.csv</a>
<a href="/-/media/project/frbstl/stlouisfed/research/fred-md/quarterly/2026-11-qd.csv">current.csv</a>
</body></html>
"""


def test_parse_page_finds_current_monthly_and_archives():
    links = f.parse_page(PAGE)
    assert links.current.filename == "2026-11-md.csv"
    assert links.current.vintage == "2026-11"
    assert links.current.url.startswith("https://www.stlouisfed.org/-/media/")
    by_name = {m.filename: m for m in links.monthly}
    assert set(by_name) == {"2026-11-md.csv", "2026-rev-08-md.csv"}
    assert by_name["2026-rev-08-md.csv"].vintage == "2026-08"
    assert by_name["2026-rev-08-md.csv"].revised
    # FRED-QD archive and quarterly files are ignored
    assert [z.filename for z in links.historical_zips] == [
        "historical-vintages-of-fred-md-2015-01-to-2025-12.zip",
        "historical_fred-md.zip",
    ]
    assert links.appendix.filename == "fred-md_appendix0324.zip"


def test_parse_page_fails_loudly_without_current_link():
    with pytest.raises(f.FredMdError):
        f.parse_page(PAGE.replace(">current.csv<", ">latest<"))


@pytest.mark.parametrize(
    "member, expected",
    [
        ("Historical FRED-MD Vintages Final/1999-08.csv", ("1999", "08")),
        ("2017-03.csv", ("2017", "03")),
        ("FRED-MD_2024m03.csv", ("2024", "03")),
        ("FRED-MD-2025m08.csv", ("2025", "08")),
    ],
)
def test_zip_member_names(member, expected):
    m = f._ZIP_MEMBER_RE.search(member)
    assert m is not None and m.groups() == expected


def test_zip_member_rejects_non_vintage_files():
    assert f._ZIP_MEMBER_RE.search("Historical FRED-MD Vintages Final/ReadMe.pdf") is None


CSV = """sasdate,RPI,FEDFUNDS,CPIAUCSL
Transform:,5,2,6
1/1/1959,2437.296,2.48,29.01
2/1/1959,2446.902,2.43,29.0
3/1/1959,2462.689,,28.97
,,,
"""


def test_read_fred_md_csv():
    data, tcodes = f.read_fred_md_csv(io.StringIO(CSV))
    assert list(tcodes) == [5, 2, 6]
    assert list(tcodes.index) == ["RPI", "FEDFUNDS", "CPIAUCSL"]
    assert data.shape == (3, 3)
    assert data.index[0] == pd.Timestamp("1959-01-01")
    assert data.index[-1] == pd.Timestamp("1959-03-01")
    assert pd.isna(data.loc["1959-03-01", "FEDFUNDS"])


def test_read_fred_md_csv_requires_transform_row():
    with pytest.raises(f.FredMdError):
        f.read_fred_md_csv(io.StringIO("sasdate,RPI\n1/1/1959,1.0\n"))


def test_list_and_load_vintages_from_cache(tmp_path):
    raw = tmp_path / "raw"
    day = raw / "fred_md" / "2026-12-18"
    day.mkdir(parents=True)
    with zipfile.ZipFile(day / "historical_fred-md.zip", "w") as zf:
        zf.writestr("Historical FRED-MD Vintages Final/1999-08.csv", CSV)
        zf.writestr("FRED-MD_2024m03.csv", CSV)
    (day / "2026-11-md.csv").write_text(CSV)
    rows = [
        {"source": "fred_md", "kind": "historical_zip", "vintage": "", "filename": "historical_fred-md.zip",
         "download_date": "2026-12-18", "path": "fred_md/2026-12-18/historical_fred-md.zip"},
        {"source": "fred_md", "kind": "current", "vintage": "2026-11", "filename": "2026-11-md.csv",
         "download_date": "2026-12-18", "path": "fred_md/2026-12-18/2026-11-md.csv"},
    ]
    for r in rows:
        f._append_manifest(r, raw / "MANIFEST.csv")
    v = f.list_vintages(raw)
    assert list(v) == ["1999-08", "2024-03", "2026-11"]
    data, tcodes = f.load_vintage("2024-03", raw)
    assert data.shape == (3, 3)
    assert f.latest_current_path(raw).name == "2026-11-md.csv"


def test_download_refuses_to_overwrite(tmp_path):
    (tmp_path / "x.csv").write_text("old")
    rf = f.RemoteFile("monthly", "https://example.invalid/x.csv", "x.csv")
    with pytest.raises(f.FredMdError):
        f._download(None, rf, tmp_path)
    assert (tmp_path / "x.csv").read_text() == "old"


def write_manifest(raw, *rows):
    with (raw / "MANIFEST.csv").open("w") as fh:
        print(",".join(f.MANIFEST_FIELDS), file=fh)
        for kind, vintage, day, name in rows:
            print(",".join({"source": "fred_md", "kind": kind, "vintage": vintage, "filename": name, "download_date": day,
                            "path": f"fred_md/{day}/{name}"}.get(k, "") for k in f.MANIFEST_FIELDS), file=fh)


def test_a_download_that_happened_on_another_machine_does_not_count(tmp_path):
    """The manifest is in the repository and the daily job adds to it, but the files are not. After a pull its newest
    line names a file that is not here."""
    write_manifest(tmp_path, ("current", "2026-11", "2026-12-22", "2026-11-md.csv"), ("appendix", "", "2026-12-22", "a.zip"),
                   ("current", "2026-12", "2026-12-30", "2026-12-md.csv"), ("appendix", "", "2026-12-30", "a.zip"))
    for read in (f.latest_current_path, f.load_appendix):
        with pytest.raises(f.FredMdError, match="python -m src.fetch.fred_md"):
            read(tmp_path)
    folder = tmp_path / "fred_md" / "2026-12-22"
    folder.mkdir(parents=True)
    (folder / "2026-11-md.csv").write_text("x")
    with zipfile.ZipFile(folder / "a.zip", "w") as z:
        z.writestr("FRED-MD_updated_appendix.csv", "id,tcode,fred,description,group\n1,5,RPI,Real Personal Income,1\n")
    assert f.latest_current_path(tmp_path) == folder / "2026-11-md.csv"
    assert list(f.load_appendix(tmp_path).index) == ["RPI"]
