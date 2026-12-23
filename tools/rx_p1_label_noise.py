# -*- coding: utf-8 -*-
"""P1-3: sensitivity of c* and Delta-u(ref) to evaluation-label flips.

3 primary endpoints, audit seed 0 pipeline (same as main). For each noise rate
eps in {0, .01, .05, .10, .20}, 200 independent Bernoulli flip draws per
compound on the test labels; recompute Delta-u at the reference price and c*
(S4 - S1) from the fixed masks (linearity exact).
Outputs:
  out_audit/rx_p1_label_noise/summary.json, per_endpoint.json
  NC package: SupplementaryTableS44_label_noise_sensitivity.csv
"""
import os, sys, json, csv, warnings
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
warnings.filterwarnings("ignore")
import numpy as np
import run_keystone as RK
from sklearn.isotonic import IsotonicRegression

EPS = ["hERG", "DILI", "BBB_Martins", "Ames", "CYP3A4_Veith", "CYP2D6_Veith",
       "CYP2C9_Veith", "PGP_Broccatelli", "Bioavailability_MA", "HIA_Hou",
       "CYP3A4_Substrate_CarbonMangels", "CYP2D6_Substrate_CarbonMangels",
       "CYP2C9_Substrate_CarbonMangels"]
GRID = np.array([0.02, 0.05, 0.10, 0.20, 0.35, 0.50, 0.75])
RATES = [0.0, 0.01, 0.05, 0.10, 0.20]
REPS = 200
OUT = "out_audit/rx_p1_label_noise_v13"
os.makedirs(OUT, exist_ok=True)
BASE = "D:/WorkBuddy/\u672c\u5730\u6587\u4ef6/2026-11-22-01-17-12/NC\u6295\u7a3f\u5305_2026-12-12/"


def costs_vec(y, p, d, costs, c):
    cost = np.where(~d, c, 0.0)
    cost = np.where(d & (y == 1) & (p == 0), costs[0], cost)
    cost = np.where(d & (y == 0) & (p == 1), costs[1], cost)
    return cost


rows = []
per = {}
for ep in EPS:
    (mtr, ytr), (mte, yte) = RK.load_endpoint(ep, "out_ext/tdc_cache")
    y = np.asarray(yte).astype(int); n = len(y)
    rng = np.random.default_rng(0); idx = rng.permutation(len(mtr)); cut = int(0.8 * len(mtr))
    mf = [mtr[i] for i in idx[:cut]]; yf = ytr[idx[:cut]]
    mc = [mtr[i] for i in idx[cut:]]; yc = ytr[idx[cut:]]
    models, sc = RK.fit_sources(mf, yf, 0, RK.MODEL_FAMILY)
    pc = RK.predict_sources(models, sc, mc); pt = RK.predict_sources(models, sc, mte)
    calib = {}
    for k, v in pc.items():
        iso = IsotonicRegression(out_of_bounds="clip").fit(v, yc)
        calib[k] = (lambda iso_: (lambda x: iso_.predict(x)))(iso)
    mean_cal = np.mean(np.vstack([calib[k](pc[k]) for k in pc]), axis=0)
    thr = RK.pick_threshold(mean_cal, yc, 0.15, RK.COSTS[ep])
    ad = RK.knn_ad(mf, mte)
    st = RK.strategies(pt, ad, thr, calib)
    p1, d1 = st["S1_naive_majority"]; p4, d4 = st["S4_full_admission"]
    p1 = np.asarray(p1); p4 = np.asarray(p4); d1 = np.asarray(d1); d4 = np.asarray(d4)
    costs = RK.COSTS[ep]
    ref = 0.5
    du_ref0 = float(RK.utility(y, p4, d4, costs) - RK.utility(y, p1, d1, costs)) if False else None

    def du_ref(yy):
        return float(-np.mean(costs_vec(yy, p4, d4, costs, ref)) + np.mean(costs_vec(yy, p1, d1, costs, ref)))

    def cstar(yy):
        ys = []
        for c in GRID:
            ys.append(-np.mean(costs_vec(yy, p4, d4, costs, c)) + np.mean(costs_vec(yy, p1, d1, costs, c)))
        b, a = np.polyfit(GRID, np.array(ys), 1)
        return float(-a / b) if abs(b) > 1e-9 else np.nan

    base_du = du_ref(y); base_c = cstar(y)
    per_ep = []
    print(ep, "baseline du_ref %.4f c* %.4f" % (base_du, base_c))
    for eps in RATES:
        rb = np.random.default_rng(20261221 + int(eps * 1000) + hash(ep) % 1000)
        reps = 1 if eps == 0 else REPS
        dus, cs = [], []
        for _ in range(reps):
            if eps == 0:
                yy = y
            else:
                flips = rb.random(n) < eps
                yy = np.where(flips, 1 - y, y)
            dus.append(du_ref(yy)); cs.append(cstar(yy))
        dus = np.array(dus); cs = np.array(cs)
        same = int((np.sign(dus) == np.sign(base_du)).sum())
        row = dict(endpoint=ep, flip_rate=eps, n_reps=reps,
                   du_ref_median=round(float(np.median(dus)), 4),
                   du_ref_p2_5=round(float(np.percentile(dus, 2.5)), 4),
                   du_ref_p97_5=round(float(np.percentile(dus, 97.5)), 4),
                   frac_du_ref_same_sign=round(same / len(dus), 3),
                   c_star_median=round(float(np.median(cs)), 4),
                   c_star_p2_5=round(float(np.percentile(cs, 2.5)), 4),
                   c_star_p97_5=round(float(np.percentile(cs, 97.5)), 4),
                   frac_c_star_positive=round(float((cs > 0).mean()), 3))
        rows.append(row); per_ep.append(row)
        print(" ", row)
    per[ep] = dict(baseline_du_ref=round(base_du, 4), baseline_c_star=round(base_c, 4), rows=per_ep)

json.dump(per, open(os.path.join(OUT, "summary.json"), "w"), indent=1)
cols = ["endpoint", "flip_rate", "n_reps", "du_ref_median", "du_ref_p2_5", "du_ref_p97_5", "frac_du_ref_same_sign",
        "c_star_median", "c_star_p2_5", "c_star_p97_5", "frac_c_star_positive"]
p = os.path.join(OUT, "S44_label_noise_sensitivity.csv")
with open(p, "w", encoding="utf-8-sig", newline="\n") as f:
    w = csv.writer(f); w.writerow(cols)
    for r in rows:
        w.writerow([r[c] for c in cols])
print("saved", p)
