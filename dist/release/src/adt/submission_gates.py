# -*- coding: utf-8 -*-
"""G0–G2 投稿门禁（2026-12-12，回应第三轮评审 E32）。

与既有 `adt.claims_audit`（主张台账审计，G10 门）互补：
  claims_audit  —— 审计"标 ✅ 是否有产物路径与数字"
  submission_gates（本模块）—— 审计"正文数字是否与数据实算一致"

## 三道门禁

G0 数字对账：从稿件抽取关键数值声明，与 results.json 重算值比对。
   任何二级不一致即 FAIL。首个真实捕获：E5（正文 7/20 vs 实际 14/20）。

G1 哈希单一源：协议哈希与记录哈希必须同时出现，且明确区分指代。

G2 引用完整性：正文 [n] 标记必须落在文献表范围内，且无未引用条目。

用法：
    python -m adt.submission_gates --docx <path> [--refs 48]
退出码：0 全绿，1 有不一致。
"""
from __future__ import annotations

import argparse
import json
import re
import zipfile


def extract_text(docx_path: str) -> str:
    with zipfile.ZipFile(docx_path) as z:
        xml = z.read("word/document.xml").decode("utf-8")
    return "".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", xml))


def paired_diffs(results_json: str, ep: str, cost: str = "ref"):
    import numpy as np
    d = json.load(open(results_json, encoding="utf-8"))
    pr = d["per_run"]
    a, b = [], []
    for s in range(20):
        x = [r["utility"] for r in pr if r["endpoint"] == ep and r["seed"] == s
             and r["strategy"] == "S4_full_admission" and r["cost_point"] == cost]
        y = [r["utility"] for r in pr if r["endpoint"] == ep and r["seed"] == s
             and r["strategy"] == "S1_naive_majority" and r["cost_point"] == cost]
        if x and y:
            a.append(x[0]); b.append(y[0])
    return np.array(a) - np.array(b)


def g0(text: str, results_json: str) -> list:
    import numpy as np
    dh, dd, db = paired_diffs(results_json, "hERG"), paired_diffs(results_json, "DILI"), \
        paired_diffs(results_json, "BBB_Martins")
    out = []

    def chk(name, pattern, expected, tol=2e-3):
        m = re.search(pattern, text)
        if not m:
            out.append((name, expected, None, None)); return
        claimed = float(m.group(1).replace("−", "-").replace("+", ""))
        out.append((name, expected, claimed, abs(claimed - expected) <= tol))

    chk("hERG median du", r"hERG shows Δu = ([−+\-]?[\d.]+)", float(np.median(dh)))
    chk("DILI median du", r"DILI shows ([−+\-]?[\d.]+) with", float(np.median(dd)))
    chk("BBB median du", r"BBB_Martins shows ([−+\-]?[\d.]+)", float(np.median(db)))
    chk("DILI positive seeds", r"DILI shows [−+\-]?[\d.]+ with (\d+) of 20",
        float((dd > 0).sum()), tol=0.5)
    return out


def g1(text: str) -> list:
    out = []
    for h, what in (("3399cdf5", "protocol document SHA-256"),
                    ("861cd3e0", "registration record hash")):
        out.append((what, h, h in text))
    out.append(("distinctness stated", "distinct artefacts", "distinct artefacts" in text))
    return out


def g2(text: str, n_refs: int) -> list:
    marks = re.findall(r"\[(\d{1,2}(?:,\d{1,2})*)\]", text)
    used = set()
    for m in marks:
        for part in m.split(","):
            used.add(int(part))
    over = sorted(x for x in used if x > n_refs)
    missing = sorted(set(range(1, n_refs + 1)) - used)
    return [
        ("marks within 1..N", f"1..{n_refs}", sorted(used), not over),
        ("uncited references", 0, len(missing), len(missing) == 0),
        ("max cited <= N", n_refs, max(used) if used else 0, (max(used) if used else 0) <= n_refs),
    ]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--docx", required=True)
    ap.add_argument("--results", default="out_keystone_all13/results.json")
    ap.add_argument("--refs", type=int, default=48)
    a = ap.parse_args()

    text = extract_text(a.docx)
    bad = 0

    print("=" * 64); print("G0 数字对账"); print("=" * 64)
    for name, exp, claim, ok in g0(text, a.results):
        if claim is None:
            print("  SKIP  %-24s (phrase not found)" % name)
        else:
            print("  %-5s %-24s expected %.4f  claimed %.4f"
                  % ("OK" if ok else "FAIL", name, exp, claim))
            bad += (not ok)

    print("=" * 64); print("G1 哈希单一源"); print("=" * 64)
    for name, val, ok in g1(text):
        print("  %-5s %-28s %s" % ("OK" if ok else "FAIL", name, val))
        bad += (not ok)

    print("=" * 64); print("G2 引用完整性"); print("=" * 64)
    for name, exp, got, ok in g2(text, a.refs):
        print("  %-5s %-24s expected %s  got %s" % ("OK" if ok else "FAIL", name, exp, got))
        bad += (not ok)

    print("=" * 64)
    print("RESULT:", "ALL GREEN" if bad == 0 else "%d FAILURES" % bad)
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
