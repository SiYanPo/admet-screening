# -*- coding: utf-8 -*-
"""RX-9：c* 对 applicability-domain 阈值（Tanimoto 0.25–0.45）的敏感性。"""
import os, sys, json, warnings
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
warnings.filterwarnings("ignore")
import numpy as np
import run_keystone as RK
from sklearn.isotonic import IsotonicRegression

OUT = "out_audit/rx9_ad_sweep"
EPS = ["hERG", "DILI", "BBB_Martins"]
THRS = [0.25, 0.30, 0.35, 0.40, 0.45]
GRID = [0.02, 0.05, 0.1, 0.2, 0.35, 0.5]


def main():
    os.makedirs(OUT, exist_ok=True)
    res = []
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
        costs = RK.COSTS[ep]
        thr = RK.pick_threshold(mpc, yc, 0.15, costs)

        # 预先计算相似度（knn_ad 内部算 sim，这里直接调库函数但显式传 thr）
        ad = RK.knn_ad(mf, mte)
        for t in THRS:
            _old = RK.AD_THRESHOLD
            RK.AD_THRESHOLD = t          # strategies() 读模块全局，必须先设后调
            st = RK.strategies(pt, ad, thr, calib)
            RK.AD_THRESHOLD = _old
            p4, d4 = st["S4_full_admission"]
            p1, d1 = st["S1_naive_majority"]
            cov4 = float(np.asarray(d4).mean())
            xs, ys = [], []
            for c in GRID:
                u4 = RK.utility(yte, p4, d4, (costs[0], costs[1], c))
                u1 = RK.utility(yte, p1, d1, (costs[0], costs[1], c))
                xs.append(c); ys.append(u4 - u1)
            xs = np.array(xs); ys = np.array(ys)
            b, a = np.polyfit(xs, ys, 1)
            cstar = float(-a / b) if abs(b) > 1e-9 else None
            res.append(dict(endpoint=ep, ad_threshold=t, cov_S4=round(cov4, 4),
                            c_star=(round(cstar, 4) if cstar else ""),
                            du_at_zero=round(float(ys[0]), 4)))
            print("%-13s thr=%.2f cov=%.3f c*=%s" % (ep, t, cov4, ("%.4f" % cstar) if cstar else "none"))
    json.dump(res, open(os.path.join(OUT, "ad_sweep.json"), "w"), indent=1)
    print("done ->", OUT)


if __name__ == "__main__":
    main()
