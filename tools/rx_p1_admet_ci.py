# -*- coding: utf-8 -*-
"""P1-3: admet_ai comparator c* with B=4000 compound bootstrap CI."""
import os,sys,csv,json,warnings
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
warnings.filterwarnings("ignore")
import numpy as np
import run_keystone as RK

EPS=["hERG","DILI","BBB_Martins"]; GRID=[0.02,0.05,0.1,0.2,0.35,0.5,0.75]
A1="out_audit/a1_mechanism"; AI="out_audit/rx10_modern/admet_ai_scores.csv"
OUT="out_audit/rx_p1_admet_ci"; os.makedirs(OUT,exist_ok=True)

rows=[]
for ep in EPS:
    a1=list(csv.DictReader(open(f"{A1}/per_compound_{ep}.csv",encoding="utf-8")))
    ai=[r for r in csv.DictReader(open(AI,encoding="utf-8")) if r["endpoint"]==ep]
    if len(a1)!=len(ai): print(ep,"len mismatch",len(a1),len(ai)); continue
    y=np.array([int(r["y_true"]) for r in a1])
    p4=np.array([int(r["S4_pred"]) for r in a1]); d4=np.array([int(r["S4_decided"]) for r in a1])
    pai=(np.array([float(r["admet_ai_score"]) for r in ai])>=0.5).astype(int)
    dai=np.ones(len(y),dtype=bool)
    costs=RK.COSTS[ep]
    def diff_vec(c):
        def co(p,d):
            o=np.zeros(len(y))
            for i in range(len(y)):
                if not d[i]: o[i]=c
                elif y[i]==1 and p[i]==0: o[i]=costs[0]
                elif y[i]==0 and p[i]==1: o[i]=costs[1]
            return o
        return -(co(p4,d4)-co(pai,dai))
    xs=np.array(GRID); ys=np.array([diff_vec(c).mean() for c in GRID])
    b,a=np.polyfit(xs,ys,1); cstar=-a/b
    boots=[]; rng=np.random.default_rng(20261217)
    for _ in range(4000):
        j=rng.integers(0,len(y),len(y))
        yb=np.array([diff_vec(c)[j].mean() for c in GRID])
        bb,aa=np.polyfit(xs,yb,1)
        if abs(bb)>1e-9: boots.append(-aa/bb)
    lo,hi=np.percentile(boots,[2.5,97.5])
    r=dict(endpoint=ep,n=len(y),c_star_vs_admet_ai=round(float(cstar),4),
           ci_lo=round(float(lo),4),ci_hi=round(float(hi),4),n_boot=len(boots))
    rows.append(r); print(ep,r)
json.dump(rows,open(OUT+"/admet_compound_ci.json","w"),indent=1)
print("->",OUT)
