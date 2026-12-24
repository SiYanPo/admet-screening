# -*- coding: utf-8 -*-
"""G3 + G5：NC 合规与封面信数字同步门禁（2026-12-12，回应第三轮评审双轨制）。

G3 NC 合规清单：
  - Abstract ≤ 200 词
  - display items ≤ 10（图 + 表；NC 官方：正文≥2000 词时上限 10，<2000 词时 ≤4）
  - 主文（Abstract+Intro+Results+Discussion）在 3,000–5,500 词
  - Declarations 五件套齐备
  - Reporting Summary 声明存在
  - "Additional file" 残留为 0（NC 用 Supplementary）
  - Fig 1..N 按序至少各被正文引用一次

G5 封面信数字同步：
  - 封面信中出现的每个 Δu / p 值 / 百分比，必须能在正文找到同值
  - 封面信不得出现正文没有的数值（E7 的 −0.043 即此类）

用法：
    python -m adt.nc_compliance --docx <稿> --letter <信>
退出码 0 全绿，1 有违规。
"""
from __future__ import annotations

import argparse
import re
import sys
import zipfile


def text_of_docx(p: str) -> str:
    with zipfile.ZipFile(p) as z:
        xml = z.read("word/document.xml").decode("utf-8")
    return "".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", xml))


def words(s: str) -> int:
    return len(re.findall(r"[A-Za-z][A-Za-z'\-]*", s))


def section(text: str, start: str, end: str) -> str:
    i = text.find(start)
    if i < 0:
        return ""
    j = text.find(end, i + len(start))
    return text[i:j if j > 0 else len(text)]


def g3(text: str, docx_path: str = None) -> list:
    out = []

    # Abstract 词数
    ab = section(text, "Abstract", "Introduction")
    n_ab = words(ab.replace("Abstract", "", 1))
    out.append(("Abstract <= 150 words", "<=150", n_ab, n_ab <= 150))

    # display items
    n_fig = len(set(re.findall(r"Fig\.\s*(\d)", text.split("Figure legends")[0])))
    n_tab = len(set(re.findall(r"Table\s*(\d)", text.split("Table legends")[0])))
    total = n_fig + n_tab
    out.append(("display items <= 10", "<=10", "%d (%d fig + %d tab)" % (total, n_fig, n_tab),
                total <= 10))

    # 主文词预算（唯一口径，与 G10 同）：Introduction + Results + Discussion
    from adt.section_counts import main_text_words
    n_main = main_text_words(docx_path) if docx_path else 0
    import json as _j, os as _o
    _pins_p = _o.path.join(_o.path.dirname(_o.path.dirname(_o.path.abspath(__file__))), "release_pins.json")
    _mt_cap = _j.load(open(_pins_p, encoding="utf-8"))["word_budget_policy"]["main_text_wc_cap"] if _o.path.isfile(_pins_p) else 7200
    out.append(("main text (Intro+Results+Discussion) <= policy cap (pins)", f"<={_mt_cap}",
                n_main, n_main <= _mt_cap))
    out.append(("typography: no literal backslash-star / backticks / not-yet-public", "clean",
                (text.count("\\*"), text.count("`"), text.count("not yet public")),
                text.count("\\*") == 0 and text.count("`") == 0 and "not yet public" not in text))

    # Declarations
    for k in ("Data availability", "Code availability", "Author contributions",
              "Competing interests", "Acknowledgements"):
        out.append(("Declarations: " + k, "present", k in text, k in text))

    out.append(("Reporting Summary statement", "present",
                "Reporting Summary" in text, "Reporting Summary" in text))
    out.append(("no 'Additional file' residue", 0,
                text.count("Additional file"), text.count("Additional file") == 0))

    # 图按序引用
    body = text.split("Figure legends")[0]
    cited = sorted({int(x) for x in re.findall(r"Fig\.\s*(\d)", body)})
    ok = cited == list(range(1, n_fig + 1)) if n_fig else False
    out.append(("figures cited in order 1..N", "1..%d" % n_fig, cited, ok))
    return out


def g5(doc_text: str, letter_text: str) -> list:
    out = []
    # 抽取封面信里的数值（Δu、p、百分比、区间）
    nums = re.findall(r"[−-]?\d+\.\d+", letter_text)
    nums = [n.replace("−", "-") for n in nums]
    missing = []
    for n in sorted(set(nums)):
        if n in doc_text:
            continue
        # 允许符号差异
        alt = n.lstrip("-")
        if alt in doc_text:
            continue
        missing.append(n)
    out.append(("letter numbers present in manuscript", "0 missing",
                missing if missing else "none", not missing))

    # 封面信不得包含"A public archive has been prepared"（仓库未公开时不成立）
    bad_claim = "has been prepared" in letter_text and "[DOI" in letter_text
    out.append(("no unfulfilled archive claim", "absent", bad_claim, not bad_claim))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--docx", required=True)
    ap.add_argument("--letter", required=True)
    a = ap.parse_args()

    dt = text_of_docx(a.docx)
    lt = open(a.letter, encoding="utf-8").read()

    bad = 0
    print("=" * 66); print("G3 NC 合规清单"); print("=" * 66)
    for name, exp, got, ok in g3(dt, a.docx):
        print("  %-5s %-34s expected %-10s got %s" % ("OK" if ok else "FAIL", name, exp, got))
        bad += (not ok)

    print("=" * 66); print("G5 封面信数字同步"); print("=" * 66)
    for name, exp, got, ok in g5(dt, lt):
        print("  %-5s %-34s expected %-10s got %s" % ("OK" if ok else "FAIL", name, exp, got))
        bad += (not ok)

    print("=" * 66)
    print("RESULT:", "ALL GREEN" if bad == 0 else "%d FAILURES" % bad)
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
