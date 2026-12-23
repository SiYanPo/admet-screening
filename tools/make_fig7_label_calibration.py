# -*- coding: utf-8 -*-
"""Fig 7: label-source calibration, transfer boundary, duplicate audit (NC style)."""
import json
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OI={"blue":"#0072B2","orange":"#E69F00","green":"#009E73","vermillion":"#D55E00",
    "purple":"#CC79A7","sky":"#56B4E9","yellow":"#F0E442","grey":"#999999","black":"#000000"}
plt.rcParams.update({"font.family":"sans-serif","font.sans-serif":["Arial","Helvetica","DejaVu Sans"],
 "font.size":7.5,"axes.linewidth":0.6,"axes.spines.right":False,"axes.spines.top":False,
 "xtick.major.width":0.6,"ytick.major.width":0.6,"xtick.labelsize":7,"ytick.labelsize":7,
 "legend.fontsize":7,"pdf.fonttype":42,"ps.fonttype":42})
MM=1/25.4; W2=180*MM; OUT="figures_nc"
scan=json.load(open("out_audit/rx_ext_oneadmet/herg_threshold_scan.json"))
lse=json.load(open("out_audit/rx_ext_oneadmet/s24_label_source_effect.json"))
p122=json.load(open("out_audit/rx_ext_oneadmet/target_panel_122.json"))
cmp9=json.load(open("out_audit/rx_ext_openadmet_bench/s23_model_feature_comparison.json"))

fig=plt.figure(figsize=(W2,165*MM))
gs=fig.add_gridspec(2,3,height_ratios=[1.0,1.0],hspace=0.55,wspace=0.42)
ax1=fig.add_subplot(gs[0,0]); ax2=fig.add_subplot(gs[0,1]); ax3=fig.add_subplot(gs[0,2])
ax4=fig.add_subplot(gs[1,0]); ax5=fig.add_subplot(gs[1,1]); ax6=fig.add_subplot(gs[1,2])

# (a) threshold scan
ts=[x['threshold'] for x in scan['threshold_scan']]
ag=[x['agree'] for x in scan['threshold_scan']]
ax1.plot(ts,ag,"-o",color=OI['blue'],ms=3.2,lw=0.9,label="raw agreement")
ax1.plot(ts,[x['kappa'] for x in scan['threshold_scan']],"s--",color=OI['orange'],ms=2.6,lw=0.8,label="Cohen κ")
ax1.axhline(0.5,color=OI['grey'],ls=":",lw=0.5)
ax1.set_xlabel("pIC50 threshold"); ax1.set_ylabel("cross-source agreement")
ax1.set_ylim(0,1.05); ax1.legend(frameon=False,loc="upper left",handletextpad=0.4)
ax1.set_title("Agreement vs threshold",fontsize=7,loc="left")
ax1.annotate("49.7% at 5",xy=(5,0.497),xytext=(4.2,0.32),fontsize=7,
             arrowprops=dict(arrowstyle="-",lw=0.4,color=OI['grey']))
ax1.annotate("93% at 6.5",xy=(6.5,0.933),xytext=(6.0,0.68),fontsize=7,
             arrowprops=dict(arrowstyle="-",lw=0.4,color=OI['grey']))

# (b) label-source AUC swing
k=[lse['auc_vs_KCNH2_5'],lse['auc_KCNH2_6']]; h=[lse['auc_vs_hamster_5'],lse['auc_hamster_6']]
x=np.arange(2); w=0.3
ax2.bar(x-w/2,k,w,color=OI['sky'],edgecolor=OI['black'],lw=0.4,label="KCNH2 lab.")
ax2.bar(x+w/2,h,w,color=OI['vermillion'],edgecolor=OI['black'],lw=0.4,label="hamster-cell lab.")
for xi,kv,hv in zip(x,k,h):
    ax2.text(xi-w/2,kv+0.012,f"{kv+1e-9:.3f}",ha="center",fontsize=7)
    ax2.text(xi+w/2,hv+0.012,f"{hv+1e-9:.3f}",ha="center",fontsize=7)
ax2.axhline(0.5,color=OI['grey'],ls=":",lw=0.5)
ax2.set_xticks(x); ax2.set_xticklabels(["pIC50≥5\n(pos 0.23 / 0.73)","pIC50≥6\n(pos 0.08 / 0.23)"])
ax2.set_ylabel("AUC of one fixed model"); ax2.set_ylim(0,0.95)
ax2.legend(frameon=False,loc="upper right",handletextpad=0.4,borderaxespad=0.3)
ax2.set_title("Label-source AUC swing",fontsize=7,loc="left")

