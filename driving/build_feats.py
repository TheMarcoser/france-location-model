"""Driving-school features by commune / arrondissement.
1. BPE 2025 (INSEE, BPE25.parquet, millésime 2025): counts of A304 'école de conduite' and related facilities.
   Usage: python3 -I driving/build_feats.py <BPE25.parquet> <dir with unzipped Melodi x_DS_* folders>
   Raw files are not committed (>100 MB); re-download https://www.insee.fr/fr/statistiques/fichier/8217525/BPE25.parquet
   and https://api.insee.fr/melodi/file/DS_RP_TD_NAT_AGESEXEMPSTA_PRINC/DS_RP_TD_NAT_AGESEXEMPSTA_PRINC_2023_CSV_FR
2. Census 2023 (INSEE): unemployment rate and student share of residents 15+ (all nationalities, both sexes),
   share aged 15-19 = (men 0-19 + women 0-19 - all 0-14) / population, from rp2023_struct_pop_communes_arm.parquet.
Outputs data/raw/driving/bpe2025_driving_commune.csv, data/raw/driving/bpe2025_a304_points.parquet, data/raw/driving/census2023_driving_feats.csv"""
import pandas as pd, numpy as np, glob, sys, os
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); B,M=sys.argv[1],sys.argv[2]
CODES={'A304':'driving_school','C201':'college','C301':'lycee_gen','C302':'lycee_pro','C303':'lycee_agri','C305':'sep',
 'C401':'sts_cpge','C409':'postbac_other','C501':'ufr','C502':'iut','C503':'engineering','C504':'private_higher','C509':'other_higher',
 'C610':'apprentice_cfa','C701':'student_residence','A122':'france_travail','A503':'temp_agency','E107':'station_nat','E108':'station_reg',
 'E109':'station_loc','A302':'roadworthiness','A301':'car_repair','A303':'car_rental','E101':'taxi_vtc'}
b=pd.read_parquet(B,columns=['DEPCOM','DEP','TYPEQU','LAMBERT_X','LAMBERT_Y','QUALITE_XY','SIRET'],filters=[('TYPEQU','in',list(CODES))])
c=b.groupby(['DEPCOM','TYPEQU']).size().unstack(fill_value=0).rename(columns=CODES)
for k in CODES.values():
    if k not in c: c[k]=0
c.index.name='com'; c.to_csv(f'{R}/data/raw/driving/bpe2025_driving_commune.csv')
p=b[b.TYPEQU=='A304'][['DEPCOM','LAMBERT_X','LAMBERT_Y','QUALITE_XY']].rename(columns={'DEPCOM':'com'}); p.to_parquet(f'{R}/data/raw/driving/bpe2025_a304_points.parquet')
print('BPE national totals'); print(b.TYPEQU.map(CODES).value_counts().to_string())
f=glob.glob(f'{M}/x_DS_RP_TD_NAT_AGESEXEMPSTA_PRINC/*_data.csv')[0]; out=[]
for ch in pd.read_csv(f,sep=';',dtype=str,chunksize=2_000_000):
    out.append(ch[ch.GEO_OBJECT.isin(['COM','ARM'])&(ch.TIME_PERIOD=='2023')&(ch.SEX=='_T')&(ch.NATIONALITY_TYPE=='_T')])
a=pd.concat(out); a['v']=pd.to_numeric(a.OBS_VALUE,errors='coerce'); a=a.pivot_table(index='GEO',columns='EMPSTA_ENQ',values='v',aggfunc='sum')
F=pd.DataFrame({'unemp':a['2']/(a['1']+a['2']),'students15':a['33']/a['_T']})
rp=pd.read_parquet(f'{R}/data/raw/insee/rp2023_struct_pop_communes_arm.parquet').set_index('Code géographique')
F=F.join(((rp['Pop Hommes 0-19 ans  (princ)']+rp['Pop Femmes 0-19 ans (princ)']-rp['Pop 0-14 ans (princ)'])/rp['Population (princ)']).rename('sh1519'),how='outer')
F.index.name='com'; F=F.drop(['75056','69123','13055'],errors='ignore'); F.round(5).to_csv(f'{R}/data/raw/driving/census2023_driving_feats.csv')
print(F.describe().T.round(3))
