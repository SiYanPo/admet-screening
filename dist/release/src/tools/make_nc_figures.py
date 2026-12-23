# -*- coding: utf-8 -*-
"""Nature Communications 规范主图重制（2026-12-10）。

规范要点：
- 列宽：88 mm 单栏 / 180 mm 双栏
- 字体：Arial/Helvetica, 7-8 pt；panel 标号粗体小写
- 配色：Okabe-Ito 色盲安全（红绿配对禁用）
- 输出：PDF 矢量 + 300 dpi PNG 预览
- 误差来源与 n 写入图例/图注区

图：
  Fig 1  concept   — 决策单元差异 + 价格轴 + 临界点（示意图）
  Fig 2  forest    — 13 端点 c* 与 95% CI（主结果）
  Fig 3  response  — Δu vs 弃权成本（3 代表端点）
"""
import json
import os
from collections import defaultdict

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, Rectangle

# Okabe-Ito 色盲安全
OI = {"blue": "#0072B2", "orange": "#E69F00", "green": "#009E73",
      "vermillion": "#D55E00", "purple": "#CC79A7", "sky": "#56B4E9",
      "yellow": "#F0E442", "grey": "#999999", "black": "#000000"}

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
    "font.size": 7,
    "axes.linewidth": 0.6,
    "axes.spines.right": False,
    "axes.spines.top": False,
    "xtick.major.width": 0.6,
    "ytick.major.width": 0.6,
    "xtick.labelsize": 6.5,
    "ytick.labelsize": 6.5,
    "legend.fontsize": 6.5,
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
})

SRC = "out_keystone_all13/results.json"
OUT = "figures_nc"
MM = 1 / 25.4
W1, W2 = 88 * MM, 180 * MM


def load():
    d = json.load(open(SRC, encoding="utf-8"))
    rows = d["per_run"]
    by = defaultdict(dict)   # (ep,seed) -> {cost: {strategy: (u,cov)}}
    for r in rows:
        if r["strategy"] not in ("S1_naive_majority", "S4_full_admission"):
            continue
        cp = r["cost_point"]
        if not cp.startswith("abstain="):
            continue
        c = float(cp.split("=")[1])
        by[(r["endpoint"], r["seed"])].setdefault(c, {})[r["strategy"]] = (
            r["utility"], r["coverage"])
    return d["endpoints"], by


def cstar_per_seed(by):
    """对每个 (ep,seed) 用 Δu(c) 线性拟合求 y=0 交点。"""
    out = defaultdict(list)
    for (ep, seed), cd in by.items():
        xs, ys = [], []
        for c, st in cd.items():
            if "S1_naive_majority" in st and "S4_full_admission" in st:
                u1, _ = st["S1_naive_majority"]
                u4, _ = st["S4_full_admission"]
                xs.append(c)
                ys.append(u4 - u1)
        if len(xs) < 3:
            continue
        xs, ys = np.array(xs), np.array(ys)
        # 线性拟合 Δu = a + b*c，c* 使 Δu=0
        b, a = np.polyfit(xs, ys, 1)
        if abs(b) > 1e-9:
            out[ep].append(-a / b)
    return out


SHORT = {
    "CYP2C9_Substrate_CarbonMangels": "CYP2C9 (sub)",
    "CYP2D6_Substrate_CarbonMangels": "CYP2D6 (sub)",
    "CYP3A4_Substrate_CarbonMangels": "CYP3A4 (sub)",
    "Bioavailability_MA": "Bioavailability",
    "BBB_Martins": "BBB (Martins)",
    "PGP_Broccatelli": "P-gp (Broccatelli)",
}


def _short(e):
    return SHORT.get(e, e)


def fig_forest(endpoints, cstar, path):
    order = sorted(endpoints, key=lambda e: np.median(cstar.get(e, [0])))
    fig, ax = plt.subplots(figsize=(W1, 2.55))
    for i, ep in enumerate(order):
        v = np.array(cstar.get(ep, [np.nan]))
        med = np.median(v)
        lo, hi = np.percentile(v, [2.5, 97.5]) if len(v) > 3 else (v.min(), v.max())
        multi_seed = len(v) > 5
        ax.plot([lo, hi], [i, i], color=OI["grey"], lw=0.9, solid_capstyle="round")
        ax.plot(med, i, "o", ms=3.4, mfc=(OI["blue"] if multi_seed else "white"),
                mec=OI["blue"], mew=0.8)
    ax.axvline(0, color=OI["black"], lw=0.5, ls=":")
    ax.axvline(0.50, color=OI["vermillion"], lw=0.7, ls="--")
    ax.set_yticks(range(len(order)))
    ax.set_yticklabels([_short(e) for e in order], fontsize=6)
    ax.set_xlabel("Critical cost  c*  (normalised utility units)", fontsize=7)
    ax.set_ylim(-0.6, len(order) - 0.4)
    ax.set_title("a  Critical cost per endpoint", loc="left", fontsize=8,
                 fontweight="bold", pad=4)
    fig.tight_layout(pad=0.5)
    fig.savefig(path + ".pdf"); fig.savefig(path + ".png", dpi=300)
    plt.close(fig)
    return order


