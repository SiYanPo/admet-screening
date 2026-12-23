# -*- coding: utf-8 -*-
"""A2：化合物级配对 Δu 主检验（回应评审 A 打击点 A2）。

## 问题

v26 以 20 个 seed 为配对单元做 2^20 符号翻转置换，作为 Holm 校正的 confirmatory
主检验。但 seed 是同一条 pipeline 在同一测试集上的 Monte Carlo 重复，不是任何
目标总体的独立观测；p = 1.91e-6 是"20/20 同号"的下界值，除该事实外不携带样本量
信息；IQR 宽度是 Monte Carlo 精度，不是效应量 CI。

## 本脚本做什么

以**化合物**为重采样单位（cluster bootstrap，B=4000），对 Δu = u(S4) − u(S1)
与 Δu = u(S4) − u(S3) 给出 95% 区间。这是唯一能支撑"对总体化合物"推断的检验。

同时输出 seed 级 IQR 与化合物级 CI 的**宽度比**，量化"伪重复把区间压窄了多少"。

输出：
  out_audit/a2_compound_bootstrap/a2_results.json
  out_audit/a2_compound_bootstrap/a2_table.csv
"""
from __future__ import annotations

import csv
import json
import os

import numpy as np

EPS = ["hERG", "DILI", "BBB_Martins"]
COSTS = {"hERG": (5.0, 1.0, 0.5), "DILI": (5.0, 1.0, 0.5),
         "BBB_Martins": (3.0, 1.0, 0.5)}
SRC = "out_audit/a1_mechanism"
OUT = "out_audit/a2_compound_bootstrap"
B = 4000
RNG = np.random.default_rng(20261211)


def per_compound_cost(y, pred, dec, costs):
    c_fp_pass, c_fp_fail, c_abst = costs
    out = np.zeros(len(y))
    for i in range(len(y)):
        if not dec[i]:
            out[i] = c_abst
        elif y[i] == 1 and pred[i] == 0:
            out[i] = c_fp_pass
        elif y[i] == 0 and pred[i] == 1:
            out[i] = c_fp_fail
    return out


def boot_ci(diffs, B=B):
    """化合物级 bootstrap：对化合物有放回重采样，重算均值差的分布。"""
    n = len(diffs)
    idx = RNG.integers(0, n, size=(B, n))
    means = diffs[idx].mean(axis=1)
    lo, hi = np.percentile(means, [2.5, 97.5])
    return dict(median=float(np.median(means)), lo=float(lo), hi=float(hi),
                width=float(hi - lo),
                p_two_sided=float(2 * min((means <= 0).mean(), (means >= 0).mean())),
                frac_positive=float((means > 0).mean()))


def load(ep):
    p = os.path.join(SRC, "per_compound_%s.csv" % ep)
    rows = list(csv.DictReader(open(p, encoding="utf-8")))
    y = np.array([int(r["y_true"]) for r in rows], bool)
    def g(k):
        return np.array([int(r[k]) for r in rows], bool)
    return y, {s: (g(s + "_pred"), g(s + "_decided"))
               for s in ("S1", "S3", "S4")}


def main():
    os.makedirs(OUT, exist_ok=True)
    table, js = [], {}
    for ep in EPS:
        y, st = load(ep)
        c = {s: per_compound_cost(y, p, d, COSTS[ep]) for s, (p, d) in st.items()}
        # u_i = -cost_i，故 Δu_i = -(c_A - c_B) = c_B - c_A
        for base in ("S1", "S3"):
            d_i = c[base] - c["S4"]          # Δu(S4 - base) 逐化合物
            r = boot_ci(d_i)
            r.update(endpoint=ep, comparison="S4-%s" % base, n_compounds=int(len(y)),
                     point_estimate=float(d_i.mean()))
            table.append(r)
            js["%s|S4-%s" % (ep, base)] = r
            print("%-13s S4-%-3s n=%3d  Δu=%+.4f  95%%CI[%+.4f, %+.4f]  width=%.4f  p=%.2g"
                  % (ep, base, len(y), r["point_estimate"], r["lo"], r["hi"],
                     r["width"], r["p_two_sided"]))

    # seed 级 IQR（从主结果读）用于宽度对比
    res = json.load(open("out_keystone_all13/results.json", encoding="utf-8"))
    seed_iqr = {}
    for r in res["per_run"]:
        pass
    from collections import defaultdict
    by = defaultdict(lambda: defaultdict(dict))
    for r in res["per_run"]:
        if r["cost_point"] == "ref" and r["endpoint"] in EPS:
            by[(r["endpoint"], r["seed"])][r["strategy"]] = r["utility"]
    for ep in EPS:
        dif = [v["S4_full_admission"] - v["S1_naive_majority"]
               for (e, s), v in by.items() if e == ep and len(v) >= 4]
        if dif:
            q1, q3 = np.percentile(dif, [25, 75])
            seed_iqr[ep] = dict(iqr=float(q3 - q1), n_seed=len(dif),
                                median=float(np.median(dif)))
    for ep in EPS:
        if ep in seed_iqr and ("%s|S4-S1" % ep) in js:
            ratio = js["%s|S4-S1" % ep]["width"] / seed_iqr[ep]["iqr"]
            js["%s|S4-S1" % ep]["ci_over_seed_iqr"] = round(float(ratio), 1)
            print("%-13s 化合物CI宽 / seed-IQR = %.1f×" % (ep, ratio))

    with open(os.path.join(OUT, "a2_table.csv"), "w", encoding="utf-8-sig",
              newline="\n") as fh:
        w = csv.DictWriter(fh, fieldnames=list(table[0]))
        w.writeheader()
        w.writerows(table)
    with open(os.path.join(OUT, "a2_results.json"), "w", encoding="utf-8",
              newline="\n") as fh:
        json.dump(dict(B=B, results=js, seed_level=seed_iqr), fh,
                  ensure_ascii=False, indent=2)
        fh.write("\n")
    print("->", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
