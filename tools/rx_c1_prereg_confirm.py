# -*- coding: utf-8 -*-
"""Frozen execution script for the C1 out-of-family confirmatory test.

Pre-registration scope:
  - 14 sealed binary toxicity endpoints (12 Tox21 assays + ClinTox + Skin_Reaction)
    with Murcko-scaffold-disjoint train_val/test partitions fixed before execution.
  - Variants S7a (per-compound outlier drop) and S7b (endpoint-level worst-source drop),
    evaluated against S3 calibrated abstention and S4 on 20 seeds (0..19).
  - Refuses to run confirmatory endpoints unless a verified pre-execution
    ANCHOR_RECEIPT.json exists (Zenodo protocol DOI + RFC3161 token + file hashes).

Modes:
  --verify-only   : check protocol/manifest/split/receipt hashes and exit (no training).
  --smoke-dev     : development-only smoke test on hERG seeds 0,1; asserts exact match
                    with round-25 post-hoc S54 outputs (never touches confirmatory splits).
  (no flag)       : run full confirmatory test once; stdout prints progress counts only
                    (no metrics) until the single final unblinded summary is written.
"""
import os, sys, json, csv, time, hashlib, argparse, warnings
from concurrent.futures import ProcessPoolExecutor, as_completed

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
warnings.filterwarnings("ignore")
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import RidgeClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import roc_auc_score
from rdkit import Chem
import run_keystone as RK

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.environ.get("C1_PREREG_DIR", os.path.join(REPO_ROOT, "prereg", "c1_confirm"))
PROTOCOL_MD = os.path.join(DATA_DIR, "C1_CONFIRMATORY_PROTOCOL.md")
ANCHOR_RECEIPT = os.path.join(DATA_DIR, "ANCHOR_RECEIPT.json")
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   "out_audit", "rx_c1_prereg_confirm")
S54_DEV_JSON = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            "out_audit", "rx_round25_c1", "per_seed.json")

GRID = [0.02, 0.05, 0.10, 0.20, 0.35, 0.50, 0.75]
TAU = 0.30
TARGET_RISK = 0.15
COSTS_TOX = (5.0, 1.0, 0.5)
SEEDS = list(range(20))
B_UTILITY = 4000
B_PVAL = 10000
UTILITY_C = 0.10
FLOOR_COV = 0.05
FLOOR_NDEC = 30
MIN_ENDPOINTS = 8   # >=8 of 14 required for majority generalisation claim
MIN_FIXED_THR_BIDIR = 3


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fps_from_mols(mols):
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


