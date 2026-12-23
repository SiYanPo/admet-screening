# -*- coding: utf-8 -*-
"""诊断图：为什么第①条失败、真正的杠杆是什么。

a: 异质成本（按分子特性/不确定性缩放）——R² 几乎不动
b: 判定本身有成本——R² 单调下降
"""
import json

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OI = {"blue": "#0072B2", "orange": "#E69F00", "green": "#009E73",
      "grey": "#999999", "black": "#000000"}
plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
    "font.size": 7.5, "axes.linewidth": 0.6,
    "axes.spines.right": False, "axes.spines.top": False,
    "xtick.labelsize": 7, "ytick.labelsize": 7, "legend.fontsize": 7,
    "pdf.fonttype": 42,
})
MM = 1 / 25.4
COLS = {"hERG": OI["blue"], "DILI": OI["orange"], "BBB_Martins": OI["green"]}
NICE = {"hERG": "hERG", "DILI": "DILI", "BBB_Martins": "BBB"}

het = json.load(open("out_adaptive/hetero_cost.json", encoding="utf-8"))
scan = json.load(open("out_adaptive/assay_cost_scan.json", encoding="utf-8"))

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(180 * MM, 2.3))

for r in het:
    nm = r["endpoint"]
    xs, ys = [], []
    for i, s in enumerate(r["settings"]):
        if s["r2_active"] is not None:
            xs.append(i); ys.append(s["r2_active"])
    ax1.plot(xs, ys, "-o", ms=2.4, lw=0.9, color=COLS[nm], label=NICE[nm])

ax1.set_xticks(range(len(het[0]["settings"])))
short_labels = [s["label"].replace("mol+", "").replace("/unc+", "/") for s in het[0]["settings"]]
ax1.set_xticklabels(short_labels, rotation=0, ha="center", fontsize=7)
ax1.set_xlabel("Cost weights (molecular / uncertainty)", fontsize=7.5)
ax1.set_ylabel("R² of Δu(c) on the active interval")
ax1.set_ylim(0.90, 1.005)
ax1.axhline(0.99, color=OI["grey"], lw=0.5, ls=":")
ax1.legend(frameon=False, loc="lower left", ncol=3)
ax1.set_title("a  Heterogeneous cost: linearity unchanged", loc="left",
              fontsize=8.5, fontweight="bold")

xs = sorted(float(k) for k in scan["hERG"].keys())
for nm, row in scan.items():
    ys = [row[str(x)] if str(x) in row else row[x] for x in xs]
    ax2.plot(xs, ys, "-o", ms=2.6, lw=0.9, color=COLS[nm], label=NICE[nm])
ax2.set_xlabel("Cost of making a decision (assay cost)")
ax2.set_ylabel("R² of Δu(c)")
ax2.legend(frameon=False, loc="lower left", ncol=3)
ax2.set_title("b  Non-zero decision cost: linearity breaks down", loc="left",
              fontsize=8.5, fontweight="bold")

fig.tight_layout(pad=0.6)
fig.savefig("figures_nc/fig5_diagnostic.pdf")
fig.savefig("figures_nc/fig5_diagnostic.png", dpi=300)
print("saved fig5_diagnostic")
