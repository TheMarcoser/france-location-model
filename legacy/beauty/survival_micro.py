"""Business-level test: does the location of a new beauty business predict whether it is still open 3 years later?
Train on openings 2016-2018, test on openings 2019-2021 (time split). Compare a business-type-only baseline
with + town features and + micro-location (competitors within 300 m / 1 km at opening). AUC on the test cohorts.
Only facts known at opening are used (the employer flag in SIRENE is current, so it is excluded)."""
import pandas as pd, numpy as np, glob, json, os, sys, warnings; warnings.filterwarnings('ignore')
from scipy.spatial import cKDTree
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score
from common import load, vintage_frame, STATIC, R
sys.path.insert(0, f'{R}/tools')
from competing_risks import classify_competing_risks
E=f'{R}/data/raw/sirene/etablissements/naf_96.parquet'
d=pd.read_parquet(E,columns=['siret','codeCommuneEtablissement','dateCreationEtablissement','etatAdministratifEtablissement','dateDebut','activitePrincipaleEtablissement',
  'activitePrincipaleRegistreMetiersEtablissement','coordonneeLambertAbscisseEtablissement','coordonneeLambertOrdonneeEtablissement',
  'enseigne1Etablissement','denominationUsuelleEtablissement','numeroVoieEtablissement','libelleVoieEtablissement'])
d=d[d.activitePrincipaleEtablissement.isin(['96.02A','96.02B'])].copy()
d['cr']=pd.to_datetime(d.dateCreationEtablissement,errors='coerce'); d['cl']=pd.to_datetime(d.dateDebut,errors='coerce').where(d.etatAdministratifEtablissement=='F')
d['x']=pd.to_numeric(d.coordonneeLambertAbscisseEtablissement,errors='coerce'); d['y']=pd.to_numeric(d.coordonneeLambertOrdonneeEtablissement,errors='coerce')
d['com']=d.codeCommuneEtablissement.fillna(''); d=d[d.cr.notna()&~d.com.str.startswith(('97','98'))]
d['hasxy']=(d.x>100000)&(d.y>6000000)
B=d[d.activitePrincipaleEtablissement=='96.02B'].reset_index(drop=True); H=d[d.activitePrincipaleEtablissement=='96.02A']
# Competing-risks classification across full mainland 96.02B universe (moves & same-address handovers excluded from failures)
coh_mask=((B.cr>='2016-01-01')&(B.cr<'2022-01-01')&~(B.cl.notna()&(B.cl<=B.cr))).values
coh=classify_competing_risks(B,cohort_mask=coh_mask)
coh['cr']=coh['cre']; coh['cl']=coh['clo']; coh['x']=coh['x_m']; coh['y']=coh['y_m']
coh['com']=coh['codeCommuneEtablissement'].fillna(''); coh['hasxy']=coh['has_coords']
coh['s3']=coh['surv_3y_strict'].astype(int); coh['s3_econ']=coh['surv_3y_econ'].astype(int); coh['year']=coh.cr.dt.year
rm=coh.activitePrincipaleRegistreMetiersEtablissement.fillna('')
coh['shop']=(rm=='9602BA').astype(int); coh['home']=(rm=='9602BB').astype(int)
e1=coh.enseigne1Etablissement.fillna('').astype(str).replace('[ND]','')
d1=coh.denominationUsuelleEtablissement.fillna('').astype(str).replace('[ND]','')
nm=(e1+' '+d1).str.lower()
coh['named']=(nm.str.strip()!='').astype(int); coh['nails']=nm.str.contains('ongle|nail|manucure').astype(int)
sirens=set(coh.siret.str[:9].unique())
ul=pd.concat([u[u.siren.isin(sirens)] for u in (pd.read_parquet(f,columns=['siren','categorieJuridiqueUniteLegale']) for f in sorted(glob.glob(f'{R}/data/raw/sirene/unites_legales/*.parquet')))])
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
# Strictly vintage-matched town covariates: v2016 (<=2016) for 2016-18 train, v2019 (<=2019) for 2019-21 test!
v16=vintage_frame(t,'2016').set_index(t['com'].values)
v19=vintage_frame(t,'2019').set_index(t['com'].values)
is_tr_yr=(coh.year<=2018).values
for k in STATIC:
    coh[k]=np.where(is_tr_yr,coh['com'].map(v16[k]),coh['com'].map(v19[k]))