def run_seed_eval(m_tr, y_tr, m_te, y_te, seed, costs, do_bootstrap):
    """Identical core math to rx_round25_c1_nested2d.py, extended with fixed-threshold decomposition."""
    rng = np.random.default_rng(0)
    idx = rng.permutation(len(m_tr))
    cut = int(0.8 * len(m_tr))
    mf = [m_tr[i] for i in idx[:cut]]; yf = y_tr[idx[:cut]]
    mc = [m_tr[i] for i in idx[cut:]]; yc = y_tr[idx[cut:]]
    Xm_f, Xc_f, Xd_f = fps_from_mols(mf)
    Xm_c, Xc_c, Xd_c = fps_from_mols(mc)
    Xm_t, Xc_t, Xd_t = fps_from_mols(m_te)
    ad_t = max_tanimoto(Xm_t, Xm_f)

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
    p1, d1 = st["S1_naive_majority"]
    p3, d3 = st["S3_calibrated_conformal"]
    p4, d4 = st["S4_full_admission"]
    p1 = np.asarray(p1); d1 = np.asarray(d1); p3 = np.asarray(p3)
    d3 = np.asarray(d3); p4 = np.asarray(p4); d4 = np.asarray(d4)

    m_cal_a, _ = admit_percompound(Q_cal, P_raw_cal)
    m_te_a, _ = admit_percompound(Q_te, P_raw_te)
    thr_a = RK.pick_threshold(m_cal_a, yc, TARGET_RISK, costs)
    pred7a = (m_te_a >= 0.5).astype(int); dec7a = m_te_a >= thr_a

    aucs = {k: roc_auc_score(yc, pc[k]) for k in names}
    worst = min(aucs, key=aucs.get)
    keep = [k for k in names if k != worst]
    m_cal_b = np.mean([calib[k](pc[k]) for k in keep], axis=0)
    m_te_b = np.mean([calib[k](pt[k]) for k in keep], axis=0)
    thr_b = RK.pick_threshold(m_cal_b, yc, TARGET_RISK, costs)
    pred7b = (m_te_b >= 0.5).astype(int); dec7b = m_te_b >= thr_b

    out = []
    # Keep per-compound utility vectors at c=UTILITY_C for each variant and S3 to pool later
    per_comp = {}
    for name, pred, dec, score in [
            ("S7a_outlier_drop", pred7a, dec7a, m_te_a),
            ("S7b_global_drop", pred7b, dec7b, m_te_b)]:
        c3, du3 = cstar(y_te, pred, dec, p3, d3, costs)
        c1, _ = cstar(y_te, pred, dec, p1, d1, costs)
        # fixed-threshold non-nesting: S7 score decided at S3's frozen threshold thr
        dec_fixed = score >= thr
        only7_fixed = int((dec_fixed & ~d3).sum())
        only3_fixed = int((d3 & ~dec_fixed).sum())
        r = dict(endpoint=None, seed=int(seed), variant=name, n=int(len(y_te)),
                 thr_S3=float(thr), cov_S3=float(d3.mean()), cov_2d=float(dec.mean()),
                 c_star_vs_S3=(float(c3) if c3 is not None else None),
                 c_star_vs_S1=(float(c1) if c1 is not None else None),
                 du_vs_S3_at_010=float(du3),
                 n_only_2d=int((dec & ~d3).sum()), n_only_S3=int((d3 & ~dec).sum()),
                 n_only_2d_fixed_thr=only7_fixed, n_only_S3_fixed_thr=only3_fixed,
                 n_agree_dec_fixed_thr=int((dec_fixed & d3).sum()),
                 worst_source=str(worst) if name == "S7b_global_drop" else "")
        out.append(r)
        # per-compound utility delta at UTILITY_C: U_new - U_ref (positive = better)
        def u_comp(pred_, dec_):
            cost = np.where(~dec_, UTILITY_C, 0.0).astype(float)
            cost = np.where(dec_ & (y_te == 1) & (pred_ == 0), costs[0], cost)
            cost = np.where(dec_ & (y_te == 0) & (pred_ == 1), costs[1], cost)
            return -cost
        per_comp[name] = u_comp(pred, dec) - u_comp(p3, d3)
    # S4 descriptive baseline
    c43, du43 = cstar(y_te, p4, d4, p3, d3, costs)
    out.append(dict(endpoint=None, seed=int(seed), variant="S4_existing", n=int(len(y_te)),
                    thr_S3=float(thr), cov_S3=float(d3.mean()), cov_2d=float(d4.mean()),
                    c_star_vs_S3=(float(c43) if c43 is not None else None),
                    c_star_vs_S1=None, du_vs_S3_at_010=float(du43),
                    n_only_2d=int((d4 & ~d3).sum()), n_only_S3=int((d3 & ~d4).sum()),
                    n_only_2d_fixed_thr=int((d4 & ~d3).sum()), n_only_S3_fixed_thr=int((d3 & ~d4).sum()),
                    n_agree_dec_fixed_thr=int((d4 & d3).sum()),
                    worst_source=""))
    return out, per_comp


