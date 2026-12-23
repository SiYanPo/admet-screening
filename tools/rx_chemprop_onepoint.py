# -*- coding: utf-8 -*-
"""One (endpoint, seed) Chemprop point in a standalone process.

Usage: python rx_chemprop_onepoint.py <endpoint> <seed> <outdir>
Trains chemprop with a stabilised split, predicts the official test set,
computes c*(S4 vs Chemprop) against the frozen S4 decisions, writes <outdir>/<ep>_<seed>.json.
"""
import os, sys, json, csv, subprocess, glob, re, warnings
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
warnings.filterwarnings("ignore")
import numpy as np
from rdkit import Chem
from sklearn.metrics import roc_auc_score
from sklearn.isotonic import IsotonicRegression
import run_keystone as RK

ep = sys.argv[1]; seed = int(sys.argv[2]); OUT = sys.argv[3]
CHEM = "C:/Users/huawei/.workbuddy/binaries/python/envs/default/Scripts/chemprop"
EPOCHS = 30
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

def ckpt_epoch(ck):
    m = re.search(r"epoch=(\d+)", os.path.basename(ck)); return int(m.group(1)) if m else -1

(mtr, ytr), (mte, yte) = RK.load_endpoint(ep, "out_ext/tdc_cache")
yte = np.asarray(yte)
trcsv = OUT + "/%s_train.csv" % ep; tecsv = OUT + "/%s_test.csv" % ep
if not os.path.exists(trcsv):
    with open(trcsv, "w", newline="\n") as f:
        w = csv.writer(f); w.writerow(["smiles", "target"])
        for m, y in zip(mtr, ytr):
            sm = Chem.MolToSmiles(m)
            if sm: w.writerow([sm, int(y)])
    with open(tecsv, "w", newline="\n") as f:
        w = csv.writer(f); w.writerow(["smiles", "target"])
        for m, y in zip(mte, yte):
            sm = Chem.MolToSmiles(m)
            if sm: w.writerow([sm, int(y)])
# frozen S1/S4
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
st = RK.strategies(pt, RK.knn_ad(mf, mte), thr, calib)
p1, d1 = st["S1_naive_majority"]; p4, d4 = st["S4_full_admission"]
p1 = np.asarray(p1); p4 = np.asarray(p4); d1 = np.asarray(d1); d4 = np.asarray(d4)
costs = RK.COSTS[ep]
c_s1 = cstar(yte, p4, d4, p1, d1, costs)

# train chemprop (standalone, clean process)
odir = OUT + "/run_%s_s%d" % (ep, seed)
os.makedirs(odir, exist_ok=True)
cmd = [CHEM, "train", "-i", trcsv, "-s", "smiles", "-t", "classification",
       "--metrics", "roc", "--epochs", str(EPOCHS), "--patience", "100",
       "--split-sizes", "0.8", "0.2", "0.0", "--pytorch-seed", str(seed),
       "-q", "-o", odir]
r = subprocess.run(cmd, capture_output=True, text=True)
cks = glob.glob(odir + "/model_0/checkpoints/best-*.ckpt")
if not cks:
    print(ep, seed, "NO CKPT", r.stderr[-200:], flush=True); sys.exit(1)
ck = max(cks, key=ckpt_epoch); e = ckpt_epoch(ck)
predcsv = odir + "/test_pred.csv"
subprocess.run([CHEM, "predict", "-i", tecsv, "-s", "smiles", "--model-paths", ck,
                "-o", predcsv, "-q"], capture_output=True, text=True)
pr = list(csv.DictReader(open(predcsv)))
pp = np.array([float(x["pred_0"]) for x in pr])
auc = roc_auc_score(yte, pp); acc = float((((pp >= 0.5).astype(int)) == yte).mean())
cp = cstar(yte, p4, d4, pp, np.ones(len(yte), bool), costs)
res = dict(endpoint=ep, seed=seed, epoch=e, n_test=len(yte), auc=round(auc, 4),
           acc=round(acc, 4), c_star_S4_vs_CP=(round(cp, 4) if cp is not None else None),
           c_star_S4_vs_S1=round(c_s1, 4))
json.dump(res, open(OUT + "/%s_%d.json" % (ep, seed), "w"))
print(ep, seed, "epoch", e, "auc %.3f" % auc, "c*", res["c_star_S4_vs_CP"], flush=True)
