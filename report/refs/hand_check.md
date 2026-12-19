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

## Fourth run, 19 December 2026: full texts for every citation

The task was to check every citation against a full text, the published version or an open working paper, and to say which.

- **Published versions read (supplied by Emil, not in the repository):** Bernanke, Boivin and Eliasz (2005, QJE), Bai and Ng (2002), Bai and Ng (2006), Giacomini and White (2006), Boivin, Giannoni and Mojon (2009, NBER Macroeconomics Annual 2008). Their claims are restored or narrowed with page references. The US replication is now compared with the QJE version; see the decisions log for what differs from the working paper (nothing in the R2 values or the data appendix; the text on the price puzzle and on the preferred number of factors).
- **Working-paper versions read:** 28 references, each named in its row of the claims table and in the note of its bibliography entry. Found on NBER, arXiv, EconStor, RePEc-linked central bank series, the Riksbank, Norges Bank, the Cowles Foundation, the St. Louis Fed, the ECB, LSE Research Online, FRASER, an author's university page, and, after the environment allowed them on Emil's approval card, the San Francisco Fed, the Central Bank of Chile and UC Davis. No shadow library was used.
- **Hosts requested once (allowed on the approval card):** repec.dss.ucdavis.edu, econwpa.ub.uni-muenchen.de, www.frbsf.org, www.bcentral.cl, papers.ssrn.com, bm.hkust.edu.hk, www.rbnz.govt.nz, www.philadelphiafed.org, www.kansascityfed.org, fedinprint.org. Three of them still did not deliver: www.rbnz.govt.nz and papers.ssrn.com answer 403 themselves, and www.kansascityfed.org and fedinprint.org give empty replies.
- **Bibliography:** every entry still cites the published version; entries whose claims were checked against a working paper now carry a note naming it (`wp_version` in `sources.yaml`). FEDS 2004-03 is now checked against the PDF on federalreserve.gov instead of a local copy.

## Not checked against a full text (Emil)

Eight references, whose claims stay cut back to what the abstract or title supports, and one checked only in an earlier run:

1. Krippner (2013): the RBNZ and CAMA working papers are on hosts that refuse the build. Abstract only.
2. Croushore and Stark (2001): the Philadelphia Fed's file of WP 99-4 stops at p. 7, before the section on forecasts. Abstract only.
3. Clark and McCracken (2001): Kansas City Fed RWP 99-11 gives empty replies; fmwww.bc.edu resets the connection. Abstract only.
4. Mumtaz and Surico (2009): no open version found. Abstract only.
5. Loughran and McDonald (2011): SSRN refuses the build (403); no other legal open copy found. Abstract only.
6. Huang, Wang and Yang (2023): no open version found; the HKUST page links only to Wiley. Abstract only.
7. Kilian (1998): no open version found. Title only.
8. Harvey, Leybourne and Newbold (1997): no open version found. Title only.
9. Cushman and Zha (1997): read in the first run against Atlanta Fed WP 95-7; that file can no longer be reached (Atlanta Fed page 404; FRASER and Fed in Print do not answer), so the claim has no page reference.

Also open: Stock and Watson (2002, JBES), whose earlier, more specific claim (215 series; small VARs) is only in the published abstract; the JBES article on scholar.harvard.edu refuses the build. The report now uses the narrower claim that the working paper supports. `stock2016dynamic` and `araci2019finbert` remain out of the references and uncited.
