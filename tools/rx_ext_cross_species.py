# -*- coding: utf-8 -*-
"""Cross-species label concordance: HUMAN vs RAT (and MOUSE) BindingDB panels."""
import os,sys,csv,json,warnings,re
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
warnings.filterwarnings("ignore")
import numpy as np
from scipy.stats import pearsonr,spearmanr

P="assets/external/oneadmet/oneADMET.csv"; OUT="out_audit/rx_ext_oneadmet"
with open(P,encoding='utf-8',errors='ignore') as f: hdr=next(csv.reader(f))
pat=re.compile(r'BindingDB___(pIC50|pKi|pKd)_(\w+?)_(HUMAN|RAT|MOUSE|HAMSTER|BOVIN|PIG|CHICK|YEAST|ECOLI)_')
by={}
for c in hdr:
    m=pat.match(c)
    if m:
        t,g,sp=m.groups(); by.setdefault((g,t),{})[sp]=c
pairs={k:v for k,v in by.items() if 'HUMAN' in v and 'RAT' in v}
print("human-rat pairs:",len(pairs))
idx={k:(hdr.index(v['HUMAN']),hdr.index(v['RAT'])) for k,v in pairs.items() if v['HUMAN'] in hdr and v['RAT'] in hdr}
print("mapped:",len(idx))

MAX=400
data={k:[] for k in idx}
with open(P,encoding='utf-8',errors='ignore') as f:
    r=csv.reader(f); next(r)
    for row in r:
        for k,(ia,ib) in idx.items():
            if len(data[k])>=MAX: continue
            if ia<len(row) and ib<len(row) and row[ia] and row[ib]:
                try: data[k].append((float(row[ia]),float(row[ib])))
                except: pass

rows=[]
for (g,t),pl in data.items():
    if len(pl)<30: continue
    a=np.array([x[0] for x in pl]); b=np.array([x[1] for x in pl])
    rp=float(pearsonr(a,b).statistic)
    la=(a>=6).astype(int); lb=(b>=6).astype(int)
    agree=float((la==lb).mean())
    rows.append(dict(gene=g,type=t,n=len(pl),pearson=round(rp,4),
                     agree_at_6=round(agree,4),
                     med_diff_human_minus_rat=round(float(np.median(a-b)),4)))
rs=[x['pearson'] for x in rows]; ag=[x['agree_at_6'] for x in rows]
print("pairs n>=30:",len(rows))
print("median Pearson: %.3f | median agreement@6: %.3f"%(np.median(rs),np.median(ag)))
print("r<0.5:",sum(1 for x in rs if x<0.5),"| agreement<0.6:",sum(1 for x in ag if x<0.6))
print("lowest agree:",sorted(rows,key=lambda x:x['agree_at_6'])[:5])
json.dump(rows,open(OUT+"/cross_species_concordance.json","w"),indent=1)
print("-> cross_species_concordance.json")
