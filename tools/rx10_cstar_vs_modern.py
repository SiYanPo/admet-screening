# -*- coding: utf-8 -*-
"""RX-10 第二步：admet_ai 作为现代强基线，重解 c*（S4 vs admet_ai）。"""
import os, sys, json, csv
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import warnings; warnings.filterwarnings("ignore")
import numpy as np
from sklearn.metrics import roc_auc_score

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCORES = os.path.join(ROOT, "out_audit/rx10_modern/admet_ai_scores.csv")
A1DIR = os.path.join(ROOT, "out_audit/a1_mechanism")
GRID = [0.02, 0.05, 0.1, 0.2, 0.35, 0.5]
COSTS = {"hERG": (5.0, 1.0, 0.5), "DILI": (5.0, 1.0, 0.5), "BBB_Martins": (3.0, 1.0, 0.5)}


def main():
    rows = list(csv.DictReader(open(SCORES, encoding="utf-8")))
    by_ep = {}
    for r in rows:
        by_ep.setdefault(r["endpoint"], []).append(r)

    out = []
    for ep, recs in by_ep.items():
        y = np.array([int(r["y_true"]) for r in recs])
        p = np.array([float(r["admet_ai_score"]) for r in recs])
        auc = roc_auc_score(y, p)
        # admet_ai 自身判定（阈值 0.5）；标签方向：分数高 = 阳性
        pred_ai = (p >= 0.5).astype(int)

        # S4 的 per-compound（来自 a1 审计，seed=0）
        path = os.path.join(A1DIR, "per_compound_%s.csv" % ep)
        a1 = list(csv.DictReader(open(path, encoding="utf-8")))
        if len(a1) != len(y):
            print(ep, "length mismatch", len(a1), len(y)); continue
        y4 = np.array([int(r["y_true"]) for r in a1])
        p4 = np.array([int(r["S4_pred"]) for r in a1])
        d4 = np.array([int(r["S4_decided"]) for r in a1])
        assert (y4 == y).all(), ep + " label order mismatch"

        costs = COSTS[ep]
        N = len(y)

        def u_of(pred, dec, c):
            tot = 0.0
            for i in range(N):
                if not dec[i]:
                    tot += c
                elif y[i] == 1 and pred[i] == 0:
                    tot += costs[0]
                elif y[i] == 0 and pred[i] == 1:
                    tot += costs[1]
            return -tot / N

        dec_ai = np.ones(N, dtype=bool)
        xs, ys = [], []
        for c in GRID:
            xs.append(c)
            ys.append(u_of(p4, d4, c) - u_of(pred_ai, dec_ai, c))
        xs, ys = np.array(xs), np.array(ys)
        b, a = np.polyfit(xs, ys, 1)
        cstar = float(-a / b) if abs(b) > 1e-9 else None
        out.append(dict(endpoint=ep, n=N, admet_ai_auc=round(float(auc), 4),
                        du_at_0=round(float(ys[0]), 4), slope=round(float(b), 4),
                        c_star_vs_admet_ai=(round(cstar, 4) if cstar else None),
                        admet_ai_accuracy=round(float((pred_ai == y).mean()), 4)))
        print("%-13s n=%3d AUC=%.4f  Δu(0)=%+.4f  c*(S4 vs admet_ai)=%s"
              % (ep, N, auc, ys[0], ("%.4f" % cstar) if cstar else "none"))

    json.dump(out, open(os.path.join(ROOT, "out_audit/rx10_modern/cstar_vs_modern.json"), "w"), indent=1)
    print("-> out_audit/rx10_modern/cstar_vs_modern.json")


if __name__ == "__main__":
    main()