def fig_response(by, eps, path):
    fig, ax = plt.subplots(figsize=(W1, 2.4))
    colors = [OI["blue"], OI["orange"], OI["green"]]
    for ep, col in zip(eps, colors):
        agg = defaultdict(list)
        for (e, seed), cd in by.items():
            if e != ep:
                continue
            for c, st in cd.items():
                if "S1_naive_majority" in st and "S4_full_admission" in st:
                    agg[c].append(st["S4_full_admission"][0] - st["S1_naive_majority"][0])
        xs = sorted(agg)
        med = [np.median(agg[c]) for c in xs]
        lo = [np.percentile(agg[c], 2.5) for c in xs]
        hi = [np.percentile(agg[c], 97.5) for c in xs]
        yerr = [np.array(med) - np.array(lo), np.array(hi) - np.array(med)]
        ax.errorbar(xs, med, yerr=yerr, fmt="o", ms=3, color=col, ecolor=col,
                    elinewidth=0.7, capsize=1.6, lw=0, label=ep)
    for _c, _col in ((0.26, OI["blue"]), (0.21, OI["sky"]), (0.52, OI["orange"])):
        ax.axvline(_c, color=_col, lw=0.6, ls="--", alpha=0.75)
    ax.axhline(0, color=OI["black"], lw=0.5, ls=":")
    ax.set_xlabel("Abstention cost  c")
    ax.set_ylabel("Δutility  (S4 − S1)")
    ax.legend(frameon=False, loc="best")
    ax.set_title("Utility response to abstention cost", loc="left",
                 fontsize=8, fontweight="bold")
    fig.tight_layout(pad=0.6)
    fig.savefig(path + ".pdf"); fig.savefig(path + ".png", dpi=300)
    plt.close(fig)


def fig_concept(path):
    fig, ax = plt.subplots(figsize=(W2 * 0.7, 45 * MM))
    ax.set_xlim(0, 10); ax.set_ylim(0, 5); ax.axis("off")

    # 两个决策单元
    ax.add_patch(Rectangle((0.2, 3.2), 3.0, 1.35, fc="#EAF2F8", ec=OI["blue"], lw=0.7))
    ax.text(1.7, 4.08, "compound-level abstention", ha="center", va="center", fontsize=7)
    ax.text(1.7, 3.55, "keep or drop a molecule", ha="center", va="center",
            fontsize=6, color=OI["grey"])

    ax.add_patch(Rectangle((0.2, 0.55), 3.0, 1.35, fc="#FDF2E9", ec=OI["orange"], lw=0.7))
    ax.text(1.7, 1.43, "source-level admission", ha="center", va="center", fontsize=7)
    ax.text(1.7, 0.90, "keep or drop an evidence source", ha="center", va="center",
            fontsize=6, color=OI["grey"])

    # 价格轴
    ax.annotate("", xy=(9.6, 1.9), xytext=(4.4, 1.9),
                arrowprops=dict(arrowstyle="-|>", lw=0.8, color=OI["black"]))
    ax.text(7.0, 1.42, "cost of deferral  c", ha="center", fontsize=6.5)

    # 两个临界点
    ax.plot([5.6, 5.6], [1.78, 2.02], color=OI["blue"], lw=1.2)
    ax.text(5.6, 2.12, "c* (compound)", ha="center", fontsize=6, color=OI["blue"])
    ax.plot([7.9, 7.9], [1.78, 2.02], color=OI["orange"], lw=1.2)
    ax.text(7.9, 2.12, "c* (source)", ha="center", fontsize=6, color=OI["orange"])

    # 连线
    ax.add_patch(FancyArrowPatch((3.25, 4.0), (5.4, 2.15), arrowstyle="-|>",
                                 mutation_scale=7, lw=0.7, color=OI["blue"],
                                 connectionstyle="arc3,rad=-0.15"))
    ax.add_patch(FancyArrowPatch((3.25, 1.2), (7.7, 2.15), arrowstyle="-|>",
                                 mutation_scale=7, lw=0.7, color=OI["orange"],
                                 connectionstyle="arc3,rad=0.15"))

    ax.text(0.2, 4.78, "a  Two decision units, each with its own critical price",
            fontsize=8, fontweight="bold")
    fig.tight_layout(pad=0.3)
    fig.savefig(path + ".pdf"); fig.savefig(path + ".png", dpi=300)
    plt.close(fig)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    endpoints, by = load()
    cstar = cstar_per_seed(by)
    print("endpoints with c*:", len(cstar))
    order = fig_forest(endpoints, cstar, os.path.join(OUT, "fig2_forest"))
    print("forest order:", order[:5], "...")
    # 选取数据最全的三个端点
    cnt = defaultdict(int)
    for (e, s) in by:
        cnt[e] += 1
    top = [e for e, _ in sorted(cnt.items(), key=lambda x: -x[1])][:3]
    fig_response(by, top, os.path.join(OUT, "fig3_response"))
    print("response endpoints:", top)
    fig_concept(os.path.join(OUT, "fig1_concept"))
    print("done ->", OUT)
