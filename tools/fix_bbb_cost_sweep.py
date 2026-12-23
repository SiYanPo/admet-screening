# -*- coding: utf-8 -*-
"""Recompute the BBB cost sweep with BBB's own triple (3,1,c) and update:
  out_keystone_all13/results.json, full_baseline/results_primary.json (BBB utility rows)
  SupplementaryTableS2_full_cost_sweep.csv (BBB rows)
  SourceData Fig3 / Fig6 (BBB rows)
Prints new median deltas at abstain grid for text/legend updates.
"""
import os, sys, json, csv, warnings
import numpy as np

SK = "C:/Users/huawei/.workbuddy/skills/admet-screening/"
sys.path.insert(0, SK)
warnings.filterwarnings("ignore")
import run_keystone as RK

BASE = "D:/WorkBuddy/\u672c\u5730\u6587\u4ef6/2026-11-22-01-17-12/NC\u6295\u7a3f\u5305_2026-12-12/"
EP = "BBB_Martins"
COSTS = RK.COSTS[EP]  # (3.0, 1.0, 0.5)
SEEDS = list(range(20))

CPS = [("ref", COSTS)]
for ca in (0.05, 0.10, 0.20, 0.50, 1.00):
    CPS.append(("abstain=%.2f" % ca, (COSTS[0], COSTS[1], ca)))
for cfp in (2.0, 5.0, 10.0):
    CPS.append(("false_pass=%.1f" % cfp, (cfp, COSTS[1], 0.2)))

STRAT = ["S1_naive_majority", "S2_ad_guard", "S3_calibrated_conformal",
         "S4_full_admission", "S5_uncalibrated_conf"]

(mtr, ytr), (mte, yte) = RK.load_endpoint(EP, "out_ext/tdc_cache")
rng = np.random.default_rng(0); idx = rng.permutation(len(mtr)); cut = int(0.8 * len(mtr))
mf = [mtr[i] for i in idx[:cut]]; yf = ytr[idx[:cut]]
mc = [mtr[i] for i in idx[cut:]]; yc = ytr[idx[cut:]]
ad = RK.knn_ad(mf, mte)

new = {}  # (seed, strategy, cost_point) -> utility
meta = {}  # (seed, strategy) -> (coverage, risk, auc)
for seed in SEEDS:
    models, sc = RK.fit_sources(mf, yf, seed, RK.MODEL_FAMILY)
    pc = RK.predict_sources(models, sc, mc)
    pt = RK.predict_sources(models, sc, mte)
    calib = {}
    for k, v in pc.items():
        iso = __import__("sklearn.isotonic", fromlist=["IsotonicRegression"]).IsotonicRegression(
            out_of_bounds="clip").fit(v, yc)
        calib[k] = (lambda iso_: (lambda x: iso_.predict(x)))(iso)
    mean_cal = np.mean(np.vstack([calib[k](pc[k]) for k in pc]), axis=0)
    thr = RK.pick_threshold(mean_cal, yc, 0.15, COSTS)
    mean_p_cal = np.mean(np.vstack([pc[k] for k in pc]), axis=0)
    thr_raw = RK.pick_threshold(mean_p_cal, yc, 0.15, COSTS)
    st = RK.strategies(pt, ad, thr, calib, thr_raw=thr_raw)
    mean_pc_te = np.mean(np.vstack([calib[k](pt[k]) for k in pt]), axis=0)
    from sklearn.metrics import roc_auc_score
    auc = round(float(roc_auc_score(yte, mean_pc_te)), 4)
    for sname in STRAT:
        pred, dec = st[sname]
        cov = round(float(dec.mean()), 3)
        risk = round(float(np.mean(pred[dec] != yte[dec])), 3) if dec.sum() else None
        thr_use = round(float(thr_raw if sname.startswith("S5") else thr), 3)
        meta[(seed, sname)] = (cov, risk, auc, thr_use)
        for cp, costs in CPS:
            new[(seed, sname, cp)] = round(float(RK.utility(yte, pred, dec, costs)), 4)

# ---- update results json files ----
for f in [SK + "out_keystone_all13/results.json",
          "D:/WorkBuddy/\u672c\u5730\u6587\u4ef6/2026-11-22-01-17-12/full_baseline/results_primary.json"]:
    d = json.load(open(f))
    n_upd = 0; bad = 0
    for r in d["per_run"]:
        if r["endpoint"] != EP:
            continue
        key = (r["seed"], r["strategy"], r["cost_point"])
        if key not in new:
            continue
        r["utility"] = new[key]; n_upd += 1
        m = meta.get((r["seed"], r["strategy"]))
        if m:
            if abs(float(r["coverage"]) - m[0]) > 1e-6:
                bad += 1
            r["coverage"] = m[0]; r["risk_decided"] = m[1]; r["auc"] = m[2]
            r["abstain_threshold"] = m[3]
    json.dump(d, open(f, "w"))
    print("updated", f, "rows", n_upd, "coverage mismatches(was)", bad)

