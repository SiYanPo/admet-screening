# -*- coding: utf-8 -*-
"""Scaffold-split sensitivity for the 9-endpoint OpenADMET benchmark (vs official split)."""
import os,sys,json,warnings
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
from rdkit import Chem
from rdkit.Chem import Descriptors, Crippen, rdMolDescriptors
from rdkit.Chem.Scaffolds import MurckoScaffold
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import roc_auc_score
from scipy.stats import spearmanr

D="assets/external/openadmet"; OUT="out_audit/rx_ext_openadmet_bench"
tr=pd.read_csv(D+"/expansion_data_train.csv"); te=pd.read_csv(D+"/expansion_data_test.csv")
EPS=[c for c in tr.columns if c not in ("Molecule Name","SMILES")]
def desc(m):
    return [Descriptors.MolWt(m),Crippen.MolLogP(m),rdMolDescriptors.CalcNumHBD(m),
            rdMolDescriptors.CalcNumHBA(m),rdMolDescriptors.CalcTPSA(m),
            rdMolDescriptors.CalcNumRotatableBonds(m),rdMolDescriptors.CalcNumAromaticRings(m),
            Descriptors.FractionCSP3(m)]
def prep(df):
    X=[]; ys={e:[] for e in EPS}; scaf=[]; ok=[]
    for _,r in df.iterrows():
        m=Chem.MolFromSmiles(str(r["SMILES"]))
        if m is None: ok.append(False); continue
        ok.append(True); X.append(desc(m))
        scaf.append(MurckoScaffold.MurckoScaffoldSmiles(mol=m))
        for e in EPS: ys[e].append(r[e])
    return np.array(X),{e:np.array(v,dtype=float) for e,v in ys.items()},scaf
Xtr,ytr,str_=prep(tr); Xte,yte,ste=prep(te)
# combined: scaffold-grouped split: hold out test scaffolds that are NOT in train + all official test? 
# Instead: group split on combined (train+test) by scaffold: 80/20 via sha1 hash on scaffold
import hashlib
def bucket(s):
    h=hashlib.md5(s.encode()).hexdigest()
    return int(h[:8],16)%5  # 5 folds
btr=np.array([bucket(s) for s in str_]); bte=np.array([bucket(s) for s in ste])
res=[]
for e in EPS:
    mtr=~np.isnan(ytr[e]); mte=~np.isnan(yte[e])
    if mtr.sum()<100 or mte.sum()<50: continue
    # scaffold split: train only scaffolds whose bucket != 0; test = bucket 0
    trm=mtr & (btr>0); tem=mte & (bte==0)
    if trm.sum()<100 or tem.sum()<40: continue
    y=ytr[e][trm]; ye=yte[e][tem]
    mdl=RandomForestRegressor(n_estimators=200,random_state=0,n_jobs=8).fit(Xtr[trm],y)
    pr=mdl.predict(Xte[tem]); rho=float(spearmanr(ye,pr).statistic)
    thr=float(np.median(y)); yb=(ye>thr).astype(int)
    auc=float(roc_auc_score(yb,pr)) if len(set(yb))>1 else float('nan')
    res.append(dict(endpoint=e,n_train=int(trm.sum()),n_test=int(tem.sum()),
                    scaffold_rho=round(rho,3),scaffold_auc=None if np.isnan(auc) else round(auc,3)))
    print(f"  {e:30s} n_tr={trm.sum():4d} n_te={tem.sum():4d} rho={rho:.3f} AUC={auc:.3f}")
json.dump(res,open(OUT+"/scaffold_sensitivity.json","w"),indent=1)
rhos=[x['scaffold_rho'] for x in res]; aucs=[x['scaffold_auc'] for x in res if x['scaffold_auc']]
print("scaffold-split median rho %.3f | median AUC %.3f | n=%d"%(np.median(rhos),np.median(aucs),len(res)))
