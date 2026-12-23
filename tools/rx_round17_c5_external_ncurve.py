# -*- coding: utf-8 -*-
"""Round-17 C5: external-cohort calibration-size curve for the 10% coverage floor.

Extends S50 to the untouched NPASS rat-LD50 external cohort at two toxicity
thresholds (500 and 300 mg/kg). Models are frozen; only the calibration subset
size varies (10/25/50/100/200), 50 draws per size, to answer: how many
calibration compounds are needed to reach the pre-registered 10% coverage floor?
"""
import os, sys, csv, json, warnings
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
warnings.filterwarnings("ignore")
import numpy as np
from rdkit import Chem
from sklearn.isotonic import IsotonicRegression
import run_keystone as RK

PKG = "D:/WorkBuddy/\u672c\u5730\u6587\u4ef6/2026-11-22-01-17-12/NC\u6295\u7a3f\u5305_2026-12-12/"
OUT = "out_audit/rx_round17_c5"
NPASS = "assets/external/npass/npass_tox_ld50_rat.csv"
COSTS = (5.0, 1.0, 0.5)
SIZES = [10, 25, 50, 100, 200]
REPS = 50
os.makedirs(OUT, exist_ok=True)

rows_raw = list(csv.DictReader(open(NPASS, encoding="utf-8-sig")))
mols, vals, seen = [], [], set()
for r in rows_raw:
    sm = (r.get("smiles") or "").strip()
    if not sm or sm.lower() in ("n.a.", "na"): continue
    m = Chem.MolFromSmiles(sm)
    if m is None: continue
    try: ik = Chem.MolToInchiKey(m)
    except Exception: ik = None
    if ik is not None and ik in seen: continue
    if ik is not None: seen.add(ik)
    mols.append(m); vals.append(float(r["ld50_median_mg_kg"]))
vals = np.asarray(vals)
rng = np.random.default_rng(0); idx = rng.permutation(len(mols))
ntr = int(round(0.8 * len(mols))); tr_idx, te_idx = idx[:ntr], idx[ntr:]
cut = int(round(0.8 * len(tr_idx))); fit_idx, cal_idx = tr_idx[:cut], tr_idx[cut:]
mols_fit = [mols[i] for i in fit_idx]; mols_cal = [mols[i] for i in cal_idx]; mols_te = [mols[i] for i in te_idx]
v_fit, v_cal, v_te = vals[fit_idx], vals[cal_idx], vals[te_idx]

rows = []
for th in [500, 300]:
    y_fit = (v_fit < th).astype(int); y_cal = (v_cal < th).astype(int); y_te = (v_te < th).astype(int)
    models, sc = RK.fit_sources(mols_fit, y_fit, 0, RK.MODEL_FAMILY)
    pc = RK.predict_sources(models, sc, mols_cal); pt = RK.predict_sources(models, sc, mols_te)
    ad = RK.knn_ad(mols_fit, mols_te)
    print("threshold", th, "positive rate", round(float(y_te.mean()), 4), flush=True)
    for n in SIZES:
        if n > len(y_cal): continue
        covs = []
        for rep in range(REPS):
            sub = np.random.default_rng(1000 + rep).choice(len(y_cal), n, replace=False)
            calib = {}
            for k, v in pc.items():
                iso = IsotonicRegression(out_of_bounds="clip").fit(np.asarray(v)[sub], y_cal[sub])
                calib[k] = (lambda z: (lambda x: z.predict(x)))(iso)
            mc = np.mean(np.vstack([calib[k](np.asarray(v)[sub]) for k, v in pc.items()]), axis=0)
            thr = RK.pick_threshold(mc, y_cal[sub], 0.15, COSTS)
            st = RK.strategies(pt, ad, thr, calib)
            d4 = np.asarray(st["S4_full_admission"][1], dtype=bool)
            covs.append(float(d4.mean()))
        covs = np.asarray(covs)
        rows.append(dict(endpoint="NPASS_LD50_lt_%d" % th, n_cal=n, n_reps=REPS,
                         median_cov_S4=round(float(np.median(covs)), 4),
                         ci_lo=round(float(np.percentile(covs, 2.5)), 4),
                         ci_hi=round(float(np.percentile(covs, 97.5)), 4),
                         frac_meets_10pct_floor=round(float(np.mean(covs >= 0.10)), 4)))
        print("  n_cal=%3d  cov_S4 median=%.3f [%.3f,%.3f]  >=10%%: %.2f" %
              (n, np.median(covs), np.percentile(covs, 2.5), np.percentile(covs, 97.5),
               np.mean(covs >= 0.10)), flush=True)

cols = list(rows[0].keys())
with open(PKG + "02_图/SOURCE_DATA_S53_C5_EXTERNAL_NCURVE.csv", "w", encoding="utf-8-sig", newline="\n") as f:
    w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(rows)
json.dump(rows, open(OUT + "/c5_result.json", "w"), indent=1)
print("wrote", len(rows), "rows")
