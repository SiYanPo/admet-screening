# -*- coding: utf-8 -*-
"""预算约束下的决策后果对比：三列并列 vs 单一综合分。

预注册判据（在结果产生前冻结）：
- 固定 top-k 预算 k=10
- 三并列：parent_flag / metabolite_flags / exposure_note 各自独立，
  排除任一列触发阻断的候选
- 综合分：把三列归一后加权求和（权重各 1/3），按分数排序取 top-k
- 比较两者返回子集差异（Jaccard）与"后续实验分配差异"
- 若子集几乎相同（Jaccard > 0.9），则"不合成综合分"缺乏实证支撑
- 若差异显著（Jaccard < 0.7），则综合分缺席有正面证据

注意：综合分是**对照实验的假想基线**，不是本 skill 的产出。
"""
from __future__ import annotations

import csv
import io
import os
from collections import defaultdict


def _norm_flag(v):
    """三列并列下的证据状态。

    关键区分：**FAIL 是风险信号，不是证据阻断**。
    UNDETERMINED / not_assessable / unknown 才是"证据不足，不能判定"。
    曾把 FAIL 归为 blocked，导致真实数据里所有候选被排除——
    那是把"判定为有风险"与"无法判定"混为一谈，两者决策含义相反。
    """
    s = str(v or "")
    if not s:
        return "unknown"
    low = s.strip().lower()
    if any(k in low for k in ("undetermined", "not_assessable", "unknown", "gap", "unverified")):
        return "blocked"
    if "fail" in low or low == "y":
        return "flag"
    if "pass" in low or "no_reactive" in low or low in ("n", "clear"):
        return "clear"
    return "unknown"


def compare(rows, k=10):
    """rows: 至少 {compound_id, parent_flag, metabolite_flags, exposure_note}。

    综合分模拟：clear=1.0, flag=0.5, blocked=0.0，三列等权平均。
    """
    scored = []
    for r in rows:
        cid = r.get("compound_id", "")
        p = _norm_flag(r.get("parent_flag", ""))
        m = _norm_flag(r.get("metabolite_flags", ""))
        e = _norm_flag(r.get("exposure_note", r.get("abundance_threshold_flag", "")))
        vals = {"clear": 1.0, "flag": 0.5, "blocked": 0.0, "unknown": 0.25}
        comp = (vals[p] + vals[m] + vals[e]) / 3.0
        # 三并列：只有三列都 clear 的候选进入 top-k
        eligible = (p == "clear" and m == "clear" and e == "clear")
        scored.append(dict(compound_id=cid, composite=round(comp, 4),
                           eligible=eligible, p=p, m=m, e=e))

    # 三并列 top-k（先过滤，再按综合分排序打破平局）
    tri = sorted([s for s in scored if s["eligible"]],
                 key=lambda x: -x["composite"])[:k]
    tri_ids = {s["compound_id"] for s in tri}
    # 综合分 top-k（不设阻断，直接排序）
    comp_top = sorted(scored, key=lambda x: -x["composite"])[:k]
    comp_ids = {s["compound_id"] for s in comp_top}

    inter = tri_ids & comp_ids
    union = tri_ids | comp_ids
    jac = round(len(inter) / float(len(union)), 4) if union else None
    # 后续实验分配差异：综合分选了但三并列排除的（会浪费实验）
    wasted = sorted(comp_ids - tri_ids)
    # 三并列选了但综合分未选的（综合分会漏掉）
    missed = sorted(tri_ids - comp_ids)

    if jac is None:
        verdict = "no_data"
    elif jac > 0.9:
        verdict = "no_support_for_separation"
    elif jac < 0.7:
        verdict = "supports_separation"
    else:
        verdict = "borderline"

    return dict(
        k=k, n_candidates=len(scored),
        n_eligible=sum(1 for s in scored if s["eligible"]),
        tri_ids=sorted(tri_ids), composite_ids=sorted(comp_ids),
        jaccard=jac, wasted_in_composite=wasted, missed_by_composite=missed,
        verdict=verdict,
    )


def subgroup_analysis(rows, k=10):
    """按三列状态组合分层，检查整体 Jaccard 是否掩盖了冲突子群。

    实测（out_ext/reliability.csv, 20538 单元）只出现 4 种组合，
    其中 3 种 metabolite_flags 恒为 flag——**没有真正的冲突子群**。
    因此整体 Jaccard=1.0 不是被冲突稀释，而是三列本身高度共线。
    """
    groups = defaultdict(list)
    for r in rows:
        key = (_norm_flag(r.get("parent_flag", "")),
               _norm_flag(r.get("metabolite_flags", "")),
               _norm_flag(r.get("exposure_note", "")))
        groups[key].append(r)
    out = []
    for key, rs in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        res = compare(rs, k=min(k, max(1, len(rs) // 5)))
        out.append(dict(
            parent=key[0], metabolite=key[1], exposure=key[2],
            n=len(rs), n_eligible=res["n_eligible"],
            jaccard=res["jaccard"], verdict=res["verdict"],
            n_conflict=int(key[0] != key[1]),
        ))
    n_conflict_cases = sum(g["n"] for g in out if g["n_conflict"])
    return dict(
        subgroups=out, n_conflict_cases=n_conflict_cases,
        interpretation=("若 n_conflict_cases=0，则不存在真正的三列冲突子群；"
                        "整体 Jaccard 反映的是三列共线，而非冲突被稀释"),
    )


def write_json(path, obj):
    import json
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    with io.open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