coh['ld_b_pit']=np.where(is_tr_yr,coh['com'].map(v16['ld_b2016']),coh['com'].map(v19['ld_b2019']))
coh['ret_pit']=np.where(is_tr_yr,coh['com'].map(v16['ret2016']),coh['com'].map(v19['ret2019']))
coh['food_pit']=np.where(is_tr_yr,coh['com'].map(v16['food2016']),coh['com'].map(v19['food2019']))
for k in ['b300','b1k','h300']: coh[k+'_l']=np.log1p(coh[k].fillna(0))
base=['shop','home','sole','named','nails']  # no geocoding flag: BAN coordinates were refreshed mostly for active units (survivor leakage)
town=STATIC+['ld_b_pit','ret_pit','food_pit']
micro=['b300_l','b1k_l','h300_l']
coh=coh[coh.hasxy].copy()  # evaluate on geocoded salons only, so missing coordinates cannot act as a survival signal
tr=coh[coh.year<=2018].copy(); te=coh[coh.year>=2019].copy()
# Fit median imputation strictly on train (no train/test leakage)
med=tr[town].median(); tr[town]=tr[town].fillna(med); te[town]=te[town].fillna(med)
out={'n_train':len(tr),'n_test':len(te),'surv3_train':round(tr.s3_econ.mean(),3),'surv3_test':round(te.s3_econ.mean(),3),
     'surv3_train_strict':round(tr.s3.mean(),3),'surv3_test_strict':round(te.s3.mean(),3),
     'vintage_train':'<=2016','vintage_test':'<=2019',
     'definition':'economic (moves and same-address handovers excluded)','strict_comparison':{}}
for nm_,cols in [('business type only',base),('+ town features',base+town),('+ micro-location',base+town+micro),('micro-location only',micro)]:
    Xtr=(tr[cols]-tr[cols].mean())/tr[cols].std().replace(0,1); Xte=(te[cols]-tr[cols].mean())/tr[cols].std().replace(0,1)
    # Primary: economic survival (moves & handovers excluded)
    lr=LogisticRegression(max_iter=3000,C=1.0).fit(Xtr,tr.s3_econ); a=roc_auc_score(te.s3_econ,lr.predict_proba(Xte)[:,1])
    gb=HistGradientBoostingClassifier(max_iter=300,learning_rate=0.05,max_leaf_nodes=31,random_state=0).fit(tr[cols],tr.s3_econ); g=roc_auc_score(te.s3_econ,gb.predict_proba(te[cols])[:,1])
    out[nm_]={'auc_logit':round(a,3),'auc_boosting':round(g,3)}
    if nm_=='+ micro-location':
        out['logit_coefs_per_sd']=dict(zip(cols,[round(float(v),3) for v in lr.coef_[0]]))
        p=lr.predict_proba(Xte)[:,1]; q=pd.qcut(p,10,labels=False); out['test_surv_by_pred_decile']=[round(float(te.s3_econ.values[q==i].mean()),3) for i in range(10)]
    # Comparison: strict SIRET survival
    lr_s=LogisticRegression(max_iter=3000,C=1.0).fit(Xtr,tr.s3); a_s=roc_auc_score(te.s3,lr_s.predict_proba(Xte)[:,1])
    gb_s=HistGradientBoostingClassifier(max_iter=300,learning_rate=0.05,max_leaf_nodes=31,random_state=0).fit(tr[cols],tr.s3); g_s=roc_auc_score(te.s3,gb_s.predict_proba(te[cols])[:,1])
    out['strict_comparison'][nm_]={'auc_logit':round(a_s,3),'auc_boosting':round(g_s,3)}
    print(nm_,'ECON:',out[nm_],'STRICT:',out['strict_comparison'][nm_])
# competition dose-response (test + train, shops with coordinates)
s=coh[coh.hasxy].copy(); s['bin']=pd.cut(s.b300,[-1,0,2,5,10,1e9],labels=['0','1-2','3-5','6-10','11+'])
out['surv3_by_beauty_within_300m']=s.groupby('bin',observed=False).s3_econ.agg(['mean','size']).round(3).reset_index().astype(str).values.tolist()
out['surv3_by_beauty_within_300m_strict']=s.groupby('bin',observed=False).s3.agg(['mean','size']).round(3).reset_index().astype(str).values.tolist()
print(out)
json.dump(out,open(f'{R}/data/derived/beauty/survival_micro.json','w'),indent=1,default=float)
