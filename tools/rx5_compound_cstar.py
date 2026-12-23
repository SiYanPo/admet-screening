# -*- coding: utf-8 -*-
"""RX-5 补充：三主端点的 compound 级 c* 与 bootstrap 区间。

c* 是 Δu(c) 的零点。compound 级 Δu(c) = 逐化合物 Δcost 均值的负数。
对化合物做 cluster bootstrap，每次重算全部 c 点 → 拟合 → 得 c* 分布。
"""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import warnings; warnings.filterwarnings("ignore")
import numpy as np
import run_keystone as RK
from sklearn.isotonic import IsotonicRegression

EPS = ["Ames", "BBB_Martins", "Bioavailability_MA",
       "CYP2C9_Substrate_CarbonMangels", "CYP2C9_Veith",
       "CYP2D6_Substrate_CarbonMangels", "CYP2D6_Veith",
       "CYP3A4_Substrate_CarbonMangels", "CYP3A4_Veith",
       "DILI", "HIA_Hou", "PGP_Broccatelli", "hERG"]
GRID = [0.02, 0.05, 0.1, 0.2, 0.35, 0.5, 0.75]
B = 2000
OUT = "out_audit/rx5_compound_cstar"


def main():
    os.makedirs(OUT, exist_ok=True)
    rows = []
    for ep in EPS:
        (mtr, ytr), (mte, yte) = RK.load_endpoint(ep, "out_ext/tdc_cache")
        rng = np.random.default_rng(0)
        idx = rng.permutation(len(mtr)); cut = int(0.8 * len(mtr))
        fi, ci = idx[:cut], idx[cut:]
        mf = [mtr[i] for i in fi]; yf = ytr[fi]
        mc = [mtr[i] for i in ci]; yc = ytr[ci]
        models, sc = RK.fit_sources(mf, yf, 0, RK.MODEL_FAMILY)
        pc = RK.predict_sources(models, sc, mc)
        pt = RK.predict_sources(models, sc, mte)
        calib = {}
        for k, v in pc.items():
            iso = IsotonicRegression(out_of_bounds="clip").fit(v, yc)
            calib[k] = (lambda i: (lambda x: i.predict(x)))(iso)
        mpc = np.mean(np.vstack([calib[k](pc[k]) for k in pc]), axis=0)
        costs = RK.COSTS.get(ep, (5.0, 1.0, 0.5))
        thr = RK.pick_threshold(mpc, yc, 0.15, costs)
        ad = RK.knn_ad(mf, mte)
        st = RK.strategies(pt, ad, thr, calib)
        p1, d1 = st["S1_naive_majority"]
        p4, d4 = st["S4_full_admission"]
        N = len(yte)

        def per_compound(c):
            """返回逐化合物的 cost(S4) - cost(S1)，弃权价=c。"""
            def co(p, d):
                o = np.zeros(N)
                for i in range(N):
                    if not d[i]:
                        o[i] = c
                    elif yte[i] == 1 and p[i] == 0:
                        o[i] = costs[0]
                    elif yte[i] == 0 and p[i] == 1:
                        o[i] = costs[1]
                return o
            return co(p4, d4) - co(p1, d1)

        # 点估计：每个 c 的 compound 均值差
        ys = np.array([-per_compound(c).mean() for c in GRID])
        xs = np.array(GRID)
        b, a = np.polyfit(xs, ys, 1)
        cstar = float(-a / b) if abs(b) > 1e-9 else None

        # bootstrap
        diffs = np.vstack([per_compound(c) for c in GRID])  # c × N
        rngb = np.random.default_rng(20261212)
        boots = []
        for _ in range(B):
            j = rngb.integers(0, N, size=N)
            yb = -diffs[:, j].mean(axis=1)
            bb, aa = np.polyfit(xs, yb, 1)
            if abs(bb) > 1e-9:
                boots.append(-aa / bb)
        boots = np.array(boots)
        lo, hi = np.percentile(boots, [2.5, 97.5])
        rows.append(dict(endpoint=ep, n=N, c_star_compound=round(cstar, 4) if cstar else None,
                         ci_lo=round(float(lo), 4), ci_hi=round(float(hi), 4),
                         width=round(float(hi - lo), 4), n_boot=len(boots)))
        print("%-13s n=%3d c*=%.4f  95%%CI[%.4f, %.4f] w=%.4f"
              % (ep, N, cstar, lo, hi, hi - lo))
    json.dump(rows, open(os.path.join(OUT, "compound_cstar.json"), "w"), indent=1)
    print("->", OUT)


if __name__ == "__main__":
    main()
