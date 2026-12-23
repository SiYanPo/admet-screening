# -*- coding: utf-8 -*-
"""D2 (round 26): heterogeneous source panel — 3 learners + admet_ai as a 4th source.

Part A: 13 TDC endpoints, same pipeline as the main analysis (seed split 80/20,
isotonic calibration per source, S1-S4, c*(S4-S1) on a 7-point grid), paired
3-source baseline vs 4-source heterogeneous panel.
Part B: 5 external cohorts (from D1): seed 0, AUC of the 3-source and 4-source
means on external labels.

Outputs (out_audit/rx_round25_d2):
  per_seed.json, S56_hetero_panel.csv
"""
import os, sys, csv, json, time, warnings
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
warnings.filterwarnings("ignore")
import numpy as np
from rdkit import Chem
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import RidgeClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import roc_auc_score
import run_keystone as RK

EPS = ["hERG", "DILI", "BBB_Martins", "Ames", "CYP3A4_Veith", "CYP2D6_Veith",
       "CYP2C9_Veith", "PGP_Broccatelli", "Bioavailability_MA", "HIA_Hou",
       "CYP3A4_Substrate_CarbonMangels", "CYP2D6_Substrate_CarbonMangels",
       "CYP2C9_Substrate_CarbonMangels"]
AI_COL = {
    "hERG": "hERG", "DILI": "DILI", "BBB_Martins": "BBB_Martins", "Ames": "AMES",
    "CYP3A4_Veith": "CYP3A4_Veith", "CYP2D6_Veith": "CYP2D6_Veith",
    "CYP2C9_Veith": "CYP2C9_Veith", "PGP_Broccatelli": "Pgp_Broccatelli",
    "Bioavailability_MA": "Bioavailability_Ma", "HIA_Hou": "HIA_Hou",
    "CYP3A4_Substrate_CarbonMangels": "CYP3A4_Substrate_CarbonMangels",
    "CYP2D6_Substrate_CarbonMangels": "CYP2D6_Substrate_CarbonMangels",
    "CYP2C9_Substrate_CarbonMangels": "CYP2C9_Substrate_CarbonMangels",
}
GRID = [0.02, 0.05, 0.10, 0.20, 0.35, 0.50, 0.75]
OUT = "out_audit/rx_round25_d2"
AI = os.path.join(OUT, "admet_ai_tdc13_scored.csv")
BIG = {"Ames", "CYP3A4_Veith", "CYP2D6_Veith", "CYP2C9_Veith"}
os.makedirs(OUT, exist_ok=True)

# ---- admet_ai table: canonical smiles -> {col: value} ----
ai_rows = list(csv.DictReader(open(AI, encoding="utf-8")))
ai_cols = list(ai_rows[0].keys())
print("admet rows", len(ai_rows), "missing cols:",
      [c for c in set(AI_COL.values()) if c not in ai_cols], flush=True)
ai_map = {}
for r in ai_rows:
    m = Chem.MolFromSmiles(r["smiles"])
    if m is not None:
        ai_map[Chem.MolToSmiles(m)] = r
print("canonical map", len(ai_map), flush=True)


def ai_scores(mols, ep):
    col = AI_COL[ep]
    out = np.zeros(len(mols), dtype=float)
    miss = 0
    for i, m in enumerate(mols):
        cs = Chem.MolToSmiles(m)
        r = ai_map.get(cs)
        if r is None:
            miss += 1
            out[i] = 0.5
        else:
            out[i] = float(r[col])
    if miss:
        print("  WARN missing admet_ai scores", ep, miss, flush=True)
    return out


def fps(mols):
    Xm = RK.to_np([RK.fp_morgan(m) for m in mols], 2048).astype(np.float32)
    Xc = RK.to_np([RK.fp_maccs(m) for m in mols], 167).astype(np.float32)
    Xd = np.array([RK.desc_vec(m) for m in mols], dtype=np.float64)
    return Xm, Xc, Xd


def max_tanimoto(Xq, Xr):
    dot = Xq @ Xr.T
    pq = Xq.sum(1)[:, None]; pr = Xr.sum(1)[None, :]
    return (dot / (pq + pr - dot + 1e-9)).max(1)


