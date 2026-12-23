# -*- coding: utf-8 -*-
"""P1-1 label-swap c*: same 1,711 dual-source compounds, same scores/decisions,
two label conventions (KCNH2 vs hamster-cell, pIC50>=5); recompute c*(S4-S1).

Outputs:
    out_audit/rx_p1_label_swap/label_swap.json
"""
import os, sys, csv, json, warnings
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
warnings.filterwarnings("ignore")
import numpy as np
import run_keystone as RK
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import roc_auc_score

OUT = "out_audit/rx_p1_label_swap"
os.makedirs(OUT, exist_ok=True)
GRID = [0.02, 0.05, 0.1, 0.2, 0.35, 0.5, 0.75]
COSTS = RK.COSTS["hERG"]
RNG_SEED = 20261221
B = 2000

# --- load the 1,711 dual-source compounds (same as rx_ext_s24_deep) ---
P = "assets/external/oneadmet/oneADMET.csv"
with open(P, encoding="utf-8", errors="ignore") as f:
    hdr = next(csv.reader(f))
i_s = hdr.index("SMILES")
ca = hdr.index("BindingDB___pIC50_KCNH2_HUMAN_Biochemical.csv")
cb = hdr.index("PUBLIC___pIC50_hERG_HAMSTER_Cell_Public.csv")
from rdkit import Chem
sm, ka, hb = [], [], []
with open(P, encoding="utf-8", errors="ignore") as f:
    r = csv.reader(f); next(r)
    for row in r:
        if len(row) > max(ca, cb) and row[ca] and row[cb]:
            try:
                sm.append(row[i_s]); ka.append(float(row[ca])); hb.append(float(row[cb]))
            except Exception:
                pass
mols, K, H = [], [], []
for s, a_, b_ in zip(sm, ka, hb):
    m = Chem.MolFromSmiles(s)
    if m is not None:
        mols.append(m); K.append(a_); H.append(b_)
K = np.array(K); H = np.array(H); n = len(mols)
print("n dual-source", n)
la = (K >= 5).astype(int); lb = (H >= 5).astype(int)

# --- TDC hERG-trained source ensemble (same split as main pipeline, seed 0) ---
(mtr, ytr), (mte, yte) = RK.load_endpoint("hERG", "out_ext/tdc_cache")
rng = np.random.default_rng(0); idx = rng.permutation(len(mtr)); cut = int(0.8 * len(mtr))
mf = [mtr[i] for i in idx[:cut]]; yf = ytr[idx[:cut]]
mc = [mtr[i] for i in idx[cut:]]; yc = ytr[idx[cut:]]
models, sc = RK.fit_sources(mf, yf, 0, RK.MODEL_FAMILY)
pc = RK.predict_sources(models, sc, mc)
pt = RK.predict_sources(models, sc, mols)
calib = {}
for k, v in pc.items():
    iso = IsotonicRegression(out_of_bounds="clip").fit(v, yc)
    calib[k] = (lambda iso_: (lambda x: iso_.predict(x)))(iso)
mean_pc_cal = np.mean(np.vstack([calib[k](pc[k]) for k in pc]), axis=0)
thr = RK.pick_threshold(mean_pc_cal, yc, 0.15, COSTS)
ad = RK.knn_ad(mf, mols)
st = RK.strategies(pt, ad, thr, calib)
p1, d1 = st["S1_naive_majority"]
p4, d4 = st["S4_full_admission"]
p1 = np.asarray(p1); p4 = np.asarray(p4); d1 = np.asarray(d1); d4 = np.asarray(d4)


def cost_vec(y, p, d, c):
    cost = np.where(~d, c, 0.0)
    cost = np.where(d & (y == 1) & (p == 0), COSTS[0], cost)
    cost = np.where(d & (y == 0) & (p == 1), COSTS[1], cost)
    return cost


def cstar_boot(y, B=B):
    diffs = np.vstack([cost_vec(y, p1, d1, c) - cost_vec(y, p4, d4, c) for c in GRID])  # c x n ; du = -mean(diff)
    ys = -diffs.mean(axis=1); xs = np.array(GRID)
    b, a = np.polyfit(xs, ys, 1)
    cs = float(-a / b) if abs(b) > 1e-9 else None
    rb = np.random.default_rng(RNG_SEED)
    boots = []
    for _ in range(B):
        j = rb.integers(0, len(y), size=len(y))
        yb = -diffs[:, j].mean(axis=1)
        bb, aa = np.polyfit(xs, yb, 1)
        if abs(bb) > 1e-9:
            boots.append(-aa / bb)
    boots = np.array(boots)
    return dict(c_star=round(cs, 4), ci_lo=round(float(np.percentile(boots, 2.5)), 4),
                ci_hi=round(float(np.percentile(boots, 97.5)), 4),
                n_boot=len(boots), du_at_0=round(float(ys[GRID.index(0.02)] + 0.0), 4) if False else round(float(-diffs[0].mean()), 4))


res = {}
for name, y in [("KCNH2", la), ("hamster", lb)]:
    r = cstar_boot(y)
    r.update(dict(label=name, prevalence=round(float(y.mean()), 4)))
    # descriptive stats under this label convention
    r["auc_score"] = round(float(roc_auc_score(y, np.mean(np.vstack([calib[k](pt[k]) for k in pt]), axis=0))), 4)
    if d4.sum():
        r["S4_cov"] = round(float(d4.mean()), 4)
        r["S4_err"] = round(float((p4[d4] != y[d4]).mean()), 4)
    r["S1_err"] = round(float((p1 != y).mean()), 4)
    fn1 = int(((y == 1) & (p1 == 0)).sum()); fp1 = int(((y == 0) & (p1 == 1)).sum())
    fn4 = int(((y == 1) & (p4 == 0) & d4).sum()); fp4 = int(((y == 0) & (p4 == 1) & d4).sum())
    c1 = COSTS[0] * fn1 + COSTS[1] * fp1
    c4 = COSTS[0] * fn4 + COSTS[1] * fp4
    du0 = (c1 - c4) / n
    r.update(dict(S1_FN=fn1, S1_FP=fp1, S4_FN=fn4, S4_FP=fp4,
                  S1_weighted_cost=c1, S4_weighted_cost=c4,
                  du_at_0=round(float(du0), 4),
                  c_star_identity=round(float(du0 / (1 - d4.mean())), 4)))
    res[name] = r
    print(name, r)

out = dict(n=n, endpoints=False, costs=list(COSTS), seed=0, threshold=round(float(thr), 4),
           n_S4_decided=int(d4.sum()), n_trigger=int((d4 == 0).sum()), results=res)
json.dump(out, open(OUT + "/label_swap.json", "w"), indent=1)
print("saved", OUT)
