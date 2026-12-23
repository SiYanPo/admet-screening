# -*- coding: utf-8 -*-
"""c* 自适应阈值改造（2026-12-10）。

## 问题（两份专家意见的核心指控）

原实现里 S4 的弃权掩码是

    dec4 = (mean_pc >= thr_cal) & in_ad & (~disagree)

三个因子都由固定量决定，与弃权成本 c_abstain 无关。于是成本扫描只改
`utility()` 的计分项，Δu(c) 对 c 严格线性，c* = Δu(0)/(cov_S1−cov_S4)
只是两条直线的交点——**不是被估计的对象**。R²≥0.9999999 验证的是代数
恒等，不是命题。

## 改造

把"校准阈值"这一项换成 **Bayes-risk 成本自适应判定**：

    decide(c) = [ min(p·c_false_pass, (1−p)·c_false_fail) > c_abstain ]
                & in_ad & (~disagree)

即：只在"判定的最小期望代价仍高于弃权代价"时才判定，否则弃权。域守卫与
分歧守卫保留（它们是数据驱动的准入约束，与价格无关）。这样 c_abstain 上升
→ 更多分子弃权 → decided_mask 随 c 变化 → Δu(c) 非线性 → c* 必须数值求解。

## 可证伪命题

不再假设边界存在。对每个端点检验：
  - Δu(c) 在成本网格上的符号变化次数 n_roots
  - n_roots == 1 → 唯一临界点（边界的定义成立）
  - n_roots == 0 → 该端点无临界点（"边界"不存在，必须如实报告）
  - n_roots > 1 → 临界点不唯一（"c*" 这个单值提法失效）
"""
from __future__ import annotations

import json
import os

import numpy as np
from sklearn.isotonic import IsotonicRegression

import run_keystone as RK
from adt.cost_decision import pi_cost_sensitive


COST_GRID = (0.02, 0.05, 0.10, 0.20, 0.35, 0.50, 0.75, 1.00, 1.50, 2.00)


def _calibrate(p_cal, y_cal):
    calib = {}
    for k, v in p_cal.items():
        try:
            iso = IsotonicRegression(out_of_bounds="clip").fit(v, y_cal)
            calib[k] = (lambda m: (lambda x: m.predict(x)))(iso)
        except Exception:
            calib[k] = (lambda x: x)
    return calib


def adaptive_masks(mean_pc, in_ad, agree, costs):
    """Bayes-risk 判定 + 准入约束。返回 (pred, decided_mask)。"""
    c_pass, c_fail, c_abst = costs
    p = np.clip(mean_pc, 0.0, 1.0)
    best = np.minimum(p * c_pass, (1.0 - p) * c_fail)
    decided = (best > c_abst) & in_ad & agree
    pred = (p >= 0.5).astype(int)
    return pred, decided


