import pandas as pd, numpy as np, statsmodels.api as sm, json, warnings; warnings.filterwarnings('ignore')
from sklearn.model_selection import GroupKFold
c=pd.read_pickle('model_data.pkl'); t=c[c['pop']>=5000].copy()
# names
arrn={'751':'Paris','6938':'Lyon','132':'Marseille'}
def nm(r):
    s=r.com
    for k,v in arrn.items():
        if s.startswith(k) and s not in('75056','69123','13055') and not (k=='132' and s=='13200'): n=int(s[-2:]); return f"{v} {n}{'er' if n==1 else 'e'}"
    return r.nom_standard
t['name']=t.apply(nm,axis=1)
B={'hair':('All hairdressers, incl. home-based (INSEE BPE 2025)','bpe',None),
   'hairshop':('Hair salons with a shop (SIRENE, May 2026)','shops',None),
   'men':("Men's salons / barbershops, by name (SIRENE, May 2026)",'men',None)}
base=['sh014','sh1524','sh65','sh80','male2064','cadres','ouvriers','lmed','pov','movers','sh_nocar','sh_sec','sh_appt','sh_imm','ljpr','ltour','lrent','lpop','lpopr_0_2','lpopr_2_5','lpopr_5_10','lpopr_10_20','ld_pole50k','is_top10','sh65_10','lmed_10','cadres_10']
gkf=GroupKFold(5); out={}; Xall=set(base)
for k,(label,col,excl) in B.items():
    d=t.copy(); own=d[col]
    d['hs_shops']=np.log1p(1000*(d.retail-(own if excl=='retail' else 0)).clip(lower=0)/d['pop'])
    X=['hs_shops','lfood','sh014','sh1524','sh65','sh80','sh_imm','sh_nocar','sh_sec','ljpr','ltour','ld_pole50k','is_top10','cadres_10','lpop']
    y=np.log((own+0.5)/d['pop']*1000).values
    def oos(cols):
        Xm=sm.add_constant(d[cols].astype(float)); pr=np.zeros(len(d))
        for tr,te in gkf.split(Xm,y,d.dep_code): pr[te]=sm.OLS(y[tr],Xm.iloc[tr]).fit().predict(Xm.iloc[te])
        return 1-np.sum((y-pr)**2)/np.sum((y-y.mean())**2)
    demo=[v for v in base if v not in('lpop','lpopr_0_2','lpopr_2_5','lpopr_5_10','lpopr_10_20','ld_pole50k','is_top10')]
    r_pop=oos(['lpop']); r_demo=oos(demo); r_place=oos(base); r_full=oos(X)
    f=sm.OLS(y,sm.add_constant(d[X].astype(float))).fit(cov_type='HC1')
    smear=float(np.mean(np.exp(f.resid)))
    sd=d[X].astype(float).std()
    eff={v:[round(float((np.exp(f.params[v]*sd[v])-1)*100),1),round(float(f.tvalues[v]),1)] for v in X}
    out[k]={'label':label,'col':col,'n':int(len(d)),'total':int(own.sum()),'r2':{'pop':round(r_pop,3),'people':round(r_demo,3),'place':round(r_place,3),'full':round(r_full,3)},'r2_in':round(f.rsquared,3),
            'coef':{v:float(f.params[v]) for v in ['const']+X},'smear':smear,'eff':eff,'X':X}
    print(k,label,out[k]['r2'],'in',out[k]['r2_in'],'top:',sorted(eff.items(),key=lambda z:-abs(z[1][1]))[:4])
    t['n_'+k]=own; t['hs_'+k]=d.hs_shops
    if k=='hair':
        Xm=sm.add_constant(d[X].astype(float)); pr=np.zeros(len(d))
        for tr,te in gkf.split(Xm,y,d.dep_code): pr[te]=sm.OLS(y[tr],Xm.iloc[tr]).fit().predict(Xm.iloc[te])
        t['oos_slim']=pr; t['fit_slim']=f.fittedvalues
json.dump(out,open('multi_results.json','w'),indent=1)
t.to_pickle('towns_multi.pkl')
