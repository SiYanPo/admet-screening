# -*- coding: utf-8 -*-
"""S24 deep dive: how source choice changes model evaluation."""
import os,sys,csv,json,warnings
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
warnings.filterwarnings("ignore")
import numpy as np
import run_keystone as RK
from rdkit import Chem
from sklearn.metrics import roc_auc_score

P="assets/external/oneadmet/oneADMET.csv"; OUT="out_audit/rx_ext_oneadmet"
with open(P,encoding='utf-8',errors='ignore') as f: hdr=next(csv.reader(f))
i_s=hdr.index('SMILES')
a=hdr.index('BindingDB___pIC50_KCNH2_HUMAN_Biochemical.csv')
b=hdr.index('PUBLIC___pIC50_hERG_HAMSTER_Cell_Public.csv')

sm=[];ka=[];hb=[]
with open(P,encoding='utf-8',errors='ignore') as f:
    r=csv.reader(f); next(r)
    for row in r:
        if len(row)>max(a,b) and row[a] and row[b]:
            try: sm.append(row[i_s]); ka.append(float(row[a])); hb.append(float(row[b]))
            except: pass
ka=np.array(ka); hb=np.array(hb)

# train TDC hERG model
(mtr,ytr),(mte,yte)=RK.load_endpoint("hERG","out_ext/tdc_cache")
rng=np.random.default_rng(0); idx=rng.permutation(len(mtr)); cut=int(0.8*len(mtr))
mf=[mtr[i] for i in idx[:cut]]; yf=ytr[idx[:cut]]
models,sc=RK.fit_sources(mf,yf,0,RK.MODEL_FAMILY)

mols=[Chem.MolFromSmiles(s) for s in sm]
keep=[i for i,m in enumerate(mols) if m is not None]
mols=[mols[i] for i in keep]; ka=ka[keep]; hb=hb[keep]
raw=RK.predict_sources(models,sc,mols)
p=np.mean(np.vstack([raw[k] for k in raw]),axis=0)

# evaluate AUC against each source's label at pIC50>=5
la=(ka>=5).astype(int); lb=(hb>=5).astype(int)
auc_k=float(roc_auc_score(la,p)); auc_h=float(roc_auc_score(lb,p))
print("n:",len(p))
print("AUC vs KCNH2 label (pIC50>=5):",round(auc_k,4))
print("AUC vs hamster label (pIC50>=5):",round(auc_h,4))
print("positive rates:",round(float(la.mean()),3),round(float(lb.mean()),3))
# on concordant subset
conc=la==lb
print("concordant n:",int(conc.sum()),"agreement:",round(float(conc.mean()),3))
if len(set(la[conc]))>1:
    print("AUC on concordant subset (label-independent):",round(float(roc_auc_score(la[conc],p[conc])),4))
# also try threshold 6 for both (per Delre 2022)
la6=(ka>=6).astype(int); lb6=(hb>=6).astype(int)
print("AUC vs KCNH2>=6:",round(float(roc_auc_score(la6,p)),4),"AUC vs hamster>=6:",round(float(roc_auc_score(lb6,p)),4))

json.dump(dict(n=len(p),auc_vs_KCNH2_5=round(auc_k,4),auc_vs_hamster_5=round(auc_h,4),
  pos_KCNH2=round(float(la.mean()),4),pos_hamster=round(float(lb.mean()),4),
  concordant_n=int(conc.sum()),concordant_frac=round(float(conc.mean()),4),
  auc_concordant=(round(float(roc_auc_score(la[conc],p[conc])),4) if len(set(la[conc]))>1 else None),
  auc_KCNH2_6=round(float(roc_auc_score(la6,p)),4),auc_hamster_6=round(float(roc_auc_score(lb6,p)),4)
  ), open(OUT+"/s24_label_source_effect.json","w"),indent=1)
print("-> s24_label_source_effect.json")
