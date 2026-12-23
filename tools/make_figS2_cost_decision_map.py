# -*- coding: utf-8 -*-
"""Supplementary Fig. S2 — Per-compound confirmatory-cost decision map (D3 tariffs).

Contract (nature-figure): core claim = At D3-verified external single-assay tariffs
($113-$29,000 per compound) each compound's break-even confirmatory/deferral price c*_i
is orders of magnitude higher, so buying the confirmatory assay beats acting on the
model's prediction for 98.96-100% of test compounds under L = $5M. Archetype = quantitative
grid (three complementary inferential roles: distribution -> decision boundary -> cost
envelope). Palette: Okabe-Ito; fonts >= 7 pt; PDF TrueType (42); panel alignment strict.
"""
import os, sys, json
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import NullFormatter, FixedLocator, FixedFormatter
from matplotlib.lines import Line2D
from sklearn.isotonic import IsotonicRegression

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
import run_keystone as RK  # noqa: E402

OI = {"blue": "#0072B2", "orange": "#E69F00", "green": "#009E73",
      "grey": "#777777", "light": "#D9E6F2", "black": "#000000"}
plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
    "font.size": 7.5, "axes.linewidth": 0.6, "axes.spines.right": False, "axes.spines.top": False,
    "xtick.labelsize": 7.5, "ytick.labelsize": 7.5, "legend.fontsize": 7.2,
    "pdf.fonttype": 42, "ps.fonttype": 42, "svg.fonttype": "none", "legend.frameon": False,
})
MM = 1 / 25.4
EP_COL = {"hERG": OI["blue"], "DILI": OI["orange"], "BBB_Martins": OI["green"]}
EP_NICE = {"hERG": "hERG", "DILI": "DILI", "BBB_Martins": "BBB"}
L_MAIN = 5_000_000.0          # conservative lower bound of Phase-I wrong-candidate cost ($5M)
L_HIGH = 128e6 / 8.6          # Paul et al. 2010 ratio $128M / 8.6 = $14.88M per candidate

# Exact D3-verified external tariffs from SourceData S57 (rows with include_in_single_assay_span=1):
# MEDINA KSol external EUR 210 -> USD 226.8; CPU PAMPA external CNY 800 -> USD 112.68;
# CPU CYP IC50 external CNY 2200 -> USD 309.86; MEDINA Ames external EUR 2700 -> USD 2916;
# Lapchak hERG patch clamp USD 1250-29000. External-tariff single-assay min = $112.68 (CNY 800 / 7.1).
D3_LO, D3_HI = 800 / 7.1, 29000.0
ANCHOR_PRICES = [800 / 7.1, 210 * 1.08, 2200 / 7.1, 2700 * 1.08, 1250.0, 29000.0]

qa_dir = os.path.join(ROOT, "out_audit", "figure_qa")
os.makedirs(qa_dir, exist_ok=True)
import pickle
USE_CACHE = ("--from-cache" in sys.argv) and os.path.isfile(os.path.join(qa_dir, "figS2_curves.npz"))
if USE_CACHE:
    z = np.load(os.path.join(qa_dir, "figS2_curves.npz"))
    Ps = z["Ps"]
    comp_rows = pickle.load(open(os.path.join(qa_dir, "figS2_comp_rows.pkl"), "rb"))
    sj = json.load(open(os.path.join(qa_dir, "figS2_summary.json"), encoding="utf-8"))
    summ = {}
    for ep in ["hERG", "DILI", "BBB_Martins"]:
        cs_main = np.array([r["critical_price_usd_L5M"] for r in comp_rows if r["endpoint"] == ep])
        summ[ep] = dict(cs_main=cs_main, frac_model=list(z[ep + "_frac_model"]),
                        frac_model_hi=list(z[ep + "_frac_model_hi"]),
                        hybrid_main=list(z[ep + "_hybrid_main"]),
                        model_all_main=sj["model_all_main"][ep], model_all_high=sj["model_all_high"][ep])
