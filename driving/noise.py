"""Noise ceiling: how much of the variance of log density is pure counting chance? Simulate Poisson counts around a smooth
expected rate (in-sample OLS fit, feature set F4) and measure the share of variance that even a perfect model could not explain."""
import pandas as pd, numpy as np, json, os, sys, warnings; warnings.filterwarnings('ignore')
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from dcommon import load, BASE, NEW, R
from sklearn.linear_model import LinearRegression
t=load().reset_index(drop=True); pop=t['pop'].values; U=t.unit.values==1; rng=np.random.default_rng(0)
NB={'a_2026':'nb_a_2026','c_2026':'nb_c_2026','bpe':'nb_bpe_driving_school','reg':'nb_reg','cand':'nb_cand'}
out={}
for tg,nbk in NB.items():
    cols=BASE+['ret2026','food2026']+NEW+[nbk,'nb_pop']; n=t[tg].values.astype(float); y=np.log((n+.5)/pop*1000)
    lam=np.exp(LinearRegression().fit(t[cols],y).predict(t[cols]))*pop/1000
    if tg=='cand': lam=lam/90; scale=90   # candidates arrive in schools of ~90: count noise is at school level
    else: scale=1
    sims=[np.log((rng.poisson(lam)*scale+.5)/pop*1000) for _ in range(200)]
    nv=np.mean([((s-np.log((lam*scale+.5)/pop*1000))**2) for s in sims],axis=0)
    out[tg]={'ceiling_towns':round(1-nv.mean()/y.var(),3),'ceiling_141':round(1-nv[U].mean()/y[U].var(),3),'sd_logdens_towns':round(y.std(),3),'sd_logdens_141':round(y[U].std(),3)}
    print(tg,out[tg])
json.dump(out,open(f'{R}/data/derived/driving/noise_ceiling.json','w'),indent=1)
