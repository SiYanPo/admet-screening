# -*- coding: utf-8 -*-
"""Round-22 P2: add S3 columns to S49 so c_star_S4_vs_S3 can be recomputed independently."""
import os, sys, csv, warnings
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
warnings.filterwarnings("ignore")
import numpy as np
from rdkit import Chem
from sklearn.isotonic import IsotonicRegression
import run_keystone as RK

PKG = "D:/WorkBuddy/\u672c\u5730\u6587\u4ef6/2026-11-22-01-17-12/NC\u6295\u7a3f\u5305_2026-12-12/"
NPASS = "assets/external/npass/npass_tox_ld50_rat.csv"
COSTS = (5.0, 1.0, 0.5)

rows_raw = list(csv.DictReader(open(NPASS, encoding="utf-8-sig")))
mols, ys, seen = [], [], set()
for r in rows_raw:
    sm = (r.get("smiles") or "").strip()
    if not sm or sm.lower() in ("n.a.", "na"): continue
    m = Chem.MolFromSmiles(sm)
    if m is None: continue
    try: ik = Chem.MolToInchiKey(m)
    except Exception: ik = None
    if ik is not None and ik in seen: continue
    if ik is not None: seen.add(ik)
    mols.append(m); ys.append(1 if float(r["ld50_median_mg_kg"]) < 500 else 0)
ys = np.asarray(ys)
rng = np.random.default_rng(0); idx = rng.permutation(len(mols))
ntr = int(round(0.8 * len(mols))); tr_idx, te_idx = idx[:ntr], idx[ntr:]
cut = int(round(0.8 * len(tr_idx))); fit_idx, cal_idx = tr_idx[:cut], tr_idx[cut:]
mols_fit = [mols[i] for i in fit_idx]; y_fit = ys[fit_idx]
mols_cal = [mols[i] for i in cal_idx]; y_cal = ys[cal_idx]
mols_te = [mols[i] for i in te_idx]; y_te = ys[te_idx]

models, sc = RK.fit_sources(mols_fit, y_fit, 0, RK.MODEL_FAMILY)
pc = RK.predict_sources(models, sc, mols_cal); pt = RK.predict_sources(models, sc, mols_te)
calib = {}
for k, v in pc.items():
    iso = IsotonicRegression(out_of_bounds="clip").fit(v, y_cal)
    calib[k] = (lambda z: (lambda x: z.predict(x)))(iso)
mean_cal = np.mean(np.vstack([calib[k](pc[k]) for k in pc]), axis=0)
thr = RK.pick_threshold(mean_cal, y_cal, 0.15, COSTS)
ad = RK.knn_ad(mols_fit, mols_te)
st = RK.strategies(pt, ad, thr, calib)
p3 = np.asarray(st["S3_calibrated_conformal"][0]); d3 = np.asarray(st["S3_calibrated_conformal"][1], dtype=bool)
p4 = np.asarray(st["S4_full_admission"][0]); d4 = np.asarray(st["S4_full_admission"][1], dtype=bool)

def decomp(y, p, d):
    fp = int(np.sum(d & (y == 0) & (p == 1))); fn = int(np.sum(d & (y == 1) & (p == 0)))
    n = len(y)
    return fp, fn, (fn * COSTS[0] + fp * COSTS[1]) / n

fp3, fn3, E3 = decomp(y_te, p3, d3)
fp4, fn4, E4 = decomp(y_te, p4, d4)
k3, k4 = float(d3.mean()), float(d4.mean())
c3 = (E3 - E4) / (k3 - k4) if abs(k3 - k4) > 1e-12 else None
print("S3: cov %.4f fp %d fn %d E %.4f | S4 cov %.4f E %.4f | closed c*(S4-S3)=%s" % (k3, fp3, fn3, E3, k4, E4, c3))

p = PKG + "03_\u8865\u5145\u6750\u6599/SupplementaryTableS49_prospective_npass.csv"
rr = list(csv.DictReader(open(p, encoding="utf-8-sig")))
r = rr[0]
r["cov_S3"] = round(k3, 4)
r["n_falsePASS_S3"] = str(fn3); r["n_falseFAIL_S3"] = str(fp3)
r["E_S3_zero_cost"] = round(E3, 4)
r["c_star_S4_vs_S3_closed"] = round(c3, 4) if c3 is not None else ""
cols = list(rr[0].keys())
for k in ["cov_S3", "n_falsePASS_S3", "n_falseFAIL_S3", "E_S3_zero_cost", "c_star_S4_vs_S3_closed"]:
    if k not in cols: cols.append(k)
with open(p, "w", encoding="utf-8-sig", newline="\n") as f:
    w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerow(r)
print("S49 updated; c_star_S4_vs_S3 from file:", r["c_star_S4_vs_S3"], "closed:", r["c_star_S4_vs_S3_closed"])
