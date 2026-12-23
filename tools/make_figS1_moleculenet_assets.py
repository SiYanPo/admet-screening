# -*- coding: utf-8 -*-
"""Supplementary Fig. S1: MoleculeNet non-duplicate assets (S36)."""
import json
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OI={"blue":"#0072B2","orange":"#E69F00","grey":"#999999","vermillion":"#D55E00"}
plt.rcParams.update({"font.family":"sans-serif","font.sans-serif":["Arial","Helvetica","DejaVu Sans"],
 "font.size":7.5,"axes.linewidth":0.6,"axes.spines.right":False,"axes.spines.top":False,
 "xtick.labelsize":7,"ytick.labelsize":7,"pdf.fonttype":42,"ps.fonttype":42})
mm=1/25.4
rows=json.load(open("out_audit/rx_ext_extra_tox/moleculenet_extra.json"))
keys=["hiv","tox21_anyassay","bittersweet_bitter"]
labels=["HIV","tox21_anyassay","bittersweet"]
vals=[r["auc_random_split"] for r in rows]; ns=[r["n_valid"] for r in rows]
fig,ax=plt.subplots(figsize=(88*mm,66*mm))
bars=ax.bar(range(3),vals,color=[OI["blue"],OI["orange"],OI["blue"]],edgecolor="black",lw=0.4)
ax.axhline(0.5,color=OI["grey"],ls=":",lw=0.6)
ax.axhline(float(np.median(vals)),color=OI["vermillion"],ls="--",lw=0.6)
for i,(v,n) in enumerate(zip(vals,ns)):
    ax.text(i,v+0.015,f"{v+1e-9:.3f}",ha="center",fontsize=7)
    ax.text(i,0.02,f"n={n}",ha="center",fontsize=7,color="white")
ax.set_xticks(range(3)); ax.set_xticklabels(labels,fontsize=7)
ax.set_ylim(0,1.0); ax.set_ylabel("test AUC (random 80/20)")
ax.set_title("MoleculeNet non-duplicate assets (%d)"%len(vals),fontsize=7,loc="left")
plt.tight_layout(pad=0.5)
fig.savefig("figures_nc/figS1_moleculenet_assets.pdf"); fig.savefig("figures_nc/figS1_moleculenet_assets.png",dpi=300)
print("saved figS1",list(zip(labels,vals,ns)))
