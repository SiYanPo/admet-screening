# -*- coding: utf-8 -*-
"""P1-2: inter- vs intra-scaffold generalisation of c* (3 primary endpoints).

inter-scaffold: Murcko-scaffold-disjoint re-split of the pooled endpoint data
                (groups assigned to a ~20% test set; no scaffold in both sides).
intra-scaffold: random 20% test split of the same pooled data (scaffolds may
                overlap between train and test).
Pipeline identical to the main analysis (S1-S4, costs, 7-point abstention grid),
10 seeds per split. Outputs:
  out_audit/rx_p1_scaffold/per_seed.json, summary.json
  NC package: SupplementaryTableS43_scaffold_generalisation.csv (per-seed)
"""
import os, sys, json, warnings
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
warnings.filterwarnings("ignore")
import numpy as np
import run_keystone as RK
from rdkit.Chem.Scaffolds import MurckoScaffold
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import roc_auc_score

EPS = ["hERG", "DILI", "BBB_Martins", "Ames", "CYP3A4_Veith", "CYP2D6_Veith",
       "CYP2C9_Veith", "PGP_Broccatelli", "Bioavailability_MA", "HIA_Hou",
       "CYP3A4_Substrate_CarbonMangels", "CYP2D6_Substrate_CarbonMangels",
       "CYP2C9_Substrate_CarbonMangels"]
SEEDS = list(range(10))
GRID = [0.02, 0.05, 0.10, 0.20, 0.35, 0.50, 0.75]
OUT = "out_audit/rx_p1_scaffold_v13"
os.makedirs(OUT, exist_ok=True)
BASE = "D:/WorkBuddy/\u672c\u5730\u6587\u4ef6/2026-11-22-01-17-12/NC\u6295\u7a3f\u5305_2026-12-12/"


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


def utility_vec(y, p, d, costs, c):
    cost = np.where(~d, c, 0.0)
    cost = np.where(d & (y == 1) & (p == 0), costs[0], cost)
    cost = np.where(d & (y == 0) & (p == 1), costs[1], cost)
    return -cost.mean()


def cstar(y, p_new, d_new, p_ref, d_ref, costs):
    ys = []
    for c in GRID:
        ys.append(utility_vec(y, p_new, d_new, costs, c) - utility_vec(y, p_ref, d_ref, costs, c))
    b, a = np.polyfit(np.array(GRID), np.array(ys), 1)
    return (float(-a / b) if abs(b) > 1e-9 else None), float(ys[2])


rows = []
for ep in EPS:
    (mtr, ytr), (mte, yte) = RK.load_endpoint(ep, "out_ext/tdc_cache")
    mols = list(mtr) + list(mte)
    y = np.concatenate([np.asarray(ytr), np.asarray(yte)])
    costs = RK.COSTS[ep]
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
                calib[k] = (lambda iso_: (lambda x: iso_.predict(x)))(iso)
            mean_cal = np.mean(np.vstack([calib[k](pc[k]) for k in pc]), axis=0)
            thr = RK.pick_threshold(mean_cal, yc, 0.15, costs)
            ad = RK.knn_ad(mf, mte_m)
            st = RK.strategies(pt, ad, thr, calib)
            p1, d1 = st["S1_naive_majority"]; p3, d3 = st["S3_calibrated_conformal"]; p4, d4 = st["S4_full_admission"]
            p1 = np.asarray(p1); p3 = np.asarray(p3); p4 = np.asarray(p4); d3 = np.asarray(d3); d4 = np.asarray(d4)
            c1, du1 = cstar(yte_m, p4, d4, p1, d1, costs)
            c3, du3_010 = cstar(yte_m, p4, d4, p3, d3, costs)
            risk3 = round(float((p3[d3] != yte_m[d3]).mean()), 4) if d3.sum() else None
            rows.append(dict(endpoint=ep, split=mode, seed=seed,
                             n_train=int(len(tr)), n_test=int(len(te)),
                             scaffold_overlap_frac=round(overlap, 4),
                             cov_S3=round(float(d3.mean()), 4),
                             cov_S4=round(float(d4.mean()), 4),
                             risk_S3=risk3,
                             c_star=(round(c1, 4) if c1 is not None else None),
                             c_star_vs_S3=(round(c3, 4) if c3 is not None else None),
                             du_at_010=round(du1, 4),
                             du_vs_S3_at_010=round(du3_010, 4)))
            print(ep, mode, seed, "overlap", round(overlap, 3), "cov", round(float(d4.mean()), 3),
                  "c*", rows[-1]["c_star"], "c*S3", rows[-1]["c_star_vs_S3"])

json.dump(rows, open(os.path.join(OUT, "per_seed.json"), "w"), indent=1)
summary = []
for ep in EPS:
    for mode in ["inter", "intra"]:
        rr = [r for r in rows if r["endpoint"] == ep and r["split"] == mode]
        cs = [r["c_star"] for r in rr if r["c_star"] is not None]
        summary.append(dict(endpoint=ep, split=mode, n_train=rr[0]["n_train"], n_test=rr[0]["n_test"],
                            scaffold_overlap_frac=rr[0]["scaffold_overlap_frac"],
                            median_c_star=round(float(np.median(cs)), 4),
                            p25_c_star=round(float(np.percentile(cs, 25)), 4),
                            p75_c_star=round(float(np.percentile(cs, 75)), 4),
                            median_cov_S4=round(float(np.median([r["cov_S4"] for r in rr])), 4),
                            median_c_star_vs_S3=round(float(np.median([r["c_star_vs_S3"] for r in rr if r["c_star_vs_S3"] is not None])), 4)))
json.dump(summary, open(os.path.join(OUT, "summary.json"), "w"), indent=1)

# write per-seed SI table
import csv
p = os.path.join(OUT, "S43_scaffold_generalisation.csv")
cols = ["endpoint", "split", "seed", "n_train", "n_test", "scaffold_overlap_frac", "cov_S3", "cov_S4", "risk_S3", "c_star", "c_star_vs_S3", "du_at_010", "du_vs_S3_at_010"]
with open(p, "w", encoding="utf-8-sig", newline="\n") as f:
    w = csv.writer(f); w.writerow(cols)
    for r in rows:
        w.writerow([r[c] for c in cols])
print("summary:")
for s in summary:
    print(s)
print("saved", p)
