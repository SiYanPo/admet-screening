# -*- coding: utf-8 -*-
"""R3-M2：cost triple 的结构敏感性（改 c_false_FAIL，看 c* 与排序是否变）。"""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import warnings; warnings.filterwarnings("ignore")
import numpy as np
import run_keystone as RK
from sklearn.isotonic import IsotonicRegression

EPS = ["hERG", "DILI", "BBB_Martins"]
GRID = [0.02, 0.05, 0.1, 0.2, 0.35, 0.5]
BASE_FP = {"hERG": 5.0, "DILI": 5.0, "BBB_Martins": 3.0}
CFFS = {"ref": 1.0, "lenient": 3.0, "severe": 0.5}
OUT = "out_audit/r3m2_triple"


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
        ad = RK.knn_ad(mf, mte)
        fp = BASE_FP[ep]
        for key, cff in CFFS.items():
            name = "%s (%s,%s,0.5)" % (key, int(fp), cff)
            thr = RK.pick_threshold(mpc, yc, 0.15, (fp, cff, 0.5))
            st = RK.strategies(pt, ad, thr, calib)
            p1, d1 = st["S1_naive_majority"]
            p4, d4 = st["S4_full_admission"]
            xs, ys = [], []
            for c in GRID:
                u4 = RK.utility(yte, p4, d4, (fp, cff, c))
                u1 = RK.utility(yte, p1, d1, (fp, cff, c))
                xs.append(c); ys.append(u4 - u1)
            b, a = np.polyfit(np.array(xs), np.array(ys), 1)
            cstar = float(-a / b) if abs(b) > 1e-9 else None
            rows.append(dict(endpoint=ep, triple=name, triple_key=key, c_false_PASS=fp,
                             c_false_FAIL=cff, c_star=(round(cstar, 4) if cstar else None)))
            print("%-13s %-22s c*=%s" % (ep, name, ("%.4f" % cstar) if cstar else "none"))
    json.dump(rows, open(os.path.join(OUT, "triple_sensitivity.json"), "w"), indent=1)
    # 排序一致性
    print("\n排序检查：")
    for name in ["ref", "lenient", "severe"]:
        vals = {r["endpoint"]: r["c_star"] for r in rows if r["triple_key"] == name}
        order = sorted(vals, key=lambda k: vals[k] if vals[k] is not None else 9e9)
        print("  %-20s %s" % (name, order))


if __name__ == "__main__":
    main()
