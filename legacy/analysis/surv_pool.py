import pandas as pd,numpy as np
m=pd.read_parquet('/home/claude/sirene_raw/coiffure_9602A_full.parquet',columns=['codeCommuneEtablissement','dateCreationEtablissement','etatAdministratifEtablissement','dateDebut','enseigne1Etablissement','denominationUsuelleEtablissement','denominationUniteLegale'])
m['cre']=pd.to_datetime(m.dateCreationEtablissement,errors='coerce');m['closed']=m.etatAdministratifEtablissement=='F'
cc=m.codeCommuneEtablissement.fillna('')
m['city']=np.where(cc.str.startswith('751'),'75056',np.where(cc.str.startswith('6938'),'69123',np.where(cc.str.match(r'^132(0[1-9]|1[0-6])$'),'13055',cc)))
c5=m[(m.cre>='2019-05-01')&(m.cre<'2021-05-01')];c3=m[(m.cre>='2021-05-01')&(m.cre<'2023-05-01')]
print('national pooled surv5(2019-21)',round((~c5.closed).mean(),3),len(c5),' surv3(2021-23)',round((~c3.closed).mean(),3),len(c3))
cities=pd.read_csv('/home/claude/barbershops/demographie2/cities_99.csv',dtype=str)
out=[]
for c in cities.code_commune:
    a=c5[c5.city==c];b=c3[c3.city==c];out.append(dict(code=c,n5p=len(a),s5p=(~a.closed).mean() if len(a) else np.nan,n3p=len(b),s3p=(~b.closed).mean() if len(b) else np.nan))
o=pd.DataFrame(out);print(o.describe().T[['mean','min','max']]);print(o[o.code.isin(['95127','94028','92023','92002','35238'])])
o.to_csv('/home/claude/barbershops/sirene/survival_pooled_cities.csv',index=False)
