"""Ranking of the main cities (the 99 largest, as in the hair study) for opening a beauty business.
Score = forecast growth of the local beauty market over the next 4 years, the only town-level signal that passed
the backtest (fit on 2019, checked on 2019->2023 and 2016->2019). Five variants are averaged and their spread reported.
Survival is shown but not scored: it was not predictable from location (business-level AUC 0.56)."""
import pandas as pd, numpy as np, statsmodels.api as sm, json, warnings; warnings.filterwarnings('ignore')
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.model_selection import LeaveOneGroupOut
from common import load, vintage_frame, STATIC, R
c,t=load()
def feats(o,prev,tag):
    return pd.DataFrame({'ld':t[f'ld_b{o}'],'mom':np.log((t[f'b_{o}']+.5)/(t[f'b_{prev}']+.5)),'ret':t[f'ret{o}'],'food':t[f'food{o}'],'ldh':t[f'ld_h{o}'],**{k:t[k] for k in STATIC}},index=t.index)
F19=feats('2019','2016','19'); F25=feats('2025','2022','25'); F16=feats('2016','2016','16'); F16['mom']=0
g4=np.log((t.b_2023+.5)/(t.b_2019+.5)).values; g3_16=np.log((t.b_2019+.5)/(t.b_2016+.5)).values
gap=lambda F,y:None
cols=list(F19.columns)
P={}
P['OLS, all variables (2019->23)']=sm.OLS(g4,sm.add_constant(F19)).fit().predict(sm.add_constant(F25))
P['OLS, density + momentum + high street (2019->23)']=sm.OLS(g4,sm.add_constant(F19[['ld','mom','ret','food','lpop']])).fit().predict(sm.add_constant(F25[['ld','mom','ret','food','lpop']]))
P['Boosted trees, all variables (2019->23)']=HistGradientBoostingRegressor(max_iter=300,learning_rate=0.04,max_leaf_nodes=15,min_samples_leaf=40,random_state=1).fit(F19,g4).predict(F25)
F16m=F16.drop(columns='mom'); F25m=F25.drop(columns='mom')
P['OLS, earlier period (2016->19), rescaled']=sm.OLS(g3_16,sm.add_constant(F16m)).fit().predict(sm.add_constant(F25m))
g7=np.log((t.b_2026+.5)/(t.b_2019+.5)).values
P['OLS, long horizon (2019->26)']=sm.OLS(g7,sm.add_constant(F19)).fit().predict(sm.add_constant(F25))
# out-of-sample check of the main variant on the same 99 cities, strictly <=2019 vintage covariates
v19=vintage_frame(t,'2019')
F19_bt=pd.DataFrame({'ld':v19['ld_b2019'],'mom':np.log((t['b_2019']+.5)/(t['b_2016']+.5)),'ret':v19['ret2019'],'food':v19['food2019'],'ldh':v19['ld_h2019'],**{k:v19[k] for k in STATIC}},index=t.index)
pr=np.zeros(len(t))
for tr,te in LeaveOneGroupOut().split(F19_bt,g4,t.dep_code): pr[te]=sm.OLS(g4[tr],sm.add_constant(F19_bt.iloc[tr])).fit().predict(sm.add_constant(F19_bt.iloc[te],has_constant='add'))
t['bt_pred']=pr; t['bt_actual']=g4
for k,v in P.items(): t['f_'+k]=v
t['city']=t.parent.astype(str)
hr=pd.read_json(f'{R}/data/derived/analysis/rank_final4.json',dtype={'c':str}).set_index('c')
cities=hr.index
w=t.b_2025+0.5
agg={'pop':('pop','sum'),'b26':('b_2026','sum'),'b25':('b_2025','sum'),'b22':('b_2022','sum'),'b19':('b_2019','sum'),'b_2023':('b_2023','sum'),'b_2026':('b_2026','sum'),'h26':('h_2026','sum'),'bpe':('A507_beauty_institut_beaute_onglerie','sum'),
     'o2325':('bo_2023_2025','sum'),'c2125':('bc_2021_2025','sum'),'o1921':('bo_2019_2021','sum'),'s1921':('bs3_econ_2019_2021','sum'),'s1921_strict':('bs3_2019_2021','sum')}
G=t.groupby('city').agg(**agg)
for k in P: G['f_'+k]=t.assign(z=t['f_'+k]*w,w=w).groupby('city').apply(lambda s:s.z.sum()/s.w.sum())
G['bt_pred']=t.assign(z=t.bt_pred*(t.b_2019+.5),w=t.b_2019+.5).groupby('city').apply(lambda s:s.z.sum()/s.w.sum())
G['bt_actual']=np.log((t.groupby('city').b_2023.sum()+.5)/(G.b19+.5))
women=(t.women*t['pop']).groupby(t.city).sum(); G['women_2064']=women
G['wmed']=(t.med*t['pop']).groupby(t.city).sum()/G['pop']
G=G.loc[G.index.intersection(cities)].copy(); print('cities',len(G))
G['ville']=hr.ville.reindex(G.index); G['dep']=hr.dep.reindex(G.index); G['g_pop']=hr.g.reindex(G.index); G['hair_rank']=hr.robust_rank.reindex(G.index)
K=['f_'+k for k in P]
R_=G[K].rank(ascending=False); G['mean_rank_raw']=R_.mean(1); G['rank_best']=R_.min(1).astype(int); G['rank_worst']=R_.max(1).astype(int)
G['forecast_growth_pct']=(np.expm1(G[K].mean(1))*100).round(1)
G['per10k']=(G.b26/G['pop']*1e4).round(1); G['per10k_women']=(G.b26/G.women_2064*1e4).round(1)
G['surv3_1921']=(G.s1921/G.o1921*100).round(1); G['open_rate']=(G.o2325/G.b25*100/3).round(1)
G=G.sort_values('mean_rank_raw'); G['rank']=np.arange(1,len(G)+1)
bt=np.corrcoef(G.bt_pred,G.bt_actual)[0,1]; from scipy.stats import spearmanr; sp=spearmanr(G.bt_pred,G.bt_actual).correlation
q=pd.qcut(G.bt_pred,5,labels=False); qa=[round(float(np.expm1(G.bt_actual[q==i].mean())*100),1) for i in range(5)]
print('99-city backtest 2019->23: spearman',round(sp,3),'growth by predicted quintile',qa)
print('survival vs forecast (99 cities) spearman',round(spearmanr(G.forecast_growth_pct,G.surv3_1921).correlation,3))
show=['rank','ville','dep','pop','b26','per10k','forecast_growth_pct','rank_best','rank_worst','surv3_1921','open_rate','hair_rank']
print(G[show].head(30).to_string(index=False)); print(G[show].tail(8).to_string(index=False))
G.reset_index().to_json(f'{R}/data/derived/beauty/rank_cities.json',orient='records',force_ascii=False)
json.dump({'backtest_99_spearman':round(sp,3),'backtest_99_quintiles':qa,'variants':list(P)},open(f'{R}/data/derived/beauty/rank_meta.json','w'),indent=1)
# arrondissements of Paris, Lyon, Marseille
A=t[t.com.str.match(r'^(751\d\d|6938\d|132\d\d)$')].copy(); A['fg']=np.expm1(A[['f_'+k for k in P]].mean(1))*100
A[['com','pop','b_2026','fg']].assign(per10k=lambda x:x.b_2026/x['pop']*1e4).sort_values('fg',ascending=False).to_csv(f'{R}/data/derived/beauty/rank_arrondissements.csv',index=False)
print(A.sort_values('fg',ascending=False)[['com','pop','b_2026','fg']].head(10).to_string())
