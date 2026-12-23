# -*- coding: utf-8 -*-
"""Large-scale cross-target transfer benchmark on 30 BindingDB panels in oneADMET."""
import os,sys,csv,json,warnings,re
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
warnings.filterwarnings("ignore")
import numpy as np
import run_keystone as RK
from rdkit import Chem
from sklearn.metrics import roc_auc_score

P="assets/external/oneadmet/oneADMET.csv"; OUT="out_audit/rx_ext_oneadmet"
# 30 representative targets across families, n>=3500
TARGETS=[
 ("JAK2","BindingDB___pIC50_JAK2_HUMAN_Biochemical.csv","kinase"),
 ("EGFR","BindingDB___pIC50_EGFR_HUMAN_Biochemical.csv","kinase"),
 ("KCNH2","BindingDB___pIC50_KCNH2_HUMAN_Biochemical.csv","ion_channel"),
 ("HDAC1","BindingDB___pIC50_HDAC1_HUMAN_Biochemical.csv","epigenetic"),
 ("VGFR2","BindingDB___pIC50_VGFR2_HUMAN_Biochemical.csv","kinase"),
 ("SCN9A","BindingDB___pIC50_SCN9A_HUMAN_Biochemical.csv","ion_channel"),
 ("RORG","BindingDB___pIC50_RORG_HUMAN_Biochemical.csv","nuclear_receptor"),
 ("DRD2","BindingDB___pKi_DRD2_HUMAN_Biochemical.csv","gpcr"),
 ("BTK","BindingDB___pIC50_BTK_HUMAN_Biochemical.csv","kinase"),
 ("CAH2","BindingDB___pKi_CAH2_HUMAN_Biochemical.csv","enzyme"),
 ("JAK1","BindingDB___pIC50_JAK1_HUMAN_Biochemical.csv","kinase"),
 ("BRD4","BindingDB___pIC50_BRD4_HUMAN_Biochemical.csv","epigenetic"),
 ("IRAK4","BindingDB___pIC50_IRAK4_HUMAN_Biochemical.csv","kinase"),
 ("BACE1","BindingDB___pIC50_BACE1_HUMAN_Biochemical.csv","enzyme"),
 ("HDAC6","BindingDB___pIC50_HDAC6_HUMAN_Biochemical.csv","epigenetic"),
 ("JAK3","BindingDB___pIC50_JAK3_HUMAN_Biochemical.csv","kinase"),
 ("AA2AR","BindingDB___pIC50_AA2AR_HUMAN_Biochemical.csv","gpcr"),
 ("DRD3","BindingDB___pKi_DRD3_HUMAN_Biochemical.csv","gpcr"),
 ("CDK2","BindingDB___pIC50_CDK2_HUMAN_Biochemical.csv","kinase"),
 ("OPRM","BindingDB___pIC50_OPRM_HUMAN_Biochemical.csv","gpcr"),
 ("BRAF","BindingDB___pIC50_BRAF_HUMAN_Biochemical.csv","kinase"),
 ("5HT1A","BindingDB___pIC50_5HT1A_HUMAN_Biochemical.csv","gpcr"),
 ("CP3A4","BindingDB___pIC50_CP3A4_HUMAN_Biochemical.csv","enzyme"),
 ("MTOR","BindingDB___pIC50_MTOR_HUMAN_Biochemical.csv","kinase"),
 ("PDE10","BindingDB___pIC50_PDE10_HUMAN_Biochemical.csv","enzyme"),
 ("ROCK2","BindingDB___pIC50_ROCK2_HUMAN_Biochemical.csv","kinase"),
 ("SYK","BindingDB___pIC50_KSYK_HUMAN_Biochemical.csv","kinase"),
 ("P2RX3","BindingDB___pIC50_P2RX3_HUMAN_Biochemical.csv","ion_channel"),
 ("LXR","BindingDB___pIC50_NR1H3_HUMAN_Biochemical.csv","nuclear_receptor"),
 ("PARP1","BindingDB___pIC50_PARP1_HUMAN_Biochemical.csv","enzyme"),
]

# fixed extractor
(mtr,ytr),(mte,yte)=RK.load_endpoint("hERG","out_ext/tdc_cache")
rng=np.random.default_rng(0); idx=rng.permutation(len(mtr)); cut=int(0.8*len(mtr))
mf=[mtr[i] for i in idx[:cut]]; yf=ytr[idx[:cut]]
models,sc=RK.fit_sources(mf,yf,0,RK.MODEL_FAMILY)

with open(P,encoding='utf-8',errors='ignore') as f: hdr=next(csv.reader(f))
i_s=hdr.index('SMILES')
colmap={name:hdr.index(col) for name,col,fam in TARGETS if col in hdr}
print("found columns:",len(colmap),"of",len(TARGETS))

# one pass, collect up to 3000 per target
data={name:[] for name in colmap}
with open(P,encoding='utf-8',errors='ignore') as f:
    r=csv.reader(f); next(r)
    for row in r:
        for name,i_v in colmap.items():
            if len(data[name])>=3000: continue
            if i_v<len(row) and row[i_v]:
                try: data[name].append((row[i_s],float(row[i_v])))
                except: pass

results=[]
for name,col,fam in TARGETS:
    if name not in data or len(data[name])<100: 
        results.append(dict(target=name,family=fam,n=0,note="insufficient")); continue
    arr=data[name]
    mols=[]; vals=[]
    for s,v in arr:
        m=Chem.MolFromSmiles(s)
        if m is not None: mols.append(m); vals.append(v)
    v=np.array(vals); y=(v>np.median(v)).astype(int)
    if len(set(y))<2: continue
    # batch predict to bound memory
    ps=[]
    for j in range(0,len(mols),500):
        raw=RK.predict_sources(models,sc,mols[j:j+500])
        ps.append(np.mean(np.vstack([raw[k] for k in raw]),axis=0))
    p=np.concatenate(ps)
    auc=roc_auc_score(y,p)
    results.append(dict(target=name,family=fam,n=len(y),auc=round(float(auc),4)))
    print(f"  {name:8s} {fam:16s} n={len(y):4d} AUC={auc:.4f}")
json.dump(results,open(OUT+"/target_panel_30.json","w"),indent=1)
aucs=[r['auc'] for r in results if 'auc' in r]
print(f"\n{len(aucs)} targets | median AUC {np.median(aucs):.3f} | range {min(aucs):.3f}-{max(aucs):.3f} | >0.5: {sum(1 for a in aucs if a>0.5)}")
