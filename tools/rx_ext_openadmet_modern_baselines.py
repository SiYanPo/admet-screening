# -*- coding: utf-8 -*-
"""Modern baselines (HistGradientBoosting, MLP) on the 9-endpoint OpenADMET official split."""
import os,sys,json,warnings
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
from rdkit import Chem
from rdkit.Chem import Descriptors, Crippen, rdMolDescriptors
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.neural_network import MLPRegressor
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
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
def build(df):
    X=[]; ys={e:[] for e in EPS}
    for _,r in df.iterrows():
        m=Chem.MolFromSmiles(str(r["SMILES"]))
        if m is None: continue
        X.append(desc(m))
        for e in EPS: ys[e].append(r[e])
    return np.array(X),{e:np.array(v,dtype=float) for e,v in ys.items()}
Xtr,ytr=build(tr); Xte,yte=build(te)
rows=[]
for e in EPS:
    mtr=~np.isnan(ytr[e]); mte=~np.isnan(yte[e])
    if mtr.sum()<100 or mte.sum()<50: continue
    y=ytr[e][mtr]; ye=yte[e][mte]; thr=float(np.median(y))
    out=dict(endpoint=e,n_test=int(mte.sum()))
    for name,model in [
        ("HGB_desc",HistGradientBoostingRegressor(max_iter=300,random_state=0)),
        ("MLP_desc",make_pipeline(StandardScaler(),MLPRegressor(hidden_layer_sizes=(64,32),max_iter=600,random_state=0,early_stopping=False))),
    ]:
        mdl=model.fit(Xtr[mtr],y); pr=mdl.predict(Xte[mte])
        rho=float(spearmanr(ye,pr).statistic)
        yb=(ye>thr).astype(int)
        auc=float(roc_auc_score(yb,pr)) if len(set(yb))>1 else float('nan')
        out[name+"_rho"]=round(rho,3); out[name+"_auc"]=None if np.isnan(auc) else round(auc,3)
    rows.append(out); print(f"  {e:30s} HGB rho={out['sidebar HGB_desc_rho'] if False else out['HGB_desc_rho']:.3f} MLP rho={out['MLP_desc_rho']:.3f}")
json.dump(rows,open(OUT+"/modern_baselines.json","w"),indent=1)
import numpy as np
print("median HGB rho %.3f | MLP rho %.3f"%(np.median([r['HGB_desc_rho'] for r in rows]),np.median([r['MLP_desc_rho'] for r in rows])))
