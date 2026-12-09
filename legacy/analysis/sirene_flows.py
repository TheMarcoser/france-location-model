import pandas as pd,numpy as np,re,json
m=pd.read_parquet('/home/claude/sirene_raw/coiffure_9602A_full.parquet')
m['cre']=pd.to_datetime(m['dateCreationEtablissement'],errors='coerce')
m['closed']=m['etatAdministratifEtablissement']=='F'
m['clo']=pd.to_datetime(m['dateDebut'],errors='coerce').where(m['closed'])
biz=m[['enseigne1Etablissement','enseigne2Etablissement','enseigne3Etablissement','denominationUsuelleEtablissement','denominationUniteLegale','denominationUsuelle1UniteLegale']].fillna('').agg(' '.join,axis=1).str.upper()
m['named']=biz.str.strip()!=''
m['barber']=biz.str.contains(r'BARBER|BARBIER|BARBIERE|BARBERIA|BARBERO|\bBARBE\b|BARBERSHOP',regex=True)
cc=m['codeCommuneEtablissement'].fillna('')
m['city']=np.where(cc.str.startswith('751'),'75056',np.where(cc.str.startswith('6938'),'69123',np.where(cc.str.match(r'^132(0[1-9]|1[0-6])$'),'13055',cc)))
S=pd.Timestamp('2026-05-01');Y5=pd.Timestamp('2021-05-01');Y1=pd.Timestamp('2025-05-01')
def flows(g):
    stock5=((g.cre<Y5)&(~g.closed|(g.clo>=Y5))).sum();stock1=((g.cre<Y1)&(~g.closed|(g.clo>=Y1))).sum();now=(~g.closed).sum()
    o5=((g.cre>=Y5)&(g.cre<S)).sum();f5=(g.closed&(g.clo>=Y5)&(g.clo<S)).sum();o1=((g.cre>=Y1)&(g.cre<S)).sum();f1=(g.closed&(g.clo>=Y1)&(g.clo<S)).sum()
    co=g[(g.cre>=pd.Timestamp('2020-05-01'))&(g.cre<Y5)];surv5=(~co.closed).mean() if len(co) else np.nan
    co3=g[(g.cre>=pd.Timestamp('2022-05-01'))&(g.cre<pd.Timestamp('2023-05-01'))];surv3=(~co3.closed).mean() if len(co3) else np.nan
    return pd.Series(dict(active_2021=stock5,active_2025=stock1,active_2026=now,open5=o5,close5=f5,open1=o1,close1=f1,cohort5=len(co),surv5=surv5,cohort3=len(co3),surv3=surv3))
nat={}
for lab,g in [('all',m),('named',m[m.named]),('barber',m[m.barber]),('employer',m[m.caractereEmployeurEtablissement=='O'])]:
    nat[lab]=flows(g).to_dict()
for k,v in nat.items():print(k,{a:(round(b,3) if isinstance(b,float) else int(b)) for a,b in v.items()})
# yearly series
yrs=range(2010,2026)
ser=[]
for y in yrs:
    a=pd.Timestamp(f'{y}-01-01');b=pd.Timestamp(f'{y+1}-01-01')
    ser.append(dict(y=y,open=int(((m.cre>=a)&(m.cre<b)).sum()),close=int((m.closed&(m.clo>=a)&(m.clo<b)).sum()),barber_open=int((m.barber&(m.cre>=a)&(m.cre<b)).sum()),barber_close=int((m.barber&m.closed&(m.clo>=a)&(m.clo<b)).sum())))
for s in ser:print(s)
# active barbers now
print('active barbers',int((m.barber&~m.closed).sum()),'of active',int((~m.closed).sum()))
# cities
cities=pd.read_csv('/home/claude/barbershops/demographie2/cities_99.csv',dtype=str)
rows=[]
for c in cities.code_commune:
    g=m[m.city==c];f=flows(g).to_dict();fb=flows(g[g.named]).to_dict()
    f.update(code=c,barbers_active=int((g.barber&~g.closed).sum()),barber_open5=int((g.barber&(g.cre>=Y5)&(g.cre<S)).sum()),surv5_named=fb['surv5'],cohort5_named=fb['cohort5'])
    rows.append(f)
cdf=pd.DataFrame(rows);cdf.to_csv('/home/claude/barbershops/sirene/flows_cities_99.csv',index=False)
# departements
m['dep']=np.where(cc.str.startswith('97'),cc.str[:3],cc.str[:2])
dep=m.groupby('dep').apply(flows).reset_index();dep.to_csv('/home/claude/barbershops/sirene/flows_departements.csv',index=False)
json.dump(dict(national=nat,yearly=ser),open('/home/claude/barbershops/sirene/flows_national.json','w'),default=float)
print(cdf.describe().T[['mean','min','max']])