# (e) duplicate-column audit (NEW)
labels=["2D6/2C19","3A4/hERG","LogER","1A2/BDB","2C9/BDB","2D6/BDB","3A4/BDB","hERG/BDB"]
vals=[0.871,0.862,0.833,0.940,0.975,0.982,0.879,0.000]
cols=[OI['grey']]*7+[OI['blue']]
ax5.bar(np.arange(len(vals)),vals,color=cols,edgecolor=OI['black'],lw=0.4)
ax5.axhline(0.5,color=OI['vermillion'],ls="--",lw=0.5)
ax5.set_xticks(np.arange(len(vals))); ax5.set_xticklabels(labels,fontsize=7,rotation=45,ha="right")
ax5.set_ylabel("identical-value share"); ax5.set_ylim(0,1.05)
ax5.set_title("Duplicates vs hERG (0.000)",fontsize=7,loc="left")
ax5.text(7,0.05,"0.000",ha="center",fontsize=7,color=OI['blue'])

# (c) 122-target AUC histogram
aucs=np.array([r['auc'] for r in p122])
ax3.hist(aucs,bins=np.linspace(0.30,0.85,22),color=OI['blue'],edgecolor="white",lw=0.3)
ax3.axvline(0.5,color=OI['grey'],ls="--",lw=0.6)
ax3.axvline(float(np.median(aucs)),color=OI['vermillion'],ls="-",lw=0.8)
ax3.set_xlabel("per-target AUC (hERG extractor)"); ax3.set_ylabel("targets")
ax3.set_title("122 target panels, median 0.538",fontsize=7,loc="left")
ax3.text(0.53,0.75,f"81/122 > 0.5\np = 0.0004",transform=ax3.transAxes,fontsize=7)
ax3.text(float(np.median(aucs))+0.01,ax3.get_ylim()[1]*0.92,"median",fontsize=7,color=OI['vermillion'])

# (d) model comparison
eps=[r['endpoint'].replace("Caco-2 Permeability ","Caco2 ") for r in cmp9]
y=np.arange(len(cmp9))
dsc=[r['RF_desc_rho'] for r in cmp9]; rdg=[r['Ridge_desc_rho'] for r in cmp9]; mor=[r['RF_morgan_rho'] for r in cmp9]
ax4.plot(dsc,y,"o",ms=2.8,color=OI['grey'],label="RF + 8 descriptors")
ax4.plot(rdg,y,"^",ms=2.8,color=OI['orange'],label="Ridge + 8 descriptors")
ax4.plot(mor,y,"o",ms=2.8,color=OI['blue'],label="RF + Morgan2048")
for yi,d,m in zip(y,dsc,mor):
    ax4.plot([min(d,m),max(d,m)],[yi,yi],color=OI['grey'],lw=0.4)
ax4.set_yticks(y); ax4.set_yticklabels(eps,fontsize=7)
ax4.set_xlabel("Spearman ρ (official split)")
ax4.set_title("Model comparison: Morgan wins 7/9",fontsize=7,loc="left")
ax4.legend(frameon=True,facecolor="white",edgecolor="none",loc="upper left",fontsize=7,handletextpad=0.4)

# (f) six extra toxicity endpoints (S35) + HIV & bittersweet (S36)
et=json.load(open("out_audit/rx_ext_extra_tox/extra_tox_endpoints.json"))
mnet=json.load(open("out_audit/rx_ext_extra_tox/moleculenet_extra.json"))
names=[r['endpoint'].replace("tox21_","").replace("clintox","ClinTox").replace("skin_reaction","Skin") for r in et]+["HIV","bittersweet"]
vals=[r['auc'] for r in et]+[mnet[0]['auc_random_split'],mnet[2]['auc_random_split']]
cols=[OI['sky']]*len(et)+[OI['blue'],OI['orange']]
ax6.bar(range(len(vals)),vals,color=cols,edgecolor=OI['black'],lw=0.4)
ax6.axhline(0.5,color=OI['grey'],ls=":",lw=0.6)
ax6.axhline(float(np.median(vals)),color=OI['vermillion'],ls="--",lw=0.6)
for i,v in enumerate(vals): ax6.text(i,v+0.012,f"{v:.2f}",ha="center",fontsize=7)
ax6.set_xticks(range(len(vals))); ax6.set_xticklabels(names,fontsize=7,rotation=40,ha="right")
ax6.set_ylim(0,1.0); ax6.set_ylabel("AUC (test)")
ax6.set_title("8 extra endpoints: median 0.80",fontsize=7,loc="left")

for ax,lbl in zip([ax1,ax2,ax3,ax4,ax5,ax6],"abcdef"):
    ax.text(-0.16,1.05,lbl,transform=ax.transAxes,fontsize=8,fontweight="bold",va="bottom")
fig.savefig(OUT+"/extfig1_label_calibration.pdf",bbox_inches="tight")
fig.savefig(OUT+"/extfig1_label_calibration.png",dpi=300,bbox_inches="tight")
print("saved fig7 5-panel")
