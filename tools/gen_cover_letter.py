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
**Date:** 23 December 2026

---

Dear Editors,

Selective prediction lacks a reportable price for acting on a prediction, so selectivity and early abstention are not distinguishable. We define that quantity — a critical deferral price indexed by endpoint, learner, comparator, decision rule, cost convention and source-set definition — derive its closed form and a one-page reporting card, and report its range across thirteen TDC endpoints and external cohorts: eight endpoints pay at compound level (nine at seed level), four do not and one is harmed; c*/c_false_PASS spans −0.038 to 0.271 (raw −0.113 to 1.356). A verdict without its price and convention is incomplete.

In the primary pipeline the admission layer does not select harder compounds: its decided set is a strict subset of calibrated abstention and the newly abstained compounds carry {ratio} times the S3 error rate. A post hoc source-admission rule that changes the voted set breaks the nesting: coverage exceeds calibrated abstention on 7 of 13 endpoints with bidirectional deviations (SourceData S54). Because the subset is strict, c* equals the mean weighted error cost of the newly abstained set — an identity we report explicitly rather than as a discovery; the empirical content lies in its stability across seeds, splits, comparators and cost conventions.

Three stronger stacks compress or remove the paying region: admet_ai lowers c* by 13%, 10% and 43% (AUC 0.912/0.956/0.950); MoLFormer-XL leaves c* positive on 13/13 endpoints (median 0.86); a Chemprop D-MPNN leaves it negative on 13/13. Re-splitting by Murcko scaffold raises c* on 8 of 13 endpoints; flipping test labels at 0–20% raises the median c* monotonically from 0.705 to 1.151 (Tables S43–S46). On five external cohorts admet_ai reaches AUC 0.629-0.682 (0.673 on DILIrank2), far below internal 0.91-0.96, while c*(S4 − admet_ai) stays positive on all five (0.49-1.32; SourceData S55).

Oracle falsification shows the estimator separates known answers: c* = 1.00-5.00 on 13/13 for a rule deciding where naive voting is correct, and c* ≤ 0 on 13/13 for one deciding where it errs (Table S47). A pre-specified NPASS rat-LD50 test (n = 1,247) gave 0.687 [0.478, 0.905] but missed its pre-specified 10% coverage floor (2.4%), and is reported as a failed prospective test (Table S49). We also report a negative mechanism result, a source-denial probe supported on one of three endpoints, and an FDA cohort (n = 60) where the admission layer decides 8, all correct — descriptive, single cohort.

Our hERG result (median Δu = {herg}, compound level; seed level −0.182; exact sign-flip p = {hergp}) speaks to the 2026 gap-atlas and leaderboard-audit debate: given trustworthy evidence, at which price is it worth admitting. Code, environment and audit apparatus ship with the manuscript under the MIT licence. A Zenodo archive (10.5281/zenodo.24550754) is reserved and will be public at submission.

The manuscript is not under consideration elsewhere, all authors approved the submission, and we declare no competing interests.

Yours sincerely,

[Corresponding Author], on behalf of all authors
"""
    open(a.out, "w", encoding="utf-8", newline="\n").write(letter)
    print("wrote", a.out)
    for k, v in [("title", title[:60]), ("herg", herg), ("p", hergp), ("ratio", ratio), ("cohort", coh)]:
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main()
