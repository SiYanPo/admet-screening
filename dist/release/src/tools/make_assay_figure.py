# -*- coding: utf-8 -*-
"""方案 A 结果图：判定成本如何移动边界、如何打断线性。

a: c* 随判定成本上移（13 端点）
b: 活跃区间 R² 随判定成本下降（曲率）
c: 三个代表端点 Δu(c) 在 assay=0 与 0.5 的形态对比
"""
import json

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OI = {"blue": "#0072B2", "orange": "#E69F00", "green": "#009E73",
      "vermillion": "#D55E00", "purple": "#CC79A7", "grey": "#999999",
      "black": "#000000"}
plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
    "font.size": 7, "axes.linewidth": 0.6,
    "axes.spines.right": False, "axes.spines.top": False,
    "xtick.labelsize": 6, "ytick.labelsize": 6.5, "legend.fontsize": 5.5,
    "pdf.fonttype": 42,
})
MM = 1 / 25.4
SRC = "out_adaptive/assay_cost_13ep.json"
d = json.load(open(SRC, encoding="utf-8"))
assays = [b["assay_cost"] for b in d[0]["by_assay"]]

fig = plt.figure(figsize=(180 * MM, 4.6))
gs = fig.add_gridspec(2, 2, height_ratios=[1, 1], hspace=0.55, wspace=0.28)
ax1 = fig.add_subplot(gs[0, 0])
ax2 = fig.add_subplot(gs[0, 1])
ax3 = fig.add_subplot(gs[1, :])

# a: c* 位移
moved = 0
for r in d:
    ys = [b["critical_point"] for b in r["by_assay"]]
    if any(v is None for v in ys):
        continue
    ax1.plot(assays, ys, "-o", ms=2.2, lw=0.7, color=OI["grey"], alpha=0.55)
    moved += 1
ax1.set_xlabel("Decision (assay) cost")
ax1.set_ylabel("Critical cost  c*")
ax1.set_title("a  Boundary moves with decision cost", loc="left",
              fontsize=8, fontweight="bold")
ax1.text(0.02, 0.96, "%d endpoints" % moved, transform=ax1.transAxes,
         fontsize=6, color=OI["grey"], va="top")

# b: R² 下降
for r in d:
    ys = [b["r2_active"] for b in r["by_assay"]]
    if any(v is None for v in ys):
        continue
    ax2.plot(assays, ys, "-o", ms=2.2, lw=0.7, color=OI["grey"], alpha=0.55)
ax2.set_xlabel("Decision (assay) cost")
ax2.set_ylabel("R² of Δu(c), active interval")
ax2.set_title("b  Linearity weakens as decisions are priced", loc="left",
              fontsize=8, fontweight="bold")
ax2.axhline(0.99, color=OI["vermillion"], lw=0.6, ls=":")

# c: 三个代表端点形态对比
pick = ("CYP3A4_Substrate_CarbonMangels", "CYP2C9_Veith", "hERG")
cols = {"CYP3A4_Substrate_CarbonMangels": OI["orange"],
        "CYP2C9_Veith": OI["green"], "hERG": OI["blue"]}
SHORT = {"CYP3A4_Substrate_CarbonMangels": "CYP3A4-S",
         "CYP2C9_Veith": "CYP2C9-V", "hERG": "hERG"}
for r in d:
    if r["endpoint"] not in pick:
        continue
    col = cols[r["endpoint"]]
    b0 = r["by_assay"][0]
    b5 = [b for b in r["by_assay"] if abs(b["assay_cost"] - 0.5) < 1e-9]
    ax3.plot(r["cost_grid"], b0["delta_u"], "-o", ms=2.2, lw=0.8, color=col,
             label="%s, assay=0" % SHORT[r["endpoint"]])
    if b5:
        ax3.plot(r["cost_grid"], b5[0]["delta_u"], "--s", ms=2.2, lw=0.8,
                 color=col, alpha=0.75, label="%s, assay=0.5" % SHORT[r["endpoint"]])
ax3.axhline(0, color=OI["black"], lw=0.5, ls=":")
ax3.set_xlabel("Abstention cost  c")
ax3.set_ylabel("Δutility  (admission − naive)")
ax3.legend(frameon=False, ncol=3, fontsize=5.5)
ax3.set_title("c  Shape of the response with and without decision cost", loc="left",
              fontsize=8, fontweight="bold")

fig.savefig("figures_nc/fig6_assay_cost.pdf", bbox_inches="tight")
fig.savefig("figures_nc/fig6_assay_cost.png", dpi=300, bbox_inches="tight")
print("saved fig6_assay_cost")
