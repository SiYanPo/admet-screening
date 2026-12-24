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
    "font.size": 7.5,
    "axes.linewidth": 0.6,
    "axes.spines.right": False,
    "axes.spines.top": False,
    "xtick.major.width": 0.6,
    "ytick.major.width": 0.6,
    "xtick.labelsize": 7,
    "ytick.labelsize": 7,
    "legend.fontsize": 7,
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


def fig_forest(endpoints, cstar, path, compound=None):
    """Fig 2: compound-level c* + cluster-bootstrap 95% CI (dumbbell),
    with seed-level median as a separate open diamond (no overplotting)."""
    import json as _json
    if compound is None:
        _p = os.path.join(os.path.dirname(path), "..", "out_audit",
                          "rx5_compound_cstar", "compound_cstar.json")
        if os.path.isfile(_p):
            compound = {r["endpoint"]: r for r in _json.load(open(_p, encoding="utf-8"))}
    use = compound if compound else {}
    order = sorted(endpoints, key=lambda e: (use.get(e, {}).get("c_star_compound")
                                              if use.get(e, {}).get("c_star_compound") is not None
                                              else np.median(cstar.get(e, [0]))))
    fig, ax = plt.subplots(figsize=(W1 + 12 * MM, 2.9))
    for i, ep in enumerate(order):
        if ep in use and use[ep].get("c_star_compound") is not None:
            med = float(use[ep]["c_star_compound"])
            lo, hi = float(use[ep]["ci_lo"]), float(use[ep]["ci_hi"])
            # interval line with caps
            ax.plot([lo, hi], [i, i], color=OI["grey"], lw=1.0, solid_capstyle="butt", zorder=1)
            ax.plot([lo, lo], [i - 0.12, i + 0.12], color=OI["grey"], lw=0.7, zorder=1)
            ax.plot([hi, hi], [i - 0.12, i + 0.12], color=OI["grey"], lw=0.7, zorder=1)
            # compound-level median (filled circle)
            ax.plot(med, i, "o", ms=4.2, mfc=OI["blue"], mec=OI["blue"], mew=0.8, zorder=4)
            # seed-level median (open diamond, offset upward for dumbbell reading)
            v = np.array(cstar.get(ep, []))
            if len(v):
                smed = float(np.median(v))
                ax.plot([med, smed], [i + 0.20, i + 0.20], color=OI["grey"], lw=0.5, ls=":", zorder=2)
                ax.plot(smed, i + 0.20, "D", ms=3.2, mfc="white", mec=OI["orange"], mew=0.8, zorder=3)
        else:
            v = np.array(cstar.get(ep, [np.nan]))
            med = float(np.median(v))
            lo, hi = np.percentile(v, [2.5, 97.5]) if len(v) > 3 else (float(v.min()), float(v.max()))
            ax.plot([lo, hi], [i, i], color=OI["grey"], lw=1.0, zorder=1)
            ax.plot(med, i, "o", ms=3.8, mfc="white", mec=OI["blue"], mew=0.8, zorder=3)
    # legend proxies
    ax.plot([], [], "o", ms=4.2, mfc=OI["blue"], mec=OI["blue"], label="compound-level median (95% CI)")
    ax.plot([], [], "D", ms=3.2, mfc="white", mec=OI["orange"], label="seed-level median (20 seeds)")
    ax.axvline(0, color=OI["black"], lw=0.5, ls=":")
    ax.axvline(0.50, color=OI["vermillion"], lw=0.7, ls="--")
    ax.text(0.50, len(order) - 0.32, "reference cost 0.50", fontsize=7, color=OI["vermillion"], ha="left")
    ax.set_yticks(range(len(order)))
    ax.set_yticklabels([_short(e) for e in order], fontsize=7)
    ax.set_xlabel("Critical deferral price  c*  (raw utility units)", fontsize=7.5)
    ax.set_ylim(-0.6, len(order) - 0.25)
    ax.set_title("Critical cost per endpoint (compound-level 95% CI)", loc="left",
                 fontsize=8.5, fontweight="bold", pad=4)
    ax.legend(frameon=False, loc="lower right", fontsize=7)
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
    _med_c = {e: float(np.median(cstar_per_seed(by).get(e, [np.nan]))) for e in eps}
    ax.set_ylim(-0.88, 0.50)
    _ys = {"BBB_Martins": -0.66, "hERG": -0.79, "DILI": -0.74}
    for ep, col in zip(eps, colors):
        v = _med_c[ep]
        ax.axvline(v, color=col, lw=0.7, ls="--", alpha=0.85)
        ax.text(v, _ys.get(ep, -0.75), f"c*={v:.3f}", color=col, fontsize=6.2,
                ha="center", va="center",
                bbox=dict(boxstyle="square,pad=0.1", fc="white", ec="none", alpha=0.9))
    ax.axhline(0, color=OI["black"], lw=0.5, ls=":")
    ax.set_xlabel("Abstention cost  c", fontsize=7.5)
    ax.set_ylabel("Δutility  (S4 − S1)", fontsize=7.5)
    ax.legend(frameon=False, loc="upper right", fontsize=7)
    ax.set_title("Utility response to abstention cost", loc="left",
                 fontsize=8.5, fontweight="bold")
    fig.tight_layout(pad=0.6)
    fig.savefig(path + ".pdf"); fig.savefig(path + ".png", dpi=300)
    plt.close(fig)


