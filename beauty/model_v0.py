"""Beauty salons (NAF 96.02B): apply the hairdresser slim model unchanged, as a baseline.
Target: SIRENE active 96.02B per commune (May 2026, incl. home-based), towns of 5,000+.
Validation: 5-fold GroupKFold by département (same as pipeline/multi.py)."""
import pandas as pd, numpy as np, statsmodels.api as sm, json, warnings, os; warnings.filterwarnings('ignore')
from sklearn.model_selection import GroupKFold
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
c=pd.read_pickle(f'{R}/data/derived/model/model_data.pkl'); t=c[c['pop']>=5000].copy()
t['hs_shops']=np.log1p(1000*t.retail.clip(lower=0)/t['pop'])
t['lhair']=np.log((t.barbers+0.5)/t['pop']*1000)
base=['sh014','sh1524','sh65','sh80','male2064','cadres','ouvriers','lmed','pov','movers','sh_nocar','sh_sec','sh_appt','sh_imm','ljpr','ltour','lrent','lpop','lpopr_0_2','lpopr_2_5','lpopr_5_10','lpopr_10_20','ld_pole50k','is_top10','sh65_10','lmed_10','cadres_10']
slim=['hs_shops','lfood','sh014','sh1524','sh65','sh80','sh_imm','sh_nocar','sh_sec','ljpr','ltour','ld_pole50k','is_top10','cadres_10','lpop']
gkf=GroupKFold(5)
def run(d,y,cols):
    Xm=sm.add_constant(d[cols].astype(float)); pr=np.zeros(len(d))
    for tr,te in gkf.split(Xm,y,d.dep_code): pr[te]=sm.OLS(y[tr],Xm.iloc[tr]).fit().predict(Xm.iloc[te])
    f=sm.OLS(y,Xm).fit(cov_type='HC1')
    return 1-np.sum((y-pr)**2)/np.sum((y-y.mean())**2), f, pr
out={}
y=np.log((t.beauty+0.5)/t['pop']*1000).values
specs={'pop only':['lpop'],'hair slim model (15)':slim,'all 27 hair covariates':base,'27 + high street':base+['hs_shops','lfood'],
       'hair slim + income & class':slim+['lmed','cadres','ouvriers','pov','sh_appt','male2064']}
for k,cols in specs.items():
    r,f,pr=run(t,y,cols); out[k]={'r2_oos':round(r,3),'r2_in':round(f.rsquared,3),'k':len(cols)}; print(k,out[k])
r,f,pr=run(t,y,specs['hair slim + income & class']); X=specs['hair slim + income & class']
q=t[X].astype(float).quantile([.25,.75])
out['effects_iqr_pct']={v:[round(float((np.exp(f.params[v]*(q.loc[.75,v]-q.loc[.25,v]))-1)*100),1),round(float(f.tvalues[v]),1)] for v in X}
# hairdresser density as a predictor (how much is "shared local services")
r2,_,_=run(t,y,X+['lhair']); out['plus hairdresser density']={'r2_oos':round(r2,3)}
out['corr_beauty_hair_density']=round(float(np.corrcoef(y,t.lhair)[0,1]),3)
out['n_towns']=int(len(t)); out['beauty_total_all_places']=int(c.beauty.sum()); out['beauty_towns']=int(t.beauty.sum())
print(json.dumps(out,indent=1))
json.dump(out,open(f'{R}/data/derived/beauty/model_v0.json','w'),indent=1)
t[['com','name' if 'name' in t else 'nom_standard','dep_code','pop','beauty','barbers']].assign(oos=np.exp(pr)*t['pop']/1000).to_csv(f'{R}/data/derived/beauty/towns_v0_pred.csv',index=False)
