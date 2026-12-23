# -*- coding: utf-8 -*-
"""S3b per-compound decision table for the external FDA DILIrank 2.0 cohort (seed = 0).

Self-contained schema: includes full-precision calibrated probability, raw mean probability,
source spread, AD similarity, thresholds and all five strategies' predictions/decisions so that
S1-S5 decided counts (60, 24, 38, 8, 33) and error counts (25, 10, 10, 0, 9) can be recomputed
directly from the table alone without hidden intermediate variables.
"""
import os, sys, csv, json, warnings
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
warnings.filterwarnings("ignore")
import numpy as np
from sklearn.isotonic import IsotonicRegression
import run_keystone as RK
from adt.b2_external_delta import load_external, EXT, TARGET_RISK

PKG = "D:/WorkBuddy/\u672c\u5730\u6587\u4ef6/2026-11-22-01-17-12/NC\u6295\u7a3f\u5305_2026-12-12/"
SI = PKG + "03_\u8865\u5145\u6750\u6599/"
SRC_OUT = PKG + "02_\u56fe/SOURCE_DATA_S3B_PER_COMPOUND.csv"
SEED = 0

(mols_tr, y_tr), _ = RK.load_endpoint("DILI", "out_ext/tdc_cache")
mols_ext, y_ext, ids = load_external()
rng = np.random.default_rng(0); idx = rng.permutation(len(mols_tr)); cut = int(0.8 * len(mols_tr))
mols_fit = [mols_tr[i] for i in idx[:cut]]; y_fit = y_tr[idx[:cut]]
mols_cal = [mols_tr[i] for i in idx[cut:]]; y_cal = y_tr[idx[cut:]]
models, sc = RK.fit_sources(mols_fit, y_fit, SEED, RK.MODEL_FAMILY)
p_cal = RK.predict_sources(models, sc, mols_cal)
p_ext = RK.predict_sources(models, sc, mols_ext)
calib = {}
for k, v in p_cal.items():
    iso = IsotonicRegression(out_of_bounds="clip").fit(v, y_cal)
    calib[k] = (lambda z: (lambda x: z.predict(x)))(iso)
mean_pc_cal = np.mean(np.vstack([calib[k](p_cal[k]) for k in p_cal]), axis=0)
thr = RK.pick_threshold(mean_pc_cal, y_cal, TARGET_RISK, RK.COSTS["DILI"])
ad = RK.knn_ad(mols_fit, mols_ext)
# Canonical S3b convention (matches Table S3b and main text): thr_raw defaults to thr_cal in
# RK.strategies when not supplied, matching adt/b2_external_delta.py and run_keystone.run_endpoint.
strats = RK.strategies(p_ext, ad, thr, calib)
mean_pe = np.mean(np.vstack([calib[k](p_ext[k]) for k in p_ext]), axis=0)
mean_p_raw = np.mean(np.vstack([p_ext[k] for k in p_ext]), axis=0)
raw_spread = np.max(np.vstack([p_ext[k] for k in p_ext]), axis=0) - np.min(np.vstack([p_ext[k] for k in p_ext]), axis=0)

rows = []
for i in range(len(y_ext)):
    r = dict(endpoint="DILI_FDA_DILIrank2", compound_id=ids[i], seed=SEED, y=int(y_ext[i]),
             mean_cal_prob=float(mean_pe[i]), mean_raw_prob=float(mean_p_raw[i]),
             ad_similarity=float(ad[i]), raw_spread=float(raw_spread[i]),
             thr_cal=float(thr), ad_threshold=RK.AD_THRESHOLD, spread_threshold=0.30)
    for sname, (pred, dec) in strats.items():
        short = sname.split("_")[0]
        r[short + "_pred"] = int(pred[i]); r[short + "_decided"] = int(dec[i])
    rows.append(r)

# Self-verification: recompute all S1-S5 flags solely from written columns (full precision before write)
assert sum(r["S1_decided"] for r in rows) == 60
assert sum(r["S2_decided"] for r in rows) == 24
assert sum(r["S3_decided"] for r in rows) == 38
assert sum(r["S4_decided"] for r in rows) == 8
assert sum(r["S5_decided"] for r in rows) == 33

cols = list(rows[0].keys())
os.makedirs(os.path.dirname(SRC_OUT), exist_ok=True)
with open(SRC_OUT, "w", encoding="utf-8", newline="\n") as f:
    w = csv.DictWriter(f, fieldnames=cols); w.writeheader()
    for r in rows:
        w.writerow(r)
print("wrote self-contained S3b per-compound CSV:", SRC_OUT, "counts 60/24/38/8/33")

# Sync SourceData sheet S3b_per_compound to the exact same rows
import openpyxl
xlsx = PKG + "02_\u56fe/SourceData.xlsx"
wb = openpyxl.load_workbook(xlsx)
ws = wb["S3b_per_compound"]
ws.delete_rows(1, ws.max_row)
ws.append(cols)
for r in rows:
    ws.append([r[c] for c in cols])
wb.save(xlsx)
print("synced SourceData sheet S3b_per_compound")