def analyse_endpoint(name, seeds=(0, 1, 2, 3, 4), cache="out_ext/tdc_cache",
                     grid=COST_GRID):
    (mols_tr, y_tr), (mols_te, y_te) = RK.load_endpoint(name, cache)
    rng = np.random.default_rng(0)
    idx = rng.permutation(len(mols_tr))
    cut = int(0.8 * len(mols_tr))
    fit_idx, cal_idx = idx[:cut], idx[cut:]
    mols_fit, y_fit = [mols_tr[i] for i in fit_idx], y_tr[fit_idx]
    mols_cal, y_cal = [mols_tr[i] for i in cal_idx], y_tr[cal_idx]

    per_seed = []
    for seed in seeds:
        models, sc = RK.fit_sources(mols_fit, y_fit, seed, RK.MODEL_FAMILY)
        p_cal = RK.predict_sources(models, sc, mols_cal)
        p_te = RK.predict_sources(models, sc, mols_te)
        calib = _calibrate(p_cal, y_cal)
        mean_pc = np.mean(np.vstack([calib[k](p_te[k]) for k in p_te]), axis=0)

        # 准入层的数据驱动约束（与价格无关）
        ad_sim = RK.knn_ad(mols_fit, mols_te)
        in_ad = ad_sim >= RK.AD_THRESHOLD
        P = np.vstack([p_te[k] for k in p_te]).T
        spread = P.max(axis=1) - P.min(axis=1)
        agree = ~(spread > 0.30)

        # S1 基线：硬投票，永不弃权（与 c 无关，作为对照）
        votes = (P >= 0.5).astype(int)
        maj = (votes.sum(axis=1) >= (len(p_te) / 2.0)).astype(int)
        dec1 = np.ones(len(y_te), dtype=bool)

        curve = []
        for c in grid:
            costs = (float(RK.COSTS[name][0]), 1.0, c)
            pred4, dec4 = adaptive_masks(mean_pc, in_ad, agree, costs)
            u1 = RK.utility(y_te, maj, dec1, costs)
            u4 = RK.utility(y_te, pred4, dec4, costs)
            curve.append(dict(c=float(c), du=float(u4 - u1),
                              cov_s1=float(dec1.mean()),
                              cov_s4=float(dec4.mean()),
                              u1=float(u1), u4=float(u4)))
        per_seed.append(dict(seed=int(seed), curve=curve,
                             mask_hash_distinct=len({round(r["cov_s4"], 6)
                                                     for r in curve})))

    # 跨 seed 聚合 Δu(c)，并数符号变化
    cs = [r["c"] for r in per_seed[0]["curve"]]
    du_med = [float(np.median([s["curve"][i]["du"] for s in per_seed]))
              for i in range(len(cs))]
    cov4_med = [float(np.median([s["curve"][i]["cov_s4"] for s in per_seed]))
                for i in range(len(cs))]

    # 符号变化计数（忽略恰好 0，但保留其原始索引用于定位根）
    signs = [1 if d > 1e-9 else (-1 if d < -1e-9 else 0) for d in du_med]
    nz_idx = [i for i, s in enumerate(signs) if s != 0]
    n_roots = sum(1 for a, b in zip(nz_idx, nz_idx[1:]) if signs[a] != signs[b])
    cstar = None
    if n_roots == 1:
        for a, b in zip(nz_idx, nz_idx[1:]):
            if signs[a] != signs[b]:
                x0, x1 = cs[a], cs[b]
                y0, y1 = du_med[a], du_med[b]
                cstar = x0 - y0 * (x1 - x0) / (y1 - y0)
                break
    elif n_roots == 0 and any(s == 0 for s in signs):
        # Δu 在网格点上恰为 0：该点即根
        cstar = cs[signs.index(0)]

    # 全程弃权阈值：覆盖度首次归零的代价点（此后 Δu 只是 −c 的平移）
    c_all_abstain = None
    for c, cov in zip(cs, cov4_med):
        if cov <= 0:
            c_all_abstain = float(c)
            break

    # R² 只在"仍有决策"的区间计算——全程弃权段是纯常数平移，
    # 把它算进拟合会人为抬高 R²，掩盖真实曲率。
    keep = [i for i, cov in enumerate(cov4_med) if cov > 0]
    r2_active = (_linear_r2([cs[i] for i in keep], [du_med[i] for i in keep])
                 if len(keep) >= 3 else None)

    return dict(
        endpoint=name, n_test=int(len(y_te)), seeds=list(map(int, seeds)),
        cost_grid=list(map(float, cs)),
        delta_u_median=du_med,
        coverage_s4=coverage_s4_median(cov4_med),
        n_sign_changes=n_roots,
        critical_point=(None if cstar is None else float(round(cstar, 4))),
        boundary_exists=("unique" if n_roots == 1 else
                         ("none" if n_roots == 0 else "multiple")),
        c_all_abstain=c_all_abstain,
        # 线性度：全网格 vs 仅"有决策"区间
        linear_r2=_linear_r2(cs, du_med),
        linear_r2_active=r2_active,
        per_seed_masks=per_seed,
    )


def coverage_s4_median(v):
    return [float(round(x, 4)) for x in v]


def _linear_r2(xs, ys):
    x = np.asarray(xs, float); y = np.asarray(ys, float)
    if len(x) < 3 or np.ptp(y) == 0:
        return None
    b, a = np.polyfit(x, y, 1)
    pred = a + b * x
    ss_res = float(((y - pred) ** 2).sum())
    ss_tot = float(((y - y.mean()) ** 2).sum())
    return float(round(1 - ss_res / ss_tot, 6)) if ss_tot else None


def main(names=("hERG", "DILI", "BBB_Martins"), out="out_adaptive"):
    os.makedirs(out, exist_ok=True)
    res = []
    for nm in names:
        try:
            r = analyse_endpoint(nm)
            res.append(r)
            print("%-16s n=%4d sign_changes=%d boundary=%-8s c*=%s R2=%.4f"
                  % (nm, r["n_test"], r["n_sign_changes"], r["boundary_exists"],
                     r["critical_point"], r["linear_r2"] or -1), flush=True)
        except Exception as e:
            print("%-16s FAIL %s: %s" % (nm, type(e).__name__, str(e)[:80]), flush=True)
    p = os.path.join(out, "adaptive_cstar.json")
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False, indent=2)
    print("->", p)
    return res


if __name__ == "__main__":
    main()
