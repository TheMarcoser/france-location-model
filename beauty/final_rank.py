"""Ranking units: the 96 largest cities outside Paris/Lyon/Marseille + the 45 arrondissements of those three.
Score: mean rank over the 5 validated growth-forecast variants (rank_cities.py). Ties to the hair study's city list."""
import pandas as pd, numpy as np, json
from common import R
import rank_cities as rc  # reuses fitted forecasts in rc.t and the city table rc.G
t=rc.t; K=['f_'+k for k in rc.P]
plm=t.com.str.match(r'^(751\d\d|6938\d|132\d\d)$')
A=t[plm].copy(); A['unit']=A.com; A['ville']=A.com.map(lambda c:('Paris' if c.startswith('751') else 'Lyon' if c.startswith('6938') else 'Marseille')+' '+(lambda n:str(n)+('er' if n==1 else 'e'))(int(c[-1]) if c.startswith('6938') else int(c[-2:])))
A['dep']=A.dep_code; A['b26']=A.b_2026; A['b19']=A.b_2019; A['o2325']=A.bo_2023_2025; A['o1921']=A.bo_2019_2021; A['s1921']=A.bs3_econ_2019_2021; A['wmed']=A.med; A['bpe']=A.A507_beauty_institut_beaute_onglerie
C=rc.G[~rc.G.index.isin(['75056','69123','13055'])].copy(); C['unit']=C.index
cols=['unit','ville','dep','pop','b26','b19','b_2023','b_2026','o2325','o1921','s1921','wmed','bpe']+K
U=pd.concat([C.reset_index(drop=True)[cols],A[cols]],ignore_index=True)
Rk=U[K].rank(ascending=False); U['mean_rank']=Rk.mean(1); U['best']=Rk.min(1).astype(int); U['worst']=Rk.max(1).astype(int)
U['forecast_pct']=np.expm1(U[K].mean(1))*100; U['per10k']=U.b26/U['pop']*1e4; U['surv']=U.s1921/U.o1921*100
U['growth_19_26']=(U.b26/U.b19-1)*100; U['g2326']=(U.b_2026/U.b_2023.clip(lower=1)-1)*100
U=U.sort_values('mean_rank').reset_index(drop=True); U['rank']=U.index+1
print(len(U)); print(U[['rank','ville','dep','pop','b26','per10k','forecast_pct','best','worst','surv','wmed','g2326']].head(30).round(1).to_string(index=False))
U.drop(columns=K).to_json(f'{R}/data/derived/beauty/rank_units.json',orient='records',force_ascii=False)
