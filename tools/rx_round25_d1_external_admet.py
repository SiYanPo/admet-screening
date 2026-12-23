# -*- coding: utf-8 -*-
"""D1 (round 25): external admet_ai re-scoring and c* on external cohorts.

Inputs:
  out_audit/rx_round25_d1/admet_ai_external_scored.csv  (admet_ai 2.0.1 on unique external SMILES)
  out_ext/external/DILIrank2_independent_DILI.csv       (DILI, n=60)
  out_ext/external/_legacy_rows.csv                     (ChEMBL hERG mixed-year, n=9443)
  out_ext/external/herg_holdout_y2021_rows.csv          (ChEMBL hERG >=2021, n=1941)
  out_ext/external/herg_holdout_rows.csv                (ChEMBL hERG >=2023, n=959)
  assets/external/oneadmet/oneADMET.csv                 (oneADMET hERG hamster cell, n=1824)

For each cohort:
  - admet_ai AUC (continuous score) and accuracy at 0.5
  - TDC-trained RF panel applied with the same pipeline as the main analysis
    (seed 0..4): S1/S3/S4 coverage, risk, c*(S4-S1), c*(S4-S3), c*(S4-admet_ai)
  - compound-bootstrap CI (B=2000) for c*(S4-admet_ai) at seed 0

Outputs: out_audit/rx_round25_d1/d1_results.json, d1_cohorts.csv
"""
import os, sys, csv, json, time, warnings
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
warnings.filterwarnings("ignore")
import numpy as np
from rdkit import Chem
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import roc_auc_score
import run_keystone as RK

OUT = "out_audit/rx_round25_d1"
AI = os.path.join(OUT, "admet_ai_external_scored.csv")
GRID = [0.02, 0.05, 0.10, 0.20, 0.35, 0.50, 0.75]
N_SEED = 5
TARGET_RISK = 0.15

rd = lambda p: list(csv.DictReader(open(p, encoding="utf-8-sig")))

# ---------- 1. admet_ai scored lookup (by canonical smiles) ----------
ai_rows = list(csv.DictReader(open(AI, encoding="utf-8")))
print("admet_ai scored rows:", len(ai_rows), "cols:", list(ai_rows[0].keys())[:8], flush=True)
ai_map = {}
for r in ai_rows:
    m = Chem.MolFromSmiles(r["smiles"])
    if m is None:
        continue
    ai_map[Chem.MolToSmiles(m)] = (float(r["hERG"]), float(r["DILI"]))
print("canonical scored map:", len(ai_map), flush=True)


def build_cohort(rows, smiles_key="smiles", y_key="y", label_from=None):
    out = []
    for r in rows:
        s = r.get(smiles_key, "")
        m = Chem.MolFromSmiles(s)
        if m is None:
            continue
        cs = Chem.MolToSmiles(m)
        if cs not in ai_map:
            continue
        y = int(float(r[y_key])) if y_key in r else int(label_from(r))
        h, d = ai_map[cs]
        out.append((cs, y, h, d))
    return out


cohorts = {}
# DILIrank 60
dili = rd("out_ext/external/DILIrank2_independent_DILI.csv")
cohorts["DILIrank2_60"] = ("DILI", build_cohort(dili, "smiles", "label"))
# ChEMBL hERG cohorts
for nm, p in [("ChEMBL_hERG_mixed", "out_ext/external/_legacy_rows.csv"),
              ("ChEMBL_hERG_y2021", "out_ext/external/herg_holdout_y2021_rows.csv"),
              ("ChEMBL_hERG_y2023", "out_ext/external/herg_holdout_rows.csv")]:
    rows = rd(p)
    cohorts[nm] = ("hERG", build_cohort(rows, "smiles", "y"))
# oneADMET hamster hERG
one = []
with open("assets/external/oneadmet/oneADMET.csv", encoding="utf-8", errors="ignore") as f:
    hdr = next(csv.reader(f)); i_s = hdr.index("SMILES")
    i_v = hdr.index("PUBLIC___pIC50_hERG_HAMSTER_Cell_Public.csv")
    for row in csv.reader(f):
        if len(row) > i_v and row[i_v]:
            try:
                one.append({"smiles": row[i_s], "y": 1 if float(row[i_v]) >= 5 else 0})
            except Exception:
                pass
cohorts["oneADMET_hERG_hamster"] = ("hERG", build_cohort(one, "smiles", "y"))

for nm, (ep, recs) in cohorts.items():
    ys = np.array([r[1] for r in recs])
    print("%-24s ep=%-5s n=%5d pos=%.3f" % (nm, ep, len(recs), ys.mean() if len(ys) else -1), flush=True)


# ---------- 2. FP helpers and models ----------
def fps(mols):
    Xm = RK.to_np([RK.fp_morgan(m) for m in mols], 2048).astype(np.float32)
    Xc = RK.to_np([RK.fp_maccs(m) for m in mols], 167).astype(np.float32)
    Xd = np.array([RK.desc_vec(m) for m in mols], dtype=np.float64)
    return Xm, Xc, Xd


