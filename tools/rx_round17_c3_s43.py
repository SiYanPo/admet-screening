# -*- coding: utf-8 -*-
"""Round-17 C3: repair CYP2C9_Substrate rows of S43.

Recomputes the 20 (inter/intra x seed) rows with the SAME protocol as
rx_p1_scaffold.py, but uses the closed form from Supplementary Note 6
c*=(E_ref0-E_new0)/(kappa_new-kappa_ref) instead of polyfit, which returned
None on near-zero-slope seeds. Adds risk_S4, cov_S1, risk_S1 and the two
zero-cost expected costs so every c* is independently recomputable.
"""
import os, sys, csv, json, warnings
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
warnings.filterwarnings("ignore")
import numpy as np
from rdkit.Chem.Scaffolds import MurckoScaffold
from sklearn.isotonic import IsotonicRegression
import run_keystone as RK
GRID = [0.02, 0.05, 0.10, 0.20, 0.35, 0.50, 0.75]

def scaffold_of(m):
    try:
        s = MurckoScaffold.MurckoScaffoldSmiles(mol=m)
        return s if s else "ACYCLE:" + RK.fp_morgan(m).ToBitString()[:32]
    except Exception:
        return "ERR"

def split_inter(mols, y, frac=0.2, seed=7):
    sc = [scaffold_of(m) for m in mols]
    groups = {}
    for i, s in enumerate(sc):
        groups.setdefault(s, []).append(i)
    keys = list(groups)
    rng = np.random.default_rng(seed); keys = list(rng.permutation(keys))
    target = int(round(frac * len(mols))); te = []; tr = []
    for k in keys:
        if len(te) + len(groups[k]) <= target:
            te += groups[k]
        else:
            tr += groups[k]
    trset = set(sc[i] for i in tr); teset = set(sc[i] for i in te)
    overlap = len(trset & teset) / max(1, len(teset))
    return tr, te, overlap

def split_intra(mols, y, frac=0.2, seed=7):
    rng = np.random.default_rng(seed)
    idx = rng.permutation(len(mols)); nte = int(round(frac * len(mols)))
    te = list(idx[:nte]); tr = list(idx[nte:])
    sc = [scaffold_of(m) for m in mols]
    trset = set(sc[i] for i in tr); teset = set(sc[i] for i in te)
    overlap = len(trset & teset) / max(1, len(teset))
    return tr, te, overlap

BASE = "D:/WorkBuddy/\u672c\u5730\u6587\u4ef6/2026-11-22-01-17-12/NC\u6295\u7a3f\u5305_2026-12-12/"
EP = "CYP2C9_Substrate_CarbonMangels"
SEEDS = list(range(10))

def zero_cost_expectation(y, p, d, costs):
    n = len(y)
    fp = int(np.sum(d & (y == 0) & (p == 1)))  # false FAIL
    fn = int(np.sum(d & (y == 1) & (p == 0)))  # false PASS
    return (fn * costs[0] + fp * costs[1]) / n, fp, fn

(mtr, ytr), (mte, yte) = RK.load_endpoint(EP, "out_ext/tdc_cache")
mols = list(mtr) + list(mte)
y = np.concatenate([np.asarray(ytr), np.asarray(yte)])
costs = RK.COSTS[EP]
updates = {}
for mode, fn in [("inter", split_inter), ("intra", split_intra)]:
    tr, te, overlap = fn(mols, y)
    mtr_m = [mols[i] for i in tr]; ytr_m = y[tr]
    mte_m = [mols[i] for i in te]; yte_m = y[te]
    rng = np.random.default_rng(0); idx = rng.permutation(len(mtr_m)); cut = int(0.8 * len(mtr_m))
    mf = [mtr_m[i] for i in idx[:cut]]; yf = ytr_m[idx[:cut]]
    mc = [mtr_m[i] for i in idx[cut:]]; yc = ytr_m[idx[cut:]]
    for seed in SEEDS:
        models, sc = RK.fit_sources(mf, yf, seed, RK.MODEL_FAMILY)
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
        E1, _, _ = zero_cost_expectation(yte_m, p1, d1, costs)
        E3, _, _ = zero_cost_expectation(yte_m, p3, d3, costs)
        E4, _, _ = zero_cost_expectation(yte_m, p4, d4, costs)
        k1, k3, k4 = d1.mean(), d3.mean(), d4.mean()
        c_s1 = (E1 - E4) / (k1 - k4) if abs(k1 - k4) > 1e-12 else None
        c_s3 = (E3 - E4) / (k4 - k3) if abs(k4 - k3) > 1e-12 else None
        updates[(mode, seed)] = dict(
            cov_S1=round(float(k1), 4), cov_S3=round(float(k3), 4), cov_S4=round(float(k4), 4),
            risk_S1=round(float(np.mean(p1[d1] != yte_m[d1])), 4) if d1.sum() else None,
            risk_S3=round(float(np.mean(p3[d3] != yte_m[d3])), 4) if d3.sum() else None,
            risk_S4=round(float(np.mean(p4[d4] != yte_m[d4])), 4) if d4.sum() else None,
            E_S1_zero_cost=round(E1, 4), E_S3_zero_cost=round(E3, 4), E_S4_zero_cost=round(E4, 4),
            c_star_closed=round(c_s1, 4) if c_s1 is not None else None,
            c_star_vs_S3_closed=round(c_s3, 4) if c_s3 is not None else None)
        print(mode, seed, "cov4 %.3f c* %.4f c*S3 %s" % (k4, c_s1, c_s3), flush=True)

# write back into S43
p = BASE + "03_\u8865\u5145\u6750\u6599/SupplementaryTableS43_scaffold_generalisation.csv"
rows = list(csv.DictReader(open(p, encoding="utf-8-sig")))
newcols = list(rows[0].keys())
for k in ["cov_S1", "risk_S1", "risk_S4", "E_S1_zero_cost", "E_S3_zero_cost", "E_S4_zero_cost",
          "c_star_closed", "c_star_vs_S3_closed"]:
    if k not in newcols:
        newcols.append(k)
filled = 0
for r in rows:
    if r["endpoint"] != EP:
        continue
    u = updates[(r["split"], int(r["seed"]))]
    for k, v in u.items():
        r[k] = "" if v is None else str(v)
    if not r["c_star_vs_S3"]:
        r["c_star_vs_S3"] = r["c_star_vs_S3_closed"]
        if r["c_star_vs_S3"]:
            filled += 1
with open(p, "w", encoding="utf-8-sig", newline="\n") as f:
    w = csv.DictWriter(f, fieldnames=newcols); w.writeheader(); w.writerows(rows)
json.dump({f"{k[0]}_{k[1]}": v for k, v in updates.items()},
          open("out_audit/rx_round17_c3_s43.json", "w"), indent=1)
print("S43 updated: %d rows, %d cols; restored %d c_star_vs_S3 blanks" % (len(rows), len(newcols), filled))
