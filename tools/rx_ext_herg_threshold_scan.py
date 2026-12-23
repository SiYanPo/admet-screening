# -*- coding: utf-8 -*-
"""hERG threshold scan: cross-source label agreement across pIC50 thresholds."""
import os,sys,csv,json,warnings
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
warnings.filterwarnings("ignore")
import numpy as np
from scipy.stats import pearsonr,spearmanr

P="assets/external/oneadmet/oneADMET.csv"; OUT="out_audit/rx_ext_oneadmet"
with open(P,encoding='utf-8',errors='ignore') as f: hdr=next(csv.reader(f))
i_s=hdr.index('SMILES')
a=hdr.index('BindingDB___pIC50_KCNH2_HUMAN_Biochemical.csv')
b=hdr.index('PUBLIC___pIC50_hERG_HAMSTER_Cell_Public.csv')
sm=[];ka=[];hb=[]
with open(P,encoding='utf-8',errors='ignore') as f:
    r=csv.reader(f); next(r)
    for row in r:
        if len(row)>max(a,b) and row[a] and row[b]:
            try: sm.append(row[i_s]); ka.append(float(row[a])); hb.append(float(row[b]))
            except: pass
ka=np.array(ka); hb=np.array(hb)
print("overlap:",len(ka))
print("KCNH2: min %.2f max %.2f median %.2f"%(ka.min(),ka.max(),np.median(ka)))
print("hamster: min %.2f max %.2f median %.2f"%(hb.min(),hb.max(),np.median(hb)))
print("diff (hamster - kcnh2): mean %.3f sd %.3f"%( (hb-ka).mean(), (hb-ka).std() ))

# threshold scan
scan=[]
for t in [4.0,4.5,5.0,5.5,6.0,6.5,7.0]:
    la=(ka>=t).astype(int); lb=(hb>=t).astype(int)
    agree=float((la==lb).mean())
    # Cohen's kappa
    p_e=float(la.mean()*lb.mean()+(1-la.mean())*(1-lb.mean()))
    kappa=(agree-p_e)/(1-p_e) if p_e<1 else float('nan')
    scan.append(dict(threshold=t,agree=round(agree,4),kappa=round(float(kappa),4),
                     pos_kcn2=round(float(la.mean()),4),pos_hamster=round(float(lb.mean()),4)))
    print(f"  t={t:.1f} agree={agree:.3f} kappa={kappa:+.3f} pos {la.mean():.2f}/{lb.mean():.2f}")

# where is the disagreement concentrated?
# fraction of pairs that straddle the threshold t=5
straddle=((ka<5)&(hb>=5))|((ka>=5)&(hb<5))
print("straddle t=5:",straddle.mean())

json.dump(dict(n_overlap=len(ka),
  kcn2_stats=dict(min=round(float(ka.min()),3),max=round(float(ka.max()),3),median=round(float(np.median(ka)),3)),
  hamster_stats=dict(min=round(float(hb.min()),3),max=round(float(hb.max()),3),median=round(float(np.median(hb)),3)),
  mean_diff=round(float((hb-ka).mean()),3), sd_diff=round(float((hb-ka).std()),3),
  pearson_r=round(float(pearsonr(ka,hb).statistic),4),
  spearman_r=round(float(spearmanr(ka,hb).statistic),4),
  threshold_scan=scan,
  straddle_fraction_at_5=round(float(straddle.mean()),4),
  ), open(OUT+"/herg_threshold_scan.json","w"),indent=1)
print("-> herg_threshold_scan.json")
