# 42-Reference Item-by-Item Resolution and Verification Report (B6, 2026-12-23)

Scope: all **42** references in manuscript v37 (numbered 1–42). Every entry was checked against Crossref REST, OpenAlex, Zenodo official API (direct IP 188.185.51.60 bypassing broken system proxy), DOI Handle API, arXiv pages, NCBI PMC full-text XML, or direct PDF download + text extraction.

**Summary**: 8 reference entries had substantive errors and were **corrected/replaced in the manuscript** (Refs 3, 12, 13, 14, 25, 26, 41, 42); the remaining 34 entries were verified as real and bibliographically accurate (minor HTML-subscript/regex extractor flags on Refs 6, 17 resolved by manual title inspection). Reference count remains **42**, so no in-text `[n]` numbering changed.

## Critical provenance finding (D3 cost sources)

Refs 41 and 42 (plus four internal rows in SourceData S57) originated from a `WebSearch(mode='deep')` synthesized summary rather than fetched primary pages. Transcript audit confirmed their exact URLs were never fetched from primary pages: both root domains timed out, contract/filename strings had zero search index, and INDCRO returned 403. Rather than defending unverifiable numbers, S57 was rebuilt from primary-verified rows only (Lapchak Table 3 from PMC6452866 XML, MEDINA 2024 PDF downloaded and parsed, China Pharmaceutical University 2025 official PDF downloaded and parsed, and Inductive Bio live page), and the manuscript Regime A range updated from `$80-29,000 / 0.000005-0.006 x L` to `$113-29,000 external-tariff single-assay / 0.0000076-0.0058 x L`. The qualitative Regime A conclusion is unchanged (0.0058 < 0.012 point threshold; interval [0.000, 0.026] still overlaps). Disclosed in Note 2 and ESTIMAND_SPEC.

## Item-by-item table (final status after corrections)

