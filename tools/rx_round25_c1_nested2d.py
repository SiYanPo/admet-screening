# -*- coding: utf-8 -*-
"""C1 (round 25): non-nested two-dimensional strategy decision gate.

A source-admission rule changes WHICH sources vote -> the pooled score changes ->
the compound-level decided set is no longer a subset of calibrated abstention (S3).
We implement two admission variants on the 13-endpoint pipeline:

  S7a  per-compound outlier drop: when the raw source spread exceeds 0.30, drop the
       single most deviant source (largest |q_j - mean(others)|), re-average the
       admitted calibrated probabilities, re-derive the threshold on the calibration
       split under the same rule, then decide by calibrated abstention.
  S7b  endpoint-level source admission: drop the source with the worst calibration
       AUC, average the remaining two, re-derive the threshold on calibration.

Outputs (out_audit/rx_round25_c1):
  per_seed.json, summary.json, C1_2d_strategy_rows.csv
"""
import os, sys, json, csv, time, warnings
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
warnings.filterwarnings("ignore")
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import RidgeClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import roc_auc_score
from rdkit import DataStructs
import run_keystone as RK

EPS = ["hERG", "DILI", "BBB_Martins", "Ames", "CYP3A4_Veith", "CYP2D6_Veith",
       "CYP2C9_Veith", "PGP_Broccatelli", "Bioavailability_MA", "HIA_Hou",
       "CYP3A4_Substrate_CarbonMangels", "CYP2D6_Substrate_CarbonMangels",
       "CYP2C9_Substrate_CarbonMangels"]
GRID = [0.02, 0.05, 0.10, 0.20, 0.35, 0.50, 0.75]
TAU = 0.30
TARGET_RISK = 0.15
OUT = "out_audit/rx_round25_c1"
BIG = {"Ames", "CYP3A4_Veith", "CYP2D6_Veith", "CYP2C9_Veith"}

if len(sys.argv) > 1 and sys.argv[1] == "--smoke":
    EPS = ["hERG"]
    SEEDS = {e: [0, 1] for e in EPS}
elif len(sys.argv) > 1 and sys.argv[1] == "--bench":
    EPS = ["CYP2D6_Veith"]
    SEEDS = {e: [0] for e in EPS}
else:
    SEEDS = {e: ([0, 1, 2] if e in BIG else [0, 1, 2, 3, 4]) for e in EPS}

os.makedirs(OUT, exist_ok=True)


def fps(mols):
    Xm = RK.to_np([RK.fp_morgan(m) for m in mols], 2048).astype(np.float32)
    Xc = RK.to_np([RK.fp_maccs(m) for m in mols], 167).astype(np.float32)
    Xd = np.array([RK.desc_vec(m) for m in mols], dtype=np.float64)
    return Xm, Xc, Xd


def max_tanimoto(Xq, Xr):
    dot = Xq @ Xr.T
    pq = Xq.sum(1)[:, None]
    pr = Xr.sum(1)[None, :]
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
    return {
        "rf_morgan": rfm.predict_proba(Xm)[:, 1],
        "rf_maccs": rfc.predict_proba(Xc)[:, 1],
        "ridge_desc": 1.0 / (1.0 + np.exp(-d)),
    }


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


def admit_percompound(Q, P_raw, tau=TAU):
    """Q: n x k calibrated; P_raw: n x k raw. Returns aggregated score and trigger mask."""
    n, k = Q.shape
    spread = P_raw.max(1) - P_raw.min(1)
    trig = spread > tau
    out = Q.mean(1).copy()
    for i in np.where(trig)[0]:
        q = Q[i]
        devs = []
        for j in range(k):
            other = np.mean([q[t] for t in range(k) if t != j])
            devs.append(abs(q[j] - other))
        drop = int(np.argmax(devs))
        out[i] = np.mean([q[t] for t in range(k) if t != drop])
    return out, trig


def bootstrap_cstar(y, p_new, d_new, p_ref, d_ref, costs, B=2000, seed=20261223):
    """Compound bootstrap CI for c* using per-compound utility differences."""
    n = len(y)
    # per-compound cost vectors at each grid c for both strategies
    U = []
    for c in GRID:
        def cost_vec(p, d, cc):
            ccst = np.where(~d, cc, 0.0).astype(float)
            ccst = np.where(d & (y == 1) & (p == 0), costs[0], ccst)
            ccst = np.where(d & (y == 0) & (p == 1), costs[1], ccst)
            return -ccst
        U.append(cost_vec(p_new, d_new, c) - cost_vec(p_ref, d_ref, c))
    U = np.vstack(U)  # 7 x n
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(B, n))
    # mean over bootstrap sample: (B, n) @ (n, 7) -> careful memory: B*n = 2000*2600=5.2e6 ok
    vals = np.zeros((B, len(GRID)))
    for bstart in range(0, B, 200):
        bidx = idx[bstart:bstart + 200]
        vals[bstart:bstart + 200] = U[:, bidx].mean(2).T
    cs = []
    xs = np.array(GRID)
    for row in vals:
        b, a = np.polyfit(xs, row, 1)
        if abs(b) > 1e-9:
            cs.append(-a / b)
    cs = np.array(cs)
    if len(cs) < 50:
        return None, None
    return float(np.percentile(cs, 2.5)), float(np.percentile(cs, 97.5))


