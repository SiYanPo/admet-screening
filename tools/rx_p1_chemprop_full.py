# -*- coding: utf-8 -*-
"""P1 addition (round 13): Chemprop D-MPNN as a standard modern TDC baseline.

Trains an independent chemprop 2.x D-MPNN per endpoint with fixed seeds, predicts
on the official TDC test set, and computes c*(S4 vs Chemprop) and c*(S4 vs S1) at
each endpoint's own cost triple using S4 decisions from the frozen main pipeline.
Explicitly a standard-baseline comparison, NOT a foundation-model claim.
Outputs: out_audit/rx_chemprop/per_endpoint.json (+ per-seed probabilities cache)
and SupplementaryTableS46_chemprop_baseline.csv in the NC package.
"""
import os, sys, json, csv, subprocess, glob, warnings
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
warnings.filterwarnings("ignore")
import numpy as np
from rdkit import Chem
from sklearn.metrics import roc_auc_score
import run_keystone as RK

OUT = "out_audit/rx_chemprop_v5"
BASE = "D:/WorkBuddy/\u672c\u5730\u6587\u4ef6/2026-11-22-01-17-12/NC\u6295\u7a3f\u5305_2026-12-12/"
CHEM = "C:/Users/huawei/.workbuddy/binaries/python/envs/default/Scripts/chemprop"
EPS = ["hERG", "DILI", "BBB_Martins", "Ames", "CYP3A4_Veith", "CYP2D6_Veith",
       "CYP2C9_Veith", "PGP_Broccatelli", "Bioavailability_MA", "HIA_Hou",
       "CYP3A4_Substrate_CarbonMangels", "CYP2D6_Substrate_CarbonMangels",
       "CYP2C9_Substrate_CarbonMangels"]
SEEDS = [0, 1, 2]
EPOCHS = 30
GRID = [0.02, 0.05, 0.10, 0.20, 0.35, 0.50, 0.75]
os.makedirs(OUT + "/data", exist_ok=True)

def util(y, p, d, costs, c):
    cost = np.where(~d, c, 0.0)
    cost = np.where(d & (y == 1) & (p == 0), costs[0], cost)
    cost = np.where(d & (y == 0) & (p == 1), costs[1], cost)
    return -cost.mean()

def cstar(y, p_new, d_new, p_ref, d_ref, costs):
    ys = [util(y, p_new, d_new, costs, c) - util(y, p_ref, d_ref, costs, c) for c in GRID]
    b, a = np.polyfit(np.array(GRID), np.array(ys), 1)
    return (float(-a / b) if abs(b) > 1e-9 else None), float(ys[2])

