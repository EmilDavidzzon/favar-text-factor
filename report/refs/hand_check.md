## Second run, 19 December 2026: retries

- The 21 claims that the first run had checked only against search snippets were tried again against Crossref (the cited record and every record with the same title, including NBER, FEDS and SSRN versions) and doi.org. Only one gave an abstract: the FEDS 2004-03 version of Bernanke, Boivin and Eliasz, now the check for `bernanke2005measuring`. Publisher pages, RePEc, NBER and SSRN cannot be opened from the build environment. The other 20 claims were cut back to what the title and the bibliographic record support, and Sims (1992) is no longer cited. Each row in the claims table says which.
- `stock2016dynamic`: the Crossref record for doi:10.1016/bs.hesmac.2016.04.002 still has no authors, so the entry stays out. It is not cited in the report.
- `araci2019finbert`: doi.org content negotiation for arXiv DOIs redirects to data.crosscite.org, which the build cannot reach. The model card of ProsusAI/finbert on Hugging Face gives the same title, author, year and arXiv number, but that is not the paper's publisher, so the entry stays out. It is not cited in the report; the report uses the FinBERT of Huang, Wang and Yang (2023).

## Third run, 19 December 2026: open full texts

The task was to check each cut-back claim, and Sims (1992), against an open full text. What the build could reach on 19 December 2026:

- **arXiv: reachable.** Goulet Coulombe, Leroux, Stevanovic and Surprenant (2021) is on arXiv (2008.01714v2). Its abstract and Section 1 (p. 1) support the specific claim, which is back in the report and cites the published IJF article; the check was against the working-paper version. Araci (2019) is also on arXiv (1908.10063, title and author match), but it is not cited in the report, so it stays out of the references.
- **RePEc IDEAS: reachable for pages, not for files.** The IDEAS pages give the published abstracts and list open working-paper versions, but every open file found sits on a host the build cannot reach: cowles.yale.edu (Sims 1992, Cowles Foundation Discussion Paper 1011), fmwww.bc.edu (Bai and Ng 2002, Boston College WP 440; Giacomini and White 2006, Boston College WP 572), www.norges-bank.no (Bjørnland 2009, Norges Bank WP 2009/09), www.escholarship.org and econwpa.ub.uni-muenchen.de (Giacomini and White 2006). NBER refuses the build's requests (HTTP 403 from nber.org) for Bernanke and Boivin (2003, w8379), Boivin and Ng (2006, w9829) and Diebold and Mariano (1995, t0169). Publisher sites are blocked.
- No open version was found from the build for Stock and Watson (2002, JASA), Boivin, Giannoni and Mojon (2009), Boivin and Giannoni (2009), Potjagailo (2017), Hansen and McMahon (2016), Hanson (2004), Kilian (1998), Harvey, Leybourne and Newbold (1997), Bai and Ng (2006) or Stock and Watson (2002, JBES).

So, apart from Goulet Coulombe et al. (2021), every claim stays as it was (cut back to its title) and stays on the list below, and Sims (1992) stays uncited. After the length trim of the third run, 18 cut-back claims remained in the claims table and 15 of them were cited; with Bjørnland (2009) restored below, 17 remain and 14 are cited; Hansen, McMahon and Prat (2018) and Blinder et al. (2008) were dropped in the third run's length trim, and Boivin and Ng (2006) and Forni et al. (2000) in the second run's. The open working papers named above are the quickest way to restore them by hand.

After the environment allowed www.riksdagen.se, cowles.yale.edu, fmwww.bc.edu and www.norges-bank.no later in the third run:

- Sims (1992) is restored: the Cowles Foundation Discussion Paper 1011 (March 1992) is a scan, and its abstract (read from the page image) supports the price-puzzle claim. The report cites the published article; the check was against the working paper.
- Bjørnland (2009) is restored from the abstract of Norges Bank Working Paper 2009/09 (4 June 2009).
- Ravn and Wilkins (2026) is verified on riksdagen.se (Reports from the Riksdag 2025/26:RFR8) and cited in the Swedish discussion, with Table 3 (p. 49) and the executive summary (p. 9).
- fmwww.bc.edu resets the connection, so Bai and Ng (2002) and Giacomini and White (2006) are still unchecked.

## Still to check by hand (Emil)

1. The claims cut back to their titles (all but Goulet Coulombe et al. 2021, restored in the third run). If you want a specific result back in the text, read the paper and restore it, with a page reference: Stock and Watson (2002, JBES), the 215-series forecast comparison; Bai and Ng (2006), the root-T condition behind treating estimated factors as data; Potjagailo (2017), the two-block design and the fourteen countries; Hanson (2004), the 1959 to 1979 finding; Kilian (1998), bias correction; Hansen and McMahon (2016), the FAVAR with FOMC text and the role of forward guidance; Harvey, Leybourne and Newbold (1997), the small-sample correction; Giacomini and White (2006), the unconditional test.
2. Claims checked against a working-paper version, not the published article: Goulet Coulombe et al. (2021; arXiv 2008.01714v2), Sims (1992; Cowles Foundation Discussion Paper 1011), Bjørnland (2009; Norges Bank Working Paper 2009/09), Bernanke, Boivin and Eliasz (2005; FEDS 2004-03), Castelnuovo and Surico (2010), Krippner (2013), De Rezende and Ristiniemi (2023), Clark and McCracken (2001), Clark and West (2007), Hansen, Lunde and Nason (2011), Medeiros et al. (2021), Croushore and Stark (2001).
3. The runbook's note on BBE: the FEDS working paper prefers 5 factors and the QJE version 3, and their Tables 1 and I report different R-squared measures. The FEDS text was read; the QJE text was not, so the QJE half of the note is unchecked and is not in the report.
4. `stock2016dynamic` and `araci2019finbert`, if you want to cite either.
