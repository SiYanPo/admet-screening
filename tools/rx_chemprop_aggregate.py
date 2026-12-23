# -*- coding: utf-8 -*-
"""Aggregate the 39 standalone Chemprop points (13 endpoints x 3 seeds) into S46.
Reports mean±SD across seeds; flags below-chance seeds and low-epoch (early-stop) runs.
"""
import os, json, csv, glob, numpy as np
OUT = "out_audit/rx_chemprop_v9"
EPS = ["hERG","DILI","BBB_Martins","Ames","CYP3A4_Veith","CYP2D6_Veith","CYP2C9_Veith",
       "PGP_Broccatelli","Bioavailability_MA","HIA_Hou","CYP3A4_Substrate_CarbonMangels",
       "CYP2D6_Substrate_CarbonMangels","CYP2C9_Substrate_CarbonMangels"]
rows = []
for ep in EPS:
    pts = []
    for s in range(3):
        p = os.path.join(OUT, "%s_%d.json" % (ep, s))
        if os.path.exists(p):
            pts.append(json.load(open(p)))
    if not pts:
        continue
    auc = np.array([x["auc"] for x in pts]); cp = np.array([x["c_star_S4_vs_CP"] for x in pts if x["c_star_S4_vs_CP"] is not None])
    acc = np.array([x["acc"] for x in pts]); epchs = [x["epoch"] for x in pts]
    rows.append(dict(endpoint=ep, n_test=pts[0]["n_test"], n_train=pts[0].get("n_train", 0),
                     n_seeds=len(pts), auc_mean=round(float(auc.mean()),4), auc_sd=round(float(auc.std()),4),
                     acc_mean=round(float(acc.mean()),4),
                     c_star_S4_vs_CP=round(float(np.median(cp)),4) if len(cp) else None,
                     c_star_S4_vs_S1=pts[0]["c_star_S4_vs_S1"],
                     epochs=epchs, n_below_chance=int((auc<0.5).sum())))
json.dump(rows, open(OUT + "/per_endpoint.json","w"), indent=1)
cols = ["endpoint","n_test","n_train","n_seeds","chemprop_auc_mean","chemprop_auc_sd",
        "chemprop_accuracy","c_star_S4_vs_Chemprop","c_star_S4_vs_S1","n_below_chance_seeds"]
with open(OUT + "/S46_chemprop_baseline.csv","w",encoding="utf-8-sig",newline="\n") as f:
    w=csv.writer(f); w.writerow(cols)
    for r in rows:
        w.writerow([r["endpoint"],r["n_test"],r["n_train"],r["n_seeds"],r["auc_mean"],r["auc_sd"],
                    r["acc_mean"],r["c_star_S4_vs_CP"],r["c_star_S4_vs_S1"],r["n_below_chance"]])
for r in rows:
    print("%-32s n=%d auc=%.3f±%.3f acc=%.3f c*(S4-CP)=%+.3f below=%d epochs=%s"%(
        r["endpoint"],r["n_seeds"],r["auc_mean"],r["auc_sd"],r["acc_mean"],
        r["c_star_S4_vs_CP"] or 0,r["n_below_chance"],r["epochs"]))
print("rows",len(rows))
