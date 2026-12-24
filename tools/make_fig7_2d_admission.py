# -*- coding: utf-8 -*-
"""Fig 7: non-nested two-dimensional source admission (C1, SourceData S54).

a  Coverage: calibrated abstention (S3) vs non-nested 2D admission (S7a, outlier drop),
   median over seeds, 13 endpoints sorted by S3 coverage.
b  Seed-level evidence: fraction of seeds on which 2D coverage exceeds S3 and
   fraction with bidirectional deviations (both directions present in the same seed).
"""
import csv
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OI = {"blue": "#0072B2", "orange": "#E69F00", "green": "#009E73",
      "vermillion": "#D55E00", "purple": "#CC79A7", "sky": "#56B4E9",
      "grey": "#999999", "black": "#000000"}
plt.rcParams.update({
    "font.family": "sans-serif", "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
    "font.size": 7.5, "axes.linewidth": 0.6, "axes.spines.right": False,
    "axes.spines.top": False, "xtick.labelsize": 7, "ytick.labelsize": 7,
    "legend.fontsize": 7, "pdf.fonttype": 42, "ps.fonttype": 42})
MM = 1 / 25.4
OUT = "figures_nc/fig7_2d_admission"
SRC = "out_audit/rx_round25_c1/C1_2d_summary.csv"

SHORT = {"CYP2C9_Substrate_CarbonMangels": "CYP2C9 (sub)", "CYP2D6_Substrate_CarbonMangels": "CYP2D6 (sub)",
         "CYP3A4_Substrate_CarbonMangels": "CYP3A4 (sub)", "Bioavailability_MA": "Bioavailability",
         "BBB_Martins": "BBB (Martins)", "PGP_Broccatelli": "P-gp"}

rows = [r for r in csv.DictReader(open(SRC, encoding="utf-8-sig")) if r["variant"] == "S7a_outlier_drop"]
rows.sort(key=lambda r: float(r["cov_S3"]))
eps = [SHORT.get(r["endpoint"], r["endpoint"]) for r in rows]
cov3 = np.array([float(r["cov_S3"]) for r in rows])
cov2 = np.array([float(r["cov_2d"]) for r in rows])
n = np.array([int(r["n_seeds"]) for r in rows], dtype=float)
frac_cov = np.array([int(r["seeds_cov_gt_S3"]) / float(r["n_seeds"]) for r in rows])
frac_bi = np.array([int(r["seeds_both_directions"]) / float(r["n_seeds"]) for r in rows])

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(180 * MM, 95 * MM),
                               gridspec_kw={"width_ratios": [1.25, 1]})
y = np.arange(len(rows))
for i in range(len(rows)):
    ax1.plot([cov3[i], cov2[i]], [i, i], color=OI["grey"], lw=1.0, zorder=1)
ax1.plot(cov3, y, "o", ms=4.2, mfc=OI["blue"], mec=OI["blue"], label="S3 calibrated abstention", zorder=3)
ax1.plot(cov2, y, "s", ms=3.8, mfc=OI["orange"], mec=OI["orange"],
         label="S7a source admission (outlier drop)", zorder=3)
ax1.set_yticks(y)
ax1.set_yticklabels(eps, fontsize=7)
ax1.set_xlabel("Coverage (median over seeds)", fontsize=7.5)
ax1.set_xlim(-0.03, 1.05)
ax1.set_title("a  Coverage: S3 versus non-nested 2D admission", loc="left", fontsize=8.5,
              fontweight="bold")
ax1.legend(frameon=False, loc="lower right", fontsize=7)

cnt_cov = np.array([int(r["seeds_cov_gt_S3"]) for r in rows], dtype=float)
cnt_bi = np.array([int(r["seeds_both_directions"]) for r in rows], dtype=float)
n_int = np.array([int(r["n_seeds"]) for r in rows], dtype=int)

h = 0.30
ax2.barh(y + 0.22, cnt_cov, height=h, color=OI["blue"], edgecolor="none",
         label="runs with cov_2d > cov_S3")
ax2.barh(y - 0.22, cnt_bi, height=h, color=OI["vermillion"], edgecolor="none",
         label="bidirectional-deviation runs")
for i in range(len(rows)):
    ax2.text(cnt_cov[i] + 0.09, y[i] + 0.22, f"{int(cnt_cov[i])}/{n_int[i]}",
             va="center", ha="left", fontsize=5.9, color=OI["blue"])
    ax2.text(cnt_bi[i] + 0.09, y[i] - 0.22, f"{int(cnt_bi[i])}/{n_int[i]}",
             va="center", ha="left", fontsize=5.9, color=OI["vermillion"])
ax2.set_yticks(y)
ax2.set_yticklabels(eps, fontsize=7)
ax2.set_xlim(0, 7.4)
ax2.set_xticks(range(0, 6))
ax2.set_xlabel("Endpoint-seed run count (k/n seeds)", fontsize=7.5)
ax2.text(0.98, 0.97, "Totals: 22/57 runs cov > S3 (7/13 ep.)\n13/57 bidirectional (6/13 ep.)",
         transform=ax2.transAxes, ha="right", va="top", fontsize=6.5, color=OI["black"])
ax2.legend(frameon=False, loc="upper right", bbox_to_anchor=(0.99, 0.88), fontsize=6.6)
ax2.set_title("b  Run counts (S7a vs S3; 57 runs)", loc="left", fontsize=8.5, fontweight="bold")

fig.tight_layout(pad=0.5)
fig.savefig(OUT + ".pdf")
fig.savefig(OUT + ".png", dpi=300)
print("saved", OUT)
