import pandas as pd, numpy as np
from pyproj import Transformer
H='/home/claude/hf/'
def isarr(s): return s.str.startswith('751')|s.str.startswith('6938')|(s.str.startswith('132')&(s!='13200'))
PLM={'75056':'751','69123':'6938','13055':'132'}
c=pd.read_parquet(H+'communes2025.parquet').astype(object); c=c[~c.dep_code.astype(str).str.startswith('97')].copy(); c['com']=c.code_insee
# arrondissement rows cloned from parent
ap=pd.read_csv('/home/claude/barbershops/demographie/arrondissements_municipaux_population_2025.csv',dtype=str); print(ap.columns.tolist())
codecol=[k for k in ap.columns if 'code' in k.lower()][0]; popcol=[k for k in ap.columns if 'pop' in k.lower()][0]
rows=[]
for city,pre in PLM.items():
    par=c[c.com==city].iloc[0]
    for _,r in ap[ap[codecol].str.startswith(pre)&isarr(ap[codecol])].iterrows():
        n=par.copy().astype(object); n['com']=r[codecol]; n['population']=float(r[popcol]); n['latitude_centre']=np.nan; n['longitude_centre']=np.nan; n['parent']=city; rows.append(n)
c=pd.concat([c[~c.com.isin(PLM)],pd.DataFrame(rows)],ignore_index=True); c['parent']=c.parent.fillna(c.com)
p=pd.read_csv('/home/claude/barbershops/demographie/communes_population_2025.csv',dtype={'code_commune':str}).set_index('code_commune').population
c['pop']=pd.to_numeric(c.com.map(p).fillna(c.population),errors='coerce'); c=c[c['pop']>0]
for k in ['latitude_centre','longitude_centre','grille_densite','densite','superficie_km2']: c[k]=pd.to_numeric(c[k],errors='coerce')
for k in ['com','dep_code','parent','reg_code']: c[k]=c[k].astype(str)
b=pd.read_csv('/home/claude/barbershops/bpe_equipements/coiffure_communes_2025_full.csv',dtype={'code_insee':str}).set_index('code_insee')
c['bpe']=c.com.map(b.nombre_2025).fillna(0)
s=pd.read_csv('sirene_counts.csv',dtype={'com':str}).set_index('com')
for k in s.columns: c[k]=c.com.map(s[k]).fillna(0)
cl=pd.read_parquet('/home/claude/sirene_raw/coiffure_classified.parquet'); cl=cl[cl.closed==0]; cc=cl.codeCommuneEtablissement
c['shops']=c.com.map(cl[cl.place=='salon'].codeCommuneEtablissement.value_counts()).fillna(0)
c['home']=c.com.map(cl[cl.place=='home'].codeCommuneEtablissement.value_counts()).fillna(0)
c['men']=c.com.map(cl[(cl.place=='salon')&(cl.clientele=='men')].codeCommuneEtablissement.value_counts()).fillna(0)
u=pd.read_parquet(H+'urssaf_com_ape.parquet',columns=['Code commune','Effectifs salariés 2025']); u['e']=pd.to_numeric(u['Effectifs salariés 2025'],errors='coerce')
c['jobs']=c.com.map(u.groupby('Code commune').e.sum()).fillna(0)
l=pd.read_parquet(H+'loyers_appt.parquet'); l['rent']=pd.to_numeric(l.loypredm2.str.replace(',','.'),errors='coerce'); c['rent']=c.com.map(l.set_index('INSEE_C').rent)
r=pd.read_parquet(H+'refgeo.parquet',columns=['COM_CODE','AAV_CODE','DEGRE_DE_DENSITE_CODE']).drop_duplicates('COM_CODE').set_index('COM_CODE')
c['AAV_CODE']=c.parent.map(r.AAV_CODE)
t=Transformer.from_crs(4326,2154,always_xy=True); x,y=t.transform(c.longitude_centre.values.astype(float),c.latitude_centre.values.astype(float)); x=np.array(x,float); y=np.array(y,float)
xy=pd.read_csv('sirene_xy.csv',dtype={'com':str}); xy=xy.set_index(xy.columns[0])
c['x']=np.where(np.isfinite(x),x,c.com.map(xy.x))/1000; c['y']=np.where(np.isfinite(y),y,c.com.map(xy.y))/1000
print(len(c),'no xy',c.x.isna().sum(), c[c.x.isna()][['com','pop']].values.tolist()); print('bpe total',c.bpe.sum(),'shops',c.shops.sum())
c=c[c.x.notna()]; c['population']=pd.to_numeric(c.population,errors='coerce'); c.to_pickle('base.pkl')
