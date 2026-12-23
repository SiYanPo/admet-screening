# -*- coding: utf-8 -*-
"""P1-2: disagreement-triggered two responses, 3 endpoints x 20 seeds, full audit.

Trigger T = S3-calibrated & in-AD & raw-probability range > 0.30 (the S4 guard).
Response A = abstain (S4 exactly).
Response B = on T, drop the source farthest from the calibrated median and
             re-vote on the remaining two raw probabilities; outside T identical
             to S4 (decisions = S3 & in-AD).
Audit: coverage, decided-set risk, c*(A-S1), c*(B-S1), compound bootstrap CI at
seed 0, and S14-style decomposition of the newly decided trigger compounds.

Outputs:
  out_audit/rx_p1_revote/per_seed.csv
  out_audit/rx_p1_revote/summary.json
  out_audit/rx_p1_revote/audit_seed_decomp.csv
"""
import os, sys, json, warnings
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
warnings.filterwarnings("ignore")
import numpy as np
import run_keystone as RK
from sklearn.isotonic import IsotonicRegression

EPS = ["hERG", "DILI", "BBB_Martins"]
SEEDS = list(range(20))
GRID = [0.02, 0.05, 0.10, 0.20, 0.35, 0.50, 0.75]
OUT = "out_audit/rx_p1_revote"
os.makedirs(OUT, exist_ok=True)
BOOT = 2000
RNG_B = 20261221


def decided_cost(y, p, d, c, costs):
    c_fp_pass, c_fp_fail, _ = costs
    cost = np.where(~d, c, 0.0)
    cost = np.where(d & (y == 1) & (p == 0), c_fp_pass, cost)
    cost = np.where(d & (y == 0) & (p == 1), c_fp_fail, cost)
    return cost


def cstar_root(y, p_new, d_new, p_ref, d_ref, costs):
    """root of mean(cost_ref - cost_new) linear in c (7-point OLS)."""
    diffs = np.vstack([decided_cost(y, p_ref, d_ref, c, costs) - decided_cost(y, p_new, d_new, c, costs)
                       for c in GRID])
    xs = np.array(GRID); ys = -diffs.mean(axis=1)
    b, a = np.polyfit(xs, ys, 1)
    return (float(-a / b) if abs(b) > 1e-9 else None), diffs


def boot_cstar(diffs, B=BOOT):
    xs = np.array(GRID); rb = np.random.default_rng(RNG_B)
    out = []
    for _ in range(B):
        j = rb.integers(0, diffs.shape[1], size=diffs.shape[1])
        yb = -diffs[:, j].mean(axis=1)
        b, a = np.polyfit(xs, yb, 1)
        if abs(b) > 1e-9:
            out.append(-a / b)
    out = np.array(out)
    return float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5)), len(out)