rows = []
for ep in EPS:
    t0 = time.time()
    (mtr, ytr), (mte, yte) = RK.load_endpoint(ep, "out_ext/tdc_cache")
    yte = np.asarray(yte)
    rng = np.random.default_rng(0)
    idx = rng.permutation(len(mtr))
    cut = int(0.8 * len(mtr))
    mf = [mtr[i] for i in idx[:cut]]; yf = ytr[idx[:cut]]
    mc = [mtr[i] for i in idx[cut:]]; yc = ytr[idx[cut:]]
    Xm_f, Xc_f, Xd_f = fps(mf)
    Xm_c, Xc_c, Xd_c = fps(mc)
    Xm_t, Xc_t, Xd_t = fps(mte)
    ad_t = max_tanimoto(Xm_t, Xm_f)
    print("%-32s n_train=%d n_cal=%d n_test=%d prep %.1fs" % (ep, len(mf), len(mc), len(mte), time.time() - t0), flush=True)

    costs = RK.COSTS[ep]
    for seed in SEEDS[ep]:
        ts = time.time()
        models = fit_models(Xm_f, Xc_f, Xd_f, yf, seed)
        pc = predict(models, Xm_c, Xc_c, Xd_c)
        pt = predict(models, Xm_t, Xc_t, Xd_t)
        names = ["rf_morgan", "ridge_desc", "rf_maccs"]
        calib = {}
        for k in names:
            iso = IsotonicRegression(out_of_bounds="clip").fit(pc[k], yc)
            calib[k] = (lambda iso_: (lambda x: iso_.predict(x)))(iso)
        P_raw_cal = np.vstack([pc[k] for k in names]).T
        P_raw_te = np.vstack([pt[k] for k in names]).T
        Q_cal = np.vstack([calib[k](pc[k]) for k in names]).T
        Q_te = np.vstack([calib[k](pt[k]) for k in names]).T
        mean_pc_cal = Q_cal.mean(1)
        mean_p_cal = P_raw_cal.mean(1)
        thr = RK.pick_threshold(mean_pc_cal, yc, TARGET_RISK, costs)
        thr_raw = RK.pick_threshold(mean_p_cal, yc, TARGET_RISK, costs)
        st = RK.strategies(pt, ad_t, thr, calib, thr_raw=thr_raw)
        p1, d1 = st["S1_naive_majority"]; p3, d3 = st["S3_calibrated_conformal"]
        p4, d4 = st["S4_full_admission"]
        p1 = np.asarray(p1); d1 = np.asarray(d1); p3 = np.asarray(p3)
        d3 = np.asarray(d3); p4 = np.asarray(p4); d4 = np.asarray(d4)

        # --- S7a per-compound outlier drop ---
        m_cal_a, trig_cal = admit_percompound(Q_cal, P_raw_cal)
        m_te_a, trig_te = admit_percompound(Q_te, P_raw_te)
        thr_a = RK.pick_threshold(m_cal_a, yc, TARGET_RISK, costs)
        pred7a = (m_te_a >= 0.5).astype(int)
        dec7a = m_te_a >= thr_a

        # --- S7b endpoint-level global source admission (drop worst-calibration source) ---
        aucs = {k: roc_auc_score(yc, pc[k]) for k in names}
        worst = min(aucs, key=aucs.get)
        keep = [k for k in names if k != worst]
        m_cal_b = np.mean([calib[k](pc[k]) for k in keep], axis=0)
        m_te_b = np.mean([calib[k](pt[k]) for k in keep], axis=0)
        thr_b = RK.pick_threshold(m_cal_b, yc, TARGET_RISK, costs)
        pred7b = (m_te_b >= 0.5).astype(int)
        dec7b = m_te_b >= thr_b

        def pack(name, pred, dec):
            c3, du3 = cstar(yte, pred, dec, p3, d3, costs)
            c1, du1 = cstar(yte, pred, dec, p1, d1, costs)
            risk = round(float((pred[dec] != yte[dec]).mean()), 4) if dec.sum() else None
            return dict(
                endpoint=ep, seed=seed, variant=name, n=int(len(yte)),
                cov_S3=round(float(d3.mean()), 4),
                cov_S4=round(float(d4.mean()), 4),
                cov_2d=round(float(dec.mean()), 4),
                risk_S3=round(float((p3[d3] != yte[d3]).mean()), 4) if d3.sum() else None,
                risk_2d=risk,
                n_only_2d=int((dec & ~d3).sum()),
                n_only_S3=int((d3 & ~dec).sum()),
                n_agree_dec=int((dec & d3).sum()),
                c_star_vs_S3=(round(c3, 4) if c3 is not None else None),
                c_star_vs_S1=(round(c1, 4) if c1 is not None else None),
                du_vs_S3_at_010=round(du3, 4),
                du_vs_S1_at_010=round(du1, 4),
                n_trigger=int((dec & ~d3).sum() + (d3 & ~dec).sum()),
                share_2d_not_S3=round(float((dec & ~d3).sum()) / max(1, int(dec.sum())), 4),
                share_S3_not_2d=round(float((d3 & ~dec).sum()) / max(1, int(d3.sum())), 4),
            )

        r7a = pack("S7a_outlier_drop", pred7a, dec7a)
        r7b = pack("S7b_global_drop", pred7b, dec7b)
        c43, du43 = cstar(yte, p4, d4, p3, d3, costs)
        c41, du41 = cstar(yte, p4, d4, p1, d1, costs)
        r4 = dict(endpoint=ep, seed=seed, variant="S4_existing", n=int(len(yte)),
                  cov_S3=round(float(d3.mean()), 4), cov_S4=round(float(d4.mean()), 4),
                  cov_2d=round(float(d4.mean()), 4),
                  risk_S3=round(float((p3[d3] != yte[d3]).mean()), 4) if d3.sum() else None,
                  risk_2d=(round(float((p4[d4] != yte[d4]).mean()), 4) if d4.sum() else None),
                  n_only_2d=int((d4 & ~d3).sum()), n_only_S3=int((d3 & ~d4).sum()),
                  n_agree_dec=int((d4 & d3).sum()),
                  c_star_vs_S3=(round(c43, 4) if c43 is not None else None),
                  c_star_vs_S1=(round(c41, 4) if c41 is not None else None),
                  du_vs_S3_at_010=round(du43, 4), du_vs_S1_at_010=round(du41, 4),
                  n_trigger=int((d4 & ~d3).sum() + (d3 & ~d4).sum()),
                  share_2d_not_S3=0.0, share_S3_not_2d=0.0, ci_lo=None, ci_hi=None)
        lo, hi = bootstrap_cstar(yte, pred7a, dec7a, p3, d3, costs)
        r7a["ci_lo"] = round(lo, 4) if lo is not None else None
        r7a["ci_hi"] = round(hi, 4) if hi is not None else None
        lo_b, hi_b = bootstrap_cstar(yte, pred7b, dec7b, p3, d3, costs)
        r7b["ci_lo"] = round(lo_b, 4) if lo_b is not None else None
        r7b["ci_hi"] = round(hi_b, 4) if hi_b is not None else None
        rows.extend([r7a, r7b, r4])
        print("  %-32s s%d cov3=%.3f cov4=%.3f cov7a=%.3f cov7b=%.3f only7a=%d only3=%d c*7a-vs3=%s (%.0fs)" % (
            ep, seed, d3.mean(), d4.mean(), dec7a.mean(), dec7b.mean(),
            int((dec7a & ~d3).sum()), int((d3 & ~dec7a).sum()),
            r7a["c_star_vs_S3"], time.time() - ts), flush=True)
        json.dump(rows, open(os.path.join(OUT, "per_seed.json"), "w"), indent=1)

json.dump(rows, open(os.path.join(OUT, "per_seed.json"), "w"), indent=1)
# write CSV
cols = ["endpoint", "seed", "variant", "n", "cov_S3", "cov_S4", "cov_2d", "risk_S3", "risk_2d",
        "n_only_2d", "n_only_S3", "n_agree_dec", "c_star_vs_S3", "c_star_vs_S1",
        "du_vs_S3_at_010", "du_vs_S1_at_010", "n_trigger", "share_2d_not_S3", "share_S3_not_2d",
        "ci_lo", "ci_hi"]
with open(os.path.join(OUT, "C1_2d_strategy_rows.csv"), "w", encoding="utf-8-sig", newline="\n") as f:
    w = csv.writer(f); w.writerow(cols)
    for r in rows:
        w.writerow([r.get(c, "") for c in cols])
print("saved", len(rows), "rows ->", OUT)