def fit_models(Xm, Xc, Xd, y, seed):
    rfm = RandomForestClassifier(n_estimators=300, random_state=seed, n_jobs=1).fit(Xm, y)
    rfc = RandomForestClassifier(n_estimators=300, random_state=seed, n_jobs=1).fit(Xc, y)
    sc = StandardScaler().fit(Xd)
    rg = RidgeClassifier(alpha=1.0).fit(sc.transform(Xd), y)
    return rfm, rfc, rg, sc


def predict(models, Xm, Xc, Xd):
    rfm, rfc, rg, sc = models
    d = rg.decision_function(sc.transform(Xd))
    return {"rf_morgan": rfm.predict_proba(Xm)[:, 1], "rf_maccs": rfc.predict_proba(Xc)[:, 1],
            "ridge_desc": 1.0 / (1.0 + np.exp(-d))}


def utility_vec(y, p, d, costs, c):
    cost = np.where(~d, c, 0.0)
    cost = np.where(d & (y == 1) & (p == 0), costs[0], cost)
    cost = np.where(d & (y == 0) & (p == 1), costs[1], cost)
    return -cost.mean()


def cstar(y, p_new, d_new, p_ref, d_ref, costs):
    ys = [utility_vec(y, p_new, d_new, costs, c) - utility_vec(y, p_ref, d_ref, costs, c)
          for c in GRID]
    b, a = np.polyfit(np.array(GRID), np.array(ys), 1)
    return (float(-a / b) if abs(b) > 1e-9 else None), float(ys[2])


rows = []
for ep in EPS:
    t0 = time.time()
    (mtr, ytr), (mte, yte) = RK.load_endpoint(ep, "out_ext/tdc_cache")
    yte = np.asarray(yte)
    rng = np.random.default_rng(0); idx = rng.permutation(len(mtr)); cut = int(0.8 * len(mtr))
    mf = [mtr[i] for i in idx[:cut]]; yf = np.asarray(ytr)[idx[:cut]]
    mc = [mtr[i] for i in idx[cut:]]; yc = np.asarray(ytr)[idx[cut:]]
    Xm_f, Xc_f, Xd_f = fps(mf); Xm_c, Xc_c, Xd_c = fps(mc); Xm_t, Xc_t, Xd_t = fps(mte)
    ad_t = max_tanimoto(Xm_t, Xm_f)
    ai_cal = ai_scores(mc, ep); ai_te = ai_scores(mte, ep)
    ai_auc = float(roc_auc_score(yte, ai_te)) if len(np.unique(yte)) > 1 else float("nan")
    seeds = [0, 1, 2] if ep in BIG else [0, 1, 2, 3, 4]
    print("%-32s n_te=%d ai_auc=%.3f prep %.1fs" % (ep, len(yte), ai_auc, time.time() - t0), flush=True)
    costs = RK.COSTS[ep]
    for seed in seeds:
        models = fit_models(Xm_f, Xc_f, Xd_f, yf, seed)
        pc = predict(models, Xm_c, Xc_c, Xd_c)
        pt = predict(models, Xm_t, Xc_t, Xd_t)
        # 3-source baseline
        calib3 = {}
        for k in pc:
            iso = IsotonicRegression(out_of_bounds="clip").fit(pc[k], yc)
            calib3[k] = (lambda iso_: (lambda x: iso_.predict(x)))(iso)
        mcal3 = np.mean(np.vstack([calib3[k](pc[k]) for k in pc]), axis=0)
        thr3 = RK.pick_threshold(mcal3, yc, 0.15, costs)
        st3 = RK.strategies(pt, ad_t, thr3, calib3)
        p1, d1 = st3["S1_naive_majority"]; p4, d4 = st3["S4_full_admission"]
        p1 = np.asarray(p1); d1 = np.asarray(d1); p4 = np.asarray(p4); d4 = np.asarray(d4)
        c41_3, du3 = cstar(yte, p4, d4, p1, d1, costs)
        mean3_te = np.mean(np.vstack([calib3[k](pt[k]) for k in pc]), axis=0)
        auc3 = float(roc_auc_score(yte, mean3_te))
        # 4-source heterogeneous panel
        pc4 = dict(pc); pc4["admet_ai"] = ai_cal
        pt4 = dict(pt); pt4["admet_ai"] = ai_te
        calib4 = {}
        for k in pc4:
            iso = IsotonicRegression(out_of_bounds="clip").fit(pc4[k], yc)
            calib4[k] = (lambda iso_: (lambda x: iso_.predict(x)))(iso)
        mcal4 = np.mean(np.vstack([calib4[k](pc4[k]) for k in pc4]), axis=0)
        thr4 = RK.pick_threshold(mcal4, yc, 0.15, costs)
        st4 = RK.strategies(pt4, ad_t, thr4, calib4)
        p14, d14 = st4["S1_naive_majority"]; p44, d44 = st4["S4_full_admission"]
        p14 = np.asarray(p14); d14 = np.asarray(d14); p44 = np.asarray(p44); d44 = np.asarray(d44)
        c41_4, du4 = cstar(yte, p44, d44, p14, d14, costs)
        mean4_te = np.mean(np.vstack([calib4[k](pt4[k]) for k in pc4]), axis=0)
        auc4 = float(roc_auc_score(yte, mean4_te))
        # admet_ai alone as comparator
        pai = (ai_te >= 0.5).astype(int); dai = np.ones(len(yte), dtype=bool)
        c4ai, _ = cstar(yte, p44, d44, pai, dai, costs)
        # 4-source S4 vs 3-source S4? and coverage
        rows.append(dict(endpoint=ep, seed=seed, n=int(len(yte)),
                         ai_auc=round(ai_auc, 4), auc3=round(auc3, 4), auc4=round(auc4, 4),
                         auc_gain=round(auc4 - auc3, 4),
                         cov_S4_3=round(float(d4.mean()), 4), cov_S4_4=round(float(d44.mean()), 4),
                         risk_S4_3=round(float((p4[d4] != yte[d4]).mean()), 4) if d4.sum() else None,
                         risk_S4_4=round(float((p44[d44] != yte[d44]).mean()), 4) if d44.sum() else None,
                         c_star_3=(round(c41_3, 4) if c41_3 is not None else None),
                         c_star_4=(round(c41_4, 4) if c41_4 is not None else None),
                         c_star_4_vs_admet_ai=(round(c4ai, 4) if c4ai is not None else None),
                         du3=round(du3, 4), du4=round(du4, 4)))
        print("  %-30s s%d auc3=%.3f auc4=%.3f c3=%s c4=%s c4ai=%s cov4=%.3f" % (
            ep, seed, auc3, auc4, rows[-1]["c_star_3"], rows[-1]["c_star_4"],
            rows[-1]["c_star_4_vs_admet_ai"], d44.mean()), flush=True)

