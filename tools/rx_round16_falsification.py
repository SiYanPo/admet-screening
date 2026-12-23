# -*- coding: utf-8 -*-
"""Round-16 falsification test of the c* instrument.

Constructs two synthetic oracle selection rules with KNOWN answers and runs the
same c*(S4 vs S1) style estimator:
  - good rule: decides exactly on compounds the naive majority classifies correctly
               (lowest error side, coverage not collapsed)  -> expect c* >> 0
  - bad rule : decides exactly on compounds the naive majority gets wrong
               (highest error side)                          -> expect c* <= 0
Reports c*(rule vs S1) alongside c*(S4 vs S1) for each of 13 endpoints at audit seed 0.
Outputs out_audit/rx_round16_falsification.json and SI Table S47.
"""
import os, sys, json, csv, warnings
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
warnings.filterwarnings("ignore")
import numpy as np
from sklearn.isotonic import IsotonicRegression
import run_keystone as RK

OUT = "out_audit/rx_round16_falsification"
BASE = "D:/WorkBuddy/\u672c\u5730\u6587\u4ef6/2026-11-22-01-17-12/NC\u6295\u7a3f\u5305_2026-12-12/"
EPS = ["hERG", "DILI", "BBB_Martins", "Ames", "CYP3A4_Veith", "CYP2D6_Veith", "CYP2C9_Veith",
       "PGP_Broccatelli", "Bioavailability_MA", "HIA_Hou", "CYP3A4_Substrate_CarbonMangels",
       "CYP2D6_Substrate_CarbonMangels", "CYP2C9_Substrate_CarbonMangels"]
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
    mc = [mtr[i] for i in idx[cut:]]; yc = ytr[idx[cut:]]
    models, sc = RK.fit_sources(mf, yf, 0, RK.MODEL_FAMILY)
    pc = RK.predict_sources(models, sc, mc); pt = RK.predict_sources(models, sc, mte)
    calib = {}
    for k, v in pc.items():
        iso = IsotonicRegression(out_of_bounds="clip").fit(v, yc)
        calib[k] = (lambda z: (lambda x: z.predict(x)))(iso)
    mean_cal = np.mean(np.vstack([calib[k](pc[k]) for k in pc]), axis=0)
    thr = RK.pick_threshold(mean_cal, yc, 0.15, RK.COSTS[ep])
    ad = RK.knn_ad(mf, mte)
    st = RK.strategies(pt, ad, thr, calib)
    p1, d1 = st["S1_naive_majority"]; p3, d3 = st["S3_calibrated_conformal"]; p4, d4 = st["S4_full_admission"]
    p1 = np.asarray(p1); p3 = np.asarray(p3); p4 = np.asarray(p4)
    d1 = np.asarray(d1); d3 = np.asarray(d3); d4 = np.asarray(d4)
    costs = RK.COSTS[ep]

    # ---- synthetic oracle rules ----
    correct = (p1 == yte)
    d_good = correct
    d_bad = ~correct
    c_s4 = cstar(yte, p4, d4, p1, d1, costs)
    c_good = cstar(yte, p1, d_good, p1, d1, costs)
    c_bad = cstar(yte, p1, d_bad, p1, d1, costs)
    # also non-oracle sanity: decide on the top-confidence half of mean_cal
    mp = np.asarray(pt)  # placeholder not used
    # expected order
    rows.append(dict(endpoint=ep, n_test=int(len(yte)),
                     cov_S1=1.0, err_S1=round(float(np.mean(p1 != yte)), 4),
                     cov_S4=round(float(d4.mean()), 4),
                     err_S4=round(float(np.mean(p4[d4] != yte[d4])), 4) if d4.sum() else None,
                     c_star_S4=round(c_s4, 4) if c_s4 is not None else None,
                     cov_good=round(float(d_good.mean()), 4), err_good=0.0,
                     c_star_good=round(c_good, 4) if c_good is not None else None,
                     cov_bad=round(float(d_bad.mean()), 4),
                     err_bad=round(float(np.mean(p1[d_bad] != yte[d_bad])), 4) if d_bad.sum() else None,
                     c_star_bad=round(c_bad, 4) if c_bad is not None else None))
    print("%-32s c*S4=%+.3f  c*good=%+.3f (cov %.2f)  c*bad=%+.3f (cov %.2f)" % (
        ep, c_s4, c_good, d_good.mean(), c_bad, d_bad.mean()), flush=True)

json.dump(rows, open(OUT + "/falsification.json", "w"), indent=1)

# ----- checks -----
good_pos = sum(1 for r in rows if r["c_star_good"] is not None and r["c_star_good"] > 0)
bad_nonpos = sum(1 for r in rows if r["c_star_bad"] is not None and r["c_star_bad"] <= 0)
ordering = sum(1 for r in rows if r["c_star_good"] is not None and r["c_star_bad"] is not None
               and r["c_star_good"] > r["c_star_bad"])
print("good>0:", good_pos, "/", len(rows), " bad<=0:", bad_nonpos, "/", len(rows),
      " good>bad:", ordering, "/", len(rows))

# SI table S47
p = BASE + "03_\u8865\u5145\u6750\u6599/SupplementaryTableS47_falsification_test.csv"
cols = ["endpoint", "n_test", "cov_S1", "err_S1", "cov_S4", "err_S4", "c_star_S4",
        "cov_good", "err_good", "c_star_good", "cov_bad", "err_bad", "c_star_bad"]
with open(p, "w", encoding="utf-8-sig", newline="\n") as f:
    w = csv.writer(f); w.writerow(cols)
    for r in rows:
        w.writerow([r[c] for c in cols])
print("wrote", p)
