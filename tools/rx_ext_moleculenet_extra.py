# -*- coding: utf-8 -*-
"""MoleculeNet extra assets: HIV, tox21_anyassay, bittersweet — baseline + usability."""
import os,warnings,json
warnings.filterwarnings("ignore")
import numpy as np,pandas as pd
from rdkit import Chem, RDLogger
RDLogger.DisableLog('rdApp.*')
from rdkit.Chem import Descriptors, Crippen, rdMolDescriptors
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import roc_auc_score

D="D:/WorkBuddy/分身文件/2026-11-13-18-01-04/data/moleculenet/prepared"
OUT="out_audit/rx_ext_extra_tox"
os.makedirs(OUT,exist_ok=True)
FILES=["hiv.csv","tox21_anyassay.csv","bittersweet_bitter.csv"]
def desc(m):
    return [Descriptors.MolWt(m),Crippen.MolLogP(m),rdMolDescriptors.CalcNumHBD(m),
            rdMolDescriptors.CalcNumHBA(m),rdMolDescriptors.CalcTPSA(m),
            rdMolDescriptors.CalcNumRotatableBonds(m),rdMolDescriptors.CalcNumAromaticRings(m),
            Descriptors.FractionCSP3(m)]
rows=[]
for fn in FILES:
    d=pd.read_csv(os.path.join(D,fn))
    X=[];y=[]
    for _,r in d.iterrows():
        m=Chem.MolFromSmiles(str(r['smiles']))
        if m is None: continue
        X.append(desc(m)); y.append(int(r['label']))
    X=np.array(X); y=np.array(y)
    Xtr,Xte,ytr,yte=train_test_split(X,y,test_size=0.2,random_state=0,stratify=y)
    clf=RandomForestClassifier(n_estimators=300,random_state=0,n_jobs=8).fit(Xtr,ytr)
    p=clf.predict_proba(Xte)[:,1]
    auc=float(roc_auc_score(yte,p))
    rows.append(dict(dataset=fn.replace(".csv",""),n_valid=len(y),pos_rate=round(float(y.mean()),3),
                     n_test=len(yte),auc_random_split=round(auc,4)))
    print(f"  {fn:24s} n={len(y):6d} pos={y.mean():.3f} AUC={auc:.3f}")
json.dump(rows,open(OUT+"/moleculenet_extra.json","w"),indent=1)
