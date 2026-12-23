# -*- coding: utf-8 -*-
"""122-target transfer benchmark (all BindingDB panels with n>=2000)."""
import os,sys,csv,json,warnings,re
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
warnings.filterwarnings("ignore")
import numpy as np
import run_keystone as RK
from rdkit import Chem
from sklearn.metrics import roc_auc_score

P="assets/external/oneadmet/oneADMET.csv"; OUT="out_audit/rx_ext_oneadmet"
census=json.load(open(OUT+"/full_column_census.json"))
targets=[x['column'] for x in census if x['column'].startswith('BindingDB') and x['n']>=2000]
print("targets n>=2000:",len(targets))

with open(P,encoding='utf-8',errors='ignore') as f: hdr=next(csv.reader(f))
i_s=hdr.index('SMILES')
colmap={c:hdr.index(c) for c in targets if c in hdr}
print("mapped:",len(colmap))

# fixed extractor from TDC hERG
(mtr,ytr),(mte,yte)=RK.load_endpoint("hERG","out_ext/tdc_cache")
rng=np.random.default_rng(0); idx=rng.permutation(len(mtr)); cut=int(0.8*len(mtr))
mf=[mtr[i] for i in idx[:cut]]; yf=ytr[idx[:cut]]
models,sc=RK.fit_sources(mf,yf,0,RK.MODEL_FAMILY)

MAXN=1500
data={c:[] for c in colmap}
with open(P,encoding='utf-8',errors='ignore') as f:
    r=csv.reader(f); next(r)
    for row in r:
        for c,i_v in colmap.items():
            if len(data[c])>=MAXN: continue
            if i_v<len(row) and row[i_v]:
                try: data[c].append((row[i_s],float(row[i_v])))
                except: pass
print("data collected")
results=[]
for c in targets:
    if c not in data or len(data[c])<200: continue
    arr=data[c]; mols=[]; vals=[]
    for s,v in arr:
        m=Chem.MolFromSmiles(s)
        if m is not None: mols.append(m); vals.append(v)
    if len(mols)<200: continue
    v=np.array(vals); y=(v>np.median(v)).astype(int)
    ps=[]
    for j in range(0,len(mols),500):
        raw=RK.predict_sources(models,sc,mols[j:j+500])
        ps.append(np.mean(np.vstack([raw[k] for k in raw]),axis=0))
    p=np.concatenate(ps); auc=roc_auc_score(y,p)
    # infer family from name
    m=re.search(r'(pIC50|pKi|pKd)_(\w+?)_',c)
    gene=m.group(2) if m else c
    results.append(dict(target=gene,column=c,n=len(y),auc=round(float(auc),4)))
    print(f"  {gene:20s} n={len(y):4d} AUC={auc:.4f}")
json.dump(results,open(OUT+"/target_panel_122.json","w"),indent=1)
aucs=[r['auc'] for r in results]
print(f"\n{len(aucs)} targets | median {np.median(aucs):.3f} | mean {np.mean(aucs):.3f} | range {min(aucs):.3f}-{max(aucs):.3f} | >0.5: {sum(1 for a in aucs if a>0.5)}")
