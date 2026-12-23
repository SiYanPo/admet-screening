# -*- coding: utf-8 -*-
"""E-M5：AD 定义轴（k=1 max vs k=5 mean）对 c* 的敏感性。"""
import os,sys,json,warnings
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
warnings.filterwarnings("ignore")
import numpy as np
import run_keystone as RK
from rdkit import DataStructs
from sklearn.isotonic import IsotonicRegression

EPS=["hERG","DILI","BBB_Martins"]; GRID=[0.02,0.05,0.1,0.2,0.35,0.5]
OUT="out_audit/rx_ad_def"; os.makedirs(OUT,exist_ok=True)

def ad_sim(mols_ref,mols_q,k):
    ref=[RK.fp_morgan(m) for m in mols_ref]
    out=[]
    for m in mols_q:
        fp=RK.fp_morgan(m); s=DataStructs.BulkTanimotoSimilarity(fp,ref)
        s=sorted(s,reverse=True)
        out.append(s[0] if k==1 else float(np.mean(s[:k])))
    return np.array(out)

res=[]
for ep in EPS:
    (mtr,ytr),(mte,yte)=RK.load_endpoint(ep,"out_ext/tdc_cache")
    rng=np.random.default_rng(0); ii=rng.permutation(len(mtr)); cut=int(.8*len(mtr))
    mf=[mtr[i] for i in ii[:cut]]; yf=ytr[ii[:cut]]; mc=[mtr[i] for i in ii[cut:]]; yc=ytr[ii[cut:]]
    models,sc=RK.fit_sources(mf,yf,0,RK.MODEL_FAMILY)
    pc=RK.predict_sources(models,sc,mc); pt=RK.predict_sources(models,sc,mte)
    calib={}
    for k,v in pc.items():
        iso=IsotonicRegression(out_of_bounds="clip").fit(v,yc)
        calib[k]=(lambda i:(lambda x:i.predict(x)))(iso)
    mpc=np.mean(np.vstack([calib[k](pc[k]) for k in pc]),axis=0)
    costs=RK.COSTS.get(ep,(5.,1.,.5)); thr=RK.pick_threshold(mpc,yc,.15,costs)
    for k in [1,5]:
        sim=ad_sim(mf,mte,k)
        st=RK.strategies(pt,sim,thr,calib)
        p1,d1=st["S1_naive_majority"]; p4,d4=st["S4_full_admission"]
        def u(p,d,c):
            o=np.zeros(len(yte))
            for i in range(len(yte)):
                if not d[i]: o[i]=c
                elif yte[i]==1 and p[i]==0: o[i]=costs[0]
                elif yte[i]==0 and p[i]==1: o[i]=costs[1]
            return -o.mean()
        xs,ys=[],[]
        for c in GRID: xs.append(c); ys.append(u(p4,d4,c)-u(p1,d1,c))
        b,a=np.polyfit(xs,ys,1)
        r=dict(endpoint=ep,ad_definition=("k=1 max" if k==1 else "k=5 mean"),
               cov_S4=round(float(np.asarray(d4).mean()),4),
               c_star=round(float(-a/b),4) if abs(b)>1e-9 else None)
        res.append(r); print(ep,r)
json.dump(res,open(os.path.join(OUT,"ad_definition.json"),"w"),indent=1)
print("->",OUT)