per_seed = []
for ep in EPS:
    costs = RK.COSTS[ep]
    (mtr, ytr), (mte, yte) = RK.load_endpoint(ep, "out_ext/tdc_cache")
    yte = np.asarray(yte)
    rng = np.random.default_rng(0); idx = rng.permutation(len(mtr)); cut = int(0.8 * len(mtr))
    mf = [mtr[i] for i in idx[:cut]]; yf = ytr[idx[:cut]]
    mc = [mtr[i] for i in idx[cut:]]; yc = ytr[idx[cut:]]
    ad = RK.knn_ad(mf, mte)

    for seed in SEEDS:
        models, sc = RK.fit_sources(mf, yf, seed, RK.MODEL_FAMILY)
        pc = RK.predict_sources(models, sc, mc)
        pt = RK.predict_sources(models, sc, mte)
        calib = {}
        for k, v in pc.items():
            iso = IsotonicRegression(out_of_bounds="clip").fit(v, yc)
            calib[k] = (lambda iso_: (lambda x: iso_.predict(x)))(iso)
        mean_cal = np.mean(np.vstack([calib[k](pc[k]) for k in pc]), axis=0)
        thr = RK.pick_threshold(mean_cal, yc, 0.15, costs)
        st = RK.strategies(pt, ad, thr, calib)
        p1, d1 = st["S1_naive_majority"]; p1 = np.asarray(p1); d1 = np.asarray(d1)
        p3, d3 = st["S3_calibrated_conformal"]; p3 = np.asarray(p3); d3 = np.asarray(d3)
        p4, d4 = st["S4_full_admission"]; p4 = np.asarray(p4); d4 = np.asarray(d4)
        P = np.vstack([pt[k] for k in pt]).T
        Pc = np.vstack([calib[k](pt[k]) for k in pt]).T
        mean_pc = Pc.mean(axis=1)
        in_ad = ad >= RK.AD_THRESHOLD
        trigger = d3 & in_ad & ((P.max(1) - P.min(1)) > 0.30)  # == d3&in_ad minus S4
        # sanity: S4 should equal (d3 & in_ad & ~trigger_raw)
        disagree_raw = (P.max(1) - P.min(1)) > 0.30
        assert np.array_equal(d4, (d3 & in_ad & ~disagree_raw)), "S4 definition mismatch"
        # Response B: drop farthest source from calibrated median, re-vote raw majority on remaining two
        med = np.median(Pc, axis=1, keepdims=True)
        drop_idx = np.argmax(np.abs(Pc - med), axis=1)
        pdrop = np.zeros(len(yte), dtype=int)
        keys = list(pt)
        for j in range(len(yte)):
            keep = [t for t in range(3) if t != drop_idx[j]]
            pdrop[j] = 1 if (P[j, keep] >= 0.5).sum() >= 1 else 0
        dB = (d3 & in_ad).copy()
        pB = np.where(disagree_raw, pdrop, p4)
        # build c* and diffs (u(S4)-u(S1); u(B)-u(S1))
        c4, D4 = cstar_root(yte, p4, d4, p1, d1, costs)
        cB, DB = cstar_root(yte, pB, dB, p1, d1, costs)
        c43, _D43 = cstar_root(yte, p4, d4, p3, d3, costs)
        cB3, _DB3 = cstar_root(yte, pB, dB, p3, d3, costs)
        dset3ad = d3 & in_ad
        sp_ = (P.max(1) - P.min(1))[dset3ad]
        sp_max_on_d3ad = float(sp_.max()) if len(sp_) else float("nan")
        sp_med_on_d3ad = float(np.median(sp_)) if len(sp_) else float("nan")
        risk4 = float(np.mean(p4[d4] != yte[d4])) if d4.sum() else np.nan
        riskB = float(np.mean(pB[dB] != yte[dB])) if dB.sum() else np.nan
        new = trigger & dB
        risk_new = float(np.mean(pB[new] != yte[new])) if new.sum() else np.nan
        row = dict(endpoint=ep, seed=seed, n=int(len(yte)),
                   cov_S1=1.0, cov_S4=round(float(d4.mean()), 4), cov_B=round(float(dB.mean()), 4),
                   risk_S1=round(float(np.mean(p1 != yte)), 4),
                   risk_S4=round(risk4, 4), risk_B=round(riskB, 4),
                   n_trigger=int(trigger.sum()), n_new_decided=int(new.sum()),
                   risk_new=round(risk_new, 4) if not np.isnan(risk_new) else "",
                   c_star_S4=round(c4, 4) if c4 is not None else "",
                   c_star_B=round(cB, 4) if cB is not None else "",
                   c_star_S4_vs_S3=round(c43, 4) if c43 is not None else "",
                   c_star_B_vs_S3=round(cB3, 4) if cB3 is not None else "",
                   n_dec3_AD=int(dset3ad.sum()),
                   spread_max_on_dec3_AD=(round(sp_max_on_d3ad, 4) if len(sp_) else ""),
                   spread_med_on_dec3_AD=(round(sp_med_on_d3ad, 4) if len(sp_) else ""))
        per_seed.append(row)
        if seed == 0:
            # save diffs for CI and decomposition
            lo4, hi4, nb4 = boot_cstar(D4)
            loB, hiB, nbB = boot_cstar(DB)
            ci = dict(endpoint=ep, c_star_S4=round(c4, 4), ci_S4=[round(lo4, 4), round(hi4, 4)],
                      c_star_B=round(cB, 4), ci_B=[round(loB, 4), round(hiB, 4)], B=BOOT)
            json.dump(ci, open(os.path.join(OUT, "audit_ci_%s.json" % ep), "w"), indent=1)
            ci3 = dict(endpoint=ep, c43=round(c43, 4) if c43 is not None else None,
                       cB3=round(cB3, 4) if cB3 is not None else None)
            json.dump(ci3, open(os.path.join(OUT, "audit_s3_%s.json" % ep), "w"), indent=1)
            # S14-style decomposition (seed 0): groups by (d4, dB)
            sets = {
                "S4 retained (B retained too)": d4 & dB,
                "S4 abstains, B decides (trigger response)": (~d4) & dB,
                "both abstain": (~d4) & (~dB),
            }
            rowsd = []
            for nm, mask in sets.items():
                n_ = int(mask.sum())
                errB = int(((pB != yte) & mask).sum())
                errS1 = int(((p1 != yte) & mask).sum())
                rowsd.append(dict(endpoint=ep, set=nm, n=n_,
                                  B_error_rate=round(errB / n_, 4) if n_ else "",
                                  n_B_errors=errB,
                                  S1_error_rate=round(errS1 / n_, 4) if n_ else "",
                                  n_S1_errors=errS1))
            ad_ = dict(endpoint=ep, seed=0, rows=rowsd)
            json.dump(ad_, open(os.path.join(OUT, "audit_decomp_%s.json" % ep), "w"), indent=1)
        print(ep, seed, "cov4", row["cov_S4"], "covB", row["cov_B"], "c4", row["c_star_S4"], "cB", row["c_star_B"])

json.dump(per_seed, open(os.path.join(OUT, "per_seed.json"), "w"), indent=1)
print("done", len(per_seed))
