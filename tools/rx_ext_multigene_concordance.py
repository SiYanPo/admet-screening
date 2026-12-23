# -*- coding: utf-8 -*-
"""Generalised cross-measurement concordance: pIC50 vs pKi across 189 human genes."""
import os,sys,csv,json,warnings
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
warnings.filterwarnings("ignore")
import numpy as np
from scipy.stats import pearsonr,spearmanr

P="assets/external/oneadmet/oneADMET.csv"; OUT="out_audit/rx_ext_oneadmet"
both=json.load(open(OUT+"/multi_gene_cols.json"))
with open(P,encoding='utf-8',errors='ignore') as f: hdr=next(csv.reader(f))
i_s=hdr.index('SMILES')
idx={}
for g,v in both.items():
    try: idx[g]=(hdr.index(v['ic50']),hdr.index(v['ki']))
    except: pass
print("mapped genes:",len(idx))

# collect pairs per gene; cap 400 pairs each
pairs={g:[] for g in idx}
MAX=400
with open(P,encoding='utf-8',errors='ignore') as f:
    r=csv.reader(f); next(r)
    for row in r:
        for g,(ia,ib) in idx.items():
            if len(pairs[g])>=MAX: continue
            if ia<len(row) and ib<len(row) and row[ia] and row[ib]:
                try: pairs[g].append((float(row[ia]),float(row[ib])))
                except: pass

rows=[]
for g,pl in pairs.items():
    if len(pl)<30: continue
    a=np.array([x[0] for x in pl]); b=np.array([x[1] for x in pl])
    rp=float(pearsonr(a,b).statistic); rs=float(spearmanr(a,b).statistic)
    la=(a>=6).astype(int); lb=(b>=6).astype(int)
    agree=float((la==lb).mean())
    rows.append(dict(gene=g,n=len(pl),pearson=round(rp,4),spearman=round(rs,4),
                     agree_at_6=round(agree,4),
                     med_diff=round(float(np.median(b-a)),4)))
rs_=[x['pearson'] for x in rows]; ag=[x['agree_at_6'] for x in rows]
print("genes with n>=30:",len(rows))
print("median pearson: %.3f | median agreement@6: %.3f"%(np.median(rs_),np.median(ag)))
print("pearson>0.9: %d/%d | agreement<0.6: %d/%d"%(
  sum(1 for x in rs_ if x>0.9),len(rs_),sum(1 for x in ag if x<0.6),len(ag)))
json.dump(rows,open(OUT+"/multigene_concordance.json","w"),indent=1)
print("-> multigene_concordance.json")
