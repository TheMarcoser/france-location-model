import pandas as pd,numpy as np,json
m=pd.read_parquet('/home/claude/sirene_raw/coiffure_classified.parquet')
cc=m.codeCommuneEtablissement.fillna('')
m['city']=np.where(cc.str.startswith('751'),'75056',np.where(cc.str.startswith('6938'),'69123',np.where(cc.str.match(r'^132(0[1-9]|1[0-6])$'),'13055',cc)))
S=pd.Timestamp('2026-05-01');Y5=pd.Timestamp('2021-05-01');Y1=pd.Timestamp('2025-05-01')
sh=m[m.place=='salon']
def F(g):
    a21=((g.cre<Y5)&(~g.closed|(g.clo>=Y5))).sum();a25=((g.cre<Y1)&(~g.closed|(g.clo>=Y1))).sum()
    co=g[(g.cre>='2019-05-01')&(g.cre<Y5)]
    return dict(shops=int((~g.closed).sum()),shops21=int(a21),shops25=int(a25),sopen5=int(((g.cre>=Y5)&(g.cre<S)).sum()),sclose5=int((g.closed&(g.clo>=Y5)&(g.clo<S)).sum()),sopen1=int(((g.cre>=Y1)&(g.cre<S)).sum()),sclose1=int((g.closed&(g.clo>=Y1)&(g.clo<S)).sum()),scoh=len(co),ssurv=float((~co.closed).mean()) if len(co) else None,
                men_shops=int(((g.clientele=='men')&~g.closed).sum()),men_open5=int(((g.clientele=='men')&(g.cre>=Y5)&(g.cre<S)).sum()),men_close5=int(((g.clientele=='men')&g.closed&(g.clo>=Y5)&(g.clo<S)).sum()))
cities=pd.read_csv('/home/claude/barbershops/demographie2/cities_99.csv',dtype=str)
rows=[dict(code=c,**F(sh[sh.city==c])) for c in cities.code_commune]
o=pd.DataFrame(rows);o.to_csv('/home/claude/barbershops/sirene/shops_cities_99.csv',index=False)
nat=F(sh);print('NATIONAL SHOPS',nat)
print(o.describe().T[['mean','min','max']])
# also all-place men (incl home) per city
