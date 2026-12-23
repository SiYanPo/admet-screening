# -*- coding: utf-8 -*-
"""U7 / B-次4：回归端点的 ranking-free / margin-free variant（框架可移植性演示）。

## 为什么做

TDC ADMET 基准中回归端点约占 41%，本文主框架只覆盖分类。评审 B 要求
"给一个 ranking-based / margin-free variant 的 SI 可行性 sketch，哪怕明确标注非推断"。

## 设计（与分类版结构同构，但不共用 c_false_PASS）

1. 回归预测误差定义风险：r_i = |ŷ_i − y_i|
2. 决定集：误差不超过 τ 的化合物（τ 由校准集误差分位数给出，等价于覆盖度参数）
3. 效用：u = −[ c_abstain·(1 − cov) + mean(r_i | decided) ]
4. c* 仍由 Δu(c) 过零定出，形式与分类一致

## 必须写明的限制

- 回归端点**没有 false PASS 的自然对应物**，故 c_false_PASS 无定义
- c* 只能以"误差单位"表达，**不可与分类端点的 c* 同轴比较**
- 本结果仅用于演示"框架可移植"，**不承担推断**

输出：out_audit/u7_regression/u7_results.json
"""
from __future__ import annotations

import json
import os

import numpy as np
import pandas as pd

import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import run_keystone as RK

OUT = "out_audit/u7_regression"
DATA = "out_ext/tdc_cache/sol_regression_full.csv"
COVERAGE_TARGETS = [0.5, 0.6, 0.7]
C_GRID = [0.02, 0.05, 0.1, 0.2, 0.35, 0.5, 0.75, 1.0]


def main():
    os.makedirs(OUT, exist_ok=True)
    df = pd.read_csv(DATA)
    mols, y = [], []
    for s, v in zip(df["Drug"], df["Y"]):
        m = RK.Chem.MolFromSmiles(str(s))
        if m is None:
            continue
        mols.append(m)
        y.append(float(v))
    y = np.array(y)
    print("usable compounds:", len(y), "| Y range %.2f .. %.2f" % (y.min(), y.max()))

    rng = np.random.default_rng(0)
    idx = rng.permutation(len(mols))
    n_fit, n_cal = int(0.6 * len(mols)), int(0.2 * len(mols))
    fit_idx = idx[:n_fit]
    cal_idx = idx[n_fit:n_fit + n_cal]
    te_idx = idx[n_fit + n_cal:]

    from sklearn.ensemble import RandomForestRegressor

    X = np.vstack([
        RK.to_np([RK.fp_morgan(mols[i]) for i in fit_idx], 2048),
    ]) if False else None
    # 用 Morgan + MACCS 拼接
    def fp(i):
        return np.concatenate([
            np.array(RK.fp_morgan(mols[i])),
            np.array(RK.fp_maccs(mols[i])),
        ]).astype(np.float64)
    Xfit = np.vstack([fp(i) for i in fit_idx])
    Xcal = np.vstack([fp(i) for i in cal_idx])
    Xte = np.vstack([fp(i) for i in te_idx])
    yfit, ycal, yte = y[fit_idx], y[cal_idx], y[te_idx]

    rf = RandomForestRegressor(n_estimators=300, random_state=0, n_jobs=1)
    rf.fit(Xfit, yfit)
    r_cal = np.abs(rf.predict(Xcal) - ycal)
    r_te = np.abs(rf.predict(Xte) - yte)

    results = {"n_test": int(len(yte)), "coverage_targets": COVERAGE_TARGETS,
               "cost_grid": C_GRID, "curves": {}, "critical_points": {}}

    for cov_t in COVERAGE_TARGETS:
        tau = float(np.quantile(r_cal, cov_t))
        dec = r_te <= tau
        cov = float(dec.mean())
        u1 = -float(np.mean(r_te))                       # S1 全决定
        curve = []
        for c in C_GRID:
            u_ab = -float(c * (1 - cov) + np.mean(r_te[dec]) if dec.sum() else c)
            curve.append({"c": c, "du": round(u_ab - u1, 5), "cov": round(cov, 4)})
        xs = np.array([p["c"] for p in curve])
        ys = np.array([p["du"] for p in curve])
        cstar = None
        if len(xs) >= 3:
            b, a = np.polyfit(xs, ys, 1)
            if abs(b) > 1e-12:
                cstar = float(-a / b)
        results["curves"]["cov%.1f" % cov_t] = curve
        results["critical_points"]["cov%.1f" % cov_t] = dict(
            tau_round6=round(tau, 4), realised_coverage=round(cov, 4),
            c_star_round6=cstar, c_star_round4=(round(cstar, 4) if cstar is not None else None),
            baseline_risk=round(float(np.mean(r_te)), 4),
            decided_risk=(round(float(np.mean(r_te[dec])), 4) if dec.sum() else None),
        )
        print("cov_target=%.1f tau=%.3f realised=%.3f  c*=%s  risk %.3f -> %s"
              % (cov_t, tau, cov,
                 ("%.4f" % cstar) if cstar is not None else "none",
                 np.mean(r_te),
                 ("%.4f" % np.mean(r_te[dec])) if dec.sum() else "n/a"))

    results["caveat"] = ("Regression endpoints have no false-PASS counterpart, so c_false_PASS is "
                         "undefined and these c* values are in error units. They must not be plotted "
                         "on the same axis as the classification c* values. This analysis "
                         "demonstrates framework portability only and carries no inferential claim.")
    with open(os.path.join(OUT, "u7_results.json"), "w", encoding="utf-8",
              newline="\n") as fh:
        json.dump(results, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    print("->", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
