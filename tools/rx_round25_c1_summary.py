# -*- coding: utf-8 -*-
"""Summarise C1 (round 25): non-nested two-dimensional source-admission strategy."""
import json, os, csv
import numpy as np

OUT = "out_audit/rx_round25_c1"
rows = json.load(open(os.path.join(OUT, "per_seed.json"), encoding="utf-8"))
variants = ["S7a_outlier_drop", "S7b_global_drop", "S4_existing"]
eps = sorted({r["endpoint"] for r in rows})

summary = []
for v in variants:
    for ep in eps:
        rr = [r for r in rows if r["endpoint"] == ep and r["variant"] == v]
        if not rr:
            continue
        def med(k):
            vals = [r[k] for r in rr if r.get(k) is not None]
            return round(float(np.median(vals)), 4) if vals else None
        bidir = sum(1 for r in rr if r["n_only_2d"] > 0 and r["n_only_S3"] > 0)
        cov_win = sum(1 for r in rr if r["cov_2d"] > r["cov_S3"] + 1e-12)
        summary.append(dict(variant=v, endpoint=ep, n_seeds=len(rr),
                            cov_S3=med("cov_S3"), cov_2d=med("cov_2d"), cov_S4=med("cov_S4"),
                            risk_S3=med("risk_S3"), risk_2d=med("risk_2d"),
                            c_star_vs_S3=med("c_star_vs_S3"), c_star_vs_S1=med("c_star_vs_S1"),
                            n_only_2d_med=med("n_only_2d"), n_only_S3_med=med("n_only_S3"),
                            seeds_both_directions=bidir, seeds_cov_gt_S3=cov_win))

with open(os.path.join(OUT, "C1_2d_summary.csv"), "w", encoding="utf-8-sig", newline="\n") as f:
    w = csv.DictWriter(f, fieldnames=list(summary[0].keys())); w.writeheader(); w.writerows(summary)

# gate verdict
verdict = {}
for v in variants:
    rr = [r for r in rows if r["variant"] == v]
    any_cov_gt = sum(1 for r in rr if r["cov_2d"] > r["cov_S3"] + 1e-12)
    any_bidir = sum(1 for r in rr if r["n_only_2d"] > 0 and r["n_only_S3"] > 0)
    tot7 = sum(r["n_only_2d"] for r in rr); tot3 = sum(r["n_only_S3"] for r in rr)
    verdict[v] = dict(seed_rows=len(rr), rows_cov_gt_S3=any_cov_gt, rows_bidirectional=any_bidir,
                      total_only_2d=tot7, total_only_S3=tot3,
                      endpoints_with_cov_gt=len({r["endpoint"] for r in rr if r["cov_2d"] > r["cov_S3"] + 1e-12}),
                      endpoints_with_bidir=len({r["endpoint"] for r in rr if r["n_only_2d"] > 0 and r["n_only_S3"] > 0}))

gate = dict(criterion="cov_2d > cov_S3 OR nonzero bidirectional deviation",
            triggered=bool(verdict["S7a_outlier_drop"]["rows_cov_gt_S3"] > 0 or
                           verdict["S7a_outlier_drop"]["rows_bidirectional"] > 0),
            by_variant=verdict)
json.dump(dict(gate=gate, summary=summary), open(os.path.join(OUT, "c1_summary.json"), "w"), indent=1)

print("variant | endpoints cov> S3 | endpoints bidir | rows cov>S3 | rows bidir | only2d onlyS3")
for v in variants:
    vv = verdict[v]
    print("%-18s %d/13  %d/13  %d  %d  %d %d" % (v, vv["endpoints_with_cov_gt"], vv["endpoints_with_bidir"],
                                                vv["rows_cov_gt_S3"], vv["rows_bidirectional"],
                                                vv["total_only_2d"], vv["total_only_S3"]))
print("GATE triggered:", gate["triggered"])
print()
for s in summary:
    if s["variant"] == "S7a_outlier_drop":
        print("%-32s cov3=%.3f cov2d=%.3f cov4=%.3f c*7a-vs3=%.3f only7a=%.0f only3=%.0f bidir=%d covwin=%d" % (
            s["endpoint"], s["cov_S3"], s["cov_2d"], s["cov_S4"],
            s["c_star_vs_S3"] if s["c_star_vs_S3"] is not None else -9,
            s["n_only_2d_med"], s["n_only_S3_med"], s["seeds_both_directions"], s["seeds_cov_gt_S3"]))
