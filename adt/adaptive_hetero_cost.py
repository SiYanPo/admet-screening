# -*- coding: utf-8 -*-
"""c* 自适应改造第①条：成本依赖分子特性（2026-12-11）。

## 设计

同质成本（前一版）里 c_abstain 对所有分子是同一个数。这里让弃权成本随分子
**可测量的性质**变化，理由取自真实 assay 流程：

1. **样品处理成本随分子特性上升**：分子量越大、极性表面积越大，LC-MS 样品
   制备与色谱分离越费时费耗材。这是实验室里可观测的常识，不是模型假设。

       g_mol(m) = 1 + α·MW_n(m) + β·TPSA_n(m)       （两者归一化到 [0,1]）

2. **重复测量成本随预测不确定性上升**：一个判定概率贴着 0.5 的化合物，实验
   室不会测一次就罢，而是重复到能下结论为止；重复次数直接乘成本。

       g_unc(p) = 1 + κ·(1 − |2p − 1|)              （p→0.5 时最大）

   总弃权成本：  c_abst(m) = c · g_mol(m) · g_unc(p_m)

## 为什么这能打散线性（或不能）

若只有 g_mol（不含 g_unc），决策条件等价于"每个分子有一个私有阈值
c*(m) = min(p·c_fp,(1−p)·c_ff)/g_mol(m)"，总弃权数是 c*(m) 分布的分位数
函数——对 c 仍近似线性，只能改变斜率，打不散线性结构。

加入 g_unc 后成本与风险 p 直接相乘，而 p 与"判定风险"同源，两项在阈值条件
里出现乘积交互，弃权集的扩张速率随 p 的分布形状变化，才可能产生真实曲率。

本模块把这两种情形都算出来，让数据自己回答。
"""
from __future__ import annotations

import json
import os

import numpy as np
from rdkit.Chem import Descriptors

import run_keystone as RK

COST_GRID = (0.02, 0.05, 0.10, 0.20, 0.35, 0.50, 0.75, 1.00, 1.50, 2.00)


def _norm(v):
    v = np.asarray(v, dtype=float)
    lo, hi = float(np.min(v)), float(np.max(v))
    return (v - lo) / (hi - lo) if hi > lo else np.zeros_like(v)


def mol_cost_factor(mols, alpha, beta):
    mw = np.array([Descriptors.MolWt(m) for m in mols])
    tp = np.array([Descriptors.TPSA(m) for m in mols])
    return 1.0 + alpha * _norm(mw) + beta * _norm(tp)


def decide_hetero(p, g_cost, in_ad, agree, costs):
    """异质成本下的 Bayes 判定：每行有自己的弃权价。"""
    c_pass, c_fail, c_abst = costs
    p = np.clip(p, 0.0, 1.0)
    best = np.minimum(p * c_pass, (1.0 - p) * c_fail)
    local_abst = c_abst * g_cost
    decided = (best > local_abst) & in_ad & agree
    return (p >= 0.5).astype(int), decided


def _linear_r2(xs, ys):
    x, y = np.asarray(xs, float), np.asarray(ys, float)
    if len(x) < 3 or np.ptp(y) == 0:
        return None
    b, a = np.polyfit(x, y, 1)
    ss_res = float(((y - (a + b * x)) ** 2).sum())
    ss_tot = float(((y - y.mean()) ** 2).sum())
    return float(round(1 - ss_res / ss_tot, 6)) if ss_tot else None


def _curve(mean_pc, in_ad, agree, y_te, maj, mols_te, alpha, beta, kappa):
    g_mol = mol_cost_factor(mols_te, alpha, beta)
    g_unc = 1.0 + kappa * (1.0 - np.abs(2.0 * mean_pc - 1.0))
    g = g_mol * g_unc
    du, cov = [], []
    dec1 = np.ones(len(y_te), dtype=bool)
    for c in COST_GRID:
        costs = (5.0, 1.0, c)
        pred4, dec4 = decide_hetero(mean_pc, g, in_ad, agree, costs)
        u1 = RK.utility(y_te, maj, dec1, costs)
        u4 = RK.utility(y_te, pred4, dec4, costs)
        du.append(float(u4 - u1))
        cov.append(float(dec4.mean()))
    keep = [i for i, v in enumerate(cov) if v > 0]
    r2a = (_linear_r2([COST_GRID[i] for i in keep], [du[i] for i in keep])
           if len(keep) >= 3 else None)
    return dict(delta_u=du, coverage=cov, r2_all=_linear_r2(COST_GRID, du),
                r2_active=r2a)


