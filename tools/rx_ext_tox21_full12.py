# -*- coding: utf-8 -*-
"""Tox21 full 12-assay panel: common random 80/20 split, RF + 8 RDKit descriptors."""
import os,warnings,json
warnings.filterwarnings("ignore")
import numpy as np,pandas as pd
from rdkit import Chem,RDLogger
RDLogger.DisableLog('rdApp.*')
from rdkit.Chem import Descriptors,Crippen,rdMolDescriptors
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import roc_auc_score

SRC=r"D:/WorkBuddy/分身文件/2026-11-13-18-01-04/data/moleculenet/tox21.csv.gz"
OUT="out_audit/rx_ext_extra_tox"; os.makedirs(OUT,exist_ok=True)
d=pd.read_csv(SRC)
ASSAYS=["NR-AR","NR-AR-LBD","NR-AhR","NR-Aromatase","NR-ER","NR-ER-LBD",
        "NR-PPAR-gamma","SR-ARE","SR-ATAD5","SR-HSE","SR-MMP","SR-p53"]
def desc(m):
    return [Descriptors.MolWt(m),Crippen.MolLogP(m),rdMolDescriptors.CalcNumHBD(m),
            rdMolDescriptors.CalcNumHBA(m),rdMolDescriptors.CalcTPSA(m),
            rdMolDescriptors.CalcNumRotatableBonds(m),rdMolDescriptors.CalcNumAromaticRings(m),
            Descriptors.FractionCSP3(m)]
mols=[]; ok=[]
for i,s in enumerate(d['smiles']):
    m=Chem.MolFromSmiles(str(s)); ok.append(m is not None); mols.append(m)
X=np.array([desc(m) for m in mols if m is not None])
sub=d[ok].reset_index(drop=True)
print("valid:",len(X),"of",len(d))
rows=[]
for a in ASSAYS:
    y=sub[a].values
    m=~pd.isna(y)
    Xa=X[m]; ya=y[m].astype(int)
    Xtr,Xte,ytr,yte=train_test_split(Xa,ya,test_size=0.2,random_state=0,stratify=ya)
    clf=RandomForestClassifier(n_estimators=300,random_state=0,n_jobs=8).fit(Xtr,ytr)
    p=clf.predict_proba(Xte)[:,1]
    auc=float(roc_auc_score(yte,p))
    rows.append(dict(assay=a,n=int(m.sum()),pos_rate=round(float(ya.mean()),3),n_test=int(len(yte)),auc=round(float(auc),4)))
    print(f"  {a:15s} n={m.sum():5d} pos={ya.mean():.3f} AUC={auc:.3f}")
json.dump(rows,open(OUT+"/tox21_full12.json","w"),indent=1)
print("median AUC:",round(float(np.median([r['auc'] for r in rows])),3))
