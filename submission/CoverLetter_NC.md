# Cover Letter — Nature Communications

**To:** The Editors, *Nature Communications*
**Article type:** Article
**Title:** Pricing evidence admission in multi-view ADMET ensembles
**Date:** 23 December 2026

---

Dear Editors,

Selective prediction lacks a reportable price for acting on a prediction, so selectivity and early abstention are not distinguishable. We define that quantity — a critical deferral price indexed by endpoint, learner, comparator, decision rule, cost convention and source-set definition — derive its closed form and a one-page reporting card, and report its range across thirteen TDC endpoints and external cohorts: eight endpoints pay at compound level (nine at seed level), four do not and one is harmed; c*/c_false_PASS spans −0.038 to 0.271 (raw −0.113 to 1.356). A verdict without its price and convention is incomplete.

In the primary pipeline the admission layer does not select harder compounds: its decided set is a strict subset of calibrated abstention and the newly abstained compounds carry 0.63 to 1.20 times the S3 error rate. A post hoc source-admission rule breaks that nesting on development endpoints (SourceData S54); on a pre-registered out-of-family test of 14 toxicity endpoints (protocol DOI 10.5281/zenodo.25567800), endpoint-level source drop confirmed fixed-threshold non-nesting but not majority utility superiority, while per-compound outlier drop confirmed neither. Because the subset is strict, c* equals the mean weighted error cost of the newly abstained set — an identity we report explicitly rather than as a discovery; the empirical content lies in its stability across seeds, splits, comparators and cost conventions.

Three stronger stacks compress or remove the paying region: admet_ai lowers c* by 13%, 10% and 43% (AUC 0.912/0.956/0.950); MoLFormer-XL leaves c* positive on 13/13 endpoints (median 0.86); a Chemprop D-MPNN leaves it negative on 13/13. Re-splitting by Murcko scaffold raises c* on 8 of 13 endpoints; flipping test labels at 0–20% raises the median c* monotonically from 0.705 to 1.151 (Tables S43–S46). On five external cohorts admet_ai reaches AUC 0.629-0.682 (0.673 on DILIrank2), far below internal 0.91-0.96, while c*(S4 − admet_ai) stays positive on all five (0.49-1.32; SourceData S55).

Oracle falsification shows the estimator separates known answers: c* = 1.00-5.00 on 13/13 for a rule deciding where naive voting is correct, and c* ≤ 0 on 13/13 for one deciding where it errs (Table S47). A pre-specified NPASS rat-LD50 test (n = 1,247) gave 0.687 [0.478, 0.905] but missed its pre-specified 10% coverage floor (2.4%), and is reported as a failed prospective test (Table S49). We also report a negative mechanism result, a source-denial probe supported on one of three endpoints, and an FDA cohort (n = 60) where the admission layer decides 8, all correct — descriptive, single cohort.

Our hERG result (median Δu = −0.197, compound level; seed level −0.182; exact sign-flip p = 1.9 × 10⁻⁶) speaks to the 2026 gap-atlas and leaderboard-audit debate: given trustworthy evidence, at which price is it worth admitting. Code, environment and audit apparatus are public under the MIT licence at https://doi.org/10.5281/zenodo.24550753, and the out-of-family confirmatory protocol was frozen before execution under DOI 10.5281/zenodo.25567800.

The manuscript is not under consideration elsewhere, the author approved the submission, and declares no competing interests.

Yours sincerely,

Yanpo Si (Corresponding Author)
Henan University of Traditional Chinese Medicine
ORCID: 0009-0004-6564-4760; 912033477@qq.com