def analyse(name, seeds=(0, 1, 2, 3, 4)):
    (mols_tr, y_tr), (mols_te, y_te) = RK.load_endpoint(name)
    rng = np.random.default_rng(0)
    idx = rng.permutation(len(mols_tr))
    cut = int(0.8 * len(mols_tr))
    fit_idx, cal_idx = idx[:cut], idx[cut:]
    mols_fit, y_fit = [mols_tr[i] for i in fit_idx], y_tr[fit_idx]
    mols_cal, y_cal = [mols_tr[i] for i in cal_idx], y_tr[cal_idx]

    from sklearn.isotonic import IsotonicRegression
    settings = [(0.0, 0.0, 0.0), (0.5, 0.5, 0.0), (0.5, 0.5, 0.5),
                (0.5, 0.5, 1.0), (1.0, 1.0, 1.0), (0.25, 0.25, 1.0)]
    agg = {s: {"du": [], "cov": []} for s in settings}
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
        mean_pc = np.mean(np.vstack([calib[k](p_te[k]) for k in p_te]), axis=0)
        ad_sim = RK.knn_ad(mols_fit, mols_te)
        in_ad = ad_sim >= RK.AD_THRESHOLD
        P = np.vstack([p_te[k] for k in p_te]).T
        spread = P.max(axis=1) - P.min(axis=1)
        agree = ~(spread > 0.30)
        maj = ((P >= 0.5).astype(int).sum(axis=1)
               >= (len(p_te) / 2.0)).astype(int)
        for s in settings:
            r = _curve(mean_pc, in_ad, agree, y_te, maj, mols_te, *s)
            agg[s]["du"].append(r["delta_u"])
            agg[s]["cov"].append(r["coverage"])

    out = []
    for s in settings:
        du = np.median(np.array(agg[s]["du"]), axis=0).tolist()
        cov = np.median(np.array(agg[s]["cov"]), axis=0).tolist()
        keep = [i for i, v in enumerate(cov) if v > 0]
        r2a = (_linear_r2([COST_GRID[i] for i in keep], [du[i] for i in keep])
               if len(keep) >= 3 else None)
        signs = [1 if d > 1e-9 else (-1 if d < -1e-9 else 0) for d in du]
        nzi = [i for i, v in enumerate(signs) if v != 0]
        n_roots = sum(1 for a, b in zip(nzi, nzi[1:]) if signs[a] != signs[b])
        out.append(dict(alpha=s[0], beta=s[1], kappa=s[2],
                        label="mol%+.2f/unc%+.2f" % (s[0], s[2]),
                        delta_u=[round(v, 4) for v in du],
                        coverage_S4=[round(v, 4) for v in cov],
                        r2_all=_linear_r2(COST_GRID, du),
                        r2_active=round(r2a, 6) if r2a is not None else None,
                        n_sign_changes=n_roots))
    return dict(endpoint=name, n_test=int(len(y_te)), cost_grid=list(COST_GRID),
                settings=out)


def main(names=("hERG", "DILI", "BBB_Martins"), out="out_adaptive"):
    os.makedirs(out, exist_ok=True)
    res = []
    for nm in names:
        try:
            r = analyse(nm)
            res.append(r)
            print("== %s (n=%d)" % (nm, r["n_test"]), flush=True)
            for s in r["settings"]:
                print("   %-22s R2_all=%.4f R2_active=%s roots=%d"
                      % (s["label"], s["r2_all"],
                         ("%.4f" % s["r2_active"]) if s["r2_active"] is not None else "NA",
                         s["n_sign_changes"]), flush=True)
        except Exception as e:
            print("%s FAIL %s: %s" % (nm, type(e).__name__, str(e)[:100]), flush=True)
    p = os.path.join(out, "hetero_cost.json")
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False, indent=2)
    print("->", p)
    return res


if __name__ == "__main__":
    main()
