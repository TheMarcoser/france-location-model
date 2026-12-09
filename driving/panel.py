"""Point-in-time panel of driving schools (NAF 85.53Z) by commune/arrondissement from the SIRENE stock (1 May 2026).
Closure date = dateDebut when etat == 'F'. Legal form from the unités légales file:
 sole traders (catégorie juridique 1000, mostly self-employed instructors since the 2015-16 reform) vs companies.
Outputs data/derived/driving/panel.parquet (by commune) and flows.json / sirene_units.parquet (business level)."""
import pandas as pd, numpy as np, glob, os, json, sys
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); S=f'{R}/data/raw/sirene'
sys.path.insert(0, f'{R}/tools')
from competing_risks import classify_competing_risks
C=['siret','codeCommuneEtablissement','dateCreationEtablissement','etatAdministratifEtablissement','dateDebut','activitePrincipaleEtablissement',
   'caractereEmployeurEtablissement','trancheEffectifsEtablissement','coordonneeLambertAbscisseEtablissement','coordonneeLambertOrdonneeEtablissement',
   'codePostalEtablissement','numeroVoieEtablissement','libelleVoieEtablissement']
d=pd.read_parquet(f'{S}/etablissements/naf_85.parquet',columns=C); d=d[d.activitePrincipaleEtablissement=='85.53Z'].copy()
d['siren']=d.siret.str[:9]
sirens=set(d.siren.unique())
u=pd.concat([x[x.siren.isin(sirens)] for x in (pd.read_parquet(f,columns=['siren','categorieJuridiqueUniteLegale']) for f in sorted(glob.glob(f'{S}/unites_legales/*.parquet')))])
u=u.drop_duplicates('siren').set_index('siren').categorieJuridiqueUniteLegale
d['cj']=d.siren.map(u).fillna('').astype(str); d['sole']=(d.cj=='1000').astype(int)
d['cr']=pd.to_datetime(d.dateCreationEtablissement,errors='coerce')
d['cl']=pd.to_datetime(d.dateDebut,errors='coerce').where(d.etatAdministratifEtablissement=='F')
d['com']=d.codeCommuneEtablissement.fillna('').replace({'93059':'93066'})  # Pierrefitte merged into Saint-Denis on 1 Jan 2025
d=d[d.cr.notna()&~d.com.str.startswith(('97','98'))&(d.com!='')].copy()
# Competing-risks decomposition across full mainland 85.53Z universe (moves & same-address handovers)
d_cr=classify_competing_risks(d)
d=d.reset_index(drop=True)
for col in ['is_move','is_handover','is_reprise','exit_type','elig_3y','elig_5y','surv_3y_strict','surv_3y_econ','surv_5y_strict','surv_5y_econ']:
    d[col]=d_cr[col].values
d['y']=d.cr.dt.year
d['s3']=(d.cl.isna()|(d.cl>=d.cr+pd.DateOffset(years=3))).astype(int)
d['s3_econ']=d['surv_3y_econ'].fillna(d['s3']).astype(int)
d['dec31']=((d.cl.dt.month==12)&(d.cl.dt.day==31)).astype(int)
d['emp']=(d.caractereEmployeurEtablissement=='O').astype(int)
DATES=['2016-01-01','2019-01-01','2021-01-01','2022-01-01','2023-01-01','2025-01-01','2026-05-01']
P=[]
for tag,sub in [('a',d),('c',d[d.sole==0]),('s',d[d.sole==1])]:
    o={}
    for D in DATES:
        t=pd.Timestamp(D); o[f'{tag}_{D[:4]}']=sub[(sub.cr<t)&(sub.cl.isna()|(sub.cl>=t))].groupby('com').size()
    P.append(pd.DataFrame(o))
for y0,y1 in [(2013,2015),(2016,2018),(2019,2021),(2022,2022)]:
    k=d[(d.y>=y0)&(d.y<=y1)]; g=k.groupby('com'); P.append(pd.DataFrame({f'ao_{y0}_{y1}':g.size(),f'as3_{y0}_{y1}':g.s3.sum(),f'as3_econ_{y0}_{y1}':g.s3_econ.sum()}))
k=d[(d.y>=2023)&(d.y<=2025)]; P.append(pd.DataFrame({'ao_2023_2025':k.groupby('com').size()}))
P.append(pd.DataFrame({'a_emp_2026':d[d.cl.isna()&(d.emp==1)].groupby('com').size()}))
P=pd.concat(P,axis=1).fillna(0).astype(int); P.index.name='com'
os.makedirs(f'{R}/data/derived/driving',exist_ok=True); P.to_parquet(f'{R}/data/derived/driving/panel.parquet')
# national flows by year and legal form
fl=[]
for y in range(2008,2026):
    fl.append({'y':y,'o_c':int(((d.y==y)&(d.sole==0)).sum()),'o_s':int(((d.y==y)&(d.sole==1)).sum()),
               'c_c':int(((d.cl.dt.year==y)&(d.sole==0)).sum()),'c_s':int(((d.cl.dt.year==y)&(d.sole==1)).sum()),
               'c_c_clean':int(((d.cl.dt.year==y)&(d.sole==0)&(d.exit_type==1)).sum()),
               'c_s_clean':int(((d.cl.dt.year==y)&(d.sole==1)&(d.exit_type==1)).sum()),
               'c_dec31':int(((d.cl.dt.year==y)&(d.dec31==1)).sum())})
json.dump(fl,open(f'{R}/data/derived/driving/flows.json','w'))
# business-level file for survival (no names kept)
d[['siret','com','cr','cl','sole','emp','s3','s3_econ','is_move','is_handover','is_reprise','exit_type','elig_3y','elig_5y','surv_3y_strict','surv_3y_econ','surv_5y_strict','surv_5y_econ','dec31','y','trancheEffectifsEtablissement','coordonneeLambertAbscisseEtablissement','coordonneeLambertOrdonneeEtablissement','codePostalEtablissement']].to_parquet(f'{R}/data/derived/driving/sirene_units.parquet')
print(P.shape); print(P.sum().to_string()); print(pd.DataFrame(fl).to_string(index=False))
print('active by form',d[d.cl.isna()].sole.value_counts().to_dict(),'cj top',d[d.cl.isna()].cj.value_counts().head(6).to_dict())
