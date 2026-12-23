# -*- coding: utf-8 -*-
"""P1-1 substitute (MolE weights unavailable): MoLFormer-XL linear probe, 13 endpoints.

Frozen MoLFormer-XL (IBM, hf-mirror local copy) embeddings (masked mean of the
last hidden state, max_length 96); L2 logistic regression (C=1) trained on a
stratified <=800-compound subset of the official train_val split; scored on the
official test split. c*(S4 - MoLFormer) at the audit seed (seed 0) uses the
probe probability threshold 0.5 (all compounds decided), versus S4's decisions.

Outputs:
  out_audit/rx_p1_modern_molformer/per_endpoint.json
  out_audit/rx_p1_modern_molformer/scores_{ep}.csv
  NC package: SupplementaryTableS45_modern_molformer_13ep.csv
"""
import os, sys, json, csv, warnings, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
warnings.filterwarnings("ignore")
import numpy as np
import torch
from rdkit import Chem
from sklearn.linear_model import LogisticRegression
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import roc_auc_score
import run_keystone as RK
from transformers import AutoTokenizer, AutoModel

OUT = "out_audit/rx_p1_modern_molformer"
os.makedirs(OUT, exist_ok=True)
BASE = "D:/WorkBuddy/\u672c\u5730\u6587\u4ef6/2026-11-22-01-17-12/NC\u6295\u7a3f\u5305_2026-12-12/"
MODEL_DIR = "assets/models/molformer"
EPS = ["Bioavailability_MA", "BBB_Martins", "hERG", "HIA_Hou", "DILI", "CYP2D6_Veith", "PGP_Broccatelli",
       "Ames", "CYP3A4_Veith", "CYP2C9_Veith", "CYP3A4_Substrate_CarbonMangels",
       "CYP2D6_Substrate_CarbonMangels", "CYP2C9_Substrate_CarbonMangels"]
GRID = [0.02, 0.05, 0.10, 0.20, 0.35, 0.50, 0.75]
N_PROBE = 800

torch.set_num_threads(8)
tok = AutoTokenizer.from_pretrained(MODEL_DIR, trust_remote_code=True)
model = AutoModel.from_pretrained(MODEL_DIR, trust_remote_code=True)
model.eval()


def embed(smiles, bs=64, max_len=96):
    out = []
    with torch.no_grad():
        for i in range(0, len(smiles), bs):
            chunk = smiles[i:i + bs]
            b = tok(chunk, padding=True, truncation=True, return_tensors="pt", max_length=max_len)
            h = model(**b).last_hidden_state
            mask = b["attention_mask"].unsqueeze(-1).float()
            vec = (h * mask).sum(1) / mask.sum(1).clamp(min=1)
            out.append(vec.numpy().astype("float32"))
    return np.vstack(out)


def utility(y, p, d, costs, c):
    cost = np.where(~d, c, 0.0)
    cost = np.where(d & (y == 1) & (p == 0), costs[0], cost)
    cost = np.where(d & (y == 0) & (p == 1), costs[1], cost)
    return -cost.mean()