json.dump(rows, open(os.path.join(OUT, "per_seed.json"), "w"), indent=1)

# ---- summary ----
summary = []
for ep in EPS:
    rr = [r for r in rows if r["endpoint"] == ep]
    def med(k):
        v = [r[k] for r in rr if r.get(k) is not None]
        return round(float(np.median(v)), 4) if v else None
    summary.append(dict(endpoint=ep, n_seeds=len(rr), ai_auc=med("ai_auc"),
                        auc3=med("auc3"), auc4=med("auc4"), auc_gain=med("auc_gain"),
                        cov_S4_3=med("cov_S4_3"), cov_S4_4=med("cov_S4_4"),
                        c_star_3=med("c_star_3"), c_star_4=med("c_star_4"),
                        c_star_4_vs_admet_ai=med("c_star_4_vs_admet_ai")))
json.dump(summary, open(os.path.join(OUT, "summary.json"), "w"), indent=1)
cols = ["endpoint", "n_seeds", "ai_auc", "auc3", "auc4", "auc_gain", "cov_S4_3", "cov_S4_4",
        "c_star_3", "c_star_4", "c_star_4_vs_admet_ai"]
with open(os.path.join(OUT, "S56_hetero_panel.csv"), "w", encoding="utf-8-sig", newline="\n") as f:
    w = csv.DictWriter(f, fieldnames=cols); w.writeheader()
    for r in summary:
        w.writerow({k: r.get(k, "") for k in cols})
print("saved", len(rows), "per-seed rows; summary:", len(summary))
