"""Business-level test: does the location of a new beauty business predict whether it is still open 3 years later?
Train on openings 2016-2018, test on openings 2019-2021 (time split). Compare a business-type-only baseline
with + town features and + micro-location (competitors within 300 m / 1 km at opening). AUC on the test cohorts.
Only facts known at opening are used (the employer flag in SIRENE is current, so it is excluded)."""
import pandas as pd, numpy as np, glob, json, warnings; warnings.filterwarnings('ignore')
from scipy.spatial import cKDTree
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score
from common import load, STATIC, R
E=f'{R}/data/raw/sirene/etablissements/naf_96.parquet'
d=pd.read_parquet(E,columns=['siret','codeCommuneEtablissement','dateCreationEtablissement','etatAdministratifEtablissement','dateDebut','activitePrincipaleEtablissement',
  'activitePrincipaleRegistreMetiersEtablissement','coordonneeLambertAbscisseEtablissement','coordonneeLambertOrdonneeEtablissement','enseigne1Etablissement','denominationUsuelleEtablissement'])
d=d[d.activitePrincipaleEtablissement.isin(['96.02A','96.02B'])].copy()
d['cr']=pd.to_datetime(d.dateCreationEtablissement,errors='coerce'); d['cl']=pd.to_datetime(d.dateDebut,errors='coerce').where(d.etatAdministratifEtablissement=='F')
d['x']=pd.to_numeric(d.coordonneeLambertAbscisseEtablissement,errors='coerce'); d['y']=pd.to_numeric(d.coordonneeLambertOrdonneeEtablissement,errors='coerce')
d['com']=d.codeCommuneEtablissement.fillna(''); d=d[d.cr.notna()&~d.com.str.startswith(('97','98'))]
d['hasxy']=(d.x>100000)&(d.y>6000000)
B=d[d.activitePrincipaleEtablissement=='96.02B']; H=d[d.activitePrincipaleEtablissement=='96.02A']
coh=B[(B.cr>='2016-01-01')&(B.cr<'2022-01-01')].copy()
coh['s3']=(coh.cl.isna()|(coh.cl>=coh.cr+pd.DateOffset(years=3))).astype(int); coh['year']=coh.cr.dt.year
rm=coh.activitePrincipaleRegistreMetiersEtablissement.fillna('')
coh['shop']=(rm=='9602BA').astype(int); coh['home']=(rm=='9602BB').astype(int)
nm=(coh.enseigne1Etablissement.fillna('')+' '+coh.denominationUsuelleEtablissement.fillna('')).str.lower()
coh['named']=(nm.str.strip()!='').astype(int); coh['nails']=nm.str.contains('ongle|nail|manucure').astype(int)
ul=pd.concat([pd.read_parquet(f,columns=['siren','categorieJuridiqueUniteLegale']) for f in sorted(glob.glob(f'{R}/data/raw/sirene/unites_legales/*.parquet'))])
ul=ul.drop_duplicates('siren').set_index('siren').categorieJuridiqueUniteLegale
coh['sole']=(coh.siret.str[:9].map(ul)==1000).astype(int)
# micro-location: competitors open at 1 Jan of the opening year (point in time)
def near(pool,year,pts,rad):
    t0=pd.Timestamp(f'{year}-01-01'); a=pool[pool.hasxy&(pool.cr<t0)&(pool.cl.isna()|(pool.cl>=t0))]
    tr=cKDTree(a[['x','y']].values); return np.array([len(z) for z in tr.query_ball_point(pts,rad)])
for col in ['b300','b1k','h300']: coh[col]=np.nan
for yr in range(2016,2022):
    m=(coh.year==yr)&coh.hasxy; P=coh.loc[m,['x','y']].values
    coh.loc[m,'b300']=near(B,yr,P,300); coh.loc[m,'b1k']=near(B,yr,P,1000); coh.loc[m,'h300']=near(H,yr,P,300)
c,t=load(minpop=0)
T=t.set_index('com')[STATIC+['ld_b2019','ret2019','food2019']]
coh=coh.join(T,on='com'); coh['town_gap']=np.nan
bt=pd.read_parquet(f'{R}/data/derived/beauty/backtest_towns.parquet').set_index('com'); coh['town_gap']=coh.com.map(bt.gap19)
coh['small_town']=coh.town_gap.isna().astype(int); coh['town_gap']=coh.town_gap.fillna(0)
for k in ['b300','b1k','h300']: coh[k+'_l']=np.log1p(coh[k].fillna(0))
coh['noxy']=(~coh.hasxy).astype(int)
base=['shop','home','sole','named','nails']  # no geocoding flag: BAN coordinates were refreshed mostly for active units (survivor leakage)
town=STATIC+['ld_b2019','ret2019','food2019','town_gap','small_town']
micro=['b300_l','b1k_l','h300_l']
coh[town]=coh[town].fillna(coh[town].median())
coh=coh[coh.hasxy].copy()  # evaluate on geocoded salons only, so missing coordinates cannot act as a survival signal
tr=coh[coh.year<=2018]; te=coh[coh.year>=2019]
out={'n_train':len(tr),'n_test':len(te),'surv3_train':round(tr.s3.mean(),3),'surv3_test':round(te.s3.mean(),3)}
for nm_,cols in [('business type only',base),('+ town features',base+town),('+ micro-location',base+town+micro),('micro-location only',micro)]:
    lr=LogisticRegression(max_iter=3000,C=1.0); Xtr=(tr[cols]-tr[cols].mean())/tr[cols].std().replace(0,1); Xte=(te[cols]-tr[cols].mean())/tr[cols].std().replace(0,1)
    lr.fit(Xtr,tr.s3); a=roc_auc_score(te.s3,lr.predict_proba(Xte)[:,1])
    gb=HistGradientBoostingClassifier(max_iter=300,learning_rate=0.05,max_leaf_nodes=31).fit(tr[cols],tr.s3); g=roc_auc_score(te.s3,gb.predict_proba(te[cols])[:,1])
    out[nm_]={'auc_logit':round(a,3),'auc_boosting':round(g,3)}
    if nm_=='+ micro-location':
        out['logit_coefs_per_sd']=dict(zip(cols,[round(float(v),3) for v in lr.coef_[0]]))
        p=lr.predict_proba(Xte)[:,1]; q=pd.qcut(p,10,labels=False); out['test_surv_by_pred_decile']=[round(float(te.s3.values[q==i].mean()),3) for i in range(10)]
    print(nm_,out[nm_])
# competition dose-response (test + train, shops with coordinates)
s=coh[coh.hasxy]; s['bin']=pd.cut(s.b300,[-1,0,2,5,10,1e9],labels=['0','1-2','3-5','6-10','11+'])
out['surv3_by_beauty_within_300m']=s.groupby('bin').s3.agg(['mean','size']).round(3).reset_index().astype(str).values.tolist()
print(out)
json.dump(out,open(f'{R}/data/derived/beauty/survival_micro.json','w'),indent=1,default=float)
