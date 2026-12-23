# -*- coding: utf-8 -*-
"""Official OpenADMET-ExpansionRx train/test benchmark on 8 endpoints.

Data: Zenodo 10.5281/zenodo.21504733 (CC-BY-4.0), official ML-ready split.
Train on train.csv, evaluate on test.csv -- a genuinely held-out, uniformly
measured external benchmark (as opposed to literature-aggregated oneADMET).
"""
import os,sys,json,warnings
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
import run_keystone as RK
from rdkit import Chem
from rdkit.Chem import Descriptors, Crippen, rdMolDescriptors
from scipy.stats import spearmanr
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import r2_score, roc_auc_score

D="assets/external/openadmet"; OUT="out_audit/rx_ext_openadmet_bench"; os.makedirs(OUT,exist_ok=True)
tr=pd.read_csv(D+"/expansion_data_train.csv"); te=pd.read_csv(D+"/expansion_data_test.csv")
endpoints=[c for c in tr.columns if c not in ("Molecule Name","SMILES")]
print("endpoints:",endpoints)

def feats(m):
    return [Descriptors.MolWt(m),Crippen.MolLogP(m),rdMolDescriptors.CalcNumHBD(m),
            rdMolDescriptors.CalcNumHBA(m),rdMolDescriptors.CalcTPSA(m),
            rdMolDescriptors.CalcNumRotatableBonds(m),rdMolDescriptors.CalcNumAromaticRings(m),
            Descriptors.FractionCSP3(m)]

def prep(df):
    X=[]; y={e:[] for e in endpoints}
    for _,r in df.iterrows():
        m=Chem.MolFromSmiles(str(r["SMILES"]))
        if m is None: continue
        X.append(feats(m))
        for e in endpoints:
            y[e].append(r[e])
    return np.array(X),{e:np.array(v,dtype=float) for e,v in y.items()}

Xtr,ytr=prep(tr); Xte,yte=prep(te)
print("train/test molecules:",len(Xtr),len(Xte))

res=[]
for e in endpoints:
    mtr=~np.isnan(ytr[e]); mte=~np.isnan(yte[e])
    if mtr.sum()<100 or mte.sum()<50: 
        res.append(dict(endpoint=e,n_train=int(mtr.sum()),n_test=int(mte.sum()),note="insufficient")); continue
    model=RandomForestRegressor(n_estimators=300,random_state=0,n_jobs=8).fit(Xtr[mtr],ytr[e][mtr])
    pred=model.predict(Xte[mte]); obs=yte[e][mte]
    rho=float(spearmanr(obs,pred).statistic); r2=float(r2_score(obs,pred))
    # binary AUC via median split of training distribution (pre-registered rule)
    thr=float(np.median(ytr[e][mtr])); yb=(obs>thr).astype(int); pb=(pred>thr).astype(int)
    auc=float(roc_auc_score(yb,pred)) if len(set(yb))>1 else None
    r=dict(endpoint=e,n_train=int(mtr.sum()),n_test=int(mte.sum()),
           spearman=round(rho,4),r2=round(r2,4),
           auc_median_split=(round(auc,4) if auc else None),threshold=round(thr,4))
    res.append(r); print(f"  {e:32s} n={mte.sum():4d} rho={rho:.3f} R2={r2:.3f} AUC={r['auc_median_split']}")
json.dump(dict(source="Zenodo 10.5281/zenodo.21504733",license="CC-BY-4.0",
               split="official ML-ready train/test",model="RF300 on 8 RDKit descriptors",results=res),
          open(OUT+"/openadmet_benchmark.json","w"),indent=1)
print("->",OUT)
