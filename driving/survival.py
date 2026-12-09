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
k=u[(u.y>=2013)&(u.y<=2022)].copy()
def comp(r,rad):
    if np.isnan(r.x): return np.nan
    i=tree.query_ball_point([r.x,r.yy],rad); h=g.iloc[i]; return int(((h.cr<r.cr)&(h.cl.isna()|(h.cl>=r.cr))).sum())
k=k[k.x.notna()].copy()  # geocoded openings only: a has-coordinates flag leaks survival (BAN refresh favoured active units)
# Exact point-in-time town stock at each opening date (replaces 2019 snapshot look-ahead on 2013-2018 train)
by_com={c:g[['cr','cl']] for c,g in u.groupby('com')}
def town_stock_pit(r):
    h=by_com.get(r.com)
    if h is None: return 0
    return int(((h.cr<r.cr)&(h.cl.isna()|(h.cl>=r.cr))).sum())
k['a_pit']=[town_stock_pit(r) for r in k.itertuples()]
k['comp1k']=[comp(r,1000) for r in k.itertuples()]
t=load(0).set_index('com')
T=['lpop','sh1519','unemp','students15','sh_nocar','transit','lmed','sh_imm','ld_pole50k','lycees','stations']
k=k.join(t[T+['pop']],on='com',how='inner')
k['ld_town']=np.log((k.a_pit+.5)/k['pop']*1000)
tr=k.y<=2018; te=k.y>=2019
# Excluded '+ candidates per school (register)': register_schools.parquet is a 2026 survivor snapshot (look-ahead leak).
S={'Type only (sole trader vs company)':['sole'],'+ town':['sole']+T+['ld_town'],'+ town + competitors within 1 km':['sole']+T+['ld_town','comp1k']}
res=[]
for nm,cols in S.items():
    Xtr=k.loc[tr,cols].copy(); Xte=k.loc[te,cols].copy()
    med=Xtr.median(); Xtr=Xtr.fillna(med); Xte=Xte.fillna(med)
    s=StandardScaler().fit(Xtr)
    lg=LogisticRegression(max_iter=2000).fit(s.transform(Xtr),k.s3[tr]); a1=roc_auc_score(k.s3[te],lg.predict_proba(s.transform(Xte))[:,1])
    gb=HistGradientBoostingClassifier(max_iter=200,learning_rate=0.05,max_leaf_nodes=15,random_state=0).fit(Xtr,k.s3[tr]); a2=roc_auc_score(k.s3[te],gb.predict_proba(Xte)[:,1])
    res.append({'set':nm,'auc_logit':round(a1,3),'auc_gb':round(a2,3)}); print(res[-1])
k['cb']=pd.cut(k.comp1k,[-1,0,2,5,10,1e9],labels=['0','1–2','3–5','6–10','11+'])
dose=k.groupby('cb').s3.agg(['mean','size']).reset_index().values.tolist()
form=k.groupby('sole').s3.agg(['mean','size']).reset_index().values.tolist()
yr=k.groupby('y').s3.mean().round(3).to_dict()
# survival by forecast/density quintile of the town
J={'auc':res,'dose':[[str(a),round(float(b),3),int(c)] for a,b,c in dose],'form':[[int(a),round(float(b),3),int(c)] for a,b,c in form],
   'by_year':{int(a):b for a,b in yr.items()},'n':int(len(k))}
json.dump(J,open(f'{R}/data/derived/driving/survival.json','w'),indent=1); print(json.dumps(J,indent=0)[:1500])