def endpoint_worker(ep, split_csv, do_bootstrap=True):
    t0 = time.time()
    import pandas as pd
    df = pd.read_csv(split_csv)
    tr = df[df["partition"] == "train_val"]
    te = df[df["partition"] == "test"]
    pairs_tr = [(Chem.MolFromSmiles(str(s)), int(y)) for s, y in zip(tr["canonical_smiles"], tr["Y"])]
    pairs_tr = [(m, y) for m, y in pairs_tr if m is not None]
    m_tr = [p[0] for p in pairs_tr]; y_tr = np.array([p[1] for p in pairs_tr], dtype=int)
    pairs_te = [(Chem.MolFromSmiles(str(s)), int(y)) for s, y in zip(te["canonical_smiles"], te["Y"])]
    pairs_te = [(m, y) for m, y in pairs_te if m is not None]
    m_te = [p[0] for p in pairs_te]; y_te = np.array([p[1] for p in pairs_te], dtype=int)

    rows = []
    u_deltas = {"S7a_outlier_drop": [], "S7b_global_drop": []}
    for seed in SEEDS:
        rr, pc = run_seed_eval(m_tr, y_tr, m_te, y_te, seed, COSTS_TOX, do_bootstrap)
        for r in rr:
            r["endpoint"] = ep
        rows.extend(rr)
        for v in u_deltas:
            u_deltas[v].append(pc[v])

    ep_idx = sorted(EPS14).index(ep)
    summary = []
    for v_idx, v in enumerate(["S7a_outlier_drop", "S7b_global_drop"]):
        vr = [r for r in rows if r["variant"] == v]
        d_compound = np.mean(np.vstack(u_deltas[v]), axis=0)  # mean over 20 seeds per compound
        G = float(d_compound.mean())
        seed = 20261223 + 100 * ep_idx + v_idx
        rng = np.random.default_rng(seed)
        n = len(d_compound)
        boots = np.zeros(B_UTILITY)
        for b0 in range(0, B_UTILITY, 200):
            bi = rng.integers(0, n, size=(min(200, B_UTILITY - b0), n))
            boots[b0:b0 + len(bi)] = d_compound[bi].mean(axis=1)
        lo, hi = np.percentile(boots, [2.5, 97.5])
        p_tail_pos = (int(np.sum(boots <= 0.0)) + 1) / (B_UTILITY + 1)
        p_tail_neg = (int(np.sum(boots >= 0.0)) + 1) / (B_UTILITY + 1)
        p_raw = min(1.0, 2.0 * min(p_tail_pos, p_tail_neg))
        cov_med = float(np.median([r["cov_2d"] for r in vr]))
        ndec_med = float(np.median([r["cov_2d"] * r["n"] for r in vr]))
        fixed_bidir_rate = float(np.mean([
            (r["n_only_2d_fixed_thr"] >= MIN_FIXED_THR_BIDIR and r["n_only_S3_fixed_thr"] >= MIN_FIXED_THR_BIDIR)
            for r in vr]))
        fixed_bidir_seeds = sum(1 for r in vr if r["n_only_2d_fixed_thr"] >= MIN_FIXED_THR_BIDIR and r["n_only_S3_fixed_thr"] >= MIN_FIXED_THR_BIDIR)
        both_dir_rethr = sum(1 for r in vr if r["n_only_2d"] > 0 and r["n_only_S3"] > 0)
        cov_win = sum(1 for r in vr if r["cov_2d"] > r["cov_S3"] + 1e-12)
        cstars = [r["c_star_vs_S3"] for r in vr if r["c_star_vs_S3"] is not None]
        floor_ok = (cov_med >= FLOOR_COV and ndec_med >= FLOOR_NDEC)
        summary.append(dict(
            endpoint=ep, variant=v, n_test=int(len(y_te)), n_seeds=len(vr),
            G_mean_seed_averaged=G, G_ci_lo=float(lo), G_ci_hi=float(hi), p_raw=p_raw,
            cov_S3_med=float(np.median([r["cov_S3"] for r in vr])), cov_V_med=cov_med,
            n_decided_V_med=ndec_med, risk_floor_ok=bool(floor_ok),
            du_vs_S3_at_010_med=float(np.median([r["du_vs_S3_at_010"] for r in vr])),
            c_star_vs_S3_med=(float(np.median(cstars)) if cstars else None),
            fixed_thr_bidir_pass_seeds=fixed_bidir_seeds, fixed_thr_bidir_rate=fixed_bidir_rate,
            fixed_thr_bidir_endpoint_pass=bool(fixed_bidir_rate >= 0.5),
            rethr_both_dir_seeds=both_dir_rethr, rethr_cov_gt_S3_seeds=cov_win,
            fixed_thr_onlyV_med=float(np.median([r["n_only_2d_fixed_thr"] for r in vr])),
            fixed_thr_onlyS3_med=float(np.median([r["n_only_S3_fixed_thr"] for r in vr])),
            runtime_sec=round(time.time() - t0, 2)))
    return rows, summary


