import pandas as pd, numpy as np, json
t=pd.read_pickle('towns_multi.pkl'); R=json.load(open('multi_results.json'))
fixed=['sh014','sh1524','sh65','sh80','male2064','cadres','ouvriers','lmed','pov','movers','sh_nocar','sh_sec','sh_appt','sh_imm','ljpr','ltour','lrent','lpop','lpopr_0_2','lpopr_2_5','lpopr_5_10','lpopr_10_20','ld_pole50k','is_top10','sh65_10','lmed_10','cadres_10','lfood']
B=list(R)
cols=['name','dep','pop']+fixed+['hs_'+k for k in B]+['n_'+k for k in B]
rows=[]
for _,r in t.sort_values('pop',ascending=False).iterrows():
    row=[r['name'],str(r.dep_code),int(r['pop'])]
    for v in fixed+['hs_'+k for k in B]: row.append(round(float(r[v]),4))
    for k in B: row.append(int(r['n_'+k]))
    rows.append(row)
# residual sd per business for ranges
for k in B:
    X=R[k]['X']; c=R[k]['coef']; xx=t[[('hs_'+k if v=='hs_shops' else v) for v in X]].astype(float).values
    yhat=c['const']+xx@np.array([c[v] for v in X]); y=np.log((t['n_'+k]+0.5)/t['pop']*1000)
    R[k]['sd']=float(np.std(y-yhat)); R[k]['coef']={kk:round(vv,6) for kk,vv in c.items()}
q=lambda v,a: float(np.nanpercentile(t[v],a))
rng={v:[q(v,2),q(v,98)] for v in fixed+['hs_'+k for k in B]}
json.dump({'cols':cols,'rows':rows,'models':R,'range':rng},open('/home/claude/site/sim.json','w'),separators=(',',':'),ensure_ascii=False)
import os; print(os.path.getsize('/home/claude/site/sim.json')/1e6,'MB', len(rows))
