# -*- coding: utf-8 -*-
"""Cross-source (PUBLIC vs BindingDB) concordance for CYP enzymes — replication beyond hERG."""
import os,sys,csv,json,warnings
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
warnings.filterwarnings("ignore")
import numpy as np
from scipy.stats import pearsonr,spearmanr

P="assets/external/oneadmet/oneADMET.csv"; OUT="out_audit/rx_ext_oneadmet"
PAIRS={
 "CYP1A2":("BindingDB___pIC50_CYP1A2_HUMAN_Biochemical.csv","PUBLIC___pIC50_CYP1A2_HUMAN_Biochemical_Public.csv"),
 "CYP2C9":("BindingDB___pIC50_CP2C9_HUMAN_Biochemical.csv","PUBLIC___pIC50_CYP2C9_HUMAN_Biochemical_Public.csv"),
 "CYP2D6":("BindingDB___pIC50_CP2D6_HUMAN_Biochemical.csv","PUBLIC___pIC50_CYP2D6_HUMAN_Biochemical_Public.csv"),
 "CYP3A4":("BindingDB___pIC50_CP3A4_HUMAN_Biochemical.csv","PUBLIC___pIC50_CYP3A4_HUMAN_Biochemical_Public.csv"),
}
with open(P,encoding='utf-8',errors='ignore') as f: hdr=next(csv.reader(f))
i_s=hdr.index('SMILES')
idx={k:(hdr.index(a),hdr.index(b)) for k,(a,b) in PAIRS.items() if a in hdr and b in hdr}
print("pairs mapped:",len(idx))
data={k:[] for k in idx}
with open(P,encoding='utf-8',errors='ignore') as f:
    r=csv.reader(f); next(r)
    for row in r:
        for k,(ia,ib) in idx.items():
            if ia<len(row) and ib<len(row) and row[ia] and row[ib]:
                try: data[k].append((float(row[ia]),float(row[ib])))
                except: pass
rows=[]
for k in idx:
    pl=data[k]
    if len(pl)<10: continue
    a=np.array([x[0] for x in pl]); b=np.array([x[1] for x in pl])
    rp=float(pearsonr(a,b).statistic); rs=float(spearmanr(a,b).statistic)
    la=(a>=6).astype(int); lb=(b>=6).astype(int)
    rows.append(dict(enzyme=k,n=len(pl),pearson=round(rp,4),spearman=round(rs,4),
      agree_at_6=round(float((la==lb).mean()),4),
      med_diff_bindingdb_minus_public=round(float(np.median(a-b)),4),
      pos_bindingdb=round(float(la.mean()),4),pos_public=round(float(lb.mean()),4)))
    print("  ",k,rows[-1])
json.dump(rows,open(OUT+"/cyp_crosssource_concordance.json","w"),indent=1)
print("-> cyp_crosssource_concordance.json")