def holm_adjust(pvals):
    m = len(pvals)
    order = sorted(range(m), key=lambda i: pvals[i])
    adj = [0.0] * m
    running = 0.0
    for rank, idx in enumerate(order):
        val = min(1.0, (m - rank) * pvals[idx])
        running = max(running, val)
        adj[idx] = running
    return adj


EPS14 = sorted([
    "ClinTox", "Skin_Reaction",
    "Tox21_NR-AR", "Tox21_NR-AR-LBD", "Tox21_NR-AhR", "Tox21_NR-Aromatase",
    "Tox21_NR-ER", "Tox21_NR-ER-LBD", "Tox21_NR-PPAR-gamma", "Tox21_SR-ARE",
    "Tox21_SR-ATAD5", "Tox21_SR-HSE", "Tox21_SR-MMP", "Tox21_SR-p53"])


def check_anchors_and_hashes():
    manifest_path = os.path.join(DATA_DIR, "DATASET_MANIFEST.csv")
    if not os.path.isfile(manifest_path):
        raise SystemExit("FATAL: dataset manifest missing")
    import pandas as pd
    man = pd.read_csv(manifest_path).set_index("endpoint")
    for ep in EPS14:
        fp = os.path.join(DATA_DIR, f"split_{ep}.csv")
        got = sha256_file(fp)
        exp = str(man.loc[ep, "sha256"])
        if got != exp:
            raise SystemExit(f"FATAL: split hash mismatch for {ep}: {got} != {exp}")
    if "--smoke-dev" in sys.argv:
        return man, "smoke_dev_skip_receipt"
    if not os.path.isfile(PROTOCOL_MD):
        raise SystemExit("FATAL: protocol file missing")
    if "--verify-only" in sys.argv and not os.path.isfile(ANCHOR_RECEIPT):
        return man, "splits_verified_no_receipt"
    if not os.path.isfile(ANCHOR_RECEIPT):
        raise SystemExit("FATAL: ANCHOR_RECEIPT.json absent; confirmatory execution forbidden")
    rec = json.load(open(ANCHOR_RECEIPT, encoding="utf-8"))
    if sha256_file(PROTOCOL_MD) != rec.get("protocol_sha256"):
        raise SystemExit("FATAL: protocol file hash differs from ANCHOR_RECEIPT")
    if sha256_file(os.path.abspath(__file__)) != rec.get("script_sha256"):
        raise SystemExit("FATAL: script file hash differs from ANCHOR_RECEIPT (code changed after freeze)")
    if not rec.get("zenodo_protocol_doi_verified"):
        raise SystemExit("FATAL: pre-execution Zenodo protocol DOI not verified in receipt")
    if not rec.get("rfc3161_token_file") or not os.path.isfile(rec["rfc3161_token_file"]):
        raise SystemExit("FATAL: RFC3161 timestamp token file missing")
    return man, rec


