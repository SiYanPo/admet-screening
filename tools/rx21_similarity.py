# -*- coding: utf-8 -*-
"""RX-21(c)：外部队列中 S4 保留集 vs S3 额外保留集的相似度对比。"""
import os,sys,csv,warnings
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
warnings.filterwarnings("ignore")
import numpy as np
import run_keystone as RK
from rdkit import DataStructs

ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
(mtr,ytr),_=RK.load_endpoint("DILI",os.path.join(ROOT,"out_ext/tdc_cache"))
ref=[RK.fp_morgan(m) for m in mtr[:2000]]
ext=list(csv.DictReader(open('out_ext/external/DILIrank2_independent_DILI.csv',encoding='utf-8-sig')))
sims=[]
for r in ext:
    m=RK.Chem.MolFromSmiles(r['smiles'])
    sims.append(max(DataStructs.BulkTanimotoSimilarity(RK.fp_morgan(m),ref)) if m else 0.0)
sims=np.array(sims)

# 用 rx8 脚本的同样管道取 S3/S4 掩码
from sklearn.isotonic import IsotonicRegression
(mtr2,ytr2),_=RK.load_endpoint("DILI",os.path.join(ROOT,"out_ext/tdc_cache"))
rng=np.random.default_rng(0); idx=rng.permutation(len(mtr2)); cut=int(0.8*len(mtr2))
fi,ci=idx[:cut],idx[cut:]
mf=[mtr2[i] for i in fi]; yf=ytr2[fi]; mc=[mtr2[i] for i in ci]; yc=ytr2[ci]
models,sc=RK.fit_sources(mf,yf,0,RK.MODEL_FAMILY)
pc=RK.predict_sources(models,sc,mc)
mols=[RK.Chem.MolFromSmiles(r['smiles']) for r in ext]
pe=RK.predict_sources(models,sc,mols)
calib={}
for k,v in pc.items():
    iso=IsotonicRegression(out_of_bounds="clip").fit(v,yc)
    calib[k]=(lambda i:(lambda x:i.predict(x)))(iso)
mpc=np.mean(np.vstack([calib[k](pc[k]) for k in pc]),axis=0)
thr=RK.pick_threshold(mpc,yc,0.15,RK.COSTS["DILI"])
ad=RK.knn_ad(mf,mols)
st=RK.strategies(pe,ad,thr,calib)
d3=np.array([int(x) for x in st["S3_calibrated_conformal"][1]])
d4=np.array([int(x) for x in st["S4_full_admission"][1]])
s4=sims[d4==1]; s3only=sims[(d3==1)&(d4==0)]
print("S4 retained n=%d median=%.3f mean=%.3f"%(len(s4),np.median(s4),s4.mean()))
print("S3-only   n=%d median=%.3f mean=%.3f"%(len(s3only),np.median(s3only),s3only.mean()))
out=os.path.join(ROOT,"out_audit/rx21_similarity.json")
import json
json.dump(dict(s4_retained=dict(n=int(len(s4)),median=float(np.median(s4)),mean=float(s4.mean())),
               s3_only=dict(n=int(len(s3only)),median=float(np.median(s3only)),mean=float(s3only.mean())),
               all_cohort=dict(n=int(len(sims)),median=float(np.median(sims)))),open(out,'w'),indent=1)
print("->",out)
