# -*- coding: utf-8 -*-
"""Systematic scan: all PUBLIC columns vs all columns by shared-SMILES correlation."""
import csv,json,warnings
warnings.filterwarnings("ignore")
import numpy as np
from scipy.stats import pearsonr

P="assets/external/oneadmet/oneADMET.csv"
with open(P,encoding='utf-8',errors='ignore') as f: hdr=next(csv.reader(f))
i_s=hdr.index('SMILES')
pub=[i for i,c in enumerate(hdr) if c.startswith("PUBLIC")]
# pass 1: collect up to 300 rows per PUBLIC column
smp={i:[] for i in pub}; seen=set()
with open(P,encoding='utf-8',errors='ignore') as f:
    r=csv.reader(f); next(r)
    for row in r:
        for i in pub:
            if len(smp[i])>=300: continue
            if i<len(row) and row[i]:
                try:
                    v=float(row[i])
                    if np.isfinite(v): smp[i].append((row[i_s],v)); seen.add(row[i_s])
                except: pass
# pass 2: values for all columns for target molecules
vals={}
with open(P,encoding='utf-8',errors='ignore') as f:
    r=csv.reader(f); next(r)
    for row in r:
        if row[i_s] not in seen: continue
        for i,c in enumerate(hdr):
            if i==i_s: continue
            if i<len(row) and row[i]:
                vals.setdefault(i,{})[row[i_s]]=row[i]
out=[]
for pi in pub:
    arr=smp[pi]; maps=dict(arr)
    for j,c in enumerate(hdr):
        if j in (i_s,pi): continue
        vm=vals.get(j,{})
        both=[]
        for sm in maps:
            if sm in vm:
                try: both.append((maps[sm],float(vm[sm])))
                except: pass
        if len(both)<15: continue
        a=np.array([x[0] for x in both]); b=np.array([x[1] for x in both])
        m=np.isfinite(b); a=a[m]; b=b[m]
        if len(a)<15 or a.std()==0 or b.std()==0: continue
        r=pearsonr(a,b).statistic
        if abs(r)>0.98:
            out.append(dict(public=hdr[pi][:60],other=hdr[j][:70],n=len(a),pearson=round(float(r),4)))
out.sort(key=lambda x:-abs(x['pearson']))
print("high-corr pairs (|r|>0.98):",len(out))
for x in out[:25]: print(f"  {x['pearson']:.3f} n={x['n']:4d} {x['public'][:35]:35s} <-> {x['other'][:50]}")
json.dump(out,open("out_audit/rx_ext_oneadmet/crosssource_scan.json","w"),indent=1)
