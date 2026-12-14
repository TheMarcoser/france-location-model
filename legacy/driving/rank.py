"""Ranking of the 141 markets (those with at least 10 establishments in May 2026; backtest rho 0.62-0.67 on them) (96 cities + 45 arrondissements of Paris, Lyon, Marseille) for opening a driving school.
Engine: the validated growth forecast of driving-school establishments (SIRENE 85.53Z), 5 variants (period x model), fitted on
all towns of 5,000+, applied to 2026 data (start density 2026, momentum 2023-2026, neighbours 2026). Mean rank, best and worst.
Context indicators (not in the score): register schools, first-attempt candidates per school, pass rate, density gap from the
register density model (blend OLS + gradient boosting, out of sample)."""
import pandas as pd, numpy as np, json, os, sys, warnings; warnings.filterwarnings('ignore')
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from dcommon import load, BASE, NEW, R
from sklearn.linear_model import LinearRegression, RidgeCV
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.preprocessing import StandardScaler
t=load().reset_index(drop=True); pop=t['pop'].values; G=t.dep_code.values
def X(o,p):
    D=pd.DataFrame({'ld':np.log((t[f'a_{o}']+.5)/pop*1000),'mom':np.log((t[f'a_{o}']+.5)/(t[f'a_{p}']+.5)),'nb':t[f'nb_a_{o}'],
                    'ret':t[f'ret{o}' if o!='2023' else 'ret2022'],'food':t[f'food{o}' if o!='2023' else 'food2022']})
    for k in BASE+NEW: D[k]=t[k]
    return D
def ridge(): return lambda A,y,B:(lambda s:RidgeCV(alphas=np.logspace(-2,3,20)).fit(s.transform(A),y).predict(s.transform(B)))(StandardScaler().fit(A))
def ols(): return lambda A,y,B:LinearRegression().fit(A,y).predict(B)
def gb(): return lambda A,y,B:HistGradientBoostingRegressor(max_iter=250,learning_rate=0.04,max_leaf_nodes=12,min_samples_leaf=30,l2_regularization=1.0,random_state=0).fit(A,y).predict(B)
V={'Ridge 2019→23':('2019','2023','2016',[ridge()]),'Ridge 2019→26':('2019','2026','2016',[ridge()]),'Ridge 2022→26':('2022','2026','2019',[ridge()]),
   'OLS 2019→26':('2019','2026','2016',[ols()]),'Ridge+GB 2019→26':('2019','2026','2016',[ridge(),gb()])}
NOW=X('2026','2023'); U=(t.unit.values==1)&(t.a_2026.values>=10); F={}   # markets with fewer than 10 establishments are too small to forecast (one opening = +10%)
for nm,(o,e,p,fs) in V.items():
    y=np.log((t[f'a_{e}']+.5)/(t[f'a_{o}']+.5)).values; yrs=(pd.Timestamp(f'{e}-05-01' if e=='2026' else f'{e}-01-01')-pd.Timestamp(f'{o}-01-01')).days/365.25
    pr=np.mean([f(X(o,p).values,y,NOW.values) for f in fs],axis=0); F[nm]=(np.exp(pr*4/yrs)-1)*100
F=pd.DataFrame(F); Fu=F[U]; rk=Fu.rank(ascending=False)
u=t[U].copy(); u['forecast_pct']=Fu.mean(1).values; u['rank_mean']=rk.mean(1).values; u['best']=rk.min(1).astype(int).values; u['worst']=rk.max(1).astype(int).values
for c in F: u['v_'+c]=Fu[c].values
u=u.sort_values('rank_mean'); u['rank']=np.arange(1,len(u)+1)
# context: register density gap (out-of-sample blend OLS+GB, feature set F3), candidates per school, pass rate
from sklearn.linear_model import LinearRegression as LR
cols=BASE+['ret2026','food2026']+NEW+['nb_reg','nb_pop']; y=np.log((t.reg+.5)/pop*1000).values; Xr=t[cols].values; p=np.zeros(len(t))
for g in np.unique(G):
    te=G==g; p[te]=(LR().fit(Xr[~te],y[~te]).predict(Xr[te])+gb()(Xr[~te],y[~te],Xr[te]))/2
t['reg_exp']=np.exp(p)*pop/1000; u['reg_exp']=t.loc[u.index,'reg_exp']
u['cps']=u.cand_med; u['cps_mean']=u.cand/u.reg.where(u.reg>0); u['per10k_all']=u.a_2026/u['pop']*1e4; u['per10k_reg']=u.reg/u['pop']*1e4
u['g2326']=(u.a_2026/u.a_2023.clip(lower=1)-1)*100; u['g1926_c']=(u.c_2026/u.c_2019.clip(lower=1)-1)*100
u['wmed']=np.exp(u.lmed); u['dep']=u.dep_code
keep=['rank','name','com','dep','pop','forecast_pct','best','worst','a_2026','c_2026','s_2026','reg','reg_exp','cand','cps','cps_mean','pass1','per10k_all','per10k_reg','g2326','g1926_c','wmed','sh1519','sh014','unemp']+['v_'+c for c in F]
small=t[(t.unit==1)&(t.a_2026<10)][['name','com','pop','a_2026','reg']]
small.to_json(f'{R}/data/derived/driving/rank_small.json',orient='records',force_ascii=False)
o=u[keep].round(3); o.to_json(f'{R}/data/derived/driving/rank_units.json',orient='records',force_ascii=False,indent=0)
json.dump({'variants':list(V),'corr_between_variants':F[U].corr(method='spearman').round(2).values.tolist()},open(f'{R}/data/derived/driving/rank_meta.json','w'))
pd.set_option('display.width',250); print(o.head(30)[['rank','name','pop','forecast_pct','best','worst','a_2026','reg','reg_exp','cps','pass1','g2326','wmed','sh1519']].round(2).to_string(index=False))
print(F[U].corr(method='spearman').round(2))
