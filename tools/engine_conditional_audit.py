# -*- coding: utf-8 -*-
"""引擎/系统条件性不一致率分析。

原计划做 BioTransformer vs MicrobeRX 的并跑，但 MicrobeRX 0.3.2 在当前 Python
3.13 无法安装（parmed 与 Bio.Align.Applications 都需要 MSVC Build Tools，沙箱
无法提权）。退而求其次，用 skill 里已存在的真实产物：同一批母体在两种代谢系统
（HGUT 肠道菌 vs ABIOTICBIO 非生物/生物）下的产物，分别走 met-risk，比较输出的
parent_flag / metabolite_flags / exposure_note 等价列的不一致率。

这不是"引擎准确率"的替代，而是"条件性"的直接证据：如果同一母体在不同系统下
产物风险结论不同，那么任何脱离条件的结论都不可外推。
"""
from __future__ import annotations

import csv
import io
import os
import sys
from collections import defaultdict

from adt import met_risk as MR


def read_table(path):
    rows, problems = MR.load_metabolites(path)
    if not rows:
        raise ValueError("空产物表: %s" % path)
    return rows, problems


def summarise(rows):
    compounds, mapping, summary, dropped = MR.build(rows)
    return {s["parent_id"]: s for s in summary}, mapping


def main(a_path, b_path, out):
    ra, _ = read_table(a_path)
    rb, _ = read_table(b_path)
    sa, ma = summarise(ra)
    sb, mb = summarise(rb)

    parents = sorted(set(sa) | set(sb))
    rows = []
    for p in parents:
        x, y = sa.get(p, {}), sb.get(p, {})
        # 三列等价物：
        #  parent_flag        -> 是否触发反应性告警（n_reactive_flag > 0）
        #  metabolite_flags   -> 告警类型集合（reactive_types）
        #  exposure_note      -> 产物来源的系统/相别构成
        fa = "Y" if int(x.get("n_reactive_flag") or 0) > 0 else "N"
        fb = "Y" if int(y.get("n_reactive_flag") or 0) > 0 else "N"
        ta = x.get("reactive_types") or ""
        tb = y.get("reactive_types") or ""
        ea = "I%d/II%d" % (int(x.get("n_phase1") or 0), int(x.get("n_phase2") or 0))
        eb = "I%d/II%d" % (int(y.get("n_phase1") or 0), int(y.get("n_phase2") or 0))
        rows.append(dict(
            parent_id=p,
            a_products=x.get("n_products", 0), b_products=y.get("n_products", 0),
            product_overlap_ratio=round(
                min(int(x.get("n_products") or 0), int(y.get("n_products") or 0)) /
                float(max(int(x.get("n_products") or 0), int(y.get("n_products") or 0), 1)), 3),
            a_parent_flag=fa, b_parent_flag=fb, parent_flag_match="Y" if fa == fb else "N",
            a_reactive_types=ta, b_reactive_types=tb,
            reactive_types_match="Y" if ta == tb else "N",
            a_phase=ea, b_phase=eb, phase_match="Y" if ea == eb else "N",
        ))

    n = len(rows)
    os.makedirs(os.path.dirname(os.path.abspath(out)) or ".", exist_ok=True)
    with io.open(out, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        for r in rows:
            w.writerow(r)

    print("A:", a_path)
    print("B:", b_path)
    print("母体数:", n)
    for col in ("parent_flag_match", "reactive_types_match", "phase_match"):
        yes = sum(1 for r in rows if r[col] == "Y")
        print("  %-22s 一致 %d/%d = %.1f%%  不一致率 %.1f%%"
              % (col, yes, n, 100.0 * yes / n, 100.0 * (n - yes) / n))
    for r in rows:
        print("  %-10s 产物 %s vs %s (重叠比 %.2f) | flag %s/%s | phase %s/%s"
              % (r["parent_id"], r["a_products"], r["b_products"],
                 r["product_overlap_ratio"], r["a_parent_flag"], r["b_parent_flag"],
                 r["a_phase"], r["b_phase"]))
    print("\n输出:", out)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3])
