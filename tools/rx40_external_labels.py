import csv,os,sys,warnings
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import run_keystone as RK
from sklearn.isotonic import IsotonicRegression
import numpy as np
warnings.filterwarnings("ignore")
ext=list(csv.DictReader(open('out_ext/external/DILIrank2_independent_DILI.csv',encoding='utf-8-sig')))
y=np.array([int(r['label']) for r in ext])
(mtr,ytr),_=RK.load_endpoint("DILI","out_ext/tdc_cache")
rng=np.random.default_rng(0); idx=rng.permutation(len(mtr)); cut=int(.8*len(mtr))
mf=[mtr[i] for i in idx[:cut]]; yf=ytr[idx[:cut]]; mc=[mtr[i] for i in idx[cut:]]; yc=ytr[idx[cut:]]
models,sc=RK.fit_sources(mf,yf,0,RK.MODEL_FAMILY)
mols=[RK.Chem.MolFromSmiles(r['smiles']) for r in ext]
pc=RK.predict_sources(models,sc,mc); pe=RK.predict_sources(models,sc,mols)
calib={}
for k,v in pc.items():
    iso=IsotonicRegression(out_of_bounds="clip").fit(v,yc)
    calib[k]=(lambda i:(lambda x:i.predict(x)))(iso)
mpc=np.mean(np.vstack([calib[k](pc[k]) for k in pc]),axis=0)
thr=RK.pick_threshold(mpc,yc,.15,RK.COSTS["DILI"]); ad=RK.knn_ad(mf,mols)
st=RK.strategies(pe,ad,thr,calib)
d4=np.array([int(x) for x in st["S4_full_admission"][1]])
print("S4 retained:",d4.sum(),"pos:",int(y[d4==1].sum()),"neg:",int((y[d4==1]==0).sum()),"of",len(y))
