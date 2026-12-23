# -*- coding: utf-8 -*-
"""What drives transfer? Ligand-space similarity to hERG training set vs AUC."""
import os,sys,csv,json,warnings,re
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
warnings.filterwarnings("ignore")
import numpy as np
import run_keystone as RK
from rdkit import Chem
from rdkit import DataStructs
from scipy.stats import spearmanr,pearsonr

OUT="out_audit/rx_ext_oneadmet"
P="assets/external/oneadmet/oneADMET.csv"
d=json.load(open(OUT+"/target_panel_122.json"))
cols={x['target']:x['column'] for x in d}

with open(P,encoding='utf-8',errors='ignore') as f: hdr=next(csv.reader(f))
i_s=hdr.index('SMILES')
idx={c:hdr.index(c) for c in cols.values() if c in hdr}

# hERG training fingerprints
(mtr,ytr),(mte,yte)=RK.load_endpoint("hERG","out_ext/tdc_cache")
rng=np.random.default_rng(0); ii=rng.permutation(len(mtr)); cut=int(0.8*len(mtr))
mh=[mtr[i] for i in ii[:cut]]
hf=[RK.fp_morgan(m) for m in mh]

# collect up to 300 molecules per target (enough for median similarity)
MAXN=300
data={c:[] for c in idx}
with open(P,encoding='utf-8',errors='ignore') as f:
    r=csv.reader(f); next(r)
    for row in r:
        for c,i_v in idx.items():
            if len(data[c])>=MAXN: continue
            if i_v<len(row) and row[i_v]: data[c].append(row[i_s])

rows=[]
for t,c in cols.items():
    if c not in data: continue
    fps=[]
    for s in data[c]:
        m=Chem.MolFromSmiles(s)
        if m is not None: fps.append(RK.fp_morgan(m))
    if len(fps)<50: continue
    sims=np.array([max(DataStructs.BulkTanimotoSimilarity(fp,hf)) for fp in fps])
    rows.append(dict(target=t,auc=next(x['auc'] for x in d if x['target']==t),
                     median_max_sim=round(float(np.median(sims)),4),
                     frac_above_035=round(float((sims>=0.35).mean()),4)))
aucs=np.array([r['auc'] for r in rows]); sims=np.array([r['median_max_sim'] for r in rows])
print("n:",len(rows))
print("Spearman(AUC, median_max_Tanimoto)=%.4f p=%.2e"%(spearmanr(aucs,sims).statistic,spearmanr(aucs,sims).pvalue))
print("Pearson(AUC, median_max_Tanimoto)=%.4f p=%.2e"%(pearsonr(aucs,sims).statistic,pearsonr(aucs,sims).pvalue))
# also frac above 0.35
fr=np.array([r['frac_above_035'] for r in rows])
print("Spearman(AUC, frac_above_0.35)=%.4f p=%.2e"%(spearmanr(aucs,fr).statistic,spearmanr(aucs,fr).pvalue))
print("median sim range: %.3f - %.3f"%(sims.min(),sims.max()))
json.dump(dict(n=len(rows),spearman_auc_vs_sim=round(float(spearmanr(aucs,sims).statistic),4),
               spearman_p=float(spearmanr(aucs,sims).pvalue),
               pearson_auc_vs_sim=round(float(pearsonr(aucs,sims).statistic),4),
               spearman_auc_vs_frac035=round(float(spearmanr(aucs,fr).statistic),4),
               rows=rows), open(OUT+"/panel_drivers.json","w"),indent=1)
print("-> panel_drivers.json")
