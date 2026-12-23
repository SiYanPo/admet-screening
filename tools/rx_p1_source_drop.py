# -*- coding: utf-8 -*-
"""P1-1: source-drop-and-revote — drop the source farthest from median, re-vote."""
import os,sys,json,warnings
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
warnings.filterwarnings("ignore")
import numpy as np
import run_keystone as RK
from sklearn.isotonic import IsotonicRegression

EPS=["hERG","DILI","BBB_Martins"]; GRID=[0.02,0.05,0.1,0.2,0.35,0.5,0.75]
OUT="out_audit/rx_p1_source_drop"; os.makedirs(OUT,exist_ok=True)

def utility(p,d,c,y,costs):
    tot=0.0
    for i in range(len(y)):
        if not d[i]: tot+=c
        elif y[i]==1 and p[i]==0: tot+=costs[0]
        elif y[i]==0 and p[i]==1: tot+=costs[1]
    return -tot/len(y)

def cstar(p4,d4,p0,d0,y,costs):
    xs=np.array(GRID)
    ys=np.array([utility(p4,d4,c,y,costs)-utility(p0,d0,c,y,costs) for c in GRID])
    b,a=np.polyfit(xs,ys,1)
    return round(float(-a/b),4) if abs(b)>1e-9 else None

rows=[]
for ep in EPS:
    (mtr,ytr),(mte,yte)=RK.load_endpoint(ep,"out_ext/tdc_cache")
    rng=np.random.default_rng(0); idx=rng.permutation(len(mtr)); cut=int(0.8*len(mtr))
    mf=[mtr[i] for i in idx[:cut]]; yf=ytr[idx[:cut]]
    mc=[mtr[i] for i in idx[cut:]]; yc=ytr[idx[cut:]]
    models,sc=RK.fit_sources(mf,yf,0,RK.MODEL_FAMILY)
    pc=RK.predict_sources(models,sc,mc); pt=RK.predict_sources(models,sc,mte)
    calib={}
    for k,v in pc.items():
        iso=IsotonicRegression(out_of_bounds="clip").fit(v,yc)
        calib[k]=(lambda z:(lambda x:z.predict(x)))(iso)
    Pcal=np.vstack([calib[k](pc[k]) for k in pc]).T
    mpc_cal=Pcal.mean(axis=1)
    thr=RK.pick_threshold(mpc_cal,yc,0.15,RK.COSTS[ep])
    Pc=np.vstack([calib[k](pt[k]) for k in pt]).T
    Praw=np.vstack([pt[k] for k in pt]).T
    names=list(pt)
    mean_pc=Pc.mean(axis=1)
    ad=RK.knn_ad(mf,mte)
    st=RK.strategies(pt,ad,thr,calib)
    p1,d1=st["S1_naive_majority"]
    p4,d4=st["S4_full_admission"]
    # S4drop: drop source farthest from median, re-vote on remaining two
    med=np.median(Pc,axis=1,keepdims=True)
    dist=np.abs(Pc-med)
    drop_idx=np.argmax(dist,axis=1)
    pdrop=np.zeros(len(yte),dtype=int)
    for j in range(len(yte)):
        keep=[k for k in range(len(names)) if k!=drop_idx[j]]
        pdrop[j]=1 if (Praw[j,keep]>=0.5).sum()>=1 else 0
    # guards: same AD + disagreement + calibration abstention
    spread=Pc.max(axis=1)-Pc.min(axis=1)
    ddrop=(mean_pc>=thr)&(ad>=RK.AD_THRESHOLD)&(spread<=0.30)
    costs=RK.COSTS[ep]
    c_s1=cstar(p4,d4,p1,d1,yte,costs)
    c_drop=cstar(pdrop,ddrop,p1,d1,yte,costs)
    e1=float(((p1!=yte)&d1).sum()/d1.sum())
    ed=float(((pdrop!=yte)&ddrop).sum()/ddrop.sum())
    r=dict(endpoint=ep,cost_triple=costs,n_test=len(yte),cov_S4=round(float(d4.mean()),4),
           cov_S4drop=round(float(ddrop.mean()),4),
           c_star_S4_vs_S1=c_s1,c_star_S4drop_vs_S1=c_drop,
           decide_err_S1=round(e1,4),decide_err_S4drop=round(ed,4),
           drop_rate=round(float(np.mean(drop_idx>=0)),4))
    rows.append(r); print(ep,r)
json.dump(rows,open(OUT+"/source_drop.json","w"),indent=1)
print("->",OUT)
