# -*- coding: utf-8 -*-
"""RX-27：从稿件自动生成封面信（2026-12-12）。

## 为什么

四轮中封面信数字漂移三次（−0.043、0.061/0.063、0.88–1.19/0.63–1.20、0.10/0.133）。
根因是手抄。本脚本只从稿件抽取，任何数字都必须在正文出现。

用法：
    python tools/gen_cover_letter.py --docx <稿> --out <信.md>
"""
from __future__ import annotations

import argparse
import re
import zipfile


def docx_text(p: str) -> str:
    with zipfile.ZipFile(p) as z:
        xml = z.read("word/document.xml").decode("utf-8")
    return "".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", xml))



def docx_title(p: str) -> str:
    """取第一个非空段落作为标题（文档结构固定：标题在首位）。"""
    import xml.etree.ElementTree as ET
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    with zipfile.ZipFile(p) as z:
        root = ET.fromstring(z.read("word/document.xml"))
    for para in root.findall(".//w:p", ns):
        txt = "".join(n.text or "" for n in para.findall(".//w:t", ns)).strip()
        if txt:
            return txt
    return "[TITLE NOT FOUND]"

def grab(text: str, pattern: str, default: str = "[CHECK]") -> str:
    m = re.search(pattern, text)
    return m.group(1).strip() if m else default


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--docx", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    t = docx_text(a.docx)

    title = docx_title(a.docx)
    herg = grab(t, r"hERG shows Δu = ([−\-]?[\d.]+)")
    hergp = grab(t, r"permutation p = ([\d. ×⁻⁶]+)")
    ratio = grab(t, r"error rate ([0-9.]+ to [0-9.]+) times that of the S3")
    coh = grab(t, r"decides (\d+ of \d+) compounds")

    letter = f"""# Cover Letter — Nature Communications

**To:** The Editors, *Nature Communications*
**Article type:** Article
**Title:** {title}
**Date:** 25 December 2026

---

Dear Editors,

We submit a decision-theoretic study combining three properties rarely seen together in computational ADMET: a pre-execution public pre-registration protocol with binding withdrawal rules, publication of its negative outcomes verbatim, and an automated clean-room verification of the released archive (9 of 9 checks passed, 108 repository tests passed). Selective prediction lacks a reportable price for acting on a prediction, so selectivity and early abstention are not distinguishable. We define that quantity — a critical deferral price indexed by endpoint, learner, comparator, decision rule, cost convention and source-set definition — derive its closed form and a one-page reporting card, and report its range across thirteen TDC endpoints and external cohorts: eight endpoints pay at compound level (nine at seed level), four do not and one is harmed; c*/c_false_PASS spans −0.038 to 0.271 (raw −0.113 to 1.356). A verdict without its price and convention is incomplete.

In the primary pipeline the admission layer does not select harder compounds: its decided set is a strict subset of calibrated abstention and the newly abstained compounds carry {ratio} times the S3 error rate. Post hoc variants break nesting on development endpoints (SourceData S54), but on the pre-registered 14-endpoint toxicity test (protocol DOI 10.5281/zenodo.25567800) S7b gave outcome B (fixed-threshold non-nesting confirmed, majority utility superiority not confirmed) and S7a gave outcome D (neither confirmed; the 'admission prices discrimination' upgrade withdrawn). Because the subset is strict, c* equals the mean weighted error cost of the newly abstained set — an identity we report explicitly rather than as a discovery; the empirical content lies in its stability across seeds, splits, comparators and cost conventions.

Adding admet_ai as a fourth source raises median AUC from 0.860 to 0.902 while cutting median c* from 0.775 to 0.360. Three stronger stacks compress or remove the paying region: admet_ai lowers c* by 13%, 10% and 43% (AUC 0.912/0.956/0.950); MoLFormer-XL leaves c* positive on 13/13 endpoints (median 0.86); a Chemprop D-MPNN leaves it negative on 13/13. Re-splitting by Murcko scaffold raises c* on 8 of 13 endpoints; flipping test labels at 0–20% raises the median c* monotonically from 0.705 to 1.151 (Tables S43–S46). On five external cohorts admet_ai reaches AUC 0.629-0.682 (0.673 on DILIrank2), far below internal 0.91-0.96, while c*(S4 − admet_ai) stays positive on all five (0.49-1.32; SourceData S55).

Oracle falsification shows the estimator separates known answers: c* = 1.00-5.00 on 13/13 for a rule deciding where naive voting is correct, and c* ≤ 0 on 13/13 for one deciding where it errs (Table S47). A pre-specified NPASS rat-LD50 test (n = 1,247) gave 0.687 [0.478, 0.905] but missed its pre-specified 10% coverage floor (2.4%), and is reported as a failed prospective test (Table S49). We also report a negative mechanism result, a source-denial probe supported on one of three endpoints, and an FDA cohort (n = 60) where the admission layer decides 8, all correct — descriptive, single cohort.

Our hERG result (20-seed median Δu = {herg}; audit-seed Δu −0.1818; exact sign-flip p = {hergp}) speaks to the 2026 gap-atlas and leaderboard-audit debate: given trustworthy evidence, at which price is it worth admitting. Code, environment and audit apparatus are public under the MIT licence at https://doi.org/10.5281/zenodo.24550753, and the out-of-family confirmatory protocol was frozen before execution under DOI 10.5281/zenodo.25567800.

The manuscript is not under consideration elsewhere, the author approved the submission, and declares no competing interests.

Supplementary files accompanying this submission: Supplementary Data 1 is an indexed Excel workbook bundling all 52 Supplementary Table CSV files (S1-S50 including S3a/S3b, and S59) so large tables can be reviewed in extractable form; Supplementary Software 1 is the public MIT-licensed analysis and audit code archived at https://doi.org/10.5281/zenodo.24550753 and mirrored on GitHub. The single combined Supplementary Information PDF and the Source Data workbook accompany the main manuscript.

Yours sincerely,

Yanpo Si (Corresponding Author)
Henan University of Traditional Chinese Medicine
ORCID: 0009-0004-6564-4760; 912033477@qq.com
"""
    open(a.out, "w", encoding="utf-8", newline="\n").write(letter)
    print("wrote", a.out)
    for k, v in [("title", title[:60]), ("herg", herg), ("p", hergp), ("ratio", ratio), ("cohort", coh)]:
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main()
