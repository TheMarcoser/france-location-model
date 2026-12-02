import pandas as pd, numpy as np
c=pd.read_pickle('feats2.pkl')
d=pd.read_parquet('/home/claude/hf/insee/log2023.parquet',filters=[('RP_MEASURE','==','DWELLINGS')])
d=d[d.GEO_OBJECT.isin(['COM','ARM'])&(d.TIME_PERIOD.astype(str)=='2023-01-01')]
for k in ['L_STAY','NRG_SRC','CARPARK','NOR','TSH','BUILD_END']: d=d[d[k].astype(str)=='_T']
def pick(**kw):
    x=d
    for k,v in kw.items(): x=x[x[k].astype(str)==v]
    return x.groupby(x.GEO.astype(str)).OBS_VALUE.sum()
tot=pick(OCS='_T',TDW='_T',CARS='_T'); sec=pick(OCS='DW_SEC_DW_OCC',TDW='_T',CARS='_T'); main=pick(OCS='DW_MAIN',TDW='_T',CARS='_T')
nocar=pick(OCS='DW_MAIN',TDW='_T',CARS='C0'); appt=pick(OCS='_T',TDW='2',CARS='_T')
print(len(tot),len(sec),len(nocar),len(appt))
c['sh_sec']=c.com.map(sec/tot); c['sh_nocar']=c.com.map(nocar/main); c['sh_appt']=c.com.map(appt/tot)
i=pd.read_csv('/home/claude/hf/insee/iris/base-ic-evol-struct-pop-2022.CSV',sep=';',usecols=['COM','P22_POP','P22_POP_ETR','P22_POP_IMM'],dtype={'COM':str})
g=i.groupby('COM').sum(); c['sh_foreign']=c.com.map(g.P22_POP_ETR/g.P22_POP); c['sh_imm']=c.com.map(g.P22_POP_IMM/g.P22_POP)
print(c[['sh_sec','sh_nocar','sh_appt','sh_foreign','sh_imm']].describe().T)
# area (10km pop-weighted) demographics
from scipy.spatial import cKDTree
P=c[['x','y']].values; T=cKDTree(P); nb=T.query_ball_point(P,r=10); w=c['P23'].fillna(c['pop']).values
for v in ['sh65','sh1524','med','sh_foreign','cadres','sh_sec']:
    a=c[v].fillna(c[v].median()).values; c[v+'_10']=[np.average(a[j],weights=w[j]) for j in map(np.array,nb)]
c.to_pickle('feats3.pkl'); print(c[['sh65_10','med_10']].describe().T)
