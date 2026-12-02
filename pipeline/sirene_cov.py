import pyarrow.parquet as pq, pandas as pd, numpy as np, collections
f=pq.ParquetFile('/home/claude/sirene_raw/etab.parquet')
cols=['etatAdministratifEtablissement','codeCommuneEtablissement','activitePrincipaleEtablissement','coordonneeLambertAbscisseEtablissement','coordonneeLambertOrdonneeEtablissement','caractereEmployeurEtablissement']
groups={'retail':lambda a:a.str.startswith('47.'),'super':lambda a:a.isin(['47.11D','47.11F','47.11E']),
 'pharma':lambda a:a.eq('47.73Z'),'bakery':lambda a:a.isin(['10.71C','10.71D']),'resto':lambda a:a.str.startswith('56.'),
 'hotel':lambda a:a.isin(['55.10Z']),'tourlodg':lambda a:a.isin(['55.20Z','55.30Z']),'doctor':lambda a:a.eq('86.21Z'),
 'beauty':lambda a:a.eq('96.02B'),'ehpad':lambda a:a.isin(['87.10A','87.30A']),'school':lambda a:a.isin(['85.20Z','85.31Z','85.32Z']),
 'clothes':lambda a:a.isin(['47.71Z','47.72A']),'barbers':lambda a:a.eq('96.02A')}
acc=collections.defaultdict(lambda:collections.Counter())
pts=[];xy=[]
for b in f.iter_batches(batch_size=2_000_000,columns=cols):
    d=b.to_pandas(); d=d[d.etatAdministratifEtablissement=='A']
    c=d.codeCommuneEtablissement.fillna('')
    d=d.assign(com=c); a=d.activitePrincipaleEtablissement.fillna('')
    acc['all'].update(d.com.value_counts().to_dict())
    acc['employer'].update(d[d.caractereEmployeurEtablissement=='O'].com.value_counts().to_dict())
    for k,fn in groups.items(): acc[k].update(d[fn(a)].com.value_counts().to_dict())
    p=d[a.eq('96.02A')][['com','coordonneeLambertAbscisseEtablissement','coordonneeLambertOrdonneeEtablissement']]
    pts.append(p)
    xx=pd.to_numeric(d.coordonneeLambertAbscisseEtablissement,errors='coerce'); yy=pd.to_numeric(d.coordonneeLambertOrdonneeEtablissement,errors='coerce')
    ok=xx.notna()&yy.notna()&(xx>0)
    g=pd.DataFrame({'com':d.com[ok],'x':xx[ok],'y':yy[ok]}).groupby('com').agg(['median','count'])
    xy.append(g)
out=pd.DataFrame({k:pd.Series(v) for k,v in acc.items()}).fillna(0); out.index.name='com'
out.to_csv('/home/claude/model/sirene_counts.csv')
pd.concat(pts).to_parquet('/home/claude/model/barber_points.parquet')
g=pd.concat(xy); g.columns=['x','nx','y','ny']; g=g.groupby(level=0).apply(lambda z: pd.Series({'x':(z.x*z.nx).sum()/z.nx.sum(),'y':(z.y*z.ny).sum()/z.ny.sum()}))
g.to_csv('/home/claude/model/sirene_xy.csv'); print(out.sum())
