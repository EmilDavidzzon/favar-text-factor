"""Verify the references in sources.yaml and write references.bib and citation_audit.md.

Run from the repository root: python report/refs/verify.py
Only verified entries go into references.bib. Downloads go to a temporary directory and are not kept.
"""

from __future__ import annotations

import datetime as dt
import difflib
import html
import re
import subprocess
import tempfile
import time
import unicodedata
from pathlib import Path

import requests
import yaml

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "report" / "refs" / "sources.yaml"
BIB = ROOT / "report" / "references.bib"
AUDIT = ROOT / "report" / "citation_audit.md"
EXCLUDED = ROOT / "report" / "refs" / "excluded.yaml"
CROSSREF = "https://api.crossref.org/works"
HEADERS = {"User-Agent": "favar-text-factor reference check (python-requests)"}
TODAY = dt.date.today().isoformat()


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", html.unescape(s or "")).encode("ascii", "ignore").decode()
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"[^a-z0-9 ]+", " ", s.lower()).split().__str__()


def words(s: str) -> list[str]:
    s = unicodedata.normalize("NFKD", html.unescape(s or "")).encode("ascii", "ignore").decode()
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"[^a-z0-9 ]+", " ", s.lower()).split()


def sim(a: str, b: str) -> float:
    return difflib.SequenceMatcher(None, " ".join(words(a)), " ".join(words(b))).ratio()


_last = [0.0]


def get(url, headers=None, **kw):
    wait = 1.0 - (time.monotonic() - _last[0])
    if wait > 0:
        time.sleep(wait)
    h = {**HEADERS, **(headers or {})}
    try:
        r = requests.get(url, headers=h, timeout=60, **kw)
    finally:
        _last[0] = time.monotonic()
    for pause in (5, 15, 45):
        if r.status_code != 429:
            break
        time.sleep(pause)
        r = requests.get(url, headers=h, timeout=60, **kw)
    return r


def year_of(m: dict) -> int | None:
    for k in ("published-print", "published", "issued", "published-online"):
        dp = m.get(k, {}).get("date-parts")
        if dp and dp[0] and dp[0][0]:
            return int(dp[0][0])
    return None


def first_family(m: dict) -> str:
    a = m.get("author") or m.get("editor") or []
    return a[0].get("family", a[0].get("name", "")) if a else ""


def crossref_lookup(e: dict) -> tuple[dict | None, str]:
    if e.get("doi"):
        r = get(f"{CROSSREF}/{e['doi']}")
        if r.status_code != 200:
            return None, f"Crossref DOI lookup returned HTTP {r.status_code}"
        return r.json()["message"], f"Crossref record for doi:{e['doi']}"
    q = f"{e['title']} {e['first']}"
    r = get(CROSSREF, params={"query.bibliographic": q, "rows": 20})
    if r.status_code != 200:
        return None, f"Crossref query returned HTTP {r.status_code}"
    # Working-paper versions share the title, so rank by: title match, first author, year, published type.
    best, score, rank = None, 0.0, None
    for m in r.json()["message"]["items"]:
        t = (m.get("title") or [""])[0]
        s = sim(t, e["title"])
        if s < 0.85:
            continue
        fam = " ".join(words(first_family(m)))
        want = " ".join(words(e["first"]))
        y = year_of(m)
        cont_ok = not e.get("container_hint") or e["container_hint"].lower() in " ".join(m.get("container-title", [])).lower()
        key = (cont_ok, bool(fam) and (want in fam or fam in want), y is not None and abs(y - int(e["year"])) <= 1,
               m.get("type") in ("journal-article", "book-chapter"), s)
        if rank is None or key > rank:
            best, score, rank = m, s, key
    if best is None:
        return None, "no Crossref match"
    return best, f"Crossref bibliographic query, best match doi:{best.get('DOI')} (title similarity {score:.2f})"


def check_match(e: dict, m: dict) -> list[str]:
    problems = []
    t = (m.get("title") or [""])[0]
    if sim(t, e["title"]) < 0.85 and not " ".join(words(t)).startswith(" ".join(words(e["title"]))):
        problems.append(f"title differs: '{t}'")
    fam = " ".join(words(first_family(m)))
    want = " ".join(words(e["first"]))
    if not fam or (want not in fam and fam not in want):
        problems.append(f"first author differs or missing in the record: '{first_family(m)}'")
    y = year_of(m)
    if y is None or abs(y - int(e["year"])) > 1:
        problems.append(f"year differs: {y}")
    if e.get("container_hint") and e["container_hint"].lower() not in " ".join(m.get("container-title", [])).lower():
        problems.append(f"container differs: {m.get('container-title')}")
    return problems


def tex(s: str) -> str:
    s = html.unescape(re.sub(r"<[^>]+>", "", s or ""))
    return s.replace("&", r"\&").replace("%", r"\%").replace("_", r"\_").replace("#", r"\#")


def name_case(x: str) -> str:
    """Some Crossref records give names in capitals (WU, MUMTAZ); print them in title case."""
    if not (x.isupper() and len(x) > 1):
        return x
    t = x.title()
    return "Mc" + t[2:].capitalize() if t.startswith("Mc") else t


