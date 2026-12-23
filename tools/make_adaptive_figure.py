# -*- coding: utf-8 -*-
"""自适应改造对比图（NC 规范）。

a: 三个端点的 Δu(c) 曲线（自适应阈值版），标注 c* 与全程弃权点
b: 旧闭式解 vs 新数值解 c* 对比
"""
import json

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OI = {"blue": "#0072B2", "orange": "#E69F00", "green": "#009E73",
      "vermillion": "#D55E00", "grey": "#999999", "black": "#000000"}
plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
    "font.size": 7.5, "axes.linewidth": 0.6,
    "axes.spines.right": False, "axes.spines.top": False,
    "xtick.labelsize": 7, "ytick.labelsize": 7, "legend.fontsize": 7,
    "pdf.fonttype": 42,
})
MM = 1 / 25.4
SRC = "out_adaptive/adaptive_cstar.json"
OUT = "figures_nc/fig4_adaptive"

d = json.load(open(SRC, encoding="utf-8"))
cols = {"hERG": OI["blue"], "DILI": OI["orange"], "BBB_Martins": OI["green"]}

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(180 * MM, 2.7),
                               gridspec_kw={"width_ratios": [1.55, 1]})

for r in d:
    c = np.array(r["cost_grid"]); du = np.array(r["delta_u_median"])
    col = cols.get(r["endpoint"], OI["grey"])
    ax1.plot(c, du, "-o", ms=2.6, lw=0.9, color=col, label=r["endpoint"])
    if r["critical_point"]:
        ax1.plot(r["critical_point"], 0, "o", ms=6, mfc="none", mec=col, mew=1.1)

ax1.plot([], [], "o", ms=6, mfc="none", mec=OI["black"], mew=1.1, label="c* (Δu = 0 crossing)")
ax1.axhline(0, color=OI["black"], lw=0.5, ls=":")
ax1.axvline(1.0, color=OI["grey"], lw=0.5, ls="--")
ax1.text(1.02, ax1.get_ylim()[0] * 0.92, "all-abstain\nthreshold", fontsize=7,
         color=OI["grey"], va="bottom")
ax1.set_xlabel("Abstention cost  c")
ax1.set_ylabel("Δutility  (adaptive S4 − S1)")
ax1.legend(frameon=False, loc="lower left", fontsize=7)
ax1.set_title("a  Utility response under an adaptive decision rule", loc="left",
              fontsize=8.5, fontweight="bold")

names = [r["endpoint"] for r in d]
old = {"hERG": 0.2602, "DILI": 0.515, "BBB_Martins": 0.1556}
x = np.arange(len(names))
w = 0.36
ax2.bar(x - w / 2, [old.get(n, np.nan) for n in names], w, color=OI["grey"],
        label="closed form (original)", edgecolor="none")
ax2.bar(x + w / 2, [r["critical_point"] for r in d], w, color=OI["blue"],
        label="numerical root (adaptive)", edgecolor="none")
for i, r in enumerate(d):
    o, n = old.get(r["endpoint"]), r["critical_point"]
    if o and n:
        ax2.text(i + w / 2, n + 0.012, "%+.0f%%" % (100 * (n - o) / o),
                 ha="center", fontsize=7, color=OI["blue"])
ax2.set_xticks(x); ax2.set_xticklabels(names, fontsize=7)
ax2.set_ylabel("Critical cost  c*")
ax2.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.22), ncol=1, fontsize=7)
ax2.set_title("b  Closed form vs numerical root", loc="left",
              fontsize=8.5, fontweight="bold")

fig.tight_layout(pad=0.6)
fig.savefig(OUT + ".pdf"); fig.savefig(OUT + ".png", dpi=300)
print("saved", OUT)
