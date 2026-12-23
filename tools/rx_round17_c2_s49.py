# -*- coding: utf-8 -*-
"""Round-17 C2: enrich S49 with compound-bootstrap CI and FP/FF decomposition.

Reuses the frozen NPASS protocol (sha256 407d2ac6...) and dataset. Seed-0
pipeline is reproduced exactly; the closed form c*=(E_S1-E_S4)/(kappa_S1-kappa_S4)
from Supplementary Note 6 is used for the 2,000-resample compound bootstrap.
"""
import os, sys, csv, json, warnings, hashlib
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
warnings.filterwarnings("ignore")
import numpy as np
from rdkit import Chem
from sklearn.isotonic import IsotonicRegression
import run_keystone as RK

BASE = "D:/WorkBuddy/\u672c\u5730\u6587\u4ef6/2026-11-22-01-17-12/NC\u6295\u7a3f\u5305_2026-12-12/"
NPASS = "assets/external/npass/npass_tox_ld50_rat.csv"
OUT = "out_audit/rx_round17_c2_s49"
COSTS = (5.0, 1.0, 0.5)
os.makedirs(OUT, exist_ok=True)

rows = list(csv.DictReader(open(NPASS, encoding="utf-8-sig")))
mols, ys, seen = [], [], set()
for r in rows:
    sm = (r.get("smiles") or "").strip()
    if not sm or sm.lower() in ("n.a.", "na"):
        continue
    m = Chem.MolFromSmiles(sm)
    if m is None:
        continue
    try:
        ik = Chem.MolToInchiKey(m)
    except Exception:
        ik = None
    if ik is not None and ik in seen:
        continue
    if ik is not None:
        seen.add(ik)
    v = float(r["ld50_median_mg_kg"])
    mols.append(m); ys.append(1 if v < 500 else 0)
ys = np.asarray(ys)
rng = np.random.default_rng(0); idx = rng.permutation(len(mols))
ntr = int(round(0.8 * len(mols))); tr_idx, te_idx = idx[:ntr], idx[ntr:]
cut = int(round(0.8 * len(tr_idx))); fit_idx, cal_idx = tr_idx[:cut], tr_idx[cut:]
mols_fit = [mols[i] for i in fit_idx]; y_fit = ys[fit_idx]
mols_cal = [mols[i] for i in cal_idx]; y_cal = ys[cal_idx]
mols_te = [mols[i] for i in te_idx]; y_te = ys[te_idx]

models, sc = RK.fit_sources(mols_fit, y_fit, 0, RK.MODEL_FAMILY)
pc = RK.predict_sources(models, sc, mols_cal)
pt = RK.predict_sources(models, sc, mols_te)
calib = {}
for k, v in pc.items():
    iso = IsotonicRegression(out_of_bounds="clip").fit(v, y_cal)
    calib[k] = (lambda z: (lambda x: z.predict(x)))(iso)
mean_cal = np.mean(np.vstack([calib[k](pc[k]) for k in pc]), axis=0)
thr = RK.pick_threshold(mean_cal, y_cal, 0.15, COSTS)
ad = RK.knn_ad(mols_fit, mols_te)
st = RK.strategies(pt, ad, thr, calib)
p1 = np.asarray(st["S1_naive_majority"][0]); d1 = np.asarray(st["S1_naive_majority"][1], dtype=bool)
p4 = np.asarray(st["S4_full_admission"][0]); d4 = np.asarray(st["S4_full_admission"][1], dtype=bool)

def decompose(y, p, d):
    fp = int(np.sum(d & (y == 0) & (p == 1)))   # false FAIL (predicted liability, truly safe)
    fn = int(np.sum(d & (y == 1) & (p == 0)))   # false PASS (predicted safe, truly liability)
    return fp, fn

fp1, fn1 = decompose(y_te, p1, d1)
fp4, fn4 = decompose(y_te, p4, d4)
n = len(y_te)
E1 = (fn1 * COSTS[0] + fp1 * COSTS[1]) / n
E4 = (fn4 * COSTS[0] + fp4 * COSTS[1]) / n
k1 = float(d1.mean()); k4 = float(d4.mean())
c_point = (E1 - E4) / (k1 - k4)
print("n_test %d  S1 fp=%d fn=%d E1=%.4f  S4 fp=%d fn=%d E4=%.4f cov4=%.4f c*=%.4f" %
      (n, fp1, fn1, E1, fp4, fn4, E4, k4, c_point), flush=True)

# compound-level bootstrap: resample test indices with replacement, scores/calibrators frozen
B = 2000
rng_b = np.random.default_rng(17)
cs = []
for b in range(B):
    ix = rng_b.integers(0, n, n)
    yb, p1b, d1b = y_te[ix], p1[ix], d1[ix]
    p4b, d4b = p4[ix], d4[ix]
    f1p, f1n = decompose(yb, p1b, d1b)
    f4p, f4n = decompose(yb, p4b, d4b)
    kb1, kb4 = d1b.mean(), d4b.mean()
    if abs(kb1 - kb4) < 1e-12:
        continue
    Eb1 = (f1n * COSTS[0] + f1p * COSTS[1]) / n
    Eb4 = (f4n * COSTS[0] + f4p * COSTS[1]) / n
    cs.append((Eb1 - Eb4) / (kb1 - kb4))
cs = np.asarray(cs)
lo, hi = float(np.percentile(cs, 2.5)), float(np.percentile(cs, 97.5))
print("bootstrap B=%d  c* 95%% CI [%.4f, %.4f]  median %.4f" % (len(cs), lo, hi, float(np.median(cs))), flush=True)

# write enriched S49
p = BASE + "03_\u8865\u5145\u6750\u6599/SupplementaryTableS49_prospective_npass.csv"
rows49 = list(csv.DictReader(open(p, encoding="utf-8-sig")))
r = rows49[0]
r["n_falsePASS_S1"] = str(fn1); r["n_falseFAIL_S1"] = str(fp1)
r["n_falsePASS_S4"] = str(fn4); r["n_falseFAIL_S4"] = str(fp4)
r["E_S1_zero_cost"] = round(E1, 4); r["E_S4_zero_cost"] = round(E4, 4)
r["c_star_ci_lo"] = round(lo, 4); r["c_star_ci_hi"] = round(hi, 4)
r["n_bootstrap"] = str(len(cs))
r["verdict"] = ("failed prospective test: coverage %.4f < pre-registered 0.10 floor; "
                "point estimate reported for completeness only" % k4)
cols = list(rows49[0].keys())
# append new columns in stable order
for k in ["n_falsePASS_S1", "n_falseFAIL_S1", "n_falsePASS_S4", "n_falseFAIL_S4",
          "E_S1_zero_cost", "E_S4_zero_cost", "c_star_ci_lo", "c_star_ci_hi", "n_bootstrap", "verdict"]:
    if k not in cols:
        cols.append(k)
with open(p, "w", encoding="utf-8-sig", newline="\n") as f:
    w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerow(r)
json.dump(dict(fp1=fp1, fn1=fn1, fp4=fp4, fn4=fn4, E1=E1, E4=E4, c_point=c_point,
               ci_lo=lo, ci_hi=hi, n_boot=len(cs)), open(OUT + "/c2_result.json", "w"), indent=1)
print("wrote", p, "cols", len(cols))