rows = []
for ep in EPS:
    (mtr, ytr), (mte, yte) = RK.load_endpoint(ep, "out_ext/tdc_cache")
    yte = np.asarray(yte)
    if len(np.unique(yte)) < 2:
        print(ep, "single-class test - skip"); continue
    # write CSVs once
    trcsv = OUT + "/data/%s_train.csv" % ep; tecsv = OUT + "/data/%s_test.csv" % ep
    with open(trcsv, "w", newline="\n") as f:
        w = csv.writer(f); w.writerow(["smiles", "target"])
        for m, y in zip(mtr, ytr):
            sm = Chem.MolToSmiles(m)
            if sm: w.writerow([sm, int(y)])
    test_sm = []
    with open(tecsv, "w", newline="\n") as f:
        w = csv.writer(f); w.writerow(["smiles", "target"])
        for m, y in zip(mte, yte):
            sm = Chem.MolToSmiles(m)
            if sm:
                w.writerow([sm, int(y)]); test_sm.append(sm)
    # frozen main-pipeline S1/S4 decisions (audit seed 0) for c* reference
    rng = np.random.default_rng(0); idx = np.random.permutation(len(mtr)); cut = int(0.8 * len(mtr))
    mf = [mtr[i] for i in idx[:cut]]; yf = ytr[idx[:cut]]
    mc = [mtr[i] for i in idx[cut:]]; yc = ytr[idx[cut:]]
    from sklearn.isotonic import IsotonicRegression
    models, sc = RK.fit_sources(mf, yf, 0, RK.MODEL_FAMILY)
    pc = RK.predict_sources(models, sc, mc); pt = RK.predict_sources(models, sc, mte)
    calib = {}
    for k, v in pc.items():
        iso = IsotonicRegression(out_of_bounds="clip").fit(v, yc)
        calib[k] = (lambda z: (lambda x: z.predict(x)))(iso)
    mean_cal = np.mean(np.vstack([calib[k](pc[k]) for k in pc]), axis=0)
    thr = RK.pick_threshold(mean_cal, yc, 0.15, RK.COSTS[ep])
    ad = RK.knn_ad(mf, mte); st = RK.strategies(pt, ad, thr, calib)
    p1, d1 = st["S1_naive_majority"]; p4, d4 = st["S4_full_admission"]
    p1 = np.asarray(p1); p4 = np.asarray(p4); d1 = np.asarray(d1); d4 = np.asarray(d4)
    costs = RK.COSTS[ep]
    c_s1, _ = cstar(yte, p4, d4, p1, d1, costs)

    aucs, cstars, accs = [], [], []
    for seed in SEEDS:
        odir = OUT + "/run_%s_s%d" % (ep, seed)
        os.makedirs(odir, exist_ok=True)
        cmd = [CHEM, "train", "-i", trcsv, "-s", "smiles", "-t", "classification",
               "--metrics", "roc", "--epochs", str(EPOCHS), "--patience", "100", "--split-sizes", "0.8", "0.2", "0.0", "--pytorch-seed", str(seed),
               "-q", "-o", odir]
        r = subprocess.run(cmd, capture_output=True, text=True)
        cks = sorted(glob.glob(odir + "/model_*/checkpoints/best-*.ckpt"))
        if not cks:
            print(ep, seed, "TRAIN FAILED", r.stderr[-200:]); continue
        predcsv = odir + "/test_pred.csv"
        rp = subprocess.run([CHEM, "predict", "-i", tecsv, "-s", "smiles",
                             "--model-paths", cks[0], "-o", predcsv, "-q"],
                            capture_output=True, text=True)
        if not os.path.exists(predcsv):
            print(ep, seed, "PRED FAILED", rp.stderr[-200:]); continue
        pr = list(csv.DictReader(open(predcsv)))
        pc_prob = np.array([float(x["pred_0"]) for x in pr])
        if len(pc_prob) != len(yte):
            print(ep, seed, "len mismatch", len(pc_prob), len(yte)); continue
        auc = roc_auc_score(yte, pc_prob)
        acc = float((((pc_prob >= 0.5).astype(int)) == yte).mean())
        cp, _ = cstar(yte, p4, d4, pc_prob, np.ones(len(yte), bool), costs)
        aucs.append(auc); accs.append(acc)
        if cp is not None: cstars.append(cp)
        print("%-32s seed%d auc=%.3f acc=%.3f c*(S4-CP)=%s" % (ep, seed, auc, acc, cp))
    rows.append(dict(endpoint=ep, n_test=len(yte), n_train=len(mtr), seeds=SEEDS,
                     auc_mean=round(float(np.mean(aucs)), 4) if aucs else None,
                     auc_sd=round(float(np.std(aucs)), 4) if aucs else None,
                     acc_mean=round(float(np.mean(accs)), 4) if accs else None,
                     c_star_S4_vs_CP=round(float(np.median(cstars)), 4) if cstars else None,
                     c_star_S4_vs_S1=round(c_s1, 4),
                     n_cstar_seeds=len(cstars)))

json.dump(rows, open(OUT + "/per_endpoint.json", "w"), indent=1)
# SI table
p = os.path.join(OUT, "S46_chemprop_baseline.csv")
cols = ["endpoint", "n_test", "n_train", "n_seeds", "chemprop_auc_mean", "chemprop_auc_sd",
        "chemprop_accuracy", "c_star_S4_vs_Chemprop", "c_star_S4_vs_S1", "n_cstar_seeds"]
with open(p, "w", encoding="utf-8-sig", newline="\n") as f:
    w = csv.writer(f); w.writerow(cols)
    for r in rows:
        w.writerow([r["endpoint"], r["n_test"], r["n_train"], len(r["seeds"]),
                    r["auc_mean"], r["auc_sd"], r["acc_mean"],
                    r["c_star_S4_vs_CP"], r["c_star_S4_vs_S1"], r["n_cstar_seeds"]])
print("wrote", p, "rows", len(rows))
