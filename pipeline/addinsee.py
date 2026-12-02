import pandas as pd, numpy as np
c=pd.read_pickle('feats.pkl')
s=pd.read_parquet('/home/claude/hf/insee/struct2023.parquet'); s.columns=range(s.shape[1])
s=s.rename(columns={0:'com',2:'P'}); 
for k in range(2,102): s[k if k!=2 else 'P']=pd.to_numeric(s[k if k!=2 else 'P'],errors='coerce')
f=pd.DataFrame({'com':s.com,'P23':s.P,
 'sh014':s[3]/s.P,'sh1524':s[4]/s.P,'sh2539':s[5]/s.P,'sh4054':s[6]/s.P,'sh5564':s[7]/s.P,'sh65':(s[8]+s[9])/s.P,'sh80':s[9]/s.P,
 'male2064':s[19]/s.P,'movers':(s[35]+s[36]+s[37]+s[38]+s[39])/s[32],
 'cadres':s[51]/s[48],'ouvriers':s[54]/s[48],'employes':s[53]/s[48],'retired':s[55]/s[48],'inactive_oth':s[56]/s[48]})
c=c.merge(f,on='com',how='left')
F=pd.read_csv('/home/claude/hf/insee/filo/DS_FILOSOFI_CC_2023_data.csv',sep=';',dtype=str)
F['v']=pd.to_numeric(F.OBS_VALUE,errors='coerce')
def get(obj,meas): x=F[(F.GEO_OBJECT.isin(['COM','ARM']) if obj=='COM' else F.GEO_OBJECT==obj)&(F.FILOSOFI_MEASURE==meas)]; return x.set_index('GEO').v
c['med']=c.com.map(get('COM','MED_SL')); c['pov']=c.com.map(get('COM','PR_MD60')); c['inc_missing']=c.med.isna().astype(int)
c['med']=c.med.fillna(c.AAV_CODE.map(get('AAV2020','MED_SL'))); c['pov']=c.pov.fillna(c.AAV_CODE.map(get('AAV2020','PR_MD60')))
d=pd.read_csv('/home/claude/barbershops/demographie/revenus_pauvrete_dep_2023.csv',dtype={'DEP':str}).set_index('DEP')
c['med']=c.med.fillna(c.dep_code.map(d.mediane_niveau_vie_2023_eur)); c['pov']=c.pov.fillna(c.dep_code.map(d.taux_pauvrete_2023_pct))
print(c[['P23','sh65','movers','cadres','med','pov']].describe().T); print('missing med after AAV',c.med.isna().sum(),'own income share',1-c.inc_missing.mean())
c.to_pickle('feats2.pkl')
