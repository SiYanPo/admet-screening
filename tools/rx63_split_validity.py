# -*- coding: utf-8 -*-
"""RX-63/K-M1: scaffold vs cluster 的 test→train max-Tanimoto 分布验证。"""
import os,sys,json,warnings
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
warnings.filterwarnings("ignore")
import numpy as np
import run_keystone as RK
from rdkit import DataStructs
from rdkit.Chem.Scaffolds import MurckoScaffold

EPS=["hERG","DILI","BBB_Martins"]
OUT="out_audit/rx63_split_validity"; os.makedirs(OUT,exist_ok=True)
rows=[]
for ep in EPS:
    (mtr,ytr),(mte,yte)=RK.load_endpoint(ep,"out_ext/tdc_cache")
    # official scaffold: mtr vs mte
    reft=[RK.fp_morgan(m) for m in mtr]
    qte=[RK.fp_morgan(m) for m in mte]
    sim_off=np.array([max(DataStructs.BulkTanimotoSimilarity(f,reft)) for f in qte])
    # rederived cluster: same grouping as rx39
    allm=list(mtr)+list(mte); ally=np.concatenate([ytr,yte])
    scaf=[str(i//5) for i in range(len(allm))]
    groups={}
    for i,k in enumerate(scaf): groups.setdefault(k,[]).append(i)
    rng=np.random.default_rng(0); keys=rng.permutation(list(groups))
    tr=[];te=[];nte=0
    for k in keys:
        g=groups[k]
        if nte<int(.2*len(allm)): te+=g; nte+=len(g)
        else: tr+=g
    reft2=[RK.fp_morgan(allm[i]) for i in tr]
    qte2=[RK.fp_morgan(allm[i]) for i in te]
    sim_cl=np.array([max(DataStructs.BulkTanimotoSimilarity(f,reft2)) for f in qte2])
    r=dict(endpoint=ep,n_clusters=len(groups),cluster_bin_size=5,
           scaffold_median=round(float(np.median(sim_off)),4),
           scaffold_p25=round(float(np.percentile(sim_off,25)),4),
           cluster_median=round(float(np.median(sim_cl)),4),
           cluster_p25=round(float(np.percentile(sim_cl,25)),4),
           scaffold_frac_below_035=round(float((sim_off<0.35).mean()),4),
           cluster_frac_below_035=round(float((sim_cl<0.35).mean()),4))
    rows.append(r); print(ep,r)
json.dump(rows,open(OUT+"/split_validity.json","w"),indent=1)
print("->",OUT)
