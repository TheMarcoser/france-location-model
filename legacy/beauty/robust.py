"""Robustness of the backtest: (a) towns of 20k+ only (less count noise), (b) second origin 2016 -> 2019 growth,
(c) ranking-relevant test: do the top 20% predicted towns grow more than the bottom 20%, at each origin."""
import pandas as pd, numpy as np, statsmodels.api as sm, json, warnings; warnings.filterwarnings('ignore')
from sklearn.model_selection import LeaveOneGroupOut
from scipy.stats import spearmanr
from common import load, vintage_frame, STATIC, R
c,t=load()
V={yr:vintage_frame(t,yr) for yr in ('2016','2019')}
def oos(d,y,cols):
    Xm=sm.add_constant(d[cols].astype(float)); pr=np.zeros(len(y))
    for tr,te in LeaveOneGroupOut().split(Xm,y,d.dep_code.values): pr[te]=sm.OLS(y[tr],Xm.iloc[tr]).fit().predict(Xm.iloc[te])
    return pr
r2=lambda y,p:1-np.sum((y-p)**2)/np.sum((y-y.mean())**2)
out={}
for o0,o1,o2,prev in [('2019','2023','2016',None),('2016','2019',None,None),('2019','2026','2016',None)]:
    vv=V[o0].copy()
    vv['dep_code']=t.dep_code; vv['pop']=vv['pop_v']
    vv['g']=np.log((t[f'b_{o1}']+0.5)/(t[f'b_{o0}']+0.5))
    vv['mom']=np.log((t[f'b_{o0}']+0.5)/(t[f'b_{o2}']+0.5)) if o2 else 0.0
    vv['gap']=oos(vv,vv[f'ld_b{o0}'].values,STATIC+[f'ret{o0}',f'food{o0}'])-vv[f'ld_b{o0}']
    for minpop in [5000,20000]:
        d=vv[t['pop']>=minpop].copy(); y=d.g.values
        specs={'naive density':[f'ld_b{o0}'],'naive + momentum':[f'ld_b{o0}']+(['mom'] if o2 else []),
               '+ model gap':[f'ld_b{o0}','gap']+(['mom'] if o2 else []),'full forecast':[f'ld_b{o0}']+(['mom'] if o2 else [])+STATIC+[f'ret{o0}',f'food{o0}']}
        row={'n':len(d),'vintage_cutoff':f'{o0}-01-01','max_covariate_year':int(o0)}
        for k,cols in specs.items():
            p=oos(d,y,cols); row[k]=round(r2(y,p),3)
            if k=='full forecast':
                q=pd.qcut(p,5,labels=False); row['full: actual growth by predicted quintile %']=[round(float(np.expm1(y[q==i].mean())*100),1) for i in range(5)]
                row['full: spearman']=round(spearmanr(p,y).correlation,3)
        out[f'{o0}->{o1} towns {minpop}+']=row; print(o0,o1,minpop,row)
json.dump(out,open(f'{R}/data/derived/beauty/robust.json','w'),indent=1)
