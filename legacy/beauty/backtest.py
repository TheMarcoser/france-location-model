"""Real test of the beauty location model: fit on the situation at 1 Jan 2019 only, then check what happened.
Unit: towns of 5,000+ (and PLM arrondissements). Predictions for each département come from a model fitted
without that département (leave-one-département-out).
Outcomes after 2019: openings 2019-21 per resident, 3-year survival of those openings, net stock growth 2019->2023
(stops before the 2023-24 year-end mass deregistrations)."""
import pandas as pd, numpy as np, statsmodels.api as sm, json, warnings; warnings.filterwarnings('ignore')
from sklearn.model_selection import LeaveOneGroupOut
from scipy.stats import spearmanr
from common import load, vintage_frame, STATIC, R
c,t=load()
v19=vintage_frame(t,'2019')
logo=LeaveOneGroupOut(); G=t.dep_code.values
def oos(y,X,w=None,groups=None):
    Xm=sm.add_constant(X.astype(float)); pr=np.zeros(len(y))
    for tr,te in logo.split(Xm,y,G if groups is None else groups):
        f=sm.WLS(y[tr],Xm.iloc[tr],weights=1.0 if w is None else w[tr]).fit(); pr[te]=f.predict(Xm.iloc[te])
    return pr
def r2(y,p,w=None):
    w=np.ones(len(y)) if w is None else w; m=np.average(y,weights=w); return 1-np.sum(w*(y-p)**2)/np.sum(w*(y-m)**2)
out={'vintage_cutoff':'2019-01-01','max_covariate_year':2019}
# 1. density model on 2019 stock with strictly <=2019 covariates (RP 2019, Logement 2017, SIRENE < 2019-01-01)
X19=v19[STATIC].assign(ret=v19.ret2019,food=v19.food2019); y19=v19.ld_b2019.values
p19=oos(y19,X19); t['gap19']=p19-y19; out['density_model_2019_r2_lodo']=round(r2(y19,p19),3)
X26=t[STATIC].assign(ret=t.ret2026,food=t.food2026); y26=t.ld_b2026.values; p26=oos(y26,X26); out['density_model_2026_r2_lodo']=round(r2(y26,p26),3)
# outcomes & strictly <=2019 predictors
t['ld_b2019_v']=v19.ld_b2019; t['ret2019_v']=v19.ret2019; t['food2019_v']=v19.food2019
for k in STATIC: t[f'v19_{k}']=v19[k]
STATIC_V19=[f'v19_{k}' for k in STATIC]
t['open_rate']=np.log((t.bo_2019_2021+0.5)/v19['pop_v']*1000)
t['surv3_strict']=t.bs3_2019_2021/t.bo_2019_2021.replace(0,np.nan)
t['surv3']=t.bs3_econ_2019_2021/t.bo_2019_2021.replace(0,np.nan)
t['growth']=np.log((t.b_2023+0.5)/(t.b_2019+0.5))
t['mom']=np.log((t.b_2019+0.5)/(t.b_2016+0.5))
t['past_surv']=(t.bs3_econ_2013_2015+0.730*10)/(t.bo_2013_2015+10)   # shrunk to national economic mean (10 pseudo-openings)
t['hair_gap']=v19.ld_h2019-v19.ld_b2019
ok=t.surv3.notna()&(t.bo_2019_2021>=5)
res={}
for yv in ['open_rate','surv3','growth']:
    m=ok if yv=='surv3' else np.ones(len(t),bool); d=t[m]; y=d[yv].values; w=d.bo_2019_2021.values if yv=='surv3' else None
    row={'n':int(m.sum())}
    row['spearman_gap']=round(spearmanr(d.gap19,y).correlation,3)
    row['spearman_neg_density']=round(spearmanr(-d.ld_b2019_v,y).correlation,3)
    # incremental value of the model gap over naive baselines, out of sample
    B={'naive: low density (national mean reversion)':['ld_b2019_v'],'naive + momentum 2016-19':['ld_b2019_v','mom'],
       '+ model gap':['ld_b2019_v','mom','gap19'],'+ all town covariates directly':['ld_b2019_v','mom']+STATIC_V19+['ret2019_v','food2019_v'],
       '+ past local survival':['ld_b2019_v','mom']+STATIC_V19+['ret2019_v','food2019_v','past_surv']}
    for k,cols in B.items():
        p=oos(y,d[cols],w,d.dep_code.values)
        row['r2: '+k]=round(r2(y,p,w),3)
    # decile lift on the model gap
    q=pd.qcut(d.gap19,10,labels=False,duplicates='drop')
    agg=lambda s:(np.average(s[yv],weights=s.bo_2019_2021) if yv=='surv3' else s[yv].mean())
    row['deciles_gap_low_to_high']=[round(float(agg(d[q==i])),3) for i in range(10)]
    res[yv]=row; print(yv,json.dumps(row,indent=0))
out['outcomes']=res
json.dump(out,open(f'{R}/data/derived/beauty/backtest.json','w'),indent=1,default=float)
t[['com','dep_code','pop','b_2019','b_2023','gap19','open_rate','surv3','growth','mom','past_surv']].to_parquet(f'{R}/data/derived/beauty/backtest_towns.parquet')
print(out['density_model_2019_r2_lodo'],out['density_model_2026_r2_lodo'])