def clean_title(t: str) -> str:
    """Drop footnote stars, chapter numbers and a space before a colon that some records carry."""
    t = re.sub(r"^Chapter \d+\s+", "", t.strip())
    return re.sub(r"\s+:", ":", t).rstrip("*").strip()


def bib_from_crossref(key: str, m: dict, wp_version: str = "", author_override: str = "") -> str:
    # author_override: where the Crossref record splits a name wrongly, the name as the paper prints it
    authors = author_override or " and ".join(
        f"{tex(name_case(a.get('family', '')))}, {tex(name_case(a.get('given', '')))}".strip(", ") if a.get("family") else "{" + tex(a.get("name", "")) + "}"
        for a in (m.get("author") or []))
    typ = m.get("type")
    title = tex(clean_title((m.get("title") or [""])[0]))
    cont = tex((m.get("container-title") or [""])[0])
    f = {"author": authors, "title": "{" + title + "}", "year": str(year_of(m))}
    if typ == "journal-article":
        kind = "article"
        f["journal"] = cont
    elif typ in ("book-chapter", "book-part", "book-section"):
        kind = "incollection"
        f["booktitle"] = cont
        if m.get("publisher"):
            f["publisher"] = tex(m["publisher"])
    elif typ == "report" or typ == "posted-content":
        kind = "techreport"
        f["institution"] = tex(m.get("publisher", ""))
        if cont:
            f["type"] = cont
    else:
        kind = "misc"
        if cont:
            f["howpublished"] = cont
    for src, dst in (("volume", "volume"), ("issue", "number"), ("page", "pages")):
        if m.get(src):
            f[dst] = str(m[src]).replace("-", "--")
    if m.get("article-number") and "pages" not in f:
        f["pages"] = str(m["article-number"])
    f["doi"] = m.get("DOI", "")
    if wp_version:
        # the claims citing this entry were checked against an open working-paper version; say which
        f["note"] = f"Claims checked against {wp_version}"
    body = ",\n".join(f"  {k} = {{{v}}}" for k, v in f.items() if v)
    return f"@{kind}{{{key},\n{body}\n}}\n"


def bib_manual(e: dict) -> str:
    kind = e.get("type", "misc")
    f = {"author": e.get("author", ""), "title": "{" + e.get("bibtitle", e["title"]) + "}", "year": str(e["year"])}
    if kind == "techreport":
        f["institution"] = e.get("institution", "")
        if e.get("series"):
            f["type"] = e["series"]
        if e.get("number"):
            f["number"] = e["number"]
    for k in ("howpublished", "note"):
        if e.get(k):
            f[k] = e[k]
    if e.get("url"):
        f["url"] = e["url"]
    body = ",\n".join(f"  {k} = {{{v}}}" for k, v in f.items() if v)
    return f"@{kind}{{{e['key']},\n{body}\n}}\n"


def pdf_text(path: Path, pages: int = 3) -> str:
    out = subprocess.run(["pdftotext", "-l", str(pages), str(path), "-"], capture_output=True, text=True)
    return out.stdout


def check_doc(e: dict, tmp: Path) -> tuple[bool, str, str]:
    """Returns (ok, where, detail)."""
    url = e.get("url", "")
    if e["check"] == "localpdf":
        txt, where = pdf_text(Path(e["path"])), "PDF of the paper (local copy, not in the repository)"
    else:
        if not url and e.get("find_on"):
            r = get(e["find_on"])
            if r.status_code != 200:
                return False, e["find_on"], f"HTTP {r.status_code}"
            slug = "-".join(words(e["title"]))[:40]
            hits = sorted(set(re.findall(r'href="([^"]*' + re.escape(slug[:25]) + r'[^"]*)"', r.text)))
            if not hits:
                return False, e["find_on"], "document link not found on the listing page"
            url = hits[0] if hits[0].startswith("http") else "https://www.riksbank.se" + hits[0]
            e["url"] = url
        r = get(url)
        if r.status_code != 200:
            return False, url, f"HTTP {r.status_code}"
        where = url
        if e["check"] == "page":
            txt = r.text
        else:
            f = tmp / (e["key"] + ".pdf")
            f.write_bytes(r.content)
            txt = pdf_text(f)
            if e.get("authors_unknown"):
                e["first_page_text"] = txt[:600]
    tw = " ".join(words(txt))
    missing = []
    if e["title"] and " ".join(words(e["title"])) not in tw:
        missing.append("title")
    for s in e.get("surnames", []):
        if s.lower() not in tw:
            missing.append(f"author {s}")
    # number_in_url: the document does not print its series number, but the issuer's address for it holds it
    num_ok = e.get("number_in_url") and e["number_in_url"] in url
    if e.get("number") and e["check"] == "pdf" and not num_ok and e["number"].lower() not in txt.lower():
        missing.append(f"number {e['number']}")
    return (not missing), where, ("title and authors found" if not missing else "not found: " + ", ".join(missing))