else:
    comp_rows = []
    summ = {}
    Ps = np.geomspace(100.0, 5_000_000.0, 120)

    for ep in ["hERG", "DILI", "BBB_Martins"]:
        (mols_tr, y_tr), (mols_te, y_te) = RK.load_endpoint(ep, "out_ext/tdc_cache")
        rng = np.random.default_rng(0)
        idx = rng.permutation(len(mols_tr)); cut = int(0.8 * len(mols_tr))
        mf = [mols_tr[i] for i in idx[:cut]]; yf = y_tr[idx[:cut]]
        mc = [mols_tr[i] for i in idx[cut:]]; yc = y_tr[idx[cut:]]
        pc_list = []
        for seed in range(20):
            models, sc = RK.fit_sources(mf, yf, seed, RK.MODEL_FAMILY)
            pc = RK.predict_sources(models, sc, mc)
            pe = RK.predict_sources(models, sc, mols_te)
            cal = {k: IsotonicRegression(out_of_bounds="clip").fit(pc[k], yc) for k in pc}
            pc_list.append(np.mean(np.vstack([cal[k].predict(pe[k]) for k in pe]), axis=0))
        P_mat = np.asarray(pc_list)            # 20 seeds x n_test
        p_bar = P_mat.mean(axis=0)             # compound-level mean calibrated liability probability
        c0, c1 = RK.COSTS[ep][0], RK.COSTS[ep][1]
        # Expected loss of Bayes-optimal model action (loss units): min(p*c0, (1-p)*c1)
        # Normalised to c0 then converted to USD by L (so e_norm = min(p, (1-p)*c1/c0)).
        e_norm = np.minimum(p_bar, (1.0 - p_bar) * (c1 / c0))
        cs_main = e_norm * L_MAIN
        cs_high = e_norm * L_HIGH
        model_all_main = float(cs_main.mean())
        model_all_high = float(cs_high.mean())

        frac_model = [float(np.mean(cs_main <= P)) for P in Ps]     # model action cheaper than buying assay
        frac_model_hi = [float(np.mean(cs_high <= P)) for P in Ps]
        hybrid_main = [float(np.mean(np.minimum(cs_main, P))) for P in Ps]

        for i in range(len(y_te)):
            comp_rows.append(dict(endpoint=ep, compound_idx=i, y_true=int(y_te[i]),
                                  p_mean_20seeds=round(float(p_bar[i]), 6),
                                  expected_model_loss_norm=round(float(e_norm[i]), 6),
                                  critical_price_usd_L5M=round(float(cs_main[i]), 2),
                                  critical_price_usd_L14_88M=round(float(cs_high[i]), 2)))

        summ[ep] = dict(p_bar=p_bar, cs_main=cs_main, cs_high=cs_high,
                        frac_model=frac_model, frac_model_hi=frac_model_hi,
                        hybrid_main=hybrid_main, model_all_main=model_all_main, model_all_high=model_all_high)
        print(ep, "model-only expected cost/comp L5M = $%.0f, L14.88M = $%.0f; max model-action share in D3 band = %.3f"
              % (model_all_main, model_all_high, max(np.mean(cs_main <= P) for P in [D3_LO, D3_HI])))

# ---------------- Plot ----------------
fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(180 * MM, 66 * MM))
XT = [100, 1000, 10000, 100000, 1000000]
XL = ["100", "1k", "10k", "100k", "1M"]
for ax in (ax1, ax2, ax3):
    ax.axvspan(D3_LO, D3_HI, color=OI["light"], alpha=0.85, zorder=0)
    ax.set_xscale("log")
    ax.set_xlim(90, 6e6)
    ax.xaxis.set_minor_locator(FixedLocator([]))
    ax.xaxis.set_minor_formatter(NullFormatter())
    ax.xaxis.set_major_locator(FixedLocator(XT))
    ax.xaxis.set_major_formatter(FixedFormatter(XL))

# a: ECDF of per-compound critical price
for ep in ["hERG", "DILI", "BBB_Martins"]:
    xs = np.sort(summ[ep]["cs_main"])
    ys = np.arange(1, len(xs) + 1) / len(xs)
    ax1.step(xs, ys, where="post", color=EP_COL[ep], lw=1.2, label=EP_NICE[ep])
ax1.set_xlabel("Critical per-compound price (USD)")
ax1.set_ylabel("Cumulative share of compounds")
ax1.set_ylim(0, 1.05)
ax1.set_yticks([0.2, 0.4, 0.6, 0.8, 1.0])
ax1.set_title("a  Critical confirmatory price", loc="left", fontsize=8, fontweight="bold")
ax1.legend(loc="lower right", handlelength=1.3, borderaxespad=0.3, fontsize=7.0, labelspacing=0.2)
ax1.text((D3_LO * D3_HI) ** 0.5, 0.97, "D3", fontsize=7.0, color="#17456B", va="top", ha="center")