def smoke_dev():
    df = None
    from adt.tdc_local import load_split
    d = load_split("out_ext/tdc_cache", "hERG")
    # Match S54 exact RK.load_endpoint order
    (mtr, ytr), (mte, yte) = RK.load_endpoint("hERG", "out_ext/tdc_cache")
    dev_s54 = json.load(open(S54_DEV_JSON, encoding="utf-8"))
    mismatches = []
    for seed in [0, 1]:
        rr, _ = run_seed_eval(mtr, ytr, mte, yte, seed, RK.COSTS["hERG"], False)
        for r in rr:
            r["endpoint"] = "hERG"
            ref = [x for x in dev_s54 if x["endpoint"] == "hERG" and x["seed"] == seed and x["variant"] == r["variant"]][0]
            for k in ["cov_S3", "cov_2d", "n_only_2d", "n_only_S3"]:
                a = round(float(r[k]), 4) if isinstance(r[k], float) else r[k]
                if a != ref[k]:
                    mismatches.append((seed, r["variant"], k, a, ref[k]))
    print("smoke-dev mismatches vs S54:", mismatches)
    if mismatches:
        raise SystemExit("SMOKE FAILED: self-contained math diverges from S54")
    print("SMOKE PASSED: exact match on hERG seeds 0,1 vs S54 for S7a, S7b, S4.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--verify-only", action="store_true")
    ap.add_argument("--smoke-dev", action="store_true")
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    man, rec_info = check_anchors_and_hashes()
    if a.verify_only:
        print("VERIFY-ONLY OK:", rec_info if isinstance(rec_info, str) else "receipt verified")
        return
    os.makedirs(OUT, exist_ok=True)
    if a.smoke_dev:
        smoke_dev()
        return

    # Confirmatory single run: no metrics printed before final summary written
    t0 = time.time()
    all_rows, all_summary = [], []
    with ProcessPoolExecutor(max_workers=a.workers) as ex:
        futs = {ex.submit(endpoint_worker, ep, os.path.join(DATA_DIR, f"split_{ep}.csv"), True): ep for ep in EPS14}
        done = 0
        for fut in as_completed(futs):
            rr, ss = fut.result()
            all_rows.extend(rr)
            all_summary.extend(ss)
            done += 1
            print(f"progress: {done}/{len(EPS14)} endpoints complete (elapsed {time.time()-t0:.0f}s)", flush=True)

    # Holm family across all 28 utility tests (14 endpoints x 2 variants)
    pvals = [s["p_raw"] for s in all_summary]
    padj = holm_adjust(pvals)
    for s, pa in zip(all_summary, padj):
        s["p_holm_28"] = float(pa)
        s["utility_endpoint_pass"] = bool(pa <= 0.05 and s["G_mean_seed_averaged"] > 0 and s["risk_floor_ok"])

    verdict = {}
    for v in ["S7a_outlier_drop", "S7b_global_drop"]:
        ss = [s for s in all_summary if s["variant"] == v]
        n_u = sum(1 for s in ss if s["utility_endpoint_pass"])
        n_h = sum(1 for s in ss if s["fixed_thr_bidir_endpoint_pass"])
        hu = n_u >= MIN_ENDPOINTS
        hh = n_h >= MIN_ENDPOINTS
        if hu and hh: code = "A"
        elif hh and not hu: code = "B"
        elif hu and not hh: code = "C"
        else: code = "D"
        verdict[v] = dict(endpoints_utility_pass=n_u, endpoints_fixed_thr_struct_pass=n_h,
                          H_utility_supported=bool(hu), H_struct_supported=bool(hh),
                          outcome_code=code)

    all_rows.sort(key=lambda r: (r["endpoint"], r["variant"], r["seed"]))
    all_summary.sort(key=lambda s: (s["endpoint"], s["variant"]))
    payload = dict(
        executed_at_unix=int(time.time()), runtime_seconds=round(time.time() - t0, 2),
        protocol_sha256=rec_info["protocol_sha256"], script_sha256=rec_info["script_sha256"],
        protocol_zenodo_doi=rec_info.get("zenodo_protocol_doi"),
        anchor_receipt=rec_info, verdicts=verdict,
        utility_family_size=28, holm_alpha=0.05, utility_c=UTILITY_C,
        costs=COSTS_TOX, floor_cov=FLOOR_COV, floor_ndec=FLOOR_NDEC,
        summary=all_summary, per_seed=all_rows)
    with open(os.path.join(OUT, "c1_confirmatory_result.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(payload, f, indent=1, ensure_ascii=False)
    cols = list(all_rows[0].keys())
    with open(os.path.join(OUT, "C1_confirm_per_seed.csv"), "w", encoding="utf-8-sig", newline="\n") as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader()
        for r in all_rows: w.writerow(r)
    with open(os.path.join(OUT, "C1_confirm_summary.csv"), "w", encoding="utf-8-sig", newline="\n") as f:
        w = csv.DictWriter(f, fieldnames=list(all_summary[0].keys())); w.writeheader()
        for s in all_summary: w.writerow(s)
    # Only now print unblinded summary
    print("UNBLINDED RESULT:", json.dumps(verdict, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
