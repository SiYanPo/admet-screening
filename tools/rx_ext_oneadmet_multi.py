# -*- coding: utf-8 -*-
"""Stream 8 oneADMET ADMET endpoints; cross-database AUC with TDC-trained model."""
import os,sys,csv,json,warnings
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
warnings.filterwarnings("ignore")
import numpy as np
import run_keystone as RK
from rdkit import Chem
from sklearn.metrics import roc_auc_score

P="assets/external/oneadmet/oneADMET.csv"; OUT="out_audit/rx_ext_oneadmet"
ENDPOINTS=[
 ("LogPow","PUBLIC___LogPow_Public.csv","lipophilicity"),
 ("LD50_rat","pLD50-po-Rat-pmg%kg_Public.csv","toxicity"),
 ("LogS_water","PUBLIC___LogS_Water_Public.csv","solubility"),
 ("CYP3A4","PUBLIC___pIC50_CYP3A4_HUMAN_Biochemical_Public.csv","metabolism"),
 ("LogD74","PUBLIC___LogD74_Public.csv","distribution"),
 ("HalfLife_human","Half-Life_Human-Plasma-pHours_Public.csv","excretion"),
 ("PPB_human","PPB_Human_Public.csv","distribution"),
 ("CYP2D6","PUBLIC___pIC50_CYP2D6_HUMAN_Biochemical_Public.csv","metabolism"),
]

# train one generic TDC hERG model as the fixed feature extractor
(mtr,ytr),(mte,yte)=RK.load_endpoint("hERG","out_ext/tdc_cache")
rng=np.random.default_rng(0); idx=rng.permutation(len(mtr)); cut=int(0.8*len(mtr))
mf=[mtr[i] for i in idx[:cut]]; yf=ytr[idx[:cut]]
models,sc=RK.fit_sources(mf,yf,0,RK.MODEL_FAMILY)

with open(P,encoding='utf-8',errors='ignore') as f: hdr=next(csv.reader(f))
i_s=hdr.index('SMILES')
results=[]
for name,col,task in ENDPOINTS:
    i_v=hdr.index(col); sm=[]; val=[]
    with open(P,encoding='utf-8',errors='ignore') as f:
        r=csv.reader(f); next(r)
        for row in r:
            if len(row)>i_v and row[i_v]:
                try: sm.append(row[i_s]); val.append(float(row[i_v]))
                except: pass
    if len(sm)>6000:  # cap for memory
        sub=rng.choice(len(sm),6000,replace=False); sm=[sm[i] for i in sub]; val=[val[i] for i in sub]
    mols=[Chem.MolFromSmiles(s) for s in sm]; keep=[i for i,m in enumerate(mols) if m is not None]
    mols=[mols[i] for i in keep]; v=np.array([val[i] for i in keep])
    med=float(np.median(v)); y=(v>med).astype(int)
    if len(set(y))<2: results.append(dict(endpoint=name,task=task,n=0,note="single class")); continue
    raw=RK.predict_sources(models,sc,mols)
    p=np.mean(np.vstack([raw[k] for k in raw]),axis=0)
    auc=roc_auc_score(y,p)
    results.append(dict(endpoint=name,task=task,n=len(y),median=round(med,4),
                        auc=round(float(auc),4),note="median split, TDC hERG model as fixed extractor"))
    print(name,task,"n=",len(y),"AUC=",round(auc,4))
json.dump(results,open(OUT+"/multi_endpoint_census.json","w"),indent=1)
print("->",OUT+"/multi_endpoint_census.json")