def fig_concept(path):
    fig, ax = plt.subplots(figsize=(W2 * 0.88, 64 * MM))
    ax.set_xlim(0, 12.6); ax.set_ylim(-2.05, 5); ax.axis("off")

    # 两个决策单元
    ax.add_patch(Rectangle((0.15, 3.2), 3.7, 1.35, fc="#EAF2F8", ec=OI["blue"], lw=0.7))
    ax.text(2.0, 4.08, "compound-level abstention", ha="center", va="center", fontsize=7.2)
    ax.text(2.0, 3.55, "keep or drop a molecule", ha="center", va="center",
            fontsize=6.6, color=OI["grey"])

    ax.add_patch(Rectangle((0.15, 0.55), 3.7, 1.35, fc="#FDF2E9", ec=OI["orange"], lw=0.7))
    ax.text(2.0, 1.43, "source-level admission", ha="center", va="center", fontsize=7.2)
    ax.text(2.0, 0.90, "keep or drop an evidence source", ha="center", va="center",
            fontsize=6.4, color=OI["grey"])

    # 价格轴
    ax.annotate("", xy=(9.6, 1.9), xytext=(4.4, 1.9),
                arrowprops=dict(arrowstyle="-|>", lw=0.8, color=OI["black"]))
    ax.text(9.85, 1.90, "cost of deferral  c", ha="left", va="center", fontsize=7)

    # 两个临界点
    ax.plot([5.6, 5.6], [1.78, 2.02], color=OI["blue"], lw=1.2)
    ax.text(5.6, 2.22, "c* (compound)", ha="center", fontsize=7, color=OI["blue"])
    ax.plot([7.9, 7.9], [1.78, 2.02], color=OI["orange"], lw=1.2)
    ax.text(7.9, 2.22, "c* (source)", ha="center", fontsize=7, color=OI["orange"])

    # 连线
    ax.add_patch(FancyArrowPatch((3.90, 4.0), (5.4, 2.15), arrowstyle="-|>",
                                 mutation_scale=7, lw=0.7, color=OI["blue"],
                                 connectionstyle="arc3,rad=-0.15"))
    ax.add_patch(FancyArrowPatch((3.90, 1.2), (7.7, 2.15), arrowstyle="-|>",
                                 mutation_scale=7, lw=0.7, color=OI["orange"],
                                 connectionstyle="arc3,rad=0.15"))

    ax.text(0.2, 4.78, "Two decision units, each with its own critical price",
            fontsize=8.5, fontweight="bold")
    # pipeline schematic (bottom strip): sources -> pool -> admission -> abstention -> verdict
    boxes = [(0.15, "3 learners\nRF-Morgan / RF-MACCS\nRidge descriptors", 3.05, 6.2),
             (3.50, "pool\n(mean score)", 1.65, 6.8),
             (5.45, "source\nadmission", 1.75, 6.8),
             (7.50, "compound\nabstention", 1.90, 6.8),
             (9.70, "verdict", 1.35, 6.8)]
    for xb, lab, wbox, fsz in boxes:
        ax.add_patch(Rectangle((xb, -1.30), wbox, 0.86, fc="white", ec=OI["grey"], lw=0.7))
        ax.text(xb + wbox / 2, -0.87, lab, ha="center", va="center", fontsize=fsz)
    for xa, xb in [(3.22, 3.48), (5.17, 5.43), (7.22, 7.48), (9.42, 9.68)]:
        ax.annotate("", xy=(xb, -0.87), xytext=(xa, -0.87),
                    arrowprops=dict(arrowstyle="-|>", lw=0.7, color=OI["black"]))
    ax.text(0.15, -1.78, "Pipeline: every source is polled, pooled, then admitted or dropped before the compound-level abstention decision.",
            fontsize=7, color=OI["grey"], va="center")
    fig.tight_layout(pad=0.3)
    fig.savefig(path + ".pdf", bbox_inches="tight"); fig.savefig(path + ".png", dpi=300, bbox_inches="tight")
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
