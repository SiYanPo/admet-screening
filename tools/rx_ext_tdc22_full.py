# -*- coding: utf-8 -*-
"""TDC ADMET 22-endpoint completeness: the 9 regression endpoints not in the c*-panel."""
import os,sys,json,warnings
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
from rdkit import Chem
from rdkit.Chem import Descriptors, Crippen, rdMolDescriptors
from scipy.stats import spearmanr
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import roc_auc_score

D="out_ext/tdc_cache/admet_group"; OUT="out_audit/rx_ext_tdc22"
os.makedirs(OUT,exist_ok=True)
EPS=["caco2_wang","clearance_hepatocyte_az","clearance_microsome_az",
     "half_life_obach","ld50_zhu","lipophilicity_astrazeneca","ppbr_az",
     "solubility_aqsoldb","vdss_lombardo"]

def desc(m):
    return [Descriptors.MolWt(m),Crippen.MolLogP(m),rdMolDescriptors.CalcNumHBD(m),
            rdMolDescriptors.CalcNumHBA(m),rdMolDescriptors.CalcTPSA(m),
            rdMolDescriptors.CalcNumRotatableBonds(m),rdMolDescriptors.CalcNumAromaticRings(m),
            Descriptors.FractionCSP3(m)]

rows=[]
for ep in EPS:
    tr=pd.read_csv(f"{D}/{ep}/train_val.csv"); te=pd.read_csv(f"{D}/{ep}/test.csv")
    Xtr=[];ytr=[];Xte=[];yte=[]
    for _,r in tr.iterrows():
        m=Chem.MolFromSmiles(str(r["Drug"]))
        if m is not None: Xtr.append(desc(m)); ytr.append(float(r["Y"]))
    for _,r in te.iterrows():
        m=Chem.MolFromSmiles(str(r["Drug"]))
        if m is not None: Xte.append(desc(m)); yte.append(float(r["Y"]))
    if len(Xtr)<100 or len(Xte)<50: continue
    Xtr=np.array(Xtr); ytr=np.array(ytr); Xte=np.array(Xte); yte=np.array(yte)
    mdl=RandomForestRegressor(n_estimators=200,random_state=0,n_jobs=8).fit(Xtr,ytr)
    pr=mdl.predict(Xte)
    rho=float(spearmanr(yte,pr).statistic)
    thr=float(np.median(ytr)); yb=(yte>thr).astype(int)
    auc=float(roc_auc_score(yb,pr)) if len(set(yb))>1 else None
    rows.append(dict(endpoint=ep,n_train=len(ytr),n_test=len(yte),
                     spearman=round(rho,4),auc_median_split=(round(auc,4) if auc else None),
                     note="TDC ADMET group official split; RF200 on 8 RDKit descriptors"))
    print(f"  {ep:28s} n_test={len(yte):4d} rho={rho:.3f} AUC={rows[-1]['auc_median_split']}")
json.dump(rows,open(OUT+"/tdc22_regression9.json","w"),indent=1)
aucs=[r['auc_median_split'] for r in rows if r['auc_median_split'] is not None]
print(f"\n{len(rows)} regression endpoints | median AUC {np.median(aucs):.3f} | median rho {np.median([r['spearman'] for r in rows]):.3f}")
