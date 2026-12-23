# -*- coding: utf-8 -*-
"""MD 指标 → desirability 轴：M11 成药性-稳定性联合评估的输入适配层。

核查结论：本 skill 已有 Pareto + rank guard（`desire` / `rank`），也已有适用域
（`trust` / `knn-sensitivity` / `conformal`）。**缺的不是排序方法，是 MD 数据接口。**
`interop` 只对接 PK-Sim / NONMEM，不接 GROMACS / AMBER / Desmond。

设计依据（2026-11-29 检索）：
- Factor Xa 抑制剂工作流（IJMS 2026）：对接排名最高的两个化合物因 MD 一致性
  与 MM/GBSA 被降级 → 联合评估确实改变优先级
- NDM-1 研究（2026）：4 个配体对接分数都好，MD 中全部漂移 → 对接假阳性
- ERα 研究（MDPI 2025）：先分别看各端点，再用 Pareto 考察权衡，不加权求和

三条硬规则：
1. **不合成综合分**。输出各轴分数 + Pareto 标记，交给 `desire` / `rank`。
2. **域外不参与排名**。适用域未经验证的化合物即使 MD 稳定也不进 Pareto。
3. **对接好 ≠ MD 稳定**。docking_score 轴与 md_stability 轴分开，不得互相抵消。
"""
from __future__ import annotations

import csv
import io
import os
from collections import defaultdict

# (axis, 列候选名, 方向, low阈值, high阈值, 单位)
# direction=high: low=差端(低值), high=好端(高值)
# direction=low : low=差端(高值), high=好端(低值) —— 注意 low/high 是"好坏端"，
#                 不是数值大小。曾把 RMSD 写成 low=0.15/high=0.50，导致
#                 稳定值 0.18 被算成 desirability=0，方向完全反了。
# 阈值来自文献常用判读（RMSD 0.25 nm 稳定 / 0.5 nm 漂移），并允许 CLI 覆盖。
MD_AXIS_SPECS = [
    ("md_ligand_rmsd", ["ligand_rmsd_mean", "ligand_rmsd", "rmsd_ligand"],
     "low", 0.50, 0.15, "nm"),
    ("md_contact_persistence", ["contact_persistence", "contact_fraction", "occupancy_pct"],
     "high", 20.0, 80.0, "%"),
    ("md_binding_dg", ["binding_dg", "mmgbsa_dg", "mmpbsa_dg", "delta_g"],
     "low", -20.0, -60.0, "kcal/mol"),
    ("md_hbond_occupancy", ["hbond_occupancy", "hbond_pct"],
     "high", 10.0, 70.0, "%"),
    ("md_protein_rmsd", ["protein_rmsd_mean", "backbone_rmsd", "rmsd_protein"],
     "low", 0.50, 0.15, "nm"),
]

# 对接轴单独列出：不得与 MD 轴合并成一个分数
DOCKING_AXIS = ("docking_score", ["docking_score", "dock_score", "affinity"],
                "low", -5.0, -10.0, "kcal/mol")


def _num(v):
    try:
        return float(str(v).strip())
    except (ValueError, TypeError):
        return None


def desirability(v, direction, low, high):
    """分段线性 desirability，0..1。与 adt/desirability.py 的语义一致。

    direction=high: v<=low -> 0, v>=high -> 1
    direction=low : v>=low -> 0, v<=high -> 1（low 是"差"端，high 是"好"端）
    """
    if v is None:
        return None
    if direction == "high":
        if v <= low:
            return 0.0
        if v >= high:
            return 1.0
        return (v - low) / float(high - low)
    # low: 数值越小越好，high 端（更负/更小）为好
    if v >= low:
        return 0.0
    if v <= high:
        return 1.0
    return (low - v) / float(low - high)


def build(md_rows, domain_rows=None, include_docking=False, thresholds=None):
    """返回 (axis_scores, blocked, meta)。

    md_rows: MD 结果 CSV 的行（至少 compound_id + 任一识别列）
    domain_rows: 可选 {compound_id: domain_flag}，域外/未知者不进 Pareto
    """
    thresholds = thresholds or {}
    domain_rows = domain_rows or {}
    by_id = defaultdict(dict)
    for r in md_rows:
        by_id[r.get("compound_id", "")].update(r)

    specs = list(MD_AXIS_SPECS)
    if include_docking:
        specs.append(DOCKING_AXIS)

    axis_rows, blocked = [], []
    for cid, row in sorted(by_id.items()):
        if not cid:
            continue
        dflag = domain_rows.get(cid, "unknown")
        if dflag in ("out_of_domain", "unknown", "error", "saturated"):
            blocked.append(dict(
                compound_id=cid,
                domain_flag=dflag,
                reason=("适用域未验证；MD 稳定不能补偿 ADMET 域外预测"),
            ))
            continue
        for axis, names, direction, lo_default, hi_default, unit in specs:
            col = next((n for n in names if n in row), None)
            if col is None:
                continue
            v = _num(row.get(col))
            lo = thresholds.get(axis + "_low", lo_default)
            hi = thresholds.get(axis + "_high", hi_default)
            d = desirability(v, direction, float(lo), float(hi))
            if d is None:
                continue
            axis_rows.append(dict(
                compound_id=cid,
                axis=axis,
                desirability=round(d, 4),
                value_used=v,
                unit=unit,
                source="md",
                domain_flag=dflag,
            ))

    # 与 adt/desirability.py 的 axis_scores.csv 契约对齐：
    # 每分子每轴一行，geo_mean 此处就是该轴 desirability（单指标轴），
    # coverage=1（该轴有值），pareto 留给 desire 计算，不在这里判定。
    out = []
    for r in axis_rows:
        out.append(dict(
            compound_id=r["compound_id"],
            axis=r["axis"],
            geo_mean=r["desirability"],
            coverage=1.0,
            value_used=r["value_used"],
            unit=r["unit"],
            source=r["source"],
            domain_flag=r["domain_flag"],
        ))
    meta = dict(
        n_compounds=len(by_id),
        n_axes=len({r["axis"] for r in out}),
        n_blocked=len(blocked),
        note=("未合成综合分；各轴独立输出，交 desire/rank 做 Pareto。"
              "对接轴与 MD 轴分开，不得互相抵消。"),
    )
    return out, blocked, meta


def write_outputs(outdir, axis_rows, blocked, meta):
    os.makedirs(outdir, exist_ok=True)
    ap = os.path.join(outdir, "md_axis_scores.csv")
    cols = ["compound_id", "axis", "geo_mean", "coverage",
            "value_used", "unit", "source", "domain_flag"]
    with io.open(ap, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        for r in axis_rows:
            w.writerow({k: r.get(k, "") for k in cols})

    bp = os.path.join(outdir, "md_blocked.csv")
    with io.open(bp, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["compound_id", "domain_flag", "reason"])
        w.writeheader()
        for r in blocked:
            w.writerow(r)

    mp = os.path.join(outdir, "md_axes_meta.txt")
    with io.open(mp, "w", encoding="utf-8", newline="\n") as fh:
        for k, v in meta.items():
            fh.write("%s=%s\n" % (k, v))
    return ap, bp