| Ref | Final status | Basis and notes |
|---:|---|---|
| 1 | VERIFIED (Crossref exact DOI match) | Crossref record matched title/container (similarity 1.0); official title: On optimum recognition error and reject tradeoff. |
| 2 | VERIFIED (Crossref exact DOI match) | Crossref record matched title/container (similarity 1.0); official title: Learning with Rejection. |
| 3 | CORRECTED (pages added) | OpenAlex exact-title match (NeurIPS 2017, vol 30, pp 4878-4887; Geifman & El-Yaniv); added pp 4878–4887 to reference. |
| 4 | VERIFIED (Crossref exact DOI match) | Crossref record matched title/container (similarity 1.0); official title: Machine learning with a reject option: a survey. |
| 5 | VERIFIED (Crossref exact DOI match) | Crossref record matched title/container (similarity 1.0); official title: Algorithmic Learning in a Random World. |
| 6 | VERIFIED (Crossref exact DOI match) | Crossref exact title "Conformal Prediction: A Gentle Introduction", Found. Trends Mach. Learn. 16:494–591 (2023); regex extractor cut title at colon — manual check confirms exact match. |
| 7 | VERIFIED (non-Crossref primary/official source) | IJCAI 2001 pp. 973–978 verified via OpenAlex exact-title record (Charles Elkan, first_page 973, last_page 978). |
| 8 | VERIFIED (non-Crossref primary/official source) | Scand J Stat 6:65–70 (1979) verified via OpenAlex exact-title record (Sture Holm, vol 6, pp 65–70). No Crossref DOI — DOI intentionally omitted. |
| 9 | VERIFIED (non-Crossref primary/official source) | NeurIPS 2021 Datasets & Benchmarks TDC paper verified (Kexin Huang, Tianfan Fu, Wenhao Gao, Yue Zhao et al.; arXiv:2102.09548). |
| 10 | VERIFIED (non-Crossref primary/official source) | https://www.rdkit.org returned HTTP 200 with browser User-Agent (curl default UA received WAF 406/Not Acceptable, not dead link). |
| 11 | VERIFIED (non-Crossref primary/official source) | JMLR v12 pedregosa11a URL/page verified HTTP 200 (title "Scikit-learn: Machine Learning in Python", pp. 2825–2830). |
| 12 | CORRECTED (URL updated) | Original generic LTKB path returned HTTP 404 to curl; new specific DILIrank 2.0 dataset URL verified HTTP 200 in WebFetch and user Edge (page updated 2026-04-02, n=1,336, category counts 217/351/414/354 match Note 1). |
| 13 | CORRECTED (author & title verbatim) | Zenodo API record 21374237 HTTP 200: sole creator Huajian Jiang (cited Jiang Y, et al was wrong) and exact title Trustworthy ADMET Benchmark: Reliability Regret after Single-Metric Random-Resplit Validation Selection. Crossref 404 was DataCite-vs-Crossref platform difference, not dead DOI. Citation context (gap atlas) compatible. |
| 14 | CORRECTED (DOI added) | Crossref DOI 10.1021/acs.jcim.6c00819 verified (J Chem Inf Model 66:8045–8058, 2026; authors Ihor Koleiev, Roman Stratiichuk, Nazar Shevchuk et al.). Earlier query hit .s001 SI file DOI — real article DOI added to reference. |
| 15 | VERIFIED (Crossref exact DOI match) | Crossref record matched title/container (similarity 1.0); official title: Blind Challenges Let Us See the Path Forward for Predictive Models. |
| 16 | VERIFIED (Crossref exact DOI match) | Crossref record matched title/container (similarity 1.0); official title: Mapping the avoid-ome: a systematic open-science approach to predictive ADMET. |
| 17 | VERIFIED (Crossref exact DOI match) | Crossref title matched (IC50/Ki subscript markup in Crossref XML caused raw-tag similarity dip; bibliographic record and DOI exact). |
| 18 | VERIFIED (non-Crossref primary/official source) | arXiv:2611.01512 abs page HTTP 200, title matched verbatim, authors Arnav Srivastava and Krishna Kassetty verified on arXiv page. |
| 19 | VERIFIED (Zenodo API + Handle) | Zenodo API HTTP 200 and Handle responseCode=1; Crossref 404 expected because Zenodo DOIs register with DataCite. |
| 20 | VERIFIED (Crossref exact DOI match) | Crossref record matched title/container (similarity 1.0); official title: Revisiting ADMET prediction reliability under real-world challenges in the foundation mode. |
| 21 | VERIFIED (Crossref exact DOI match) | Crossref record matched title/container (similarity 1.0); official title: Predicting With Confidence: Using Conformal Prediction in Drug Discovery. |
| 22 | VERIFIED (Crossref exact DOI match) | Crossref record matched title/container (similarity 1.0); official title: Introducing Conformal Prediction in Predictive Modeling. A Transparent and Flexible Altern. |
| 23 | VERIFIED (Crossref exact DOI match) | Crossref record matched title/container (similarity 1.0); official title: Comparison of Different Approaches to Define the Applicability Domain of QSAR Models. |
| 24 | VERIFIED (Crossref exact DOI match) | Crossref record matched title/container (similarity 1.0); official title: Decision Curve Analysis: A Novel Method for Evaluating Prediction Models. |
| 25 | CORRECTED (bibliographic conflation fixed) | Cited entry conflated 2016 PsyArXiv preprint title with non-existent Soc Psychol Personal Sci 7:1-8 coordinates. Real peer-reviewed paper is Nosek & Lakens (2014) Registered Reports, Social Psychology 45:137–141, doi:10.1027/1864-9335/a000192 (Crossref verified). Context ("broader case for such practices") fits. |
| 26 | CORRECTED (first author & verbatim title) | Crossref 10.1038/s41467-025-58606-8: authors Roman Joeres, David B. Blumenthal, Olga V. Kalinina; exact title "Data splitting to avoid information leakage with DataSAIL", Nat Commun 16:3337. Previous Sidorov P + paraphrased title corrected. |
| 27 | VERIFIED (non-Crossref primary/official source) | US FDA draft guidance (2025, 90 FR 1158) — official regulatory document citation, not a journal Crossref DOI item; real published Federal Register draft guidance. |
| 28 | VERIFIED (Crossref exact DOI match) | Crossref record matched title/container (similarity 0.889); official title: A Bayesian Approach to <i>in Silico</i> Blood-Brain Barrier Penetration Modeling. |
| 29 | VERIFIED (Crossref exact DOI match) | Crossref record matched title/container (similarity 1.0); official title: Comprehensive characterization of cytochrome P450 isozyme selectivity across chemical libr. |
| 30 | VERIFIED (Crossref exact DOI match) | Crossref record matched title/container (similarity 1.0); official title: ADMET-AI: a machine learning ADMET platform for evaluation of large-scale chemical librari. |
| 31 | VERIFIED (Crossref exact DOI match) | Crossref record matched title/container (similarity 1.0); official title: Ligand-based prediction of hERG-mediated cardiotoxicity based on the integration of differ. |
| 32 | VERIFIED (arXiv abstract page HTTP 200) | arXiv page title matched verbatim (10.48550/arXiv DOI resolves HTTP 200). |
| 33 | VERIFIED (Crossref exact DOI match) | Crossref record matched title/container (similarity 1.0); official title: A systematic study of key elements underlying molecular property prediction. |
| 34 | VERIFIED (Crossref exact DOI match) | Crossref record matched title/container (similarity 1.0); official title: MolE: a foundation model for molecular graphs using disentangled attention. |
| 35 | VERIFIED (Crossref exact DOI match) | Crossref record matched title/container (similarity 1.0); official title: Large-scale chemical language representations capture molecular structure and properties. |
| 36 | VERIFIED (Crossref exact DOI match) | Crossref record matched title/container (similarity 1.0); official title: Uncertainty quantification with graph neural networks for efficient molecular design. |
| 37 | VERIFIED (Crossref exact DOI match) | Crossref record matched title/container (similarity 1.0); official title: Analyzing Learned Molecular Representations for Property Prediction. |
| 38 | VERIFIED (Crossref exact DOI match) | Crossref record matched title/container (similarity 1.0); official title: The High Cost of Stroke and Stroke Cytoprotection Research. |
| 39 | VERIFIED (Crossref exact DOI match) | Crossref record matched title/container (similarity 0.909); official title: How to improve R&amp;D productivity: the pharmaceutical industry's grand challenge. |
| 40 | VERIFIED (PDF downloaded and numbers re-checked) | MEDINA 2024 fee schedule PDF downloaded HTTP 200 (281,102 bytes, 1 page); quoted prices verified verbatim from extracted text (Ames 1.500/2.700 €, microsomal 1.344/2.400 €, CYP3 448/800 €, PAMPA 504/900 €, Caco-2 1.400/3.700 €, KSol 118/210 €). |
| 41 | REPLACED (dead unverifiable link removed) | Original Enamine contract URL failed connection on all routes and had no search index; transcript audit proved it came from a search-engine deep-synthesis summary without primary fetch. Replaced by China Pharmaceutical University 2025 official Pharmacokinetics Evaluation Centre fee PDF (HTTP 200 downloaded, unit 万元/化合物 verified verbatim). |
| 42 | REPLACED (dead unverifiable link removed) | Original TTUHSC WTPC_Cost_Sheet_2025.pdf link failed connection on all routes and was unindexed in search; also from deep-synthesis summary. Replaced by Inductive Bio public ADME-One page (HTTP 200 fetched, $199/compound 5-assay bundle price verified verbatim). |
