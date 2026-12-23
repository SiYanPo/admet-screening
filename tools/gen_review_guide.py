# -*- coding: utf-8 -*-
"""G9：从产物自动生成评审指南（2026-12-12，回应第四轮评审 RX-15）。

## 为什么需要这一层

三轮评审里出现过同一类失败：指南声称某项已修，而实物未修（V1–V8）。
根因不是懒惰，而是**指南是前瞻性撰写的**——先写"已处理完毕"，再补产物。
本脚本把顺序倒过来：只读产物，不读人的记忆。任何指南里出现的事实都必须
能在文件系统或门禁输出里找到落点。

## 生成内容

1. 稿件元数据：标题、主文词数、Methods 词数、display items
2. 补充材料清单：逐个文件的字节数与行数
3. 门禁结果：内联运行 submission_gates 与 nc_compliance
4. 缺口清单：占位符、缺失编号、未被引用的 SI 项
5. 人为待办：凡检测到占位符即列出

## 用法

    python tools/gen_review_guide.py --package <目录> --docx <稿> --letter <信>
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def docx_text(p: str) -> str:
    with zipfile.ZipFile(p) as z:
        xml = z.read("word/document.xml").decode("utf-8")
    return "".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", xml))


def words(s: str) -> int:
    return len(re.findall(r"[A-Za-z][A-Za-z'\-]*", s))


def run_gate(args: list) -> str:
    r = subprocess.run([sys.executable, "-m"] + args, capture_output=True,
                       text=True, timeout=900, cwd=ROOT)
    tail = [l for l in (r.stdout or "").strip().split("\n") if l.strip()]
    return "\n".join(tail[-3:]) if tail else "(no output)"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--package", required=True)
    ap.add_argument("--docx", required=True)
    ap.add_argument("--letter", required=True)
    a = ap.parse_args()

    dt = docx_text(a.docx)
    from docx import Document as _Docx
    from adt.section_counts import section_counts as _sc, wc as _wc
    _d = _Docx(a.docx)
    title = _d.paragraphs[0].text.strip()[:120]
    _counts = _sc(a.docx)
    n_ab = _counts.get("Abstract", 0)
    n_main = sum(_counts.get(k, 0) for k in ("Introduction", "Results", "Discussion"))
    n_fig = len(set(re.findall(r"Fig\.\s*(\d)", dt.split("Figure legends")[0])))
    n_tab = len(set(re.findall(r"Table\s*(\d)", dt.split("Table legends")[0])))

    # 占位符扫描
    placeholder_pat = re.compile(r"\[[^\]]{2,40}\]|TODO|TBD|XXX|TO_BE_SUPPLIED|PENDING_PLACEHOLDER|recomputed|占位")
    raw = sorted(set(placeholder_pat.findall(dt)))
    hits = [h for h in raw
            if not re.fullmatch(r"\[\s*[−\-]?\d+(\.\d+)?([,\s]+[−\-]?\d+(\.\d+)?)*\s*\]", h)]

    # 补充材料清单
    supp_dir = os.path.join(a.package, "03_补充材料")
    sups = []
    if os.path.isdir(supp_dir):
        for f in sorted(os.listdir(supp_dir)):
            p = os.path.join(supp_dir, f)
            if os.path.isfile(p):
                with open(p, "rb") as fh:
                    nl = fh.read().count(b"\n")
                sups.append((f, os.path.getsize(p), nl))

    # SI 引用检查
    cited_si = set()
    for _m in re.finditer(r"S(\d+)", dt):
        _pre = dt[max(0, _m.start() - 60):_m.start()]
        if "Table" in _pre:
            cited_si.add("S" + _m.group(1))
    cited_si = sorted(cited_si)

    g0 = run_gate(["adt.submission_gates", "--docx", a.docx])
    g3 = run_gate(["adt.nc_compliance", "--docx", a.docx, "--letter", a.letter])

    out = os.path.join(a.package, "00_评审指南.md")
    L = []
    L.append("# 投稿材料包 · 外部评审说明（自动生成）\n")
    L.append("> 本文件由 `tools/gen_review_guide.py` 从产物生成，**不手工撰写**。")
    L.append("> 任何与实物的偏差都应视为产物问题，而非文档问题。\n")
    L.append("---\n")
    L.append("## 一、稿件元数据\n")
    L.append("| 项 | 值 |")
    L.append("|---|---|")
    L.append("| 标题 | %s |" % title)
    L.append("| 主文词数（Intro→Discussion） | %d |" % n_main)
    L.append("| Abstract 词数 | %d |" % n_ab)
    L.append("| display items | %d（%d 图 + %d 表） |" % (n_fig + n_tab, n_fig, n_tab))
    L.append("")
    L.append("## 二、补充材料清单（实测）\n")
    L.append("| 文件 | 字节 | 行数 |")
    L.append("|---|---|---|")
    for f, sz, nl in sups:
        L.append("| %s | %d | %d |" % (f, sz, nl))
    L.append("")
    L.append("正文引用到的 SI 项：%s\n" % (", ".join(cited_si) if cited_si else "（无）"))
    L.append("## 三、门禁结果（内联运行）\n")
    L.append("### G0–G2\n```\n%s\n```\n" % g0)
    L.append("### G3–G5\n```\n%s\n```\n" % g3)
    gr = os.path.join(a.package, "06_门禁输出", "gate-report.md")
    if os.path.isfile(gr):
        L.append("## 四、门禁运行日志\n")
        L.append("机器生成的完整日志见 `06_门禁输出/gate-report.md`（含运行时间、每条命令的 stdout 与退出码）。")
        L.append('**没有日志的"全绿"不可证伪**；本指南引用的是实际运行产物，不是人工声称。\n')
        import re as _re
        _t = open(gr, encoding="utf-8").read()
        m = _re.search(r"## 汇总：(ALL PASS|\d+ GATE\(S\) FAILED)", _t)
        L.append("最新门禁汇总：**%s**\n" % (m.group(1) if m else "未找到汇总"))
    L.append("## 五、缺口清单\n")
    if hits:
        L.append("**检测到占位符或未决标记：**\n")
        for h in hits:
            L.append("- `%s`" % h)
        L.append("")
        L.append("凡上方列出的条目，投稿前必须清零或转为显式声明。\n")
    else:
        L.append("占位符清零。\n")
    L.append("## 六、说明\n")
    L.append("本指南不包含任何人工判断性结论（如\"已达到 NC 水准\"），")
    L.append("因为这正是前三轮出现\"声称 vs 实物\"偏差的来源。")
    L.append("可核查的事实列在上方；判断留给评审人。\n")

    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(L))
    print("wrote", out)
    print("  main words:", n_main, "| abstract:", n_ab, "| items:", n_fig + n_tab)
    print("  placeholders:", hits if hits else "none")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
