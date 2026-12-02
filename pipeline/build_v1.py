import pandas as pd, numpy as np
from scipy.spatial import cKDTree
from pyproj import Transformer
H='/home/claude/hf/'
c=pd.read_parquet(H+'communes2025.parquet')
c=c[~c.dep_code.str.startswith('97')].copy()
c['com']=c.code_insee
b=pd.read_csv('/home/claude/barbershops/bpe_equipements/coiffure_communes_2025_full.csv',dtype={'code_insee':str})
arr=b.code_insee.str.startswith('751')|b.code_insee.str.startswith('6938')|(b.code_insee.str.startswith('132')&(b.code_insee!='13200'))
b=b[~arr]; c=c.merge(b[['code_insee','nombre_2025','population_municipale_2023']].rename(columns={'code_insee':'com','nombre_2025':'bpe','population_municipale_2023':'pop23'}),on='com',how='left')
c['bpe']=c.bpe.fillna(0)
p=pd.read_csv('/home/claude/barbershops/demographie/communes_population_2025.csv',dtype={'code_commune':str})[['code_commune','population']].rename(columns={'code_commune':'com','population':'pop'})
c=c.drop(columns=['population']).merge(p,on='com',how='left'); c=c[c['pop']>0]
s=pd.read_csv('sirene_counts.csv',dtype={'com':str}).set_index('com')
c=c.join(s,on='com'); 
for k in s.columns: c[k]=c[k].fillna(0)
# salons with shop from classified file
cl=pd.read_parquet('/home/claude/sirene_raw/coiffure_classified.parquet')
cl=cl[cl.closed==0] if 'closed' in cl else cl
cc=cl.codeCommuneEtablissement.fillna('')
cc=cc.where(~cc.str.startswith('751'),'75056'); cc=cc.where(~cc.str.startswith('6938'),'69123'); cc=cc.where(~(cc.str.startswith('132')&(cc!='13200')),'13055')
cl=cl.assign(com=cc)
print(cl.place.value_counts().to_dict(), cl.clientele.value_counts().to_dict())
c['shops']=c.com.map(cl[cl.place=='salon'].com.value_counts()).fillna(0)
c['men']=c.com.map(cl[(cl.place=='salon')&(cl.clientele=='men')].com.value_counts()).fillna(0)
# jobs URSSAF 2025
u=pd.read_parquet(H+'urssaf_com_ape.parquet',columns=['Code commune','Effectifs salariés 2025'])
u['e']=pd.to_numeric(u['Effectifs salariés 2025'],errors='coerce')
cu=u['Code commune'].fillna('')
cu=cu.where(~cu.str.startswith('751'),'75056'); cu=cu.where(~cu.str.startswith('6938'),'69123'); cu=cu.where(~(cu.str.startswith('132')&(cu!='13200')),'13055')
c['jobs']=c.com.map(u.groupby(cu).e.sum()).fillna(0)
# rents
l=pd.read_parquet(H+'loyers_appt.parquet'); l['rent']=pd.to_numeric(l.loypredm2.str.replace(',','.'),errors='coerce')
c['rent']=c.com.map(l.set_index('INSEE_C').rent)
# refgeo: AAV, density degree
r=pd.read_parquet(H+'refgeo.parquet',columns=['COM_CODE','AAV_CODE','AAV_NOM','DEGRE_DE_DENSITE_CODE','UU_CODE']).drop_duplicates('COM_CODE')
c=c.merge(r.rename(columns={'COM_CODE':'com'}),on='com',how='left')
# coordinates -> Lambert93 km
t=Transformer.from_crs(4326,2154,always_xy=True)
x,y=t.transform(c.longitude_centre.values,c.latitude_centre.values); c['x']=x/1000; c['y']=y/1000
# departement covariates
age=pd.read_csv('/home/claude/barbershops/demographie2/age_dep.csv',dtype=str); print(age.columns.tolist())
inc=pd.read_csv('/home/claude/barbershops/demographie/revenus_pauvrete_dep_2023.csv',dtype=str); print(inc.columns.tolist())
c.to_parquet('base.parquet'); print(c.shape, c[['bpe','shops','men','pop','jobs','rent','x']].describe().T)