# b: fraction on which model action is cheaper than assay
for ep in ["hERG", "DILI", "BBB_Martins"]:
    ax2.plot(Ps, summ[ep]["frac_model"], color=EP_COL[ep], lw=1.2, label=EP_NICE[ep])
    ax2.plot(Ps, summ[ep]["frac_model_hi"], color=EP_COL[ep], lw=0.8, ls=":", alpha=0.85)
ax2.set_xlabel("Confirmatory assay price P (USD)")
ax2.set_ylabel("Share where model beats assay")
ax2.set_ylim(0, 1.05)
ax2.set_yticks([0.2, 0.4, 0.6, 0.8, 1.0])
ax2.set_title("b  Model-action share", loc="left", fontsize=8, fontweight="bold")
ax2.text((D3_LO * D3_HI) ** 0.5, 0.97, "D3", fontsize=7.0, color="#17456B", va="top", ha="center")

# c: expected cost envelope
ax3.plot(Ps, list(Ps), ls="--", color=OI["black"], lw=0.9, label="Assay all")
ax3.plot(Ps, summ["hERG"]["hybrid_main"], color=OI["blue"], lw=1.4, label="Hybrid (hERG)")
for ep in ["hERG", "DILI", "BBB_Martins"]:
    ax3.axhline(summ[ep]["model_all_main"], color=EP_COL[ep], lw=0.8, ls=":")
ax3.set_xlabel("Confirmatory assay price P (USD)")
ax3.set_ylabel("Expected cost per compound (USD)")
ax3.set_yscale("log")
ax3.yaxis.set_minor_locator(FixedLocator([]))
ax3.yaxis.set_minor_formatter(NullFormatter())
ax3.yaxis.set_major_locator(FixedLocator([100, 1000, 10000, 100000, 1000000]))
ax3.yaxis.set_major_formatter(FixedFormatter(["100", "1k", "10k", "100k", "1M"]))
ax3.set_ylim(80, 4e6)
ax3.set_title("c  Expected cost envelope", loc="left", fontsize=8, fontweight="bold")
h_model = Line2D([], [], color=OI["grey"], lw=1.0, ls=":", label="Model only")
h1, _ = ax3.get_legend_handles_labels()
ax3.legend(handles=h1 + [h_model], loc="upper left", bbox_to_anchor=(0.015, 0.99), handlelength=0.8, handletextpad=0.4, borderpad=0.1, labelspacing=0.18, fontsize=7.0)

fig.subplots_adjust(left=0.075, right=0.985, top=0.90, bottom=0.17, wspace=0.40)

# Strict panel alignment gate (nature-figure)
qa_dir = os.path.join(ROOT, "out_audit", "figure_qa")
os.makedirs(qa_dir, exist_ok=True)
nf_scripts = r"C:\Users\huawei\.workbuddy\skills\nature-figure\scripts"
if os.path.isdir(nf_scripts):
    sys.path.insert(0, nf_scripts)
    from audit_panel_alignment import require_matplotlib_panel_alignment
    require_matplotlib_panel_alignment(
        fig, json_out=os.path.join(qa_dir, "figS2_alignment.json"),
        tolerance_pt=1.5, gutter_tolerance_pt=1.5, strict=True)
    print("figS2 panel alignment gate PASSED")

out_base = os.path.join(ROOT, "figures_nc", "figS2_cost_decision_map")
fig.savefig(out_base + ".pdf")
fig.savefig(out_base + ".png", dpi=600)
print("saved", out_base + ".pdf/.png")

# Save underlying summary arrays for SourceData export
np.savez(os.path.join(qa_dir, "figS2_curves.npz"), Ps=Ps,
         **{ep + "_frac_model": np.array(summ[ep]["frac_model"]) for ep in summ},
         **{ep + "_frac_model_hi": np.array(summ[ep]["frac_model_hi"]) for ep in summ},
         **{ep + "_hybrid_main": np.array(summ[ep]["hybrid_main"]) for ep in summ})
with open(os.path.join(qa_dir, "figS2_summary.json"), "w", encoding="utf-8") as fh:
    json.dump({"D3_low_usd": D3_LO, "D3_high_usd": D3_HI, "L_main_usd": L_MAIN, "L_high_usd": L_HIGH,
               "model_all_main": {ep: summ[ep]["model_all_main"] for ep in summ},
               "model_all_high": {ep: summ[ep]["model_all_high"] for ep in summ}}, fh, indent=1)
import pickle
with open(os.path.join(qa_dir, "figS2_comp_rows.pkl"), "wb") as fh:
    pickle.dump(comp_rows, fh)
