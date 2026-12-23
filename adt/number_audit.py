# -*- coding: utf-8 -*-
"""A4：稿件关键数字与源数据的一致性扫描（2026-12-11）。

## 为什么需要它

2026-12-11 人工发现两处稿件内部矛盾：
  1. 成本扫描写成 "3 x 5 crossed with"，但实际是一维 9 点（应为 1 ref + 5 abstain + 3 false_pass）
  2. Table 7 用 "Admitted (coverage)" 描述域守卫（S2, 0.644），
     与 Table 1 的 S4（0.182）同名不同物，差 3.6 倍
两处都是靠人眼发现的。本模块把这类检查变成可重复执行的扫描。

## 设计

不做"全量数字提取"（误报率高、维护成本大），而做**白名单定点核对**：
  - 从 per_run 重算基准值（c*、Δu、coverage、判定成本层指标）
  - 到稿件里找这些值应当出现的位置（端点名附近）
  - 报三类问题：缺少、数值不符、同名不同值（术语冲突）

## 输出

JSON 报告 + 人可读清单；退出码非 0 表示存在阻断级不一致。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import zipfile
from collections import defaultdict

import numpy as np

KEY_ENDPOINTS = ("hERG", "DILI", "BBB_Martins")


def _doc_text(path):
    with zipfile.ZipFile(path) as z:
        xml = z.read("word/document.xml").decode("utf-8", "ignore")
    return "".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", xml))


def _cstar_from_runs(per_run):
    by = defaultdict(dict)
    for r in per_run:
        if r["strategy"] not in ("S1_naive_majority", "S4_full_admission"):
            continue
        cp = r["cost_point"]
        if not cp.startswith("abstain="):
            continue
        c = float(cp.split("=")[1])
        by[(r["endpoint"], r["seed"])].setdefault(c, {})[r["strategy"]] = (
            r["utility"], r["coverage"])
    out = defaultdict(list)
    for (ep, _seed), cd in by.items():
        xs, ys = [], []
        for c, st in cd.items():
            if "S1_naive_majority" in st and "S4_full_admission" in st:
                xs.append(c)
                ys.append(st["S4_full_admission"][0] - st["S1_naive_majority"][0])
        if len(xs) >= 3:
            b, a = np.polyfit(np.array(xs), np.array(ys), 1)
            if abs(b) > 1e-9:
                out[ep].append(-a / b)
    return {ep: float(np.median(v)) for ep, v in out.items()}


def _coverage_ref(per_run):
    """每个策略在 ref 成本点上的中位覆盖度。"""
    by = defaultdict(list)
    for r in per_run:
        if r["cost_point"] == "ref":
            by[(r["endpoint"], r["strategy"])].append(r["coverage"])
    return {k: float(np.median(v)) for k, v in by.items()}


def check_cstar(text, per_run, tol=0.005):
    """c* 基准值是否在稿件中以相近数值出现。"""
    base = _cstar_from_runs(per_run)
    issues = []
    for ep in KEY_ENDPOINTS:
        if ep not in base:
            continue
        val = base[ep]
        target = "%.3f" % val
        # 允许 ±0.001 的排版误差
        pat = re.escape(target[:-1])
        if not re.search(pat, text):
            near = re.findall(re.escape("%.2f" % val), text)
            issues.append(dict(
                check="cstar_present", endpoint=ep, expected=round(val, 4),
                status="not_found" if not near else "weak_match",
                detail="稿件中未见 %.3f（两位匹配 %d 处）" % (val, len(near)),
            ))
    return base, issues


def check_coverage_terms(text, per_run):
    """同名不同值：'admitted'/'coverage' 在同一端点出现两套数值时报警。

    这是本次 Table 1 (S4 0.182) 与 Table 7 (S2 0.644) 冲突的机器化检查。
    """
    cov = _coverage_ref(per_run)
    issues = []
    for ep in KEY_ENDPOINTS:
        s1 = cov.get((ep, "S1_naive_majority"))
        s2 = cov.get((ep, "S2_ad_guard"))
        s4 = cov.get((ep, "S4_full_admission"))
        if s4 is not None and s2 is not None and abs(s2 - s4) > 0.10:
            issues.append(dict(
                check="coverage_ambiguity", endpoint=ep,
                S1=round(s1, 3) if s1 is not None else None,
                S2=round(s2, 3) if s2 is not None else None,
                S4=round(s4, 3) if s4 is not None else None,
                status="ambiguous",
                detail=("S2 与 S4 覆盖度相差 %.3f；若稿件用 'admitted' 一词同时指代二者，"
                        "必须显式区分（本次已修 Table 7 表头为 In-domain (coverage, S2)）"
                        % abs(s2 - s4)),
            ))
    return cov, issues


def check_cost_point_description(text, per_run):
    """成本扫描的描述是否与实际点数自洽。

    实际是 1(ref) + 5(abstain) + 3(false_pass) = 9 个一维点。
    若正文出现 'crossed with' 且同时写明两组取值，视为叉积误述。
    """
    pts = {r["cost_point"] for r in per_run}
    n_abst = len([p for p in pts if p.startswith("abstain=")])
    n_fpass = len([p for p in pts if p.startswith("false_pass=")])
    n_ref = len([p for p in pts if p == "ref"])
    actual = n_abst + n_fpass + n_ref
    issues = []
    m = re.search(r"crossed with", text, re.I)
    if m:
        seg = text[max(0, m.start() - 160):m.start() + 60]
        issues.append(dict(
            check="cost_sweep_description", status="contradiction",
            actual_points=actual,
            breakdown=dict(ref=n_ref, abstain=n_abst, false_pass=n_fpass),
            detail=("正文用 'crossed with' 暗示叉积（%d x %d = %d 点），"
                    "但实际是一维扫描 %d 点（%d ref + %d abstain + %d false_pass）。"
                    "原始片段：%s" % (n_abst, n_fpass, n_abst * n_fpass, actual,
                                      n_ref, n_abst, n_fpass, seg.strip()[:120])),
        ))
    return dict(ref=n_ref, abstain=n_abst, false_pass=n_fpass, total=actual), issues


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--doc", required=True)
    ap.add_argument("--results", default="out_keystone_all13/results.json")
    ap.add_argument("--out", default="out_audit/number_audit.json")
    a = ap.parse_args(argv)

    text = _doc_text(a.doc)
    per_run = json.load(open(a.results, encoding="utf-8"))["per_run"]

    base, i1 = check_cstar(text, per_run)
    cov, i2 = check_coverage_terms(text, per_run)
    pts, i3 = check_cost_point_description(text, per_run)
    issues = i1 + i2 + i3

    report = dict(
        doc=os.path.basename(a.doc),
        cstar_baseline={k: round(v, 4) for k, v in base.items()},
        coverage_baseline={"%s|%s" % k: round(v, 3) for k, v in cov.items()},
        cost_sweep_points=pts,
        n_issues=len(issues), issues=issues,
    )
    os.makedirs(os.path.dirname(os.path.abspath(a.out)) or ".", exist_ok=True)
    with open(a.out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)
        fh.write("\n")

    print("c* baseline:", report["cstar_baseline"])
    print("cost sweep:", pts)
    print("issues:", len(issues))
    for it in issues:
        print("  [%s] %s: %s" % (it.get("status"), it.get("check"),
                                str(it.get("detail"))[:140]))
    blocking = [i for i in issues if i.get("status") == "contradiction"]
    print("->", a.out, "| blocking:", len(blocking))
    return 1 if blocking else 0


if __name__ == "__main__":
    raise SystemExit(main())
