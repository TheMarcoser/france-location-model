"""Census 2023 (INSEE Melodi, files DS_RP_*_2023_CSV_FR) -> commune/arrondissement features for the beauty model.
Usage: python3 -I beauty/build_census_feats.py <dir with unzipped x_DS_* folders>
Raw files are not committed (each >100 MB unzipped); re-download from https://api.insee.fr/melodi/file/<DS>/<DS>_2023_CSV_FR"""
import pandas as pd, numpy as np, glob, sys, os
D=sys.argv[1]; R=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def load(ds,**flt):
    f=glob.glob(f'{D}/x_{ds}/*_data.csv')[0]; out=[]
    for ch in pd.read_csv(f,sep=';',dtype=str,chunksize=2_000_000):
        ch=ch[ch.GEO_OBJECT.isin(['COM','ARM'])&(ch.TIME_PERIOD=='2023')]
        for k,v in flt.items(): ch=ch[ch[k].isin(v if isinstance(v,list) else [v])]
        out.append(ch)
    d=pd.concat(out); d['OBS_VALUE']=pd.to_numeric(d.OBS_VALUE,errors='coerce'); return d
a=load('DS_RP_TD_NAT_AGESEXEMPSTA_PRINC',NATIONALITY_TYPE='_T',SEX='F',AGE='Y_GE15')
a=a.pivot_table(index='GEO',columns='EMPSTA_ENQ',values='OBS_VALUE',aggfunc='sum')
F=pd.DataFrame({'w_employed':a['1']/a['_T'],'w_athome':a['35']/a['_T'],'w_student':a['33']/a['_T'],'w_retired':a['31']/a['_T']})
F['w_employed_of_nonretired']=a['1']/(a['_T']-a['31'])
e=load('DS_RP_EMPLOI_LT_PRINC',EMPFORM='_T',AGE='_T')
e=e.pivot_table(index='GEO',columns=['SEX','WKTIME'],values='OBS_VALUE',aggfunc='sum')
jobs=e[('_T','_T')]; F['jobs_lt']=jobs; F['jobs_women_share']=e[('F','_T')]/jobs; F['jobs_parttime_share']=e[('_T','PT')]/jobs
n=load('DS_RP_NAVETTES_PRINC',AGE='Y_GE15')
w=n[n.TRANS=='_T'].pivot_table(index='GEO',columns='WORK_AREA',values='OBS_VALUE',aggfunc='sum')
t=n[n.WORK_AREA=='_T'].pivot_table(index='GEO',columns='TRANS',values='OBS_VALUE',aggfunc='sum')
F['res_workers']=w['_T']; F['work_in_commune']=w['10']; F['out_commuters']=w['_T']-w['10']
F['in_commuters']=(jobs-w['10']).clip(lower=0)
F['commute_transit']=t['6']/t['_T']; F['commute_walk']=t['2']/t['_T']; F['commute_car']=t['5']/t['_T']
F.index.name='com'
for c in ['75056','69123','13055']: F=F.drop(c,errors='ignore')
F.round(5).to_csv(f'{R}/data/raw/insee_beauty/census2023_beauty_feats.csv')
print(F.shape); print(F.describe().T[['count','mean','50%']].round(3))
