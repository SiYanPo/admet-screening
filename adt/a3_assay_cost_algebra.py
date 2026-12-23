# -*- coding: utf-8 -*-
"""A3：判定成本层"one-for-one 位移"的代数对账（回应评审 A 打击点 A3）。

## 推导（三行）

在固定规则下 S1 全决定（cov_S1 = 1），S4 的覆盖为 cov_S4，弃权价 c：

    u_S4(c) = −[c·(1−cov_S4) + E_4]
    u_S1    = −E_1
    Δu(c)   = u_S4 − u_S1 = Δu(0) − c·(1−cov_S4)

引入"判定成本" d（每做出一个决定就付 d，S4 决定比例为 cov_S4）：

    u_S4(c,d) = −[d·cov_S4 + c·(1−cov_S4) + E_4]
    Δu(c,d)   = Δu(0) + d·cov_S4 − c·(1−cov_S4)

零点：

    c*(d) = [Δu(0) + d·cov_S4] / (1−cov_S4) = c*(0) + d·cov_S4/(1−cov_S4)

**若 cov_S4 在 d 变化时不变**，则 c*(d) − c*(0) = d·cov_S4/(1−cov_S4)，
不是严格的 one-for-one，而是被 cov_S4/(1−cov_S4) 缩放。

只有当 cov_S4 = 0.5 时才是 1:1。v26 报"中位 +0.809 for d=0.8"，接近 1:1，
但这不是恒等式，而是 cov_S4/(1−cov_S4) 在该端点集合上恰好接近 1 的**巧合**，
或者 cov_S4 随 d 变化产生了抵消。这正是必须逐端点对账的地方。

## 本脚本

对 13 端点、6 个 d 档，计算：
  - 实测位移 Δc* = c*(d) − c*(0)
  - 理论预测 d·cov_S4/(1−cov_S4)（用 d=0 时的 cov_S4）
  - 残差
  - 相关 R²（实测 vs d）

输出：out_audit/a3_assay_cost/a3_residual_table.csv + a3_summary.json
"""
from __future__ import annotations

import csv
import json
import os

import numpy as np


def main():
    d = json.load(open("out_adaptive/assay_cost_13ep.json", encoding="utf-8"))
    out = []
    for ep in d:
        name = ep["endpoint"]
        by = {b["assay_cost"]: b for b in ep["by_assay"]}
        if 0.0 not in by:
            continue
        base = by[0.0]
        c0 = base["critical_point"]
        # d=0 时的 cov_S4：从 delta_u 曲线的斜率反推，或用 c_all_abstain 关系
        # Δu(c) = Δu(0) − c(1−cov_S4) → 1−cov_S4 = −slope
        du = np.array(base["delta_u"])
        cg = np.array(ep["cost_grid"])
        slope = np.polyfit(cg, du, 1)[0]
        one_minus_cov = -slope
        cov4 = 1 - one_minus_cov
        for dd, b in sorted(by.items()):
            if dd == 0.0 or b["critical_point"] is None or c0 is None:
                continue
            observed = b["critical_point"] - c0
            predicted = dd * cov4 / (1 - cov4) if (1 - cov4) > 1e-9 else float("nan")
            out.append(dict(
                endpoint=name, assay_cost=dd,
                c_star_0=round(c0, 4), c_star_d=round(b["critical_point"], 4),
                observed_shift=round(observed, 4),
                cov_S4_at_0=round(cov4, 4),
                predicted_shift_one_for_one=dd,
                predicted_shift_scaled=round(predicted, 4),
                residual_vs_one_for_one=round(observed - dd, 4),
                residual_vs_scaled=round(observed - predicted, 4) if predicted == predicted else None,
                r2=b["r2_all"],
            ))

    os.makedirs("out_audit/a3_assay_cost", exist_ok=True)
    with open("out_audit/a3_assay_cost/a3_residual_table.csv", "w",
              encoding="utf-8-sig", newline="\n") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)

    # 汇总：d=0.8 处的残差分布
    d08 = [r for r in out if abs(r["assay_cost"] - 0.8) < 1e-9]
    res = [r["residual_vs_one_for_one"] for r in d08]
    scaled_res = [r["residual_vs_scaled"] for r in d08 if r["residual_vs_scaled"] is not None]
    summary = dict(
        n_endpoints_with_boundary=len({r["endpoint"] for r in out}),
        at_d_0_8=dict(
            n=len(d08),
            median_observed_shift=round(float(np.median(
                [r["observed_shift"] for r in d08])), 4),
            median_residual_vs_one_for_one=round(float(np.median(res)), 4),
            range_residual=[round(min(res), 4), round(max(res), 4)],
            median_residual_vs_scaled=round(float(np.median(scaled_res)), 4) if scaled_res else None,
            range_residual_scaled=([round(min(scaled_res), 4), round(max(scaled_res), 4)]
                                   if scaled_res else None),
        ),
        interpretation=(
            "若 scaled 残差显著小于 one-for-one 残差，则 v26 的 '+0.809/0.8' 不是恒等式，"
            "而是 cov_S4/(1−cov_S4) 的缩放结果；若两者都大，则存在未写明机制（自适应掩码/"
            "S1 自身弃权/UNDETERMINED 计费）。"),
    )
    with open("out_audit/a3_assay_cost/a3_summary.json", "w", encoding="utf-8",
              newline="\n") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=2)
        fh.write("\n")

    print("d=0.8 处，n=%d 端点" % summary["at_d_0_8"]["n"])
    print("实测位移中位 %+.4f | 对 one-for-one 残差中位 %+.4f (范围 %s)"
          % (summary["at_d_0_8"]["median_observed_shift"],
             summary["at_d_0_8"]["median_residual_vs_one_for_one"],
             summary["at_d_0_8"]["range_residual"]))
    if summary["at_d_0_8"]["median_residual_vs_scaled"] is not None:
        print("对 scaled 预测残差中位 %+.4f (范围 %s)"
              % (summary["at_d_0_8"]["median_residual_vs_scaled"],
                 summary["at_d_0_8"]["range_residual_scaled"]))
    print("-> out_audit/a3_assay_cost/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
