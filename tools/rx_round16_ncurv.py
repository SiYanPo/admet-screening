# -*- coding: utf-8 -*-
"""Round-16 calibration-sample-size learning curve for c*.

For each primary endpoint (audit seed 0), refit isotonic calibrators on a
subsample of n calibration compounds (n = 10, 25, 50, 100 and the full
calibration fold), re-derive threshold and S4/S1 strategies, and recompute
c*(S4 - S1) on the fixed test set. 50 draws per n. Reports median and
2.5-97.5 percentile across draws -> how many calibration compounds are needed
before the price is stable.
"""
import os, sys, json, csv, warnings
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
warnings.filterwarnings("ignore")
import numpy as np
from sklearn.isotonic import IsotonicRegression
import run_keystone as RK

OUT = "out_audit/rx_round16_ncurv"
BASE = "D:/WorkBuddy/\u672c\u5730\u6587\u4ef6/2026-11-22-01-17-12/NC\u6295\u7a3f\u5305_2026-12-12/"
EPS = ["hERG", "DILI", "BBB_Martins"]
SIZES = [10, 25, 50, 100]
REPS = 50
GRID = [0.02, 0.05, 0.10, 0.20, 0.35, 0.50, 0.75]
os.makedirs(OUT, exist_ok=True)

def util(y, p, d, costs, c):
    cost = np.where(~d, c, 0.0)
    cost = np.where(d & (y == 1) & (p == 0), costs[0], cost)
    cost = np.where(d & (y == 0) & (p == 1), costs[1], cost)
    return -cost.mean()

def cstar(y, p_new, d_new, p_ref, d_ref, costs):
    ys = [util(y, p_new, d_new, costs, c) - util(y, p_ref, d_ref, costs, c) for c in GRID]
    b, a = np.polyfit(np.array(GRID), np.array(ys), 1)
    return (float(-a / b) if abs(b) > 1e-9 else None)

rows = []
for ep in EPS:
    (mtr, ytr), (mte, yte) = RK.load_endpoint(ep, "out_ext/tdc_cache")
    yte = np.asarray(yte)
    rng = np.random.default_rng(0); idx = rng.permutation(len(mtr)); cut = int(0.8 * len(mtr))
    mf = [mtr[i] for i in idx[:cut]]; yf = ytr[idx[:cut]]
    mc = [mtr[i] for i in idx[cut:]]; yc = np.asarray(ytr[idx[cut:]])
    models, sc = RK.fit_sources(mf, yf, 0, RK.MODEL_FAMILY)
    pc = RK.predict_sources(models, sc, mc); pt = RK.predict_sources(models, sc, mte)
    ad = RK.knn_ad(mf, mte)
    n_cal = len(mc)
    costs = RK.COSTS[ep]

    def fit_and_eval(sub_idx):
        calib = {}
        for k in pc:
            iso = IsotonicRegression(out_of_bounds="clip").fit(pc[k][sub_idx], yc[sub_idx])
            calib[k] = (lambda z: (lambda x: z.predict(x)))(iso)
        mean_cal = np.mean(np.vstack([calib[k](pc[k][sub_idx]) for k in pc]), axis=0)
        thr = RK.pick_threshold(mean_cal, yc[sub_idx], 0.15, costs)
        st = RK.strategies(pt, ad, thr, calib)
        p1, d1 = st["S1_naive_majority"]; p4, d4 = st["S4_full_admission"]
        return cstar(yte, np.asarray(p4), np.asarray(d4), np.asarray(p1), np.asarray(d1), costs)

    all_idx = np.arange(n_cal)
    full_c = fit_and_eval(all_idx)
    print("%s full c*=%.4f (n_cal=%d)" % (ep, full_c, n_cal), flush=True)
    rows.append(dict(endpoint=ep, n_cal="full", n=n_cal, median_c=round(full_c, 4),
                     ci_lo=round(full_c, 4), ci_hi=round(full_c, 4),
                     width=0.0, frac_same_sign=1.0, n_reps=1, is_full=1))
    for n in SIZES:
        if n >= n_cal:
            continue
        rng2 = np.random.default_rng(20261222 + n)
        cs = []
        for _ in range(REPS):
            sub = rng2.choice(n_cal, size=n, replace=False)
            try:
                c = fit_and_eval(sub)
            except Exception:
                c = None
            if c is not None:
                cs.append(c)
        cs = np.array(cs)
        if len(cs) == 0:
            print(ep, n, "all failed"); continue
        med = float(np.median(cs))
        lo = float(np.percentile(cs, 2.5)); hi = float(np.percentile(cs, 97.5))
        same = float(np.mean(np.sign(cs) == np.sign(full_c)))
        rows.append(dict(endpoint=ep, n_cal="sub", n=n, median_c=round(med, 4),
                         ci_lo=round(lo, 4), ci_hi=round(hi, 4),
                         width=round(hi - lo, 4), frac_same_sign=round(same, 3),
                         n_reps=len(cs), is_full=0))
        print("%-12s n=%3d median=%.3f CI[%.3f, %.3f] width=%.3f same-sign=%.2f (n_reps=%d)" % (
            ep, n, med, lo, hi, hi - lo, same, len(cs)), flush=True)

json.dump(rows, open(OUT + "/ncurv.json", "w"), indent=1)
p = BASE + "03_\u8865\u5145\u6750\u6599/SupplementaryTableS50_calibration_size_curve.csv"
cols = ["endpoint", "n_cal", "n", "median_c", "ci_lo", "ci_hi", "width", "frac_same_sign", "n_reps"]
with open(p, "w", encoding="utf-8-sig", newline="\n") as f:
    w = csv.writer(f); w.writerow(cols)
    for r in rows:
        w.writerow([r[c] for c in cols])
print("wrote", p)
