# -*- coding: utf-8 -*-
"""Fig 8: cross-species concordance (a-c) and RLM/censoring (d). NC style."""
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
d=json.load(open("out_audit/rx_ext_oneadmet/cross_species_concordance.json"))
d=[x for x in d if not x.get("duplicate_suspect",0)]  # exclude 5 duplicate-column pairs
rlm=json.load(open("out_audit/rx_ext_openadmet_bench/rlm_censoring.json"))

fig,axes=plt.subplots(2,2,figsize=(W2,124*MM))
(ax1,ax2),(ax3,ax4)=axes

# (a) scatter pearson vs agreement
xs=np.array([x['pearson'] for x in d]); ys=np.array([x['agree_at_6'] for x in d])
ax1.scatter(xs,ys,s=6,color=OI['blue'],edgecolor=OI['grey'],lw=0.3,zorder=3)
low=sorted([x for x in d if x['agree_at_6']<0.6],key=lambda z:z['agree_at_6'])
offs=[(-0.02,0.075),(0.05,0.055),(0.03,-0.11)]
for x,dy in zip(low,offs):
    ax1.annotate(f"{x['gene']} {x['agree_at_6']:.2f}",xy=(x['pearson'],x['agree_at_6']),
                 xytext=(x['pearson']+dy[0],x['agree_at_6']+dy[1]),fontsize=7,
                 arrowprops=dict(arrowstyle="-",lw=0.3,color=OI['grey']))
    ax1.scatter([x['pearson']],[x['agree_at_6']],s=12,color=OI['vermillion'],zorder=4)
ax1.axhline(0.885,color=OI['grey'],ls="--",lw=0.5); ax1.axvline(0.815,color=OI['grey'],ls="--",lw=0.5)
ax1.set_xlabel("Pearson r (HUMAN vs RAT pIC50/pKi)")
ax1.set_ylabel("agreement at pIC50≥6")
ax1.set_title("56 HUMAN–RAT pairs (5 duplicates excluded)",fontsize=7,loc="left")

# (b) sorted agreement lollipop
sg=sorted(d,key=lambda x:x['agree_at_6'])
yy=np.arange(len(sg)); ax2.hlines(yy,0.3,[x['agree_at_6'] for x in sg],color=OI['grey'],lw=0.4)
ax2.plot([x['agree_at_6'] for x in sg],yy,"o",ms=1.8,color=OI['blue'])
ax2.axvline(0.885,color=OI['vermillion'],ls="-",lw=0.6); ax2.axvline(0.6,color=OI['grey'],ls=":",lw=0.5)
ax2.set_yticks([]); ax2.set_xlim(0.3,1.02)
ax2.set_xlabel("cross-species agreement (sorted)")
ax2.set_title("Agreement rises to 1.0 for most pairs",fontsize=7,loc="left")
ax2.text(0.878,len(sg)*0.62,"median 0.885",fontsize=7,color=OI['vermillion'],rotation=90)
ax2.text(0.57,len(sg)*0.4,"0.6",fontsize=7,color=OI['grey'])

# (c) offset histogram (human - rat)
off=np.array([x['med_diff_human_minus_rat'] for x in d])
ax3.hist(off,bins=np.linspace(-2.5,1.5,25),color=OI['orange'],edgecolor="white",lw=0.3)
ax3.axvline(0,color=OI['black'],lw=0.5)
ax3.axvline(1.12,color=OI['vermillion'],ls="--",lw=0.6); ax3.axvline(-2.03,color=OI['vermillion'],ls="--",lw=0.6)
ax3.set_xlabel("median offset HUMAN − RAT (log units)")
ax3.set_ylabel("pairs")
ax3.set_title("Offsets are bidirectional",fontsize=7,loc="left")
ax3.text(1.05,ax3.get_ylim()[1]*0.62,"ACHA3 +1.12",fontsize=7,rotation=90,color=OI['vermillion'])
ax3.text(-2.0,ax3.get_ylim()[1]*0.62,"CCKAR −2.03",fontsize=7,rotation=90,color=OI['vermillion'])

# (d) RLM AUC + censoring
ax4.bar([0],[rlm['auc_median_split']],width=0.5,color=OI['purple'],edgecolor=OI['black'],lw=0.4)
ax4.axhline(0.5,color=OI['grey'],ls=":",lw=0.6)
ax4.set_xticks([0]); ax4.set_xticklabels(["RLM CLint\n(n=553, raw only)"],fontsize=7)
ax4.set_ylim(0,1.0); ax4.set_ylabel("AUC (median split)")
ax4.text(0,rlm['auc_median_split']+0.03,"0.762",ha="center",fontsize=7)
ax4.set_title("RLM CLint AUC and raw censoring",fontsize=7,loc="left")
ax4.text(0.42,0.62,"censored cells\n0.91% (697/76,180)",transform=ax4.transAxes,fontsize=7)
ax4.text(0.42,0.32,"Spearman 0.516",transform=ax4.transAxes,fontsize=7,color="white")

for ax,lbl in zip([ax1,ax2,ax3,ax4],"abcd"):
    ax.text(-0.14,1.04,lbl,transform=ax.transAxes,fontsize=8,fontweight="bold",va="bottom")
fig.tight_layout(pad=0.6)
fig.savefig(OUT+"/extfig2_species_censoring.pdf"); fig.savefig(OUT+"/extfig2_species_censoring.png",dpi=300)
print("saved fig8")
