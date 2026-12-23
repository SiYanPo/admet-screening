# -*- coding: utf-8 -*-
"""Small-scale self-supervised pretraining PoC on locally available molecules.

Honest scope: NOT a 842M-scale foundation model. A proof that the local
pipeline can pretrain a molecular representation from public data and that
it transfers to the TDC endpoints. Constrained by 7.7GB RAM / no GPU.
"""
import os,sys,csv,json,warnings,time
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
warnings.filterwarnings("ignore")
import numpy as np
import run_keystone as RK
from rdkit import Chem
from sklearn.linear_model import LogisticRegression
from sklearn.neural_network import MLPRegressor
from sklearn.metrics import roc_auc_score

OUT="out_audit/rx_pretrain_poc"; os.makedirs(OUT,exist_ok=True)
P="assets/external/oneadmet/oneADMET.csv"
rng=np.random.default_rng(0)

# 1. stream up to N unique molecules from oneADMET (memory bounded)
N=8000
sm=[]; seen=set()
with open(P,encoding='utf-8',errors='ignore') as f:
    r=csv.reader(f); next(r)
    for row in r:
        s=row[0] if row else ""
        if s and s not in seen:
            seen.add(s); sm.append(s)
            if len(sm)>=N: break
print("collected molecules:",len(sm))

# 2. self-supervised task: predict fingerprint bits from a masked subset
#    (analogue of BERT masked-atom: here Morgan radius-2 -> radius-1 bits)
X=[]; Y=[]
for s in sm:
    m=Chem.MolFromSmiles(s)
    if m is None: continue
    fp2=RK.fp_morgan(m)  # 2048-bit radius2
    fp1=np.array(Chem.rdMolDescriptors.GetMorganFingerprintAsBitVect(m,1,nBits=2048))
    X.append(fp1); Y.append(np.array(fp2))
X=np.vstack(X); Y=np.vstack(Y)
print("matrix:",X.shape,Y.shape,"MB:",round((X.nbytes+Y.nbytes)/1e6,1))

# 3. multi-output logistic pretraining (2048 -> 2048), CPU bounded
from sklearn.linear_model import LogisticRegression
t0=time.time()
pre=MLPRegressor(hidden_layer_sizes=(128,),max_iter=20,batch_size=256,
                 random_state=0,verbose=False)
# train on 256 target bits to keep runtime bounded
pre.fit(X,Y[:,:256])
print("pretrain seconds:",round(time.time()-t0,1))
rep=pre.predict(X)  # learned representation 256-bit

# 4. transfer: use rep as features for TDC hERG, compare with raw Morgan
(mtr,ytr),(mte,yte)=RK.load_endpoint("hERG","out_ext/tdc_cache")
rep_tr=[]; rep_te=[]
for m in mtr:
    f1=np.array(Chem.rdMolDescriptors.GetMorganFingerprintAsBitVect(m,1,nBits=2048))
    rep_tr.append(pre.predict(f1.reshape(1,-1))[0])
for m in mte:
    f1=np.array(Chem.rdMolDescriptors.GetMorganFingerprintAsBitVect(m,1,nBits=2048))
    rep_te.append(pre.predict(f1.reshape(1,-1))[0])
rep_tr=np.vstack(rep_tr); rep_te=np.vstack(rep_te)
clf=LogisticRegression(max_iter=500,C=1.0).fit(rep_tr,ytr)
auc=roc_auc_score(yte,clf.predict_proba(rep_te)[:,1])
# baseline: raw radius1
base_tr=[]; base_te=[]
for m in mtr:
    base_tr.append(np.array(Chem.rdMolDescriptors.GetMorganFingerprintAsBitVect(m,1,nBits=2048)))
for m in mte:
    base_te.append(np.array(Chem.rdMolDescriptors.GetMorganFingerprintAsBitVect(m,1,nBits=2048)))
b=LogisticRegression(max_iter=500,C=1.0).fit(np.vstack(base_tr),ytr)
auc_base=roc_auc_score(yte,b.predict_proba(np.vstack(base_te))[:,1])
r=dict(n_pretrain=len(X),targets=256,auc_pretrained=round(float(auc),4),
       auc_raw_radius1=round(float(auc_base),4),delta=round(float(auc-auc_base),4),
       scope="proof-of-concept, NOT 842M scale; 7.7GB RAM / no GPU",
       pretrain_seconds=round(time.time()-t0,1))
json.dump(r,open(OUT+"/pretrain_poc.json","w"),indent=1)
print("RESULT",r)
