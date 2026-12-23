# -*- coding: utf-8 -*-
"""Fig 8: comparator sensitivity of the critical price c*.

a  Three primary endpoints: c*(S4 - comparator) at the audit seed for five comparators
   (S1 naive, S3 calibrated abstention, admet_ai, MoLFormer-XL probe, Chemprop D-MPNN).
b  All 13 endpoints: c* against S1, MoLFormer-XL and Chemprop D-MPNN (dumbbell).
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
BASE = "D:/WorkBuddy/本地文件/2026-11-22-01-17-12/NC投稿包_2026-12-12/03_补充材料/"
OUT = "figures_nc/fig8_comparator_sensitivity"

SHORT = {"CYP2C9_Substrate_CarbonMangels": "CYP2C9 (sub)", "CYP2D6_Substrate_CarbonMangels": "CYP2D6 (sub)",
         "CYP3A4_Substrate_CarbonMangels": "CYP3A4 (sub)", "Bioavailability_MA": "Bioavailability",
         "BBB_Martins": "BBB (Martins)", "PGP_Broccatelli": "P-gp"}
PRIM = ["hERG", "DILI", "BBB_Martins"]

# primary comparator table (audit seed = 0)
c_by = {
    "S1 naive": {"hERG": 0.2778, "DILI": 0.494, "BBB_Martins": 0.1544},
    "S3 calibrated": {"hERG": 0.0588, "DILI": 0.2979, "BBB_Martins": 0.1556},
    "admet_ai": {"hERG": 0.2407, "DILI": 0.4458, "BBB_Martins": 0.0888},
    "MoLFormer-XL": {"hERG": 0.7407, "DILI": 0.5663, "BBB_Martins": 0.4015},
    "Chemprop": {"hERG": -0.0185, "DILI": -0.012, "BBB_Martins": -0.0927},
}
s45 = {r["endpoint"]: r for r in csv.DictReader(open(BASE + "SupplementaryTableS45_modern_molformer_13ep.csv", encoding="utf-8-sig"))}
s46 = {r["endpoint"]: r for r in csv.DictReader(open(BASE + "SupplementaryTableS46_chemprop_baseline.csv", encoding="utf-8-sig"))}

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(180 * MM, 88 * MM),
                               gridspec_kw={"width_ratios": [1.05, 1.25]})
# ---- panel a: grouped bars, 3 endpoints x 5 comparators ----
names = list(c_by)
cols = [OI["sky"], OI["blue"], OI["green"], OI["orange"], OI["vermillion"]]
x = np.arange(len(PRIM)); w = 0.16
for j, nm in enumerate(names):
    vals = [c_by[nm][ep] for ep in PRIM]
    ax1.bar(x + (j - 2) * w, vals, width=w, color=cols[j], edgecolor="none", label=nm)
ax1.axhline(0, color=OI["black"], lw=0.6)
ax1.set_xticks(x); ax1.set_xticklabels(PRIM, fontsize=7)
ax1.set_ylabel("Critical price  c*", fontsize=7.5)
ax1.set_title("a  Comparator sensitivity (three primary endpoints)", loc="left", fontsize=8.5, fontweight="bold")
ax1.legend(frameon=False, loc="upper left", ncol=2, fontsize=6.6, handletextpad=0.4, columnspacing=0.8)

# ---- panel b: 13 endpoints x 3 comparators ----
eps = sorted(s45, key=lambda e: float(s45[e]["c_star_S4_vs_S1"]))
y = np.arange(len(eps))
v1 = np.array([float(s45[e]["c_star_S4_vs_S1"]) for e in eps])
vM = np.array([float(s45[e]["c_star_S4_vs_M"]) for e in eps])
vC = np.array([float(s46[e]["c_star_S4_vs_Chemprop"]) for e in eps])
ax2.axvline(0, color=OI["black"], lw=0.5, ls=":")
for i in range(len(eps)):
    ax2.plot([min(v1[i], vM[i], vC[i]), max(v1[i], vM[i], vC[i])], [i, i], color=OI["grey"], lw=0.6, zorder=1)
ax2.plot(v1, y, "o", ms=4.0, mfc=OI["blue"], mec=OI["blue"], label="vs S1 naive", zorder=3)
ax2.plot(vM, y, "s", ms=3.6, mfc=OI["orange"], mec=OI["orange"], label="vs MoLFormer-XL", zorder=3)
ax2.plot(vC, y, "^", ms=4.0, mfc=OI["vermillion"], mec=OI["vermillion"], label="vs Chemprop", zorder=3)
ax2.set_yticks(y); ax2.set_yticklabels([SHORT.get(e, e) for e in eps], fontsize=7)
ax2.set_xlabel("Critical price  c*", fontsize=7.5)
ax2.set_title("b  Thirteen endpoints, three comparators", loc="left", fontsize=8.5, fontweight="bold")
ax2.legend(frameon=False, loc="lower right", fontsize=6.8)

fig.tight_layout(pad=0.5)
fig.savefig(OUT + ".pdf")
fig.savefig(OUT + ".png", dpi=300)
print("saved", OUT)