rows = []
for ep in EPS:
    t0 = time.time()
    (mtr, ytr), (mte, yte) = RK.load_endpoint(ep, "out_ext/tdc_cache")
    ytr = np.asarray(ytr).astype(int); yte = np.asarray(yte).astype(int)
    rng = np.random.default_rng(0)
    if len(mtr) > N_PROBE:
        pos = np.where(ytr == 1)[0]; neg = np.where(ytr == 0)[0]
        npos = min(len(pos), int(round(N_PROBE * len(pos) / len(mtr))))
        nneg = min(len(neg), N_PROBE - npos)
        sel = np.concatenate([rng.choice(pos, npos, replace=False), rng.choice(neg, nneg, replace=False)])
        sel = np.sort(sel)
    else:
        sel = np.arange(len(mtr))
    sm_tr = [Chem.MolToSmiles(mtr[i]) for i in sel]
    sm_te = [Chem.MolToSmiles(m) for m in mte]
    Xtr = embed(sm_tr); Xte = embed(sm_te)
    clf = LogisticRegression(C=1.0, max_iter=3000, solver="lbfgs")
    if len(np.unique(ytr[sel])) < 2:
        score = np.full(len(yte), float(ytr[sel][0]))
    else:
        clf.fit(Xtr, ytr[sel]); score = clf.predict_proba(Xte)[:, 1]
    auc = float(roc_auc_score(yte, score)) if len(np.unique(yte)) > 1 else float("nan")
    pM = (score >= 0.5).astype(int); acc = float((pM == yte).mean())

    # S4 at audit seed 0 (same pipeline as main)
    rr = np.random.default_rng(0); idx = rr.permutation(len(mtr)); cut = int(0.8 * len(mtr))
    mf = [mtr[i] for i in idx[:cut]]; yf = ytr[idx[:cut]]
    mc = [mtr[i] for i in idx[cut:]]; yc = ytr[idx[cut:]]
    models, sc = RK.fit_sources(mf, yf, 0, RK.MODEL_FAMILY)
    pc = RK.predict_sources(models, sc, mc); pt = RK.predict_sources(models, sc, mte)
    calib = {}
    for k, v in pc.items():
        iso = IsotonicRegression(out_of_bounds="clip").fit(v, yc)
        calib[k] = (lambda iso_: (lambda x: iso_.predict(x)))(iso)
    mean_cal = np.mean(np.vstack([calib[k](pc[k]) for k in pc]), axis=0)
    costs = RK.COSTS[ep]
    thr = RK.pick_threshold(mean_cal, yc, 0.15, costs)
    ad = RK.knn_ad(mf, mte)
    st = RK.strategies(pt, ad, thr, calib)
    p1, d1 = st["S1_naive_majority"]; p4, d4 = st["S4_full_admission"]
    p1 = np.asarray(p1); p4 = np.asarray(p4); d1 = np.asarray(d1); d4 = np.asarray(d4)
    dM = np.ones(len(yte), dtype=bool)
    ys = [utility(yte, p4, d4, costs, c) - utility(yte, pM, dM, costs, c) for c in GRID]
    b, a = np.polyfit(np.array(GRID), np.array(ys), 1)
    cstar_M = float(-a / b) if abs(b) > 1e-9 else None
    ys1 = [utility(yte, p4, d4, costs, c) - utility(yte, p1, d1, costs, c) for c in GRID]
    b1, a1 = np.polyfit(np.array(GRID), np.array(ys1), 1)
    cstar_S1 = float(-a1 / b1) if abs(b1) > 1e-9 else None
    du_ref = float(utility(yte, p4, d4, costs, 0.5) - utility(yte, pM, dM, costs, 0.5))
    row = dict(endpoint=ep, n_test=int(len(yte)), n_probe=int(len(sel)), molformer_auc=round(auc, 4),
               molformer_accuracy=round(acc, 4), du_ref_S4_minus_M=round(du_ref, 4),
               c_star_S4_vs_M=(round(cstar_M, 4) if cstar_M is not None else None),
               c_star_S4_vs_S1=(round(cstar_S1, 4) if cstar_S1 is not None else None),
               cov_S4=round(float(d4.mean()), 4))
    rows.append(row)
    with open(os.path.join(OUT, "scores_%s.csv" % ep), "w", encoding="utf-8", newline="\n") as f:
        w = csv.writer(f); w.writerow(["idx", "y_true", "molformer_score"]); 
        for i, (yy, ss) in enumerate(zip(yte, score)): w.writerow([i, int(yy), round(float(ss), 6)])
    print(row, "%.1fs" % (time.time() - t0))

json.dump(rows, open(os.path.join(OUT, "per_endpoint.json"), "w"), indent=1)
cols = ["endpoint", "n_test", "n_probe", "molformer_auc", "molformer_accuracy", "du_ref_S4_minus_M",
        "c_star_S4_vs_M", "c_star_S4_vs_S1", "cov_S4"]
p = BASE + "03_\u8865\u5145\u6750\u6599/SupplementaryTableS45_modern_molformer_13ep.csv"
with open(p, "w", encoding="utf-8-sig", newline="\n") as f:
    w = csv.writer(f); w.writerow(cols)
    for r in rows: w.writerow([r[c] for c in cols])
print("saved", p)