def max_tanimoto(Xq, Xr):
    dot = Xq @ Xr.T
    pq = Xq.sum(1)[:, None]; pr = Xr.sum(1)[None, :]
    return (dot / (pq + pr - dot + 1e-9)).max(1)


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


def boot_ci(y, p_new, d_new, p_ref, d_ref, costs, B=2000, seed=20261223):
    def cv(p, d, c):
        o = np.where(~d, c, 0.0).astype(float)
        o = np.where(d & (y == 1) & (p == 0), costs[0], o)
        o = np.where(d & (y == 0) & (p == 1), costs[1], o)
        return -o
    U = np.vstack([cv(p_new, d_new, c) - cv(p_ref, d_ref, c) for c in GRID])
    n = len(y); rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(B, n))
    xs = np.array(GRID)
    cs = []
    for b0 in range(0, B, 200):
        bi = idx[b0:b0 + 200]
        v = U[:, bi].mean(2).T
        for row in v:
            b, a = np.polyfit(xs, row, 1)
            if abs(b) > 1e-9:
                cs.append(-a / b)
    if len(cs) < 50:
        return None, None
    return float(np.percentile(cs, 2.5)), float(np.percentile(cs, 97.5))


# ---------- 3. Endpoint pipelines ----------
cache = {}
for ep in ("DILI", "hERG"):
    (mtr, ytr), _ = RK.load_endpoint(ep, "out_ext/tdc_cache")
    rng = np.random.default_rng(0); idx = rng.permutation(len(mtr)); cut = int(0.8 * len(mtr))
    mf = [mtr[i] for i in idx[:cut]]; yf = np.asarray(ytr)[idx[:cut]]
    mc = [mtr[i] for i in idx[cut:]]; yc = np.asarray(ytr)[idx[cut:]]
    Xm_f, Xc_f, Xd_f = fps(mf); Xm_c, Xc_c, Xd_c = fps(mc)
    cache[ep] = dict(mf=mf, yf=yf, mc=mc, yc=yc,
                     Xm_f=Xm_f, Xc_f=Xc_f, Xd_f=Xd_f,
                     Xm_c=Xm_c, Xc_c=Xc_c, Xd_c=Xd_c)
    print("prep TDC", ep, "fit", len(mf), "cal", len(mc), flush=True)

