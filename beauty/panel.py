"""Point-in-time panel by commune/arrondissement from the SIRENE stock (1 May 2026).
Stocks of beauty (96.02B), hair (96.02A), retail (47.*) and cafés-restaurants (56.*) on several dates,
plus beauty opening cohorts and their 3-year outcome. Closure date = dateDebut when etat == 'F'.
Year-end closures (31 Dec spikes in 2023-2024) are mostly automatic deregistrations of inactive
micro-businesses: kept as closures (the business had stopped), flagged in 'close_dec31'."""
import pandas as pd, numpy as np, glob, os
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); E=f'{R}/data/raw/sirene/etablissements'
C=['codeCommuneEtablissement','dateCreationEtablissement','etatAdministratifEtablissement','dateDebut','activitePrincipaleEtablissement','caractereEmployeurEtablissement','siret']
def load(pattern,keep):
    out=[]
    for f in sorted(glob.glob(f'{E}/{pattern}')):
        d=pd.read_parquet(f,columns=C); d=d[keep(d.activitePrincipaleEtablissement.fillna(''))]
        out.append(d)
    d=pd.concat(out); d['cr']=pd.to_datetime(d.dateCreationEtablissement,errors='coerce')
    d['cl']=pd.to_datetime(d.dateDebut,errors='coerce').where(d.etatAdministratifEtablissement=='F')
    d['com']=d.codeCommuneEtablissement.fillna(''); return d[d.cr.notna()&~d.com.str.startswith(('97','98'))&(d.com!='')]
DATES=['2016-01-01','2019-01-01','2021-01-01','2022-01-01','2023-01-01','2025-01-01','2026-05-01']
def stocks(d,tag):
    o={}
    for D in DATES:
        t=pd.Timestamp(D); a=d[(d.cr<t)&(d.cl.isna()|(d.cl>=t))]; o[f'{tag}_{D[:4]}']=a.groupby('com').size()
    return pd.DataFrame(o)
n96=load('naf_96*.parquet',lambda a:a.isin(['96.02A','96.02B']))
b=n96[n96.activitePrincipaleEtablissement=='96.02B']; h=n96[n96.activitePrincipaleEtablissement=='96.02A']
P=[stocks(b,'b'),stocks(h,'h'),stocks(load('naf_47*.parquet',lambda a:a.str.startswith('47.')),'ret'),stocks(load('naf_56*.parquet',lambda a:a.str.startswith('56.')),'food')]
# beauty cohorts: openings by year and 3-year survival (outcome known if cr+3y <= 2025-11-01)
b=b.assign(y=b.cr.dt.year, s3=lambda x:(x.cl.isna()|(x.cl>=x.cr+pd.DateOffset(years=3))).astype(int),
           dec31=lambda x:((x.cl.dt.month==12)&(x.cl.dt.day==31)).astype(int))
for y0,y1 in [(2013,2015),(2016,2018),(2019,2021),(2022,2022)]:
    k=b[(b.y>=y0)&(b.y<=y1)]; g=k.groupby('com')
    P.append(pd.DataFrame({f'bo_{y0}_{y1}':g.size(),f'bs3_{y0}_{y1}':g.s3.sum()}))
k=b[(b.y>=2023)&(b.y<=2025)]; P.append(pd.DataFrame({'bo_2023_2025':k.groupby('com').size()}))
cl=b[b.cl.notna()]; P.append(pd.DataFrame({'bc_2021_2025':cl[(cl.cl>='2021-01-01')&(cl.cl<'2026-01-01')].groupby('com').size(),
    'bc_dec31_2021_2025':cl[(cl.cl>='2021-01-01')&(cl.cl<'2026-01-01')&(cl.dec31==1)].groupby('com').size()}))
P=pd.concat(P,axis=1).fillna(0).astype(int); P.index.name='com'
os.makedirs(f'{R}/data/derived/beauty',exist_ok=True); P.to_parquet(f'{R}/data/derived/beauty/panel.parquet')
print(P.shape); print(P.sum().to_string())
