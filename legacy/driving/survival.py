"""Business-level 3-year survival of new driving-school establishments (SIRENE openings 2013-2022, outcome known by 2025).
Is survival predictable from location? Time split: fit on openings 2013-2018, test on 2019-2022. AUC for nested feature sets.
Competition = establishments active at the opening date within 1 km (SIRENE Lambert-93 coordinates). Only geocoded openings (82%) are used: missing coordinates correlate with closure."""
import pandas as pd, numpy as np, json, os, sys, warnings; warnings.filterwarnings('ignore')
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from dcommon import load, BASE, NEW, R
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import roc_auc_score
from scipy.spatial import cKDTree
u=pd.read_parquet(f'{R}/data/derived/driving/sirene_units.parquet')
u['x']=pd.to_numeric(u.coordonneeLambertAbscisseEtablissement,errors='coerce'); u['yy']=pd.to_numeric(u.coordonneeLambertOrdonneeEtablissement,errors='coerce')
g=u[u.x.notna()].reset_index(drop=True); tree=cKDTree(g[['x','yy']].values)
# Full unfiltered 2013-2022 cohort (excluding 0-day non-starts) for unbiased headline survival by legal form
k_all=u[(u.y>=2013)&(u.y<=2022)&~(u.cl.notna()&(u.cl<=u.cr))].copy()
form_econ=k_all.groupby('sole').s3_econ.agg(['mean','size']).reset_index().values.tolist()
form_strict=k_all.groupby('sole').s3.agg(['mean','size']).reset_index().values.tolist()
# Geocoded cohort for street-level competition & AUC (missing coordinates leak survival due to BAN refresh)
k=k_all[k_all.x.notna()].copy()
def comp(r,rad):
    if np.isnan(r.x): return np.nan
    i=tree.query_ball_point([r.x,r.yy],rad); h=g.iloc[i]; return int(((h.cr<r.cr)&(h.cl.isna()|(h.cl>=r.cr))).sum())
# Exact point-in-time town stock at each opening date (replaces 2019 snapshot look-ahead on 2013-2018 train)
by_com={c:g[['cr','cl']] for c,g in u.groupby('com')}
def town_stock_pit(r):
    h=by_com.get(r.com)
    if h is None: return 0
    return int(((h.cr<r.cr)&(h.cl.isna()|(h.cl>=r.cr))).sum())
k['a_pit']=[town_stock_pit(r) for r in k.itertuples()]
k['comp1k']=[comp(r,1000) for r in k.itertuples()]
T=['lpop','sh1519','unemp','students15','sh_nocar','transit','lmed','sh_imm','ld_pole50k','lycees','stations']
hist=pd.read_parquet(f'{R}/data/derived/insee_hist_features.parquet')
is_tr=(k.y<=2018).values
for col in T:
    k[col]=np.where(is_tr,k['com'].map(hist[f'v2016_{col}']),k['com'].map(hist[f'v2019_{col}']))
pop_pit=np.where(is_tr,k['com'].map(hist['v2016_pop']),k['com'].map(hist['v2019_pop']))
k=k[pd.notna(pop_pit)&(pop_pit>0)].copy()
k['ld_town']=np.log((k.a_pit+.5)/np.where(k.y<=2018,k['com'].map(hist['v2016_pop']),k['com'].map(hist['v2019_pop']))*1000)
tr=k.y<=2018; te=k.y>=2019
# Excluded '+ candidates per school (register)': register_schools.parquet is a 2026 survivor snapshot (look-ahead leak).
S={'Type only (sole trader vs company)':['sole'],'+ town':['sole']+T+['ld_town'],'+ town + competitors within 1 km':['sole']+T+['ld_town','comp1k']}
def eval_target(ycol):
    out=[]
    for nm,cols in S.items():
        Xtr=k.loc[tr,cols].copy(); Xte=k.loc[te,cols].copy()
        med=Xtr.median(); Xtr=Xtr.fillna(med); Xte=Xte.fillna(med)
        s=StandardScaler().fit(Xtr)
        lg=LogisticRegression(max_iter=2000).fit(s.transform(Xtr),k[ycol][tr]); a1=roc_auc_score(k[ycol][te],lg.predict_proba(s.transform(Xte))[:,1])
        gb=HistGradientBoostingClassifier(max_iter=200,learning_rate=0.05,max_leaf_nodes=15,random_state=0).fit(Xtr,k[ycol][tr]); a2=roc_auc_score(k[ycol][te],gb.predict_proba(Xte)[:,1])
        out.append({'set':nm,'auc_logit':round(a1,3),'auc_gb':round(a2,3)})
    return out
res=eval_target('s3_econ'); res_strict=eval_target('s3')
print('ECON AUC:', res); print('STRICT AUC:', res_strict)
k['cb']=pd.cut(k.comp1k,[-1,0,2,5,10,1e9],labels=['0','1–2','3–5','6–10','11+'])
dose=k.groupby('cb',observed=False).s3_econ.agg(['mean','size']).reset_index().values.tolist()
dose_strict=k.groupby('cb',observed=False).s3.agg(['mean','size']).reset_index().values.tolist()
form_geo_econ=k.groupby('sole').s3_econ.agg(['mean','size']).reset_index().values.tolist()
yr=k_all.groupby('y').s3_econ.mean().round(3).to_dict()
yr_strict=k_all.groupby('y').s3.mean().round(3).to_dict()
J={'auc':res,'auc_strict':res_strict,
   'dose':[[str(a),round(float(b),3),int(c)] for a,b,c in dose],
   'dose_strict':[[str(a),round(float(b),3),int(c)] for a,b,c in dose_strict],
   'form':[[int(a),round(float(b),3),int(c)] for a,b,c in form_econ],
   'form_strict':[[int(a),round(float(b),3),int(c)] for a,b,c in form_strict],
   'form_geocoded_econ':[[int(a),round(float(b),3),int(c)] for a,b,c in form_geo_econ],
   'by_year':{int(a):b for a,b in yr.items()},'by_year_strict':{int(a):b for a,b in yr_strict.items()},
   'n':int(len(k)),'n_all':int(len(k_all)),'definition':'economic (moves and same-address handovers excluded)'}
json.dump(J,open(f'{R}/data/derived/driving/survival.json','w'),indent=1); print(json.dumps(J,indent=0)[:1800])