results = {}
rows_csv = []
for nm, (ep, recs) in cohorts.items():
    if not recs:
        print("skip", nm, "no scored compounds"); continue
    E = cache[ep]
    cs_smiles = [r[0] for r in recs]
    y = np.array([r[1] for r in recs])
    s_herg = np.array([r[2] for r in recs])
    s_dili = np.array([r[3] for r in recs])
    score_ai = s_dili if ep == "DILI" else s_herg
    auc_ai = float(roc_auc_score(y, score_ai))
    acc_ai = float(((score_ai >= 0.5) == y).mean())
    pred_ai = (score_ai >= 0.5).astype(int)
    dec_ai = np.ones(len(y), dtype=bool)
    mols = [Chem.MolFromSmiles(s) for s in cs_smiles]
    Xm_e, Xc_e, Xd_e = fps(mols)
    ad_e = max_tanimoto(Xm_e, E["Xm_f"])
    costs = RK.COSTS[ep]
    seed_rows = []
    for seed in range(N_SEED):
        models, sc = RK.fit_sources(E["mf"], E["yf"], seed, RK.MODEL_FAMILY)
        pc = RK.predict_sources(models, sc, E["mc"])
        pt = RK.predict_sources(models, sc, mols)
        calib = {}
        for k, v in pc.items():
            iso = IsotonicRegression(out_of_bounds="clip").fit(v, E["yc"])
            calib[k] = (lambda iso_: (lambda x: iso_.predict(x)))(iso)
        mpc = np.mean(np.vstack([calib[k](pc[k]) for k in pc]), axis=0)
        thr = RK.pick_threshold(mpc, E["yc"], TARGET_RISK, costs)
        st = RK.strategies(pt, ad_e, thr, calib)
        p1, d1 = st["S1_naive_majority"]; p3, d3 = st["S3_calibrated_conformal"]
        p4, d4 = st["S4_full_admission"]
        p1 = np.asarray(p1); d1 = np.asarray(d1); p3 = np.asarray(p3)
        d3 = np.asarray(d3); p4 = np.asarray(p4); d4 = np.asarray(d4)
        c41, _ = cstar(y, p4, d4, p1, d1, costs)
        c43, _ = cstar(y, p4, d4, p3, d3, costs)
        c4ai, _ = cstar(y, p4, d4, pred_ai, dec_ai, costs)
        # mean RF probability AUC (calibrated mean)
        mean_p4 = np.mean(np.vstack([calib[k](pt[k]) for k in pt]), axis=0)
        auc_rf = float(roc_auc_score(y, mean_p4))
        seed_rows.append(dict(seed=seed, auc_rf=round(auc_rf, 4),
                              cov_S3=round(float(d3.mean()), 4), cov_S4=round(float(d4.mean()), 4),
                              risk_S3=round(float((p3[d3] != y[d3]).mean()), 4) if d3.sum() else None,
                              risk_S4=round(float((p4[d4] != y[d4]).mean()), 4) if d4.sum() else None,
                              c41=(round(c41, 4) if c41 is not None else None),
                              c43=(round(c43, 4) if c43 is not None else None),
                              c4ai=(round(c4ai, 4) if c4ai is not None else None),
                              n=int(len(y))))
        if seed == 0:
            ci_lo, ci_hi = boot_ci(y, p4, d4, pred_ai, dec_ai, costs)
            # decomposition
            n_fp_s1 = int(((p1 == 1) & (y == 0)).sum()); n_fn_s1 = int(((p1 == 0) & (y == 1)).sum())
            n_fp_ai = int(((pred_ai == 1) & (y == 0)).sum()); n_fn_ai = int(((pred_ai == 0) & (y == 1)).sum())
            seed0_extra = dict(ci_lo=(round(ci_lo, 4) if ci_lo is not None else None),
                               ci_hi=(round(ci_hi, 4) if ci_hi is not None else None),
                               n_falsePASS_S1=n_fp_s1, n_falseFAIL_S1=n_fn_s1,
                               n_falsePASS_ai=n_fp_ai, n_falseFAIL_ai=n_fn_ai,
                               pred_ai_positive=int(pred_ai.sum()),
                               ad_cov_2d=round(float((ad_e >= RK.AD_THRESHOLD).mean()), 4))
        seed_rows[-1].update(seed0_extra) if seed == 0 else None
    cs41 = [r["c41"] for r in seed_rows if r["c41"] is not None]
    cs43 = [r["c43"] for r in seed_rows if r["c43"] is not None]
    c4ai_list = [r["c4ai"] for r in seed_rows if r["c4ai"] is not None]
    res = dict(cohort=nm, endpoint=ep, n=len(y), pos_rate=round(float(y.mean()), 4),
               admet_ai_auc=round(auc_ai, 4), admet_ai_acc=round(acc_ai, 4),
               rf_auc_median=round(float(np.median([r["auc_rf"] for r in seed_rows])), 4),
               cov_S3_median=round(float(np.median([r["cov_S3"] for r in seed_rows])), 4),
               cov_S4_median=round(float(np.median([r["cov_S4"] for r in seed_rows])), 4),
               risk_S3_median=(round(float(np.median([r["risk_S3"] for r in seed_rows if r["risk_S3"] is not None])), 4)
                               if any(r["risk_S3"] is not None for r in seed_rows) else None),
               risk_S4_median=(round(float(np.median([r["risk_S4"] for r in seed_rows if r["risk_S4"] is not None])), 4)
                               if any(r["risk_S4"] is not None for r in seed_rows) else None),
               c_star_S4_vs_S1=(round(float(np.median(cs41)), 4) if cs41 else None),
               c_star_S4_vs_S3=(round(float(np.median(cs43)), 4) if cs43 else None),
               c_star_S4_vs_admet_ai=(round(float(np.median(c4ai_list)), 4) if c4ai_list else None),
               c4ai_seeds=c4ai_list,
               n_seed=N_SEED,
               seed0=seed_rows[0])
    results[nm] = res
    rows_csv.append(res)
    print("%-24s n=%5d AI_AUC=%.3f RF_AUC=%.3f cov3=%.3f cov4=%.3f c4ai=%s c41=%s c43=%s" % (
        nm, res["n"], res["admet_ai_auc"], res["rf_auc_median"], res["cov_S3_median"], res["cov_S4_median"],
        res["c_star_S4_vs_admet_ai"], res["c_star_S4_vs_S1"], res["c_star_S4_vs_S3"]), flush=True)

json.dump(results, open(os.path.join(OUT, "d1_results.json"), "w"), indent=1, ensure_ascii=False)
with open(os.path.join(OUT, "d1_cohorts.csv"), "w", encoding="utf-8-sig", newline="\n") as f:
    cols = ["cohort", "endpoint", "n", "pos_rate", "admet_ai_auc", "admet_ai_acc", "rf_auc_median",
            "cov_S3_median", "cov_S4_median", "risk_S3_median", "risk_S4_median",
            "c_star_S4_vs_S1", "c_star_S4_vs_S3", "c_star_S4_vs_admet_ai"]
    w = csv.DictWriter(f, fieldnames=cols); w.writeheader()
    for r in rows_csv:
        w.writerow({k: r.get(k, "") for k in cols})
print("saved d1_results.json, d1_cohorts.csv")
