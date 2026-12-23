# -*- coding: utf-8 -*-
"""B2：在真实外部队列上跑完整的 5 策略对照（回应评审 B 打击点 B2）。

## 问题

v26 的 Table 8 是**单一 RF**，脚注自认"tests whether the cohort can carry
decision-relevant signal, not the performance of the full framework"。
但 Abstract 写 "an independent FDA DILIrank 2.0 cohort reproduce the direction"。
全文唯一的独立外部证据并不涉及 admission 层。

## 本脚本

在 60 个 FDA DILIrank 2.0 化合物上，用与主分析相同的 RF 面板与阈值规则，
跑 S1/S3/S4（外加 S2、S5），报告 Δu 与方向。这是 0.5 天工作量，纯本地推理。

输出：
  out_audit/b2_external/external_5strategy.csv
  out_audit/b2_external/b2_verdict.json
"""
from __future__ import annotations

import csv
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import run_keystone as RK

OUT = "out_audit/b2_external"
EXT = "out_ext/external/DILIrank2_independent_DILI.csv"
N_SEED = 10          # 20 seed 意义有限（A2 已证伪重复），10 足够看方向
TARGET_RISK = 0.15


def load_external():
    rows = list(csv.DictReader(open(EXT, encoding="utf-8-sig")))
    mols, y, keep = [], [], []
    for r in rows:
        m = RK.Chem.MolFromSmiles(r["smiles"])
        if m is None:
            continue
        mols.append(m)
        y.append(int(r["label"]))
        keep.append(r["panel_id"])
    return mols, np.array(y), keep


def main():
    os.makedirs(OUT, exist_ok=True)
    # 训练/校准仍用 TDC DILI（外部队列只做测试）
    (mols_tr, y_tr), _ = RK.load_endpoint("DILI", "out_ext/tdc_cache")
    mols_ext, y_ext, ids = load_external()
    print("external usable:", len(mols_ext), "of 60; positives:", int(y_ext.sum()))

    rng = np.random.default_rng(0)
    idx = rng.permutation(len(mols_tr))
    cut = int(0.8 * len(mols_tr))
    fit_idx, cal_idx = idx[:cut], idx[cut:]
    mols_fit = [mols_tr[i] for i in fit_idx]
    y_fit = y_tr[fit_idx]
    mols_cal = [mols_tr[i] for i in cal_idx]
    y_cal = y_tr[cal_idx]

    from sklearn.isotonic import IsotonicRegression

    recs = []
    for seed in range(N_SEED):
        models, sc = RK.fit_sources(mols_fit, y_fit, seed, RK.MODEL_FAMILY)
        p_cal = RK.predict_sources(models, sc, mols_cal)
        p_ext = RK.predict_sources(models, sc, mols_ext)
        calib = {}
        for k, v in p_cal.items():
            iso = IsotonicRegression(out_of_bounds="clip").fit(v, y_cal)
            calib[k] = (lambda iso_: (lambda x: iso_.predict(x)))(iso)
        mean_pc_cal = np.mean(np.vstack([calib[k](p_cal[k]) for k in p_cal]), axis=0)
        thr = RK.pick_threshold(mean_pc_cal, y_cal, TARGET_RISK, RK.COSTS["DILI"])
        ad_sim = RK.knn_ad(mols_fit, mols_ext)
        strats = RK.strategies(p_ext, ad_sim, thr, calib)
        for sname, (pred, dec) in strats.items():
            recs.append(dict(seed=seed, strategy=sname,
                             utility=round(RK.utility(y_ext, pred, dec, RK.COSTS["DILI"]), 4),
                             coverage=round(float(np.asarray(dec).mean()), 3),
                             n=int(len(y_ext)),
                             thr=round(float(thr), 3)))

    import collections
    agg = collections.defaultdict(list)
    for r in recs:
        agg[r["strategy"]].append(r["utility"])
    res = {s: dict(median=float(np.median(v)), mean=float(np.mean(v)),
                   cov=float(np.median([x["coverage"] for x in recs if x["strategy"] == s])))
           for s, v in agg.items()}

    d41 = np.array(agg["S4_full_admission"]) - np.array(agg["S1_naive_majority"])
    d43 = np.array(agg["S4_full_admission"]) - np.array(agg["S3_calibrated_conformal"])
    verdict = dict(
        n_compounds=int(len(y_ext)), n_positive=int(y_ext.sum()), n_seed=N_SEED,
        delta_u_S4_S1=dict(median=float(np.median(d41)), min=float(d41.min()),
                           max=float(d41.max()),
                           sign_positive=int((d41 > 0).sum()), n=len(d41)),
        delta_u_S4_S3=dict(median=float(np.median(d43)),
                           sign_positive=int((d43 > 0).sum()), n=len(d43)),
        by_strategy=res,
        direction=("S4 优于 S1" if np.median(d41) > 0 else "S4 劣于 S1"),
    )
    with open(os.path.join(OUT, "external_5strategy.csv"), "w",
              encoding="utf-8-sig", newline="\n") as fh:
        w = csv.DictWriter(fh, fieldnames=list(recs[0]))
        w.writeheader()
        w.writerows(recs)
    with open(os.path.join(OUT, "b2_verdict.json"), "w", encoding="utf-8",
              newline="\n") as fh:
        json.dump(verdict, fh, ensure_ascii=False, indent=2)
        fh.write("\n")

    print("coverage:", {s: round(v["cov"], 3) for s, v in res.items()})
    print("Δu(S4-S1): median %+.4f  range [%+.4f, %+.4f]  positive %d/%d"
          % (np.median(d41), d41.min(), d41.max(), int((d41 > 0).sum()), len(d41)))
    print("Δu(S4-S3): median %+.4f  positive %d/%d"
          % (np.median(d43), int((d43 > 0).sum()), len(d43)))
    print("direction:", verdict["direction"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
