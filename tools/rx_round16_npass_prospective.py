# -*- coding: utf-8 -*-
"""Round-16 prospective pre-registered external cohort: NPASS rat LD50.

Protocol: ../NC_前瞻性预注册_NPASS_LD50_2026-12-22.md (sha256 407d2ac6...).
Datasets: assets/external/npass/npass_tox_ld50_rat.csv (sha256 2d76843b...).
Endpoint: y = 1 if ld50_median_mg_kg < 500 else 0.
Split: numpy default_rng(0) permutation -> 80/20 train/test; train -> 80/20 fit/cal.
Pipeline identical to main analysis; cost triple (5, 1, 0.5).
Primary estimand: c*(S4 - S1) at seed 0; prediction c* > 0.
"""
import os, sys, json, csv, hashlib, warnings
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
warnings.filterwarnings("ignore")
import numpy as np
from rdkit import Chem
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import roc_auc_score
import run_keystone as RK

OUT = "out_audit/rx_round16_npass"
BASE = "D:/WorkBuddy/\u672c\u5730\u6587\u4ef6/2026-11-22-01-17-12/NC\u6295\u7a3f\u5305_2026-12-12/"
NPASS = "assets/external/npass/npass_tox_ld50_rat.csv"
GRID = [0.02, 0.05, 0.10, 0.20, 0.35, 0.50, 0.75]
COSTS = (5.0, 1.0, 0.5)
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

# ---- load + filter ----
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
print("included compounds:", len(mols), "positive rate:", round(float(ys.mean()), 4), flush=True)

# ---- deterministic split ----
rng = np.random.default_rng(0)
idx = rng.permutation(len(mols))
ntr = int(round(0.8 * len(mols)))
tr_idx, te_idx = idx[:ntr], idx[ntr:]
cut = int(round(0.8 * len(tr_idx)))
fit_idx, cal_idx = tr_idx[:cut], tr_idx[cut:]
mols_fit = [mols[i] for i in fit_idx]; y_fit = ys[fit_idx]
mols_cal = [mols[i] for i in cal_idx]; y_cal = ys[cal_idx]
mols_te = [mols[i] for i in te_idx]; y_te = ys[te_idx]
print("n_fit", len(mols_fit), "n_cal", len(mols_cal), "n_test", len(mols_te), flush=True)

# ---- audit seed 0 pipeline ----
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
p1, d1 = st["S1_naive_majority"]; p3, d3 = st["S3_calibrated_conformal"]; p4, d4 = st["S4_full_admission"]
p1 = np.asarray(p1); p3 = np.asarray(p3); p4 = np.asarray(p4)
d3 = np.asarray(d3); d4 = np.asarray(d4)
mean_test = np.mean(np.vstack([calib[k](pt[k]) for k in pt]), axis=0)
auc = float(roc_auc_score(y_te, mean_test))
c_s1 = cstar(y_te, p4, d4, p1, d1, COSTS)
c_s3 = cstar(y_te, p4, d4, p3, d3, COSTS)
print("AUC mean-cal: %.4f" % auc, flush=True)
print("S4 cov %.4f  S4 err %.4f  S1 err %.4f" % (
    d4.mean(), float(np.mean(p4[d4] != y_te[d4])) if d4.sum() else None,
    float(np.mean(p1 != y_te))), flush=True)
print("c*(S4-S1)=%s  c*(S4-S3)=%s" % (c_s1, c_s3), flush=True)

# ---- secondary: 20 seeds for stability ----
cvals = []
for seed in range(20):
    models_s, sc_s = RK.fit_sources(mols_fit, y_fit, seed, RK.MODEL_FAMILY)
    pc_s = RK.predict_sources(models_s, sc_s, mols_cal); pt_s = RK.predict_sources(models_s, sc_s, mols_te)
    cal_s = {}
    for k in pc_s:
        iso = IsotonicRegression(out_of_bounds="clip").fit(pc_s[k], y_cal)
        cal_s[k] = (lambda z: (lambda x: z.predict(x)))(iso)
    mc_s = np.mean(np.vstack([cal_s[k](pc_s[k]) for k in pc_s]), axis=0)
    thr_s = RK.pick_threshold(mc_s, y_cal, 0.15, COSTS)
    ad_s = RK.knn_ad(mols_fit, mols_te)
    st_s = RK.strategies(pt_s, ad_s, thr_s, cal_s)
    q1, e1 = st_s["S1_naive_majority"]; q4, e4 = st_s["S4_full_admission"]
    cv = cstar(y_te, np.asarray(q4), np.asarray(e4), np.asarray(q1), np.asarray(e1), COSTS)
    if cv is not None:
        cvals.append(cv)
print("20-seed c* median %.4f range [%.4f, %.4f]" % (
    np.median(cvals), min(cvals), max(cvals)), flush=True)

res = dict(endpoint="NPASS_rat_LD50_500", n_total=len(mols), positive_rate=round(float(ys.mean()), 4),
           n_fit=len(mols_fit), n_cal=len(mols_cal), n_test=len(mols_te),
           auc_mean_cal=round(auc, 4),
           cov_S4=round(float(d4.mean()), 4),
           err_S4=round(float(np.mean(p4[d4] != y_te[d4])), 4) if d4.sum() else None,
           err_S1=round(float(np.mean(p1 != y_te)), 4),
           c_star_S4_vs_S1=(round(c_s1, 4) if c_s1 is not None else None),
           c_star_S4_vs_S3=(round(c_s3, 4) if c_s3 is not None else None),
           seed20_c_star_median=round(float(np.median(cvals)), 4),
           seed20_c_star_min=round(float(min(cvals)), 4),
           seed20_c_star_max=round(float(max(cvals)), 4),
           n_seeds_cstar=len(cvals))
json.dump(res, open(OUT + "/npass_result.json", "w"), indent=1)
print(json.dumps(res, indent=1))

# SI table S49
p = BASE + "03_\u8865\u5145\u6750\u6599/SupplementaryTableS49_prospective_npass.csv"
cols = ["endpoint", "n_total", "positive_rate", "n_fit", "n_cal", "n_test", "auc_mean_cal",
        "cov_S4", "err_S4", "err_S1", "c_star_S4_vs_S1", "c_star_S4_vs_S3",
        "seed20_c_star_median", "seed20_c_star_min", "seed20_c_star_max", "n_seeds_cstar"]
with open(p, "w", encoding="utf-8-sig", newline="\n") as f:
    w = csv.writer(f); w.writerow(cols)
    w.writerow([res.get(c, "") for c in cols])
print("wrote", p)