# ---- new S2 / SourceData rows ----
def exact_p(deltas):
    def sums(v):
        s = np.zeros(1)
        for x in v:
            s = np.concatenate([s + x, s - x])
        return s
    d = np.asarray(deltas, float); d = d[np.abs(d) > 1e-12]
    if len(d) == 0:
        return 1.0
    T = abs(d.sum()); h = len(d) // 2
    sa = sums(d[:h]); sb = sums(d[h:]); sb.sort(); thr = T - 1e-10; tot = 0
    for a in sa:
        tot += np.searchsorted(sb, -thr - a, side="right") + (len(sb) - np.searchsorted(sb, thr - a, side="left"))
    return tot / (2 ** len(d))


def fmt(p):
    if p < 1e-4:
        return "%.2e" % p
    return ("%.6g" % p)


def vals(cp, comp):
    a, b = comp.split("-")
    na = {"S1": "S1_naive_majority", "S3": "S3_calibrated_conformal", "S4": "S4_full_admission"}[a]
    nb = {"S1": "S1_naive_majority", "S3": "S3_calibrated_conformal", "S4": "S4_full_admission"}[b]
    da = np.array([new[(s, na, cp)] for s in SEEDS]); db = np.array([new[(s, nb, cp)] for s in SEEDS])
    return da - db


cols = ["endpoint", "cost_point", "comparison", "n_seeds", "median_delta_u", "q1", "q3",
        "positive_seeds", "exact_p", "c_false_PASS", "cstar_over_cFP_note"]
newrows = []
for cp, _ in CPS:
    for comp in ["S4-S1", "S3-S1", "S4-S3"]:
        dl = vals(cp, comp)
        newrows.append([EP, cp, comp, 20, str(round(float(np.median(dl)), 4)),
                        str(round(float(np.percentile(dl, 25)), 4)),
                        str(round(float(np.percentile(dl, 75)), 4)),
                        str(int((dl > 0).sum())), fmt(exact_p(dl)), str(COSTS[0]),
                        "(only meaningful for c* tables; cost point here is %s)" % cp])
print("new rows sample:", newrows[3:6])
for cp in ["ref", "abstain=0.05", "abstain=0.10", "abstain=0.20", "abstain=0.50", "abstain=1.00"]:
    dl = vals(cp, "S4-S1")
    print("S4-S1 %-14s median %+.4f q1 %+.4f q3 %+.4f pos %d" % (cp, np.median(dl), np.percentile(dl, 25), np.percentile(dl, 75), (dl > 0).sum()))

# write S2 CSV: replace BBB rows
p2 = BASE + "03_\u8865\u5145\u6750\u6599/SupplementaryTableS2_full_cost_sweep.csv"
rows = list(csv.reader(open(p2, encoding="utf-8-sig")))
hdr = rows[0]; keep = [r for r in rows[1:] if r[0] != EP]
# preserve ordering: hERG, DILI, BBB -> just append BBB rows at end (acceptable) or sort by endpoint order
order = {"hERG": 0, "DILI": 1, "BBB_Martins": 2}
allr = keep + newrows
allr.sort(key=lambda r: (order.get(r[0], 9), CPS_ORDER.get(r[1], 99) if False else 0, r[1], r[2]))
# simpler stable: keep original approach: sort by endpoint, then original cost order list, then comparison
cp_order = {cp: i for i, (cp, _) in enumerate(CPS)}
allr = keep + newrows
allr.sort(key=lambda r: (order.get(r[0], 9), cp_order.get(r[1], 99), r[2]))
with open(p2, "w", encoding="utf-8-sig", newline="\n") as f:
    w = csv.writer(f); w.writerow(hdr); w.writerows(allr)
print("S2 rewritten rows", len(allr))

json.dump(newrows, open(SK + "out_audit/bbb_cost_sweep_rows.json", "w"), indent=1)
print("saved newrows")
# SourceData Fig3 & Fig6 replace BBB rows
try:
    import openpyxl
except Exception as e:
    print("no openpyxl here:", e); raise SystemExit(0)
xp = BASE + "02_\u56fe/SourceData.xlsx"
wb = openpyxl.load_workbook(xp)
for sh in ["Fig3", "Fig6"]:
    ws = wb[sh]
    # gather non-BBB rows
    data = [[c.value for c in row] for row in ws.iter_rows(min_row=2)]
    non = [r for r in data if r[0] != EP]
    out = non + newrows
    out.sort(key=lambda r: (order.get(r[0], 9), cp_order.get(r[1], 99), r[2]))
    # delete sheet & rewrite
    idx = wb.sheetnames.index(sh)
    del wb[sh]
    ws2 = wb.create_sheet(sh, idx)
    ws2.append(hdr)
    for r in out:
        ws2.append(r)
    print("SourceData", sh, "rows", len(out))
wb.save(xp)
print("done")
