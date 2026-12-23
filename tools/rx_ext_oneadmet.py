# -*- coding: utf-8 -*-
"""Cross-database external validation on oneADMET hERG (independent assay source)."""
import os,sys,csv,json,warnings
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
warnings.filterwarnings("ignore")
import numpy as np
import run_keystone as RK
from rdkit import Chem
from rdkit import DataStructs
from sklearn.metrics import roc_auc_score

P="assets/external/oneadmet/oneADMET.csv"
OUT="out_audit/rx_ext_oneadmet"; os.makedirs(OUT,exist_ok=True)
ep="hERG"

# 1. stream oneADMET hERG
with open(P,encoding='utf-8',errors='ignore') as f:
    hdr=next(csv.reader(f))
i_s=hdr.index('SMILES'); i_v=hdr.index('PUBLIC___pIC50_hERG_HAMSTER_Cell_Public.csv')
data=[]
with open(P,encoding='utf-8',errors='ignore') as f:
    r=csv.reader(f); next(r)
    for row in r:
        if len(row)>i_v and row[i_v]:
            try: data.append((row[i_s],float(row[i_v])))
            except: pass
print("oneADMET hERG with value:",len(data))

# 2. label: pIC50 >= 5 = blocker (same as TDC)
smiles=[s for s,v in data]; y=np.array([1 if v>=5 else 0 for s,v in data])
print("positive rate:",y.mean())

# 3. train TDC hERG model (same as keystone audit seed)
(mtr,ytr),(mte,yte)=RK.load_endpoint(ep,'out_ext/tdc_cache')
rng=np.random.default_rng(0); idx=rng.permutation(len(mtr)); cut=int(0.8*len(mtr))
mf=[mtr[i] for i in idx[:cut]]; yf=ytr[idx[:cut]]
mc=[mtr[i] for i in idx[cut:]]; yc=ytr[idx[cut:]]
models,sc=RK.fit_sources(mf,yf,0,RK.MODEL_FAMILY)

# 4. remove exact duplicates with TDC train+test
tdc_set=set(mtr+mte)
keep=[i for i,s in enumerate(smiles) if s not in tdc_set]
smiles=[smiles[i] for i in keep]; y=y[keep]
print("after removing TDC exact duplicates:",len(y))

# 5. predict + AD (convert to mol objects, drop invalid)
mols=[]; keep2=[]
for i,s in enumerate(smiles):
    m=Chem.MolFromSmiles(s)
    if m is not None: mols.append(m); keep2.append(i)
y=y[keep2]
raw=RK.predict_sources(models,sc,mols)
ad=RK.knn_ad(mf,mols)
mean_p=np.mean(np.vstack([raw[k] for k in raw]),axis=0)
auc_all=roc_auc_score(y,mean_p)
ad_mask=ad>=RK.AD_THRESHOLD
auc_ad=roc_auc_score(y[ad_mask],mean_p[ad_mask]) if ad_mask.sum()>20 and len(set(y[ad_mask]))>1 else None
med_sim=float(np.median(ad))
r=dict(source="oneADMET_hERG_HAMSTER_cell_pIC50",n_total=len(y),n_pos=int(y.sum()),
       positive_rate=round(float(y.mean()),4),median_max_tanimoto_to_tdc=round(med_sim,4),
       auc_all=round(float(auc_all),4),ad_threshold=RK.AD_THRESHOLD,
       ad_coverage=round(float(ad_mask.mean()),4),
       auc_within_ad=(round(float(auc_ad),4) if auc_ad else None),
       comparator="TDC internal test AUC 0.8352; ChEMBL post-cutoff AUC 0.581")
json.dump(r,open(OUT+"/oneadmet_external.json","w"),indent=1)
print("RESULT",r)
