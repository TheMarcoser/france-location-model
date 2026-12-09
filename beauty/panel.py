"""Point-in-time panel by commune/arrondissement from the SIRENE stock (1 May 2026).
Stocks of beauty (96.02B), hair (96.02A), retail (47.*) and cafés-restaurants (56.*) on several dates,
plus beauty opening cohorts and their 3-year outcome. Closure date = dateDebut when etat == 'F'.
Year-end closures (31 Dec spikes in 2023-2024) are mostly automatic deregistrations of inactive
micro-businesses: kept as closures (the business had stopped), flagged in 'close_dec31'."""
import pandas as pd, numpy as np, glob, os, sys
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); E=f'{R}/data/raw/sirene/etablissements'
sys.path.insert(0, f'{R}/tools')
from competing_risks import classify_competing_risks
C=['codeCommuneEtablissement','dateCreationEtablissement','etatAdministratifEtablissement','dateDebut','activitePrincipaleEtablissement','caractereEmployeurEtablissement','siret']
C_CR=C+['numeroVoieEtablissement','libelleVoieEtablissement','coordonneeLambertAbscisseEtablissement','coordonneeLambertOrdonneeEtablissement']
def load(pattern,keep,cols=C):
    out=[]
    for f in sorted(glob.glob(f'{E}/{pattern}')):
        d=pd.read_parquet(f,columns=cols); d=d[keep(d.activitePrincipaleEtablissement.fillna(''))]
        out.append(d)
    d=pd.concat(out,ignore_index=True); d['cr']=pd.to_datetime(d.dateCreationEtablissement,errors='coerce')
    d['cl']=pd.to_datetime(d.dateDebut,errors='coerce').where(d.etatAdministratifEtablissement=='F')
    d['com']=d.codeCommuneEtablissement.fillna(''); return d[d.cr.notna()&~d.com.str.startswith(('97','98'))&(d.com!='')]
DATES=['2016-01-01','2019-01-01','2021-01-01','2022-01-01','2023-01-01','2025-01-01','2026-05-01']
def stocks(d,tag):
    o={}
    for D in DATES:
        t=pd.Timestamp(D); a=d[(d.cr<t)&(d.cl.isna()|(d.cl>=t))]; o[f'{tag}_{D[:4]}']=a.groupby('com').size()
    return pd.DataFrame(o)
n96=load('naf_96*.parquet',lambda a:a.isin(['96.02A','96.02B']),cols=C_CR)
b=n96[n96.activitePrincipaleEtablissement=='96.02B'].copy(); h=n96[n96.activitePrincipaleEtablissement=='96.02A']
P=[stocks(b,'b'),stocks(h,'h'),stocks(load('naf_47*.parquet',lambda a:a.str.startswith('47.')),'ret'),stocks(load('naf_56*.parquet',lambda a:a.str.startswith('56.')),'food')]
# Competing-risks classification (moves & same-address handovers separated from real closures)
b_cr=classify_competing_risks(b)
b_cr['com']=b_cr.codeCommuneEtablissement.fillna('')
b_cr['y']=b_cr.cre.dt.year
b_cr['s3']=(b_cr.clo.isna()|(b_cr.clo>=b_cr.cre+pd.DateOffset(years=3))).astype(int)
b_cr['s3_econ']=b_cr['surv_3y_econ'].fillna(b_cr['s3']).astype(int)
b_cr['dec31']=((b_cr.clo.dt.month==12)&(b_cr.clo.dt.day==31)).astype(int)
for y0,y1 in [(2013,2015),(2016,2018),(2019,2021),(2022,2022)]:
    k=b_cr[(b_cr.y>=y0)&(b_cr.y<=y1)]; g=k.groupby('com')
    P.append(pd.DataFrame({f'bo_{y0}_{y1}':g.size(),f'bs3_{y0}_{y1}':g.s3.sum(),f'bs3_econ_{y0}_{y1}':g.s3_econ.sum()}))
k=b_cr[(b_cr.y>=2023)&(b_cr.y<=2025)]; P.append(pd.DataFrame({'bo_2023_2025':k.groupby('com').size()}))
cl=b_cr[b_cr.clo.notna()]; P.append(pd.DataFrame({
    'bc_2021_2025':cl[(cl.clo>='2021-01-01')&(cl.clo<'2026-01-01')].groupby('com').size(),
    'bc_clean_2021_2025':cl[(cl.clo>='2021-01-01')&(cl.clo<'2026-01-01')&(cl.exit_type==1)].groupby('com').size(),
    'bc_dec31_2021_2025':cl[(cl.clo>='2021-01-01')&(cl.clo<'2026-01-01')&(cl.dec31==1)].groupby('com').size()}))
P=pd.concat(P,axis=1).fillna(0).astype(int); P.index.name='com'
os.makedirs(f'{R}/data/derived/beauty',exist_ok=True); P.to_parquet(f'{R}/data/derived/beauty/panel.parquet')
print(P.shape); print(P.sum().to_string())
