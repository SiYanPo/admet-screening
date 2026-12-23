# -*- coding: utf-8 -*-
"""方案 A：判定成本纳入正式效用，重跑 13 端点（2026-12-11）。

## 效用定义（方法变更，需在论文中明确）

原定义（判定免费）：

    u = −(错误代价 + c · N_弃权) / n

新定义（判定有成本）：

    u = −(错误代价 + c · N_弃权 + c_assay · N_判定) / n

判定成本按"每次判定一次 assay"计价，归一化到与弃权成本同单位。

## 决策规则

    decide(m) = [ min(p·c_fp,(1−p)·c_ff) > c ] & in_ad & ~disagree

S1 基线：硬投票、永不弃权（判定成本对它同样适用，故两条曲线都含 c_assay 项）。

## 输出

对每个端点 × 每个 c_assay：
  - Δu(c) 曲线、c*（数值根）、符号变化次数、活跃区间 R²
用于回答：边界位置与曲率如何随判定成本变化。
"""
from __future__ import annotations

import json
import os

import numpy as np
from sklearn.isotonic import IsotonicRegression

import run_keystone as RK

COST_GRID = (0.02, 0.05, 0.10, 0.20, 0.35, 0.50, 0.75, 1.00, 1.50, 2.00)
ASSAY_GRID = (0.0, 0.10, 0.20, 0.30, 0.50, 0.80)


def _r2(xs, ys):
    x, y = np.asarray(xs, float), np.asarray(ys, float)
    if len(x) < 3 or np.ptp(y) == 0:
        return None
    b, a = np.polyfit(x, y, 1)
    ss = float(((y - (a + b * x)) ** 2).sum())
    st = float(((y - y.mean()) ** 2).sum())
    return float(round(1 - ss / st, 6)) if st else None


def _root(cs, du):
    s = [1 if d > 1e-9 else (-1 if d < -1e-9 else 0) for d in du]
    nzi = [i for i, v in enumerate(s) if v != 0]
    n_ch = sum(1 for a, b in zip(nzi, nzi[1:]) if s[a] != s[b])
    if n_ch == 1:
        for a, b in zip(nzi, nzi[1:]):
            if s[a] != s[b]:
                return (float(cs[a] - du[a] * (cs[b] - cs[a]) / (du[b] - du[a])), n_ch)
    if n_ch == 0 and 0 in s:
        return (float(cs[s.index(0)]), 0)
    return (None, n_ch)


def analyse(name, seeds=(0, 1, 2, 3, 4)):
    (mols_tr, y_tr), (mols_te, y_te) = RK.load_endpoint(name)
    rng = np.random.default_rng(0)
    idx = rng.permutation(len(mols_tr))
    cut = int(0.8 * len(mols_tr))
    fit_idx, cal_idx = idx[:cut], idx[cut:]
    mols_fit, y_fit = [mols_tr[i] for i in fit_idx], y_tr[fit_idx]
    mols_cal, y_cal = [mols_tr[i] for i in cal_idx], y_tr[cal_idx]

    # 每个 (seed, assay) 的 du 曲线
    acc = {(a, i): [] for a in ASSAY_GRID for i in range(len(COST_GRID))}
    for seed in seeds:
        models, sc = RK.fit_sources(mols_fit, y_fit, seed, RK.MODEL_FAMILY)
        p_cal = RK.predict_sources(models, sc, mols_cal)
        p_te = RK.predict_sources(models, sc, mols_te)
        calib = {}
        for k, v in p_cal.items():
            try:
                iso = IsotonicRegression(out_of_bounds="clip").fit(v, y_cal)
                calib[k] = (lambda m: (lambda x: m.predict(x)))(iso)
            except Exception:
                calib[k] = (lambda x: x)
        p = np.clip(np.mean(np.vstack([calib[k](p_te[k]) for k in p_te]), axis=0), 0, 1)
        ad_sim = RK.knn_ad(mols_fit, mols_te)
        in_ad = ad_sim >= RK.AD_THRESHOLD
        P = np.vstack([p_te[k] for k in p_te]).T
        agree = ~((P.max(axis=1) - P.min(axis=1)) > 0.30)
        maj = ((P >= 0.5).astype(int).sum(axis=1) >= (len(p_te) / 2.0)).astype(int)
        dec1 = np.ones(len(y_te), dtype=bool)
        best = np.minimum(p * 5.0, (1.0 - p) * 1.0)
        for a in ASSAY_GRID:
            for i, c in enumerate(COST_GRID):
                costs = (5.0, 1.0, c)
                dec4 = (best > c) & in_ad & agree
                pred4 = (p >= 0.5).astype(int)
                u4 = RK.utility(y_te, pred4, dec4, costs) - a * float(dec4.mean())
                u1 = RK.utility(y_te, maj, dec1, costs) - a * 1.0
                acc[(a, i)].append(u4 - u1)

    per_assay = []
    for a in ASSAY_GRID:
        du = [float(np.median(acc[(a, i)])) for i in range(len(COST_GRID))]
        cstar, nch = _root(COST_GRID, du)
        # 活跃区间：coverage>0 的近似——用 Δu 尚未完全坍缩为纯平移判断
        keep = [i for i in range(len(du)) if abs(du[i] - du[-1]) > 1e-6 or i == len(du) - 1]
        r2a = _r2([COST_GRID[i] for i in keep], [du[i] for i in keep]) if len(keep) >= 3 else None
        per_assay.append(dict(
            assay_cost=float(a),
            delta_u=[round(v, 4) for v in du],
            critical_point=(None if cstar is None else round(cstar, 4)),
            n_sign_changes=int(nch),
            r2_all=_r2(COST_GRID, du),
            r2_active=(round(r2a, 6) if r2a is not None else None),
        ))
    return dict(endpoint=name, n_test=int(len(y_te)), seeds=list(map(int, seeds)),
                cost_grid=list(COST_GRID), by_assay=per_assay)


def main(out="out_adaptive"):
    os.makedirs(out, exist_ok=True)
    eps = json.load(open("out_keystone_all13/results.json", encoding="utf-8"))["endpoints"]
    res = []
    for nm in eps:
        try:
            r = analyse(nm)
            res.append(r)
            line = " ".join("%s:%s/R%s" % (
                b["assay_cost"],
                b["critical_point"] if b["critical_point"] is not None else "NA",
                ("%.2f" % b["r2_active"]) if b["r2_active"] is not None else "NA")
                for b in r["by_assay"])
            print("%-32s n=%4d %s" % (nm, r["n_test"], line), flush=True)
        except Exception as e:
            print("%-32s FAIL %s %s" % (nm, type(e).__name__, str(e)[:70]), flush=True)
    p = os.path.join(out, "assay_cost_13ep.json")
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False, indent=2)
    print("->", p, "| endpoints done:", len(res))


if __name__ == "__main__":
    main()
