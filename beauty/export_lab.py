"""Data for the interactive model lab (site_beauty/lab.json): towns of 5,000+ incl. PLM arrondissements,
all candidate variables on the model scale, targets and point-in-time stocks for the growth backtest."""
import pandas as pd, numpy as np, json, os
from common import load, vintage_frame, STATIC, R
c,t=load()
v16=vintage_frame(t,'2016'); v19=vintage_frame(t,'2019')
rp=pd.read_parquet(f'{R}/data/raw/insee/rp2023_struct_pop_communes_arm.parquet').set_index('Code géographique')
L=lambda s:np.log1p(1000*s.fillna(0)/t['pop'])
t['gyms']=L(t.F120_salles_remise_en_forme); t['perfume']=L(t.B310_parfumerie_cosmetique)
t['daytime']=t['daytime population ratio (log)'].fillna(t['daytime population ratio (log)'].median())
t['wemp']=t['women employed (of non-retired 15+)'].fillna(t['women employed (of non-retired 15+)'].median())
plm=t.com.str.match(r'^(751\d\d|6938\d|132\d\d)$')
def nm(r):
    c_=r.com
    if c_.startswith('751'): n=int(c_[-2:]); return f"Paris {n}{'er' if n==1 else 'e'}"
    if c_.startswith('6938'): n=int(c_[-1]); return f"Lyon {n}{'er' if n==1 else 'e'}"
    if c_.startswith('132'): n=int(c_[-2:]); return f"Marseille {n}{'er' if n==1 else 'e'}"
    return r.nom_standard
t['name']=t.apply(nm,axis=1)
hr=pd.read_json(f'{R}/data/derived/analysis/rank_final4.json',dtype={'c':str})
cities=set(hr.c)
t['unit']=(plm|t.com.isin(cities)).astype(int)            # the 141 ranking markets
t['city99']=t.parent.astype(str).where(t.parent.astype(str).isin(cities),'')   # parent id if part of the 99 cities
V=['lpop','sh014','sh1524','sh65','sh80','women','sh_imm','sh_nocar','sh_sec','ljpr','ltour','ld_pole50k','is_top10','cadres_10',
   'physio','hyper','clothes','transit','derm','parttime',
   'lmed','pov','cadres','ouvriers','sh_appt','movers','lrent','gyms','perfume','daytime','wemp']
for v in V: t[v]=t[v].astype(float).fillna(t[v].median())
# Strictly vintage-matched historical covariates for the interactive growth backtest (2016 & 2019 origins)
VH=[]
for yr,vv in [('2016',v16),('2019',v19)]:
    t[f'v{yr}_pop']=vv['pop_v']
    t[f'v{yr}_ret']=vv[f'ret{yr}']; t[f'v{yr}_food']=vv[f'food{yr}']
    VH.extend([f'v{yr}_pop',f'v{yr}_ret',f'v{yr}_food'])
    for k in STATIC:
        t[f'v{yr}_{k}']=vv[k]; VH.append(f'v{yr}_{k}')
Y=['ret2016','ret2019','ret2022','ret2025','ret2026','food2016','food2019','food2022','food2025','food2026']
N=['b_2016','b_2019','b_2022','b_2023','b_2025','b_2026','h_2016','h_2019','h_2022','h_2025','h_2026']
t['bpe']=t.A507_beauty_institut_beaute_onglerie.fillna(0); t['hairbpe']=t.bpe_x if 'bpe_x' in t else t['bpe']
t['hair_bpe']=c.set_index('com').bpe.reindex(t.com).values
cols=['name','com','dep_code','city99','unit','pop']+V+VH+Y+N+['bpe','hair_bpe']
rows=[]
for _,r in t.sort_values('pop',ascending=False).iterrows():
    row=[]
    for k in cols:
        v=r[k]
        if k in ('name','com','dep_code','city99'): row.append(str(v))
        elif k in N or k in ('pop','v2016_pop','v2019_pop','bpe','hair_bpe','unit','is_top10','v2016_is_top10','v2019_is_top10'): row.append(int(round(float(v))))
        else: row.append(round(float(v),4))
    rows.append(row)
hrn=dict(zip(hr.c,hr.ville))
json.dump({'cols':cols,'rows':rows,'city_names':hrn},open(f'{R}/site_beauty/lab.json','w'),separators=(',',':'),ensure_ascii=False)
print(len(rows),'rows',os.path.getsize(f'{R}/site_beauty/lab.json')/1e3,'KB','units',int(t.unit.sum()),'city99 rows',int((t.city99!='').sum()))
