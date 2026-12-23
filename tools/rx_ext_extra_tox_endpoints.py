# -*- coding: utf-8 -*-
"""Additional toxicity/clinical endpoints (TDC TOX category: ClinTox, Skin_Reaction, Tox21 x4)."""
import os,sys,json,warnings
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
from rdkit import Chem
from rdkit.Chem import Descriptors, Crippen, rdMolDescriptors
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import roc_auc_score

SRC=r"D:/WorkBuddy/分身文件/2026-11-19-10-40-46/_research/admet/endpoints"
OUT="out_audit/rx_ext_extra_tox"
os.makedirs(OUT,exist_ok=True)
FILES=["clintox.csv","skin_reaction.csv","tox21_NR-AhR.csv","tox21_NR-ER.csv",
       "tox21_NR-PPAR-gamma.csv","tox21_SR-ARE.csv"]
def desc(m):
    return [Descriptors.MolWt(m),Crippen.MolLogP(m),rdMolDescriptors.CalcNumHBD(m),
            rdMolDescriptors.CalcNumHBA(m),rdMolDescriptors.CalcTPSA(m),
            rdMolDescriptors.CalcNumRotatableBonds(m),rdMolDescriptors.CalcNumAromaticRings(m),
            Descriptors.FractionCSP3(m)]
rows=[]
for fn in FILES:
    d=pd.read_csv(os.path.join(SRC,fn))
    tr=d[d['split']=='train']; te=d[d['split']=='test']
    def build(x):
        X=[];y=[]
        for _,r in x.iterrows():
            m=Chem.MolFromSmiles(str(r['SMILES']))
            if m is None: continue
            X.append(desc(m)); y.append(int(float(r['Y'])))
        return np.array(X),np.array(y), (np.array([str(r['SMILES']) for _,r in x.iterrows()]) if len(x) else None)
    Xtr,ytr,_=build(tr); Xte,yte,s_te=build(te)
    if len(set(ytr))<2 or len(set(yte))<2:
        print(fn,"single-class skip"); continue
    clf=RandomForestClassifier(n_estimators=300,random_state=0,n_jobs=8).fit(Xtr,ytr)
    pr=clf.predict_proba(Xte)[:,1]
    auc=float(roc_auc_score(yte,pr))
    rows.append(dict(endpoint=fn.replace(".csv",""),n_train=len(ytr),n_test=len(yte),
                     pos_rate_test=round(float(yte.mean()),3),auc=round(auc,4)))
    print(f"  {fn:28s} n_tr={len(ytr):4d} n_te={len(yte):4d} pos={yte.mean():.2f} AUC={auc:.3f}")
json.dump(rows,open(OUT+"/extra_tox_endpoints.json","w"),indent=1)
print("median AUC:",round(float(np.median([r['auc'] for r in rows])),3))
