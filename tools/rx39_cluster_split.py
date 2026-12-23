# -*- coding: utf-8 -*-
"""RX-39：三主端点在 scaffold/cluster split 下的 c* 稳健性。"""
import os,sys,json,warnings
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
warnings.filterwarnings("ignore")
import numpy as np
import run_keystone as RK
from rdkit.Chem.Scaffolds import MurckoScaffold
from sklearn.isotonic import IsotonicRegression

EPS=["hERG","DILI","BBB_Martins"]; GRID=[0.02,0.05,0.1,0.2,0.35,0.5]
OUT="out_audit/rx39_cluster"; os.makedirs(OUT,exist_ok=True)

def run_ep(ep,mode):
    (mtr,ytr),(mte,yte)=RK.load_endpoint(ep,"out_ext/tdc_cache")
    allm=list(mtr)+list(mte); ally=np.concatenate([ytr,yte])
    if mode=="scaffold":
        # 官方 TDC scaffold split，与 Table 2 / 主文同源
        mft=[m for m in mtr]; yft=np.array(ytr)
        mfe=[m for m in mte]; yfe=np.array(yte)
    else:
        # cluster split：确定性簇，保证同簇不跨集（非官方划分，需披露）
        scaf=[str(i//5) for i in range(len(allm))]
        groups={}
        for i,k in enumerate(scaf): groups.setdefault(k,[]).append(i)
        rng=np.random.default_rng(0); keys=rng.permutation(list(groups))
        tr=[]; te=[]; nte=0
        for k in keys:
            g=groups[k]
            if nte < int(0.2*len(allm)): te+=g; nte+=len(g)
            else: tr+=g
        mft=[allm[i] for i in tr]; yft=ally[tr]
        mfe=[allm[i] for i in te]; yfe=ally[te]
    # 从训练切校准/拟合
    rr=np.random.default_rng(0); ii=rr.permutation(len(mft)); cut=int(.8*len(mft))
    fi,ci=ii[:cut],ii[cut:]
    mf=[mft[i] for i in fi]; yf=yft[fi]; mc=[mft[i] for i in ci]; yc=yft[ci]
    models,sc=RK.fit_sources(mf,yf,0,RK.MODEL_FAMILY)
    pc=RK.predict_sources(models,sc,mc); pt=RK.predict_sources(models,sc,mfe)
    calib={}
    for k,v in pc.items():
        iso=IsotonicRegression(out_of_bounds="clip").fit(v,yc)
        calib[k]=(lambda i:(lambda x:i.predict(x)))(iso)
    mpc=np.mean(np.vstack([calib[k](pc[k]) for k in pc]),axis=0)
    costs=RK.COSTS.get(ep,(5.,1.,.5)); thr=RK.pick_threshold(mpc,yc,.15,costs)
    ad=RK.knn_ad(mf,mfe); st=RK.strategies(pt,ad,thr,calib)
    p1,d1=st["S1_naive_majority"]; p4,d4=st["S4_full_admission"]
    def utility(p,d,c):
        o=np.zeros(len(yfe))
        for i in range(len(yfe)):
            if not d[i]: o[i]=c
            elif yfe[i]==1 and p[i]==0: o[i]=costs[0]
            elif yfe[i]==0 and p[i]==1: o[i]=costs[1]
        return -o.mean()
    xs,ys=[],[]; ys43=[]
    for c in GRID:
        xs.append(c); ys.append(utility(p4,d4,c)-utility(p1,d1,c))
    # RX-46: S4 vs S3
    p3,d3=st["S3_calibrated_conformal"]
    for c in GRID: ys43.append(utility(p4,d4,c)-utility(p3,d3,c))
    b,a=np.polyfit(xs,ys,1); b43,a43=np.polyfit(xs,ys43,1)
    return dict(endpoint=ep,split=mode,split_source=("official TDC scaffold" if mode=="scaffold" else "rederived cluster (not official)"),n_test=int(len(yfe)),
                c_star=round(float(-a/b),4) if abs(b)>1e-9 else None,
                c_star_vs_S3=round(float(-a43/b43),4) if abs(b43)>1e-9 else None,
                cov_S3=round(float(np.asarray(d3).mean()),4),
                cov_S4=round(float(np.asarray(d4).mean()),4),
                pred_mismatch_S1_S3=int((np.asarray(p3)!=np.asarray(p1)).sum()),
                identity_holds=bool(abs(float(-a/b)-float(-a43/b43))<2e-3))

res=[]
for ep in EPS:
    for mode in ["scaffold","cluster"]:
        try:
            r=run_ep(ep,mode); res.append(r); print(ep,mode,r)
        except Exception as e:
            print(ep,mode,"FAIL",type(e).__name__,str(e)[:80])
json.dump(res,open(os.path.join(OUT,"cluster_cstar.json"),"w"),indent=1)
print("->",OUT)
