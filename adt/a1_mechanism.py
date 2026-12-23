# -*- coding: utf-8 -*-
"""A1：admission 的真实机制审计（2026-12-11，回应评审 A 打击点 A1）。

## 要回答的问题

Manuscript 声称 "admission changes which sources vote rather than the ranking of
compounds"，同时 Table 3 报告 Δu(0) ≠ 0。两者不能同时为真，除非：

  (a) admission 改了投票但不改排序  → S1/S4 预测在共同 decided 集上应不一致
  (b) admission 其实只扩大 abstention → S4 decided ⊂ S3 decided，且预测可能与 S1 完全相同
  (c) AUC identical 是构造使然，不携带信息

本脚本落 per-compound 表，直接数三个量：
  1. n_pred_disagree：S1 与 S4 在共同 decided 化合物上预测不同的数量
  2. subset_holds：S4 decided 是否为 S3 decided 的子集
  3. newly_abstained_error_rate：S4 相对 S3 新增弃权的化合物，其 S3 预测错误率
     vs 全体 S3 决定集的错误率

判定规则（写死在代码里，避免事后解释）：
  - 若 n_pred_disagree == 0 且 subset_holds → 机制是 (b) "abstention expansion"
    则 "changes which sources vote" 是错误描述，必须改写
  - 若 n_pred_disagree > 0 → 机制含 (a)，机制句保留但需说明幅度

输出：
  out_audit/a1_mechanism/per_compound_{endpoint}.csv
  out_audit/a1_mechanism/a1_verdict.json
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import run_keystone as RK


EPS = ["hERG", "DILI", "BBB_Martins"]
OUTDIR = "out_audit/a1_mechanism"


def one_endpoint(name, seed=0, target_risk=0.15):
    (mols_tr, y_tr), (mols_te, y_te) = RK.load_endpoint(name, "out_ext/tdc_cache")

    rng = np.random.default_rng(0)
    idx = rng.permutation(len(mols_tr))
    cut = int(0.8 * len(mols_tr))
    fit_idx, cal_idx = idx[:cut], idx[cut:]
    mols_fit = [mols_tr[i] for i in fit_idx]
    y_fit = y_tr[fit_idx]
    mols_cal = [mols_tr[i] for i in cal_idx]
    y_cal = y_tr[cal_idx]

    models, sc = RK.fit_sources(mols_fit, y_fit, seed, RK.MODEL_FAMILY)
    p_cal = RK.predict_sources(models, sc, mols_cal)
    p_te = RK.predict_sources(models, sc, mols_te)

    from sklearn.isotonic import IsotonicRegression

    calib = {}
    for k, v in p_cal.items():
        iso = IsotonicRegression(out_of_bounds="clip").fit(v, y_cal)
        calib[k] = (lambda iso_: (lambda x: iso_.predict(x)))(iso)

    mean_pc_cal = np.mean(np.vstack([calib[k](p_cal[k]) for k in p_cal]), axis=0)
    thr = RK.pick_threshold(mean_pc_cal, y_cal, target_risk, RK.COSTS[name])
    ad_sim = RK.knn_ad(mols_fit, mols_te)

    strats = RK.strategies(p_te, ad_sim, thr, calib)
    return y_te, strats, dict(threshold=float(thr), n=len(y_te))


def mechanism_stats(y_te, strats):
    s1_pred, s1_dec = strats["S1_naive_majority"]
    s3_pred, s3_dec = strats["S3_calibrated_conformal"]
    s4_pred, s4_dec = strats["S4_full_admission"]

    s1_pred = np.asarray(s1_pred, bool)
    s3_pred = np.asarray(s3_pred, bool)
    s4_pred = np.asarray(s4_pred, bool)
    s1_dec = np.asarray(s1_dec, bool)
    s3_dec = np.asarray(s3_dec, bool)
    s4_dec = np.asarray(s4_dec, bool)

    both = s1_dec & s4_dec
    n_both = int(both.sum())
    n_disagree = int((s1_pred[both] != s4_pred[both]).sum()) if n_both else 0

    subset_holds = bool(np.all(s4_dec[~s3_dec] == False))  # S4 不决定的地方，S3 也不决定
    # 更直接的子集判定：S4 decided 中不属于 S3 decided 的数量
    s4_not_in_s3 = int((s4_dec & ~s3_dec).sum())

    newly_abstained = s3_dec & ~s4_dec
    n_new = int(newly_abstained.sum())
    if n_new:
        err_new = float(np.mean(s3_pred[newly_abstained] != y_te[newly_abstained]))
    else:
        err_new = float("nan")
    err_all = float(np.mean(s3_pred[s3_dec] != y_te[s3_dec])) if s3_dec.sum() else float("nan")

    return dict(
        n_decided_S1=int(s1_dec.sum()),
        n_decided_S3=int(s3_dec.sum()),
        n_decided_S4=int(s4_dec.sum()),
        n_common_S1_S4=n_both,
        n_pred_disagree_on_common=n_disagree,
        pred_disagree_rate=round(n_disagree / n_both, 4) if n_both else None,
        n_S4_decided_not_in_S3=s4_not_in_s3,
        subset_S4_within_S3=subset_holds and s4_not_in_s3 == 0,
        n_newly_abstained_vs_S3=n_new,
        newly_abstained_error_rate=round(err_new, 4) if n_new else None,
        all_S3_decided_error_rate=round(err_all, 4),
        error_rate_ratio=(round(err_new / err_all, 3) if n_new and err_all else None),
    )


def verdict(stats_by_ep):
    """按预写规则判机制类型，不做事后解释。

    三类形态（2026-12-11 修订，加入第三类）：
      abstention_expansion : 不一致率为 0 且 S4⊂S3
      abstention_dominant  : S4⊂S3 且不一致率 <5%，新增弃权无错误选择性
                             → admission 主要是"多弃权"，re-voting 可忽略
      both_revoting_and_abstention : 不一致率 >=5%，改写投票有实质贡献
    """
    total_disagree = sum(s["n_pred_disagree_on_common"] for s in stats_by_ep.values())
    total_common = sum(s["n_common_S1_S4"] for s in stats_by_ep.values())
    rate = total_disagree / total_common if total_common else 0.0
    all_subset = all(s["subset_S4_within_S3"] for s in stats_by_ep.values())
    ratios = [s["error_rate_ratio"] for s in stats_by_ep.values()
              if s.get("error_rate_ratio") is not None]
    no_selectivity = bool(ratios) and all(0.8 <= r <= 1.25 for r in ratios)

    if total_disagree == 0 and all_subset:
        return dict(
            mechanism="abstention_expansion",
            pred_disagree_rate=round(rate, 4),
            implication=("S4 在共同 decided 集上与 S1 预测完全一致，且 S4 决定集是 S3 的子集。"
                         "'changes which sources vote rather than the ranking' 是对代码行为的错误描述。"),
            action="rewrite_mechanism_sentence",
        )
    if all_subset and rate < 0.05:
        extra = ("且新增弃权化合物的错误率与全体几乎相同（比值 %.2f–%.2f），"
                 "说明 admission 的弃权判据不具备错误选择性——它无差别地多弃权，"
                 "而非优先弃掉更易错的化合物。"
                 % (min(ratios), max(ratios))) if no_selectivity else ""
        return dict(
            mechanism="abstention_dominant",
            pred_disagree_rate=round(rate, 4),
            error_rate_ratios=[round(r, 3) for r in ratios],
            implication=("S4 决定集严格是 S3 的子集（三端点均 0 例外），共同集预测不一致率仅 %.1f%%"
                         "（%d/%d），re-voting 可忽略。%s"
                         "因此 'changes which sources vote' 必须改写；"
                         "S4 相对 S3 的实际作用是在 S3 基础上进一步弃权。"
                         % (100 * rate, total_disagree, total_common, extra)),
            action="rewrite_mechanism_sentence + report_no_selectivity",
        )
    return dict(
        mechanism="both_revoting_and_abstention",
        pred_disagree_rate=round(rate, 4),
        implication="re-voting 有实质贡献，机制句可保留但需报告幅度。",
        action="report_magnitude_and_check_auc",
    )


def main():
    import sys as _sys
    seeds = [int(x) for x in (_sys.argv[1].split(",") if len(_sys.argv) > 1 else ["0"])]
    os.makedirs(OUTDIR, exist_ok=True)
    stats_by_ep = {}
    multi = {}
    for ep in EPS:
        per_seed = []
        for sd in seeds:
            y_s, st_s, _ = one_endpoint(ep, seed=sd)
            per_seed.append(mechanism_stats(y_s, st_s))
        multi[ep] = per_seed
        stats_by_ep[ep] = per_seed[0]
        if len(seeds) > 1:
            import statistics as _st
            keys = ("n_pred_disagree_on_common", "n_newly_abstained_vs_S3", "error_rate_ratio")
            rng = {k: [_st.mean([x[k] for x in per_seed if x.get(k) is not None])] for k in keys}
            print("  %-13s over %d seeds: disagree %s, ratio range %s"
                  % (ep, len(seeds),
                     [x["n_pred_disagree_on_common"] for x in per_seed],
                     ["%.3f" % x["error_rate_ratio"] for x in per_seed if x.get("error_rate_ratio")]))
    for ep in EPS:
        y_te, strats, meta = one_endpoint(ep, seed=seeds[0])
        st = mechanism_stats(y_te, strats)
        stats_by_ep[ep] = st
        print(ep, json.dumps(st, ensure_ascii=False))

        # 落 per-compound 表（含三策略的 pred/decided）
        import csv

        p1, d1 = strats["S1_naive_majority"]
        p3, d3 = strats["S3_calibrated_conformal"]
        p4, d4 = strats["S4_full_admission"]
        with open(os.path.join(OUTDIR, "per_compound_%s.csv" % ep), "w",
                  encoding="utf-8", newline="\n") as fh:
            w = csv.writer(fh)
            w.writerow(["idx", "y_true", "S1_pred", "S1_decided",
                        "S3_pred", "S3_decided", "S4_pred", "S4_decided"])
            for i in range(len(y_te)):
                w.writerow([i, int(y_te[i]), int(p1[i]), int(d1[i]),
                            int(p3[i]), int(d3[i]), int(p4[i]), int(d4[i])])

    v = verdict(stats_by_ep)
    out = dict(endpoints=EPS, seeds=seeds, stats=stats_by_ep, per_seed=multi, verdict=v)
    with open(os.path.join(OUTDIR, "a1_verdict.json"), "w", encoding="utf-8",
              newline="\n") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    print("VERDICT:", v["mechanism"], "|", v["action"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
