"""Data for the interactive model lab (site_driving/lab.json): towns of 5,000+ incl. PLM arrondissements, all candidate variables
on the model scale, targets, point-in-time SIRENE stocks and neighbour densities for the growth backtest."""
import pandas as pd, numpy as np, json, os, sys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from dcommon import load, vintage_frame, BASE, NEW, R
t=load()
EXTRA=['pov','cadres','ouvriers','sh_appt','movers','lrent','colleges','sh2539','sh80']
V=BASE+NEW+EXTRA+['nb_pop']
VH=[]
for yr in ('2016','2019','2022'):
    vfa=vintage_frame(t,yr,'a'); vfc=vintage_frame(t,yr,'c')
    t[f'v{yr}_pop']=vfa['pop_v']; t[f'v{yr}_ret']=vfa['ret']; t[f'v{yr}_food']=vfa['food']
    t[f'v{yr}_nb_a']=vfa['nb']; t[f'v{yr}_nb_c']=vfc['nb']; t[f'v{yr}_nb_pop']=vfa['nb_pop']
    VH.extend([f'v{yr}_pop',f'v{yr}_ret',f'v{yr}_food',f'v{yr}_nb_a',f'v{yr}_nb_c',f'v{yr}_nb_pop'])
    for k in BASE+NEW:
        t[f'v{yr}_{k}']=vfa[k]; VH.append(f'v{yr}_{k}')
Y=[f'{k}{y}' for k in ['ret','food'] for y in ['2016','2019','2022','2025','2026']]
NBc=['nb_a_2016','nb_a_2019','nb_a_2022','nb_a_2025','nb_a_2026','nb_c_2016','nb_c_2019','nb_c_2022','nb_c_2025','nb_c_2026','nb_bpe_driving_school','nb_reg','nb_cand']
N=[f'{k}_{y}' for k in ['a','c'] for y in ['2016','2019','2022','2023','2025','2026']]+['s_2026','bpe','reg','cand']
cols=['name','com','dep_code','city99','unit','pop']+V+VH+Y+NBc+N
rows=[]
for _,r in t[cols].sort_values('pop',ascending=False).iterrows():
    row=[]
    for k in cols:
        v=r[k]
        if k in ('name','com','dep_code','city99'): row.append(str(v))
        elif k in N or k in ('pop','v2016_pop','v2019_pop','v2022_pop','unit','is_top10','ftravail','v2016_is_top10','v2019_is_top10','v2022_is_top10','v2016_ftravail','v2019_ftravail','v2022_ftravail'): row.append(int(round(float(v))))
        else: row.append(round(float(v),4))
    rows.append(row)
json.dump({'cols':cols,'rows':rows},open(f'{R}/site_driving/lab.json','w'),separators=(',',':'))
print(len(rows),'rows',round(os.path.getsize(f'{R}/site_driving/lab.json')/1e3),'KB')