def main() -> None:
    entries = yaml.safe_load(SRC.read_text())
    excluded = yaml.safe_load(EXCLUDED.read_text()) if EXCLUDED.exists() else []
    bib, rows = [], []
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        for e in entries:
            key = e["key"]
            try:
                if e["check"] == "crossref":
                    m, where = crossref_lookup(e)
                    if m is None:
                        rows.append((key, "not verified", where, "")); continue
                    if e.get("authors_from_doi") and not m.get("author"):
                        # The published record lists no authors: take them from a record of the same paper
                        # (working-paper version) whose title matches.
                        r2 = get(f"{CROSSREF}/{e['authors_from_doi']}")
                        m2 = r2.json()["message"] if r2.status_code == 200 else {}
                        if m2.get("author") and sim((m2.get("title") or [""])[0], (m.get("title") or [""])[0]) >= 0.95:
                            m = {**m, "author": m2["author"]}
                            where += f"; authors from doi:{e['authors_from_doi']} (same title)"
                    probs = check_match(e, m)
                    if probs:
                        rows.append((key, "not verified", where, "; ".join(probs))); continue
                    bib.append(bib_from_crossref(key, m, e.get("wp_version", ""), e.get("author_override", "")))
                    detail = f"{first_family(m)} ({year_of(m)}), {(m.get('container-title') or [''])[0]}"
                    if e.get("author_override"):
                        detail += f". Author field overridden: {e['override_reason']}"
                    if e.get("note"):
                        detail += f". {e['note']}"
                    rows.append((key, "verified", where, detail))
                elif e["check"] == "datacite":
                    r = get(f"https://doi.org/{e['doi']}", headers={**HEADERS, "Accept": "application/vnd.citationstyles.csl+json"})
                    if r.status_code != 200:
                        rows.append((key, "not verified", f"doi.org content negotiation for {e['doi']}", f"HTTP {r.status_code}")); continue
                    m = r.json()
                    t = m.get("title", "")
                    fam = (m.get("author") or [{}])[0].get("family", "")
                    if sim(t, e["title"]) < 0.85 or e["first"].lower() not in fam.lower():
                        rows.append((key, "not verified", "DataCite record", f"mismatch: {t} / {fam}")); continue
                    y = (m.get("issued", {}).get("date-parts") or [[None]])[0][0]
                    authors = " and ".join(f"{a.get('family')}, {a.get('given', '')}" for a in m.get("author", []))
                    bib.append(f"@misc{{{key},\n  author = {{{authors}}},\n  title = {{{{{tex(t)}}}}},\n  year = {{{y}}},\n"
                               f"  howpublished = {{arXiv:{e['doi'].split('arXiv.')[-1]}}},\n  doi = {{{e['doi']}}}\n}}\n")
                    rows.append((key, "verified", f"DataCite record for doi:{e['doi']}", f"{fam} ({y}), arXiv preprint"))
                else:
                    ok, where, detail = check_doc(e, tmp)
                    if e.get("authors_unknown"):
                        rows.append((key, "not verified", where, "authors not recorded in the literature file; first page text kept in the run log only")); continue
                    if ok:
                        bib.append(bib_manual(e))
                    extra = e.get("note") or e.get("audit_note")
                    rows.append((key, "verified" if ok else "not verified", where, detail + (f". {extra}" if extra else "")))
            except Exception as ex:  # network or parse failure: record and leave out
                rows.append((key, "not verified", e.get("url") or e.get("doi") or "Crossref", f"{type(ex).__name__}: {ex}"[:200]))
            print(rows[-1][0], rows[-1][1])
    BIB.write_text("% Generated by report/refs/verify.py from report/refs/sources.yaml. Only verified entries.\n"
                   f"% Checked on {TODAY}; see report/citation_audit.md.\n\n" + "\n".join(bib))
    L = ["# Citation audit", "",
         f"Generated by `report/refs/verify.py` on {TODAY}. An entry is in `references.bib` only if it is verified here. "
         "Crossref checks compare title, first author and year with the Crossref record and build the entry from that record; "
         "document checks download the document from the issuing institution and look for the title and every author surname. "
         "Claims cited in the text are checked separately; see the claims table below.", "",
         "| key | status | checked against | date | detail |", "|---|---|---|---|---|"]
    for k, st, where, det in rows:
        L.append(f"| {k} | {st} | {where} | {TODAY} | {det.replace('|', '/')} |")
    L += ["", "## Left out without a check", "", "| reference | reason |", "|---|---|"]
    for x in excluded:
        L.append(f"| {x['ref']} | {x['reason']} |")
    claims = ROOT / "report" / "refs" / "claims.md"
    if claims.exists():
        L += ["", claims.read_text().strip()]
    hand = ROOT / "report" / "refs" / "hand_check.md"
    if hand.exists():
        L += ["", hand.read_text().strip()]
    AUDIT.write_text("\n".join(L) + "\n")
    n_ok = sum(r[1] == "verified" for r in rows)
    print(f"{n_ok} of {len(rows)} verified")


if __name__ == "__main__":
    main()
