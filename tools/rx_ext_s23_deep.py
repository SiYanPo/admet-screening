# -*- coding: utf-8 -*-
"""S23 deep dive: model & feature comparison on the official-split endpoints."""
import os,sys,json,warnings
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
from rdkit import Chem
from rdkit.Chem import Descriptors, Crippen, rdMolDescriptors
from scipy.stats import spearmanr
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import roc_auc_score

D="assets/external/openadmet"; OUT="out_audit/rx_ext_openadmet_bench"
tr=pd.read_csv(D+"/expansion_data_train.csv"); te=pd.read_csv(D+"/expansion_data_test.csv")
EPS=[c for c in tr.columns if c not in ("Molecule Name","SMILES")]
print("endpoints:",len(EPS))

def desc(m):
    return [Descriptors.MolWt(m),Crippen.MolLogP(m),rdMolDescriptors.CalcNumHBD(m),
            rdMolDescriptors.CalcNumHBA(m),rdMolDescriptors.CalcTPSA(m),
            rdMolDescriptors.CalcNumRotatableBonds(m),rdMolDescriptors.CalcNumAromaticRings(m),
            Descriptors.FractionCSP3(m)]
def fp(m):
    a=np.zeros(2048); from rdkit import DataStructs
    v=Chem.rdMolDescriptors.GetMorganFingerprintAsBitVect(m,2,nBits=2048)
    return np.array(v)

def build(df,fn):
    X=[]; ys={e:[] for e in EPS}; ok=[]
    for _,r in df.iterrows():
        m=Chem.MolFromSmiles(str(r["SMILES"]))
        if m is None: ok.append(False); continue
        ok.append(True); X.append(fn(m))
        for e in EPS: ys[e].append(r[e])
    return np.array(X),{e:np.array(v,dtype=float) for e,v in ys.items()}

Xtr_d,ytr_d=build(tr,desc); Xte_d,yte_d=build(te,desc)
Xtr_f,ytr_f=build(tr,fp);  Xte_f,yte_f=build(te,fp)
res=[]
for e in EPS:
    mtr=~np.isnan(ytr_d[e]); mte=~np.isnan(yte_d[e])
    if mtr.sum()<100 or mte.sum()<50: continue
    y=ytr_d[e][mtr]; ye=yte_d[e][mte]; thr=float(np.median(y))
    out=dict(endpoint=e,n_test=int(mte.sum()))
    def ev(Xtr,ytr,model,Xte):
        mdl=model.fit(Xtr,ytr)
        pr=mdl.predict(Xte)
        auc=roc_auc_score((ye>thr).astype(int),pr) if len(set((ye>thr)))>1 else None
        return round(float(spearmanr(ye,pr).statistic),3), (round(float(auc),3) if auc else None)
    for name,model,Xtr,Xte in [
        ("RF_desc",RandomForestRegressor(n_estimators=200,random_state=0,n_jobs=8),Xtr_d[mtr],Xte_d[mte]),
        ("Ridge_desc",Ridge(alpha=1.0),Xtr_d[mtr],Xte_d[mte]),
        ("RF_morgan",RandomForestRegressor(n_estimators=200,random_state=0,n_jobs=8),Xtr_f[mtr],Xte_f[mte]),
    ]:
        rho,auc=ev(Xtr,y,model,Xte)
        out[name+"_rho"]=rho; out[name+"_auc"]=auc
    res.append(out); print(f"  {e:32s} RF_desc ρ={out['RF_desc_rho']:.3f} | Ridge ρ={out['Ridge_desc_rho']:.3f} | RF_fp ρ={out['RF_morgan_rho']:.3f}")
json.dump(res,open(OUT+"/s23_model_feature_comparison.json","w"),indent=1)
print("-> s23_model_feature_comparison.json")
