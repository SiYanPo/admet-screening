# -*- coding: utf-8 -*-
"""Round-21 N6': per-compound decision table for the external FDA DILIrank cohort.

Reuses the exact b2_external_delta pipeline at audit seed 0; writes a 60-row
per-compound table with all five strategies' predictions/decisions, plus an
endpoint column on the S3b aggregate summary.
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

(mols_tr, y_tr), _ = RK.load_endpoint("DILI", "out_ext/tdc_cache")
mols_ext, y_ext, ids = load_external()
rng = np.random.default_rng(0); idx = rng.permutation(len(mols_tr)); cut = int(0.8 * len(mols_tr))
mols_fit = [mols_tr[i] for i in idx[:cut]]; y_fit = y_tr[idx[:cut]]
mols_cal = [mols_tr[i] for i in idx[cut:]]; y_cal = y_tr[idx[cut:]]
models, sc = RK.fit_sources(mols_fit, y_fit, 0, RK.MODEL_FAMILY)
p_cal = RK.predict_sources(models, sc, mols_cal)
p_ext = RK.predict_sources(models, sc, mols_ext)
calib = {}
for k, v in p_cal.items():
    iso = IsotonicRegression(out_of_bounds="clip").fit(v, y_cal)
    calib[k] = (lambda z: (lambda x: z.predict(x)))(iso)
mean_pc = np.mean(np.vstack([calib[k](p_cal[k]) for k in p_cal]), axis=0)
thr = RK.pick_threshold(mean_pc, y_cal, TARGET_RISK, RK.COSTS["DILI"])
ad = RK.knn_ad(mols_fit, mols_ext)
strats = RK.strategies(p_ext, ad, thr, calib)
mean_pe = np.mean(np.vstack([calib[k](p_ext[k]) for k in p_ext]), axis=0)

rows = []
for i in range(len(y_ext)):
    r = dict(endpoint="DILI_FDA_DILIrank2", compound_id=ids[i], y=int(y_ext[i]),
             mean_cal_prob=round(float(mean_pe[i]), 4), ad_similarity=round(float(ad[i]), 4))
    for sname, (pred, dec) in strats.items():
        short = sname.split("_")[0]
        r[short + "_pred"] = int(pred[i]); r[short + "_decided"] = int(dec[i])
    rows.append(r)

cols = list(rows[0].keys())
out = SI + "SupplementaryTableS3b_external_per_compound.csv"
with open(out, "w", encoding="utf-8-sig", newline="\n") as f:
    w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(rows)
print("per-compound S3b:", len(rows), "rows,", len(cols), "cols")

# aggregate S3b: add endpoint column
p3b = SI + "SupplementaryTableS3b_external_all_strategies.csv"
r3b = list(csv.DictReader(open(p3b, encoding="utf-8-sig")))
if "endpoint" not in r3b[0]:
    for r in r3b: r["endpoint"] = "DILI_FDA_DILIrank2"
    with open(p3b, "w", encoding="utf-8-sig", newline="\n") as f:
        w = csv.DictWriter(f, fieldnames=["endpoint"] + [c for c in r3b[0] if c != "endpoint"])
        w.writeheader(); w.writerows(r3b)
    print("S3b aggregate endpoint column added")

# consistency check against published aggregate
for sname, (pred, dec) in strats.items():
    short = sname.split("_")[0]
    print("  %-3s cov=%.4f errors=%d" % (short, np.mean([r[short+"_decided"] for r in rows]),
          sum(1 for r in rows if r[short+"_decided"] and r[short+"_pred"] != r["y"])))
