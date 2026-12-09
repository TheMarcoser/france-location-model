"""Quality checks per city: is city-level survival persistent? Who is opening (home-based, sole traders, nails)?"""
import pandas as pd, numpy as np, glob, json
from scipy.stats import spearmanr
from common import load, R
c,t=load(minpop=0)
d=pd.read_parquet(f'{R}/data/raw/sirene/etablissements/naf_96.parquet',columns=['siret','codeCommuneEtablissement','dateCreationEtablissement','etatAdministratifEtablissement','dateDebut','activitePrincipaleEtablissement','activitePrincipaleRegistreMetiersEtablissement','caractereEmployeurEtablissement','enseigne1Etablissement','denominationUsuelleEtablissement'])
d=d[d.activitePrincipaleEtablissement=='96.02B'].copy()
d['cr']=pd.to_datetime(d.dateCreationEtablissement,errors='coerce'); d['cl']=pd.to_datetime(d.dateDebut,errors='coerce').where(d.etatAdministratifEtablissement=='F')
par=c.set_index('com').parent.astype(str); d['city']=d.codeCommuneEtablissement.map(par)
ul=pd.concat([pd.read_parquet(f,columns=['siren','categorieJuridiqueUniteLegale']) for f in sorted(glob.glob(f'{R}/data/raw/sirene/unites_legales/*.parquet'))]).drop_duplicates('siren').set_index('siren').categorieJuridiqueUniteLegale
d['sole']=(d.siret.str[:9].map(ul)==1000)
rm=d.activitePrincipaleRegistreMetiersEtablissement.fillna(''); d['home']=rm=='9602BB'; d['shop']=rm=='9602BA'
nm=(d.enseigne1Etablissement.fillna('')+' '+d.denominationUsuelleEtablissement.fillna('')).str.lower(); d['nails']=nm.str.contains('ongle|nail|manucure')
d['s3']=d.cl.isna()|(d.cl>=d.cr+pd.DateOffset(years=3)); d['y']=d.cr.dt.year
act=d[d.etatAdministratifEtablissement=='A']
o1921=d[d.y.between(2019,2021)]; o1618=d[d.y.between(2016,2018)]; o2325=d[d.y.between(2023,2025)]
Q=pd.DataFrame({'surv_1618':o1618.groupby('city').s3.mean(),'n_1618':o1618.groupby('city').size(),'surv_1921':o1921.groupby('city').s3.mean(),'n_1921':o1921.groupby('city').size(),
 'home_share_1921':o1921[o1921.home|o1921.shop].groupby('city').home.mean(),'sole_share_2325':o2325.groupby('city').sole.mean(),
 'employer_share_active':act.groupby('city').caractereEmployeurEtablissement.apply(lambda s:(s=='O').mean()),'nails_share_active':act.groupby('city').nails.mean(),
 'company_active':act.groupby('city').apply(lambda s:(~s.sole).sum())})
rk=pd.read_json(f'{R}/data/derived/beauty/rank_cities.json',dtype={'index':str,'city':str}); rk=rk.set_index(rk.columns[0]); rk.index=rk.index.astype(str)
Q=Q.reindex(rk.index); big=Q
print('99 cities: survival persistence 2016-18 -> 2019-21 spearman',round(spearmanr(Q.surv_1618,Q.surv_1921,nan_policy='omit').correlation,3))
T=Q.join(rk[['forecast_growth_pct','wmed','per10k']])
for k in ['home_share_1921','sole_share_2325','employer_share_active','surv_1921','wmed','per10k']:
    print('forecast vs',k,round(spearmanr(T.forecast_growth_pct,T[k],nan_policy='omit').correlation,3))
# national persistence over towns of 20k+ (larger set)
Tw=pd.DataFrame({'a':d[d.y.between(2016,2018)].groupby('codeCommuneEtablissement').s3.mean(),'na':d[d.y.between(2016,2018)].groupby('codeCommuneEtablissement').size(),
                 'b':d[d.y.between(2019,2021)].groupby('codeCommuneEtablissement').s3.mean(),'nb':d[d.y.between(2019,2021)].groupby('codeCommuneEtablissement').size()})
Tw=Tw[(Tw.na>=40)&(Tw.nb>=40)]; print('towns with 40+ openings in both cohorts',len(Tw),'persistence spearman',round(spearmanr(Tw.a,Tw.b).correlation,3))
Q.round(3).reset_index().to_json(f'{R}/data/derived/beauty/city_quality.json',orient='records')
