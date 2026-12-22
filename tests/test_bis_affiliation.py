"""D1: a speech belongs to the central bank that employs the speaker (src/text/bis.py)."""

import pandas as pd
import pytest

from src.text import bis

CASES = [
    # a speaker from another central bank at, or about, one of the three
    ("Statement by Mr Gent Sejko, Governor of the Bank of Albania, at the European Central Bank General Council Seminar, "
     "Frankfurt am Main, 26 November 2026.", "Gent Sejko", None),
    ("Welcome address by Ms Victoria Rodríguez Ceja, Governor of Bank of Mexico, at the Fourth Women in Central Banking Workshop, "
     "organised by Bank of Mexico, the Federal Reserve Bank of Dallas and Norges Bank, Mexico City.", "Victoria Rodríguez Ceja", None),
    # national governors on an ECB body belong to the national bank
    ("Speech by Dr Joachim Nagel, President of the Deutsche Bundesbank and Member of the Governing Council of the European Central "
     "Bank, at the University of Frankfurt.", "Joachim Nagel", None),
    # two of the three banks in one description
    ("Speech by Ms Isabel Schnabel, Member of the Executive Board of the European Central Bank, at the Sveriges Riksbank "
     "conference, Stockholm.", "Isabel Schnabel", "ecb"),
    ("Remarks by Mr Ben S Bernanke, Chairman of the Board of Governors of the US Federal Reserve System, at a conference sponsored "
     "by the European Central Bank, Frankfurt.", "Ben S Bernanke", "fed"),
    ("Speech by Mr Stefan Ingves, Chairman of the Basel Committee on Banking Supervision and Governor of Sveriges Riksbank, at the "
     "Federal Reserve Bank of Chicago.", "Stefan Ingves", "riksbank"),
    ("At the invitation of the European Central Bank: speech by Mr Erik Thedéen, Governor of the Sveriges Riksbank, Frankfurt.",
     "Erik Thedéen", "riksbank"),
    # older names of the Riksbank, and the employer in front of the name
    ("Speech by Mr Urban Bäckström, Governor of the Bank of Sweden, at the Stockholm Chamber of Commerce.", "Urban Bäckström", "riksbank"),
    ("Speech given by the Governor of the Bank of Sweden, Mr Urban Bäckström, in Umeå on 9 February 1998.", "Urban Bäckström", "riksbank"),
    ("Speech by Ms Eva Srejber, Deputy Governor of the Swedish Central Bank, in Gothenburg.", "Eva Srejber", "riksbank"),
    ("Speech by Mr Villy Bergström, Deputy Governor of the Swedish National Bank, in Stockholm.", "Villy Bergström", "riksbank"),
    ("Speech by Mr Lars Heikensten, First Deputy Governor of the Central Bank of Sweden, in Lund.", "Lars Heikensten", "riksbank"),
    # the reserve banks are part of the Federal Reserve
    ("Remarks by Mr William C Dudley, President and Chief Executive Officer of the Federal Reserve Bank of New York, at the Bank of "
     "England, London.", "William C Dudley", "fed"),
]


@pytest.mark.parametrize("description,author,bank", CASES, ids=[c[1].split()[-1] + str(i) for i, c in enumerate(CASES)])
def test_institution_is_the_speakers_own_employer(description, author, bank):
    assert bis.institution(description, author) == bank


def test_a_description_without_an_employer_takes_the_one_of_the_speakers_nearest_speech():
    rows = [("r100115a", "2010-01-14", "Sarah Bloom Raskin", "Remarks by Ms Sarah Bloom Raskin, Commissioner, at a law school."),
            ("r101110a", "2010-11-09", "Sarah Bloom Raskin", "Speech by Ms Sarah Bloom Raskin, Member of the Board of Governors of the "
                                                             "Federal Reserve System, in Washington DC."),
            ("r100301a", "2010-02-28", "Mark Carney", "Remarks by Mr Mark Carney, Governor of the Bank of Canada, in Ottawa."),
            ("r100401a", "2010-03-31", "Mark Carney", "Remarks by Mr Mark Carney, at the Federal Reserve Bank of New York."),
            ("r100501a", "2010-04-30", "Nobody Known", "Remarks at the European Central Bank by Mr Nobody Known, a guest.")]
    df = pd.DataFrame([{"url": f"https://www.bis.org/review/{i}.pdf", "title": "T", "description": d, "date": day, "author": a,
                        "text": "the of and to in that is for on with " * 30} for i, day, a, d in rows])
    kept = bis.tag(df)
    assert dict(zip(kept.url.str[-12:-4], kept.institution)) == {"r100115a": "fed", "r101110a": "fed"}
