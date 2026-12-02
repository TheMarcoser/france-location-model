import pandas as pd, numpy as np, statsmodels.api as sm, json, warnings; warnings.filterwarnings('ignore')
from sklearn.model_selection import GroupKFold
from scipy.spatial import cKDTree
from statsmodels.stats.outliers_influence import variance_inflation_factor as vif
t=pd.read_pickle('towns_multi.pkl'); R=json.load(open('multi_results.json'))['hair']
X=['hs_hair' if v=='hs_shops' else v for v in R['X']]; print(X)
y=np.log((t.n_hair+0.5)/t['pop']*1000).values; Xm=sm.add_constant(t[X].astype(float))
f=sm.OLS(y,Xm).fit(cov_type='HC1'); ci=f.conf_int()
# natural-unit IQR effects
nat={'sh014':lambda v:v*100,'sh1524':lambda v:v*100,'sh65':lambda v:v*100,'sh80':lambda v:v*100,'male2064':lambda v:v*100,'cadres':lambda v:v*100,'ouvriers':lambda v:v*100,
 'lmed':np.exp,'pov':lambda v:v,'movers':lambda v:v*100,'sh_nocar':lambda v:v*100,'sh_sec':lambda v:v*100,'sh_appt':lambda v:v*100,'sh_imm':lambda v:v*100,'ljpr':np.exp,'ltour':np.expm1,'lrent':np.exp,'lpop':np.exp,
 'lpopr_0_2':np.expm1,'lpopr_2_5':np.expm1,'lpopr_5_10':np.expm1,'lpopr_10_20':np.expm1,'ld_pole50k':lambda v:np.exp(v)-1,'is_top10':lambda v:v,'sh65_10':lambda v:v*100,'lmed_10':np.exp,'cadres_10':lambda v:v*100,'hs_hair':np.expm1,'lfood':np.expm1}
rows=[]
for v in X:
    if v=='is_top10': a,b=0.0,1.0
    else: a,b=np.percentile(t[v],25),np.percentile(t[v],75)
    d=b-a; e=np.exp(f.params[v]*d)-1; lo=np.exp(ci.loc[v,0]*d)-1; hi=np.exp(ci.loc[v,1]*d)-1
    rows.append({'v':v,'p25':float(nat[v](a)),'p75':float(nat[v](b)),'eff':float(e*100),'lo':float(min(lo,hi)*100),'hi':float(max(lo,hi)*100),'t':float(f.tvalues[v]),'p':float(f.pvalues[v])})
# VIF
V=t[X].astype(float); vf={X[i]:float(vif(sm.add_constant(V).values,i+1)) for i in range(len(X))}
# Moran's I residuals (k=8)
P=t[['x','y']].values; T=cKDTree(P); _,nb=T.query(P,k=9); e=np.asarray(f.resid); ez=e-e.mean()
I=len(e)/(len(e)*8)*np.sum([ez[i]*ez[nb[i,1:]].sum() for i in range(len(e))])/np.sum(ez**2)
# permutation p
rng=np.random.default_rng(1); Is=[]
for _ in range(199):
    z=rng.permutation(ez); Is.append(len(z)/(len(z)*8)*np.sum([z[i]*z[nb[i,1:]].sum() for i in range(len(z))])/np.sum(z**2))
print('Moran I',I,'perm max',max(Is))
# spatially lagged residual model check: add neighbour mean of y (SLX of y is endogenous; we add neighbours' mean X? simple: kNN mean of y as predictor OOS)
gkf=GroupKFold(5)
def oos(Xd,yv,fitf):
    pr=np.zeros(len(t))
    for tr,te in gkf.split(Xd,yv,t.dep_code): pr[te]=fitf(tr,te)
    return pr
r2=lambda pr:1-np.sum((y-pr)**2)/np.sum((y-y.mean())**2)
res={}
res['OLS on log density (main)']=r2(oos(Xm,y,lambda tr,te: sm.OLS(y[tr],Xm.iloc[tr]).fit().predict(Xm.iloc[te])))
# Poisson & NB with log pop offset on counts
cnt=t.n_hair.values; off=np.log(t['pop'].values/1000)
def pois(tr,te,fam):
    m=sm.GLM(cnt[tr],Xm.iloc[tr],family=fam,offset=off[tr]).fit(); mu=m.predict(Xm.iloc[te],offset=off[te]); return np.log((mu+0.5)/t['pop'].values[te]*1000)
res['Poisson count model']=r2(oos(Xm,y,lambda tr,te:pois(tr,te,sm.families.Poisson())))
res['Negative binomial count model']=r2(oos(Xm,y,lambda tr,te:pois(tr,te,sm.families.NegativeBinomial(alpha=0.05))))
# département random-effect-like shrinkage: add mean residual of other towns in same AAV? use AAV fixed effects learned in train (only for AAV present)
res['OLS + département effects (in sample only)']=float(sm.OLS(y,pd.concat([Xm,pd.get_dummies(t.dep_code,drop_first=True).astype(float)],axis=1)).fit().rsquared)
from sklearn.ensemble import HistGradientBoostingRegressor
res['Gradient boosting (non-linear)']=r2(oos(Xm,y,lambda tr,te: HistGradientBoostingRegressor(max_iter=400,learning_rate=.04,min_samples_leaf=30).fit(Xm.iloc[tr],y[tr]).predict(Xm.iloc[te])))
# OLS + neighbours' actual density (spatial lag, kNN 8, from other towns, leakage-free across départements?) -> report in-sample only
lagy=np.array([y[nb[i,1:]].mean() for i in range(len(y))]); Xl=Xm.assign(lagy=lagy)
res['OLS + neighbouring towns\' density (spatial lag)']=r2(oos(Xl,y,lambda tr,te: sm.OLS(y[tr],Xl.iloc[tr]).fit().predict(Xl.iloc[te])))
print({k:round(v,3) for k,v in res.items()}); print('lag coef',sm.OLS(y,Xl).fit(cov_type='HC1').params['lagy'])
print(pd.DataFrame(rows).round(2).to_string()); print({k:round(v,1) for k,v in vf.items() if v>5})
json.dump({'rows':rows,'vif':vf,'moran':float(I),'moran_perm_max':float(max(Is)),'compare':res,'r2_in':float(f.rsquared),'n':int(len(t)),'resid_sd':float(np.std(f.resid))},open('diag.json','w'),indent=1)
