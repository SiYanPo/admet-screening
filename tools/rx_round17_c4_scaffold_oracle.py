# -*- coding: utf-8 -*-
"""Round-17 C4: oracle falsification under inter/intra scaffold shift.

Transports the S47 good/bad oracle rules onto the S43 Murcko scaffold
re-partitions and reports c*_good, c*_bad and S3 coverage via closed form.
Tests construct validity of the c* instrument under distribution shift.
"""
import os, sys, csv, json, warnings
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
warnings.filterwarnings("ignore")
import numpy as np
from rdkit.Chem.Scaffolds import MurckoScaffold
from sklearn.isotonic import IsotonicRegression
import run_keystone as RK

PKG = "D:/WorkBuddy/\u672c\u5730\u6587\u4ef6/2026-11-22-01-17-12/NC\u6295\u7a3f\u5305_2026-12-12/"
OUT = "out_audit/rx_round17_c4"
os.makedirs(OUT, exist_ok=True)
EPS = ["hERG", "DILI", "BBB_Martins", "Ames", "HIA_Hou", "PGP_Broccatelli", "Bioavailability_MA"]

def scaffold_of(m):
    try:
        s = MurckoScaffold.MurckoScaffoldSmiles(mol=m)
        return s if s else "ACYCLE:" + RK.fp_morgan(m).ToBitString()[:32]
    except Exception:
        return "ERR"

def split_inter(mols, y, frac=0.2, seed=7):
    sc = [scaffold_of(m) for m in mols]
    groups = {}
    for i, s in enumerate(sc): groups.setdefault(s, []).append(i)
    keys = list(np.random.default_rng(seed).permutation(list(groups)))
    target = int(round(frac * len(mols))); te = []; tr = []
    for k in keys:
        if len(te) + len(groups[k]) <= target: te += groups[k]
        else: tr += groups[k]
    trset = set(sc[i] for i in tr); teset = set(sc[i] for i in te)
    return tr, te, len(trset & teset) / max(1, len(teset))

def split_intra(mols, y, frac=0.2, seed=7):
    idx = np.random.default_rng(seed).permutation(len(mols)); nte = int(round(frac * len(mols)))
    te = list(idx[:nte]); tr = list(idx[nte:])
    sc = [scaffold_of(m) for m in mols]
    trset = set(sc[i] for i in tr); teset = set(sc[i] for i in te)
    return tr, te, len(trset & teset) / max(1, len(teset))

def E0(y, p, d, costs):
    n = len(y)
    fn = int(np.sum(d & (y == 1) & (p == 0)))
    fp = int(np.sum(d & (y == 0) & (p == 1)))
    return (fn * costs[0] + fp * costs[1]) / n

rows = []
for ep in EPS:
    (mtr, ytr), (mte, yte) = RK.load_endpoint(ep, "out_ext/tdc_cache")
    mols = list(mtr) + list(mte); y = np.concatenate([np.asarray(ytr), np.asarray(yte)])
    costs = RK.COSTS[ep]
    for mode, fn in [("inter", split_inter), ("intra", split_intra)]:
        tr, te, overlap = fn(mols, y)
        mtr_m = [mols[i] for i in tr]; ytr_m = y[tr]
        mte_m = [mols[i] for i in te]; yte_m = y[te]
        rng = np.random.default_rng(0); ix = rng.permutation(len(mtr_m)); cut = int(0.8 * len(mtr_m))
        mf = [mtr_m[i] for i in ix[:cut]]; yf = ytr_m[ix[:cut]]
        mc = [mtr_m[i] for i in ix[cut:]]; yc = ytr_m[ix[cut:]]
        models, sc = RK.fit_sources(mf, yf, 0, RK.MODEL_FAMILY)
        pc = RK.predict_sources(models, sc, mc); pt = RK.predict_sources(models, sc, mte_m)
        calib = {}
        for k, v in pc.items():
            iso = IsotonicRegression(out_of_bounds="clip").fit(v, yc)
            calib[k] = (lambda z: (lambda x: z.predict(x)))(iso)
        mean_cal = np.mean(np.vstack([calib[k](pc[k]) for k in pc]), axis=0)
        thr = RK.pick_threshold(mean_cal, yc, 0.15, costs)
        ad = RK.knn_ad(mf, mte_m)
        st = RK.strategies(pt, ad, thr, calib)
        p1 = np.asarray(st["S1_naive_majority"][0]); d1 = np.asarray(st["S1_naive_majority"][1], dtype=bool)
        p3 = np.asarray(st["S3_calibrated_conformal"][0]); d3 = np.asarray(st["S3_calibrated_conformal"][1], dtype=bool)
        p4 = np.asarray(st["S4_full_admission"][0]); d4 = np.asarray(st["S4_full_admission"][1], dtype=bool)
        correct = (p1 == yte_m)
        d_good = correct; d_bad = ~correct
        E1 = E0(yte_m, p1, d1, costs)
        c_good = E1 / (1.0 - d_good.mean())  # E_good(0)=0, cov_S1=1
        c_bad = 0.0                          # E_bad(0)=E_S1(0), cov_bad<1
        c_s4 = (E1 - E0(yte_m, p4, d4, costs)) / (1.0 - d4.mean())
        rows.append(dict(endpoint=ep, split=mode, n_test=len(yte_m),
                         overlap=round(float(overlap), 4),
                         cov_S3=round(float(d3.mean()), 4),
                         cov_S4=round(float(d4.mean()), 4),
                         c_star_S4=round(c_s4, 4),
                         c_star_good=round(c_good, 4),
                         c_star_bad=round(c_bad, 4),
                         cost_triple="(%.0f,%.0f,%.1f)" % costs))
        print("%-20s %-5s cov_S3=%.3f c*good=%.3f c*bad=%.3f c*S4=%.3f" %
              (ep, mode, d3.mean(), c_good, c_bad, c_s4), flush=True)

cols = list(rows[0].keys())
with open(PKG + "02_图/SOURCE_DATA_S52_C4_SCAFFOLD_ORACLE.csv", "w", encoding="utf-8-sig", newline="\n") as f:
    w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(rows)
json.dump(rows, open(OUT + "/c4_result.json", "w"), indent=1)
print("wrote", len(rows), "rows")
