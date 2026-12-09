"""Beauty salons v1: two targets (BPE 2025 A507, SIRENE May 2026 96.02B) and new candidate variables.
Towns of 5,000+, OLS on log density per 1,000 residents, out-of-sample R2 by 5-fold GroupKFold on département
(same protocol as pipeline/multi.py). Each candidate is added one at a time to the base spec, then all together."""
import pandas as pd, numpy as np, statsmodels.api as sm, json, os, warnings; warnings.filterwarnings('ignore')
from sklearn.model_selection import GroupKFold
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
c=pd.read_pickle(f'{R}/data/derived/model/model_data.pkl')
b=pd.read_csv(f'{R}/data/raw/beauty/bpe2025_selected_commune.csv',dtype={'depcom':str}).set_index('depcom')
c=c.join(b.drop(columns=['DEP','LIBCOM','population_rp2023']),on='com')
pts=pd.read_parquet(f'{R}/data/derived/beauty/beauty_points.parquet')
seg=pts.groupby('commune').agg(nails=('segment',lambda s:(s=='nails').sum()),chain=('chain','sum'))
c=c.join(seg,on='com')
newf=f'{R}/data/raw/insee_beauty/beauty_new_features.csv'
NEW=[]
if os.path.exists(newf):
    nf=pd.read_csv(newf,dtype={'com':str}).set_index('com'); NEW=[x for x in nf.columns]; c=c.join(nf,on='com')
rp=pd.read_parquet(f'{R}/data/raw/insee/rp2023_struct_pop_communes_arm.parquet').set_index('Code géographique')
c=c.join((rp['Pop Femmes 20-64 ans (princ)']/(rp['Pop Femmes 20-64 ans (princ)']+rp['Pop Hommes 20-64 ans (princ)'])).rename('women_2064'),on='com')
t=c[c['pop']>=5000].copy()
for k in ['A507_beauty_institut_beaute_onglerie','A501_coiffure','B310_parfumerie_cosmetique','F120_salles_remise_en_forme','B104_hypermarche_grand_magasin',
          'D267_dermatologie_venereologie','D279_masseur_kinesitherapeute','B302_magasin_vetements','B311_horlogerie_bijouterie','nails','chain']: t[k]=t[k].fillna(0)
L=lambda s:np.log1p(1000*s/t['pop'])
t['hs_shops']=np.log1p(1000*t.retail.clip(lower=0)/t['pop'])
cand={'gyms':L(t.F120_salles_remise_en_forme),'perfume shops':L(t.B310_parfumerie_cosmetique),'hypermarket present':(t.B104_hypermarche_grand_magasin>0).astype(float),
      'dermatologists':L(t.D267_dermatologie_venereologie),'physiotherapists':L(t.D279_masseur_kinesitherapeute),'clothes shops':L(t.B302_magasin_vetements),
      'jewellers':L(t.B311_horlogerie_bijouterie),'income (median)':t.lmed,'women share of adults 20-64':t.women_2064,'fewer men 20-64 (old proxy)':1-t.male2064,'flats':t.sh_appt,'cadres':t.cadres}
for k in NEW: cand[k]=t[k]
slim=['hs_shops','lfood','sh014','sh1524','sh65','sh80','sh_imm','sh_nocar','sh_sec','ljpr','ltour','ld_pole50k','is_top10','cadres_10','lpop']
gkf=GroupKFold(5)
def oos(y,X):
    X=X.fillna(X.median()); Xm=sm.add_constant(X.astype(float)); pr=np.zeros(len(y))
    for tr,te in gkf.split(Xm,y,t.dep_code): pr[te]=sm.OLS(y[tr],Xm.iloc[tr]).fit().predict(Xm.iloc[te])
    return 1-np.sum((y-pr)**2)/np.sum((y-y.mean())**2), sm.OLS(y,Xm).fit(cov_type='HC1'), X
T={'bpe':('Beauty institutes and nail bars, INSEE BPE 2025 (A507)',t.A507_beauty_institut_beaute_onglerie),
   'sirene':('Active beauty businesses incl. home-based, SIRENE May 2026 (96.02B)',t.beauty)}
out={'n_towns':int(len(t)),'note':'towns of 5,000+; out-of-sample R2, 5 folds grouped by département'}
for k,(lab,cnt) in T.items():
    y=np.log((cnt+0.5)/t['pop']*1000).values
    base,_,_=oos(y,t[slim]); rows=[]
    for nm,v in cand.items():
        r,f,X=oos(y,pd.concat([t[slim],v.rename('z')],axis=1))
        q=X.z.quantile([.25,.75]); eff=(np.exp(f.params['z']*(q.iloc[1]-q.iloc[0]))-1)*100
        rows.append({'var':nm,'gain_pts':round(100*(r-base),1),'effect_iqr_pct':round(float(eff),1),'t':round(float(f.tvalues['z']),1)})
    rows.sort(key=lambda z:-z['gain_pts'])
    keep=[r['var'] for r in rows if r['gain_pts']>=0.3 and r['var']!='fewer men 20-64 (old proxy)']
    Xall=pd.concat([t[slim]]+[cand[v].rename(v) for v in keep],axis=1)
    rall,fall,Xa=oos(y,Xall)
    rh,_,_=oos(y,pd.concat([Xall,t.lhair if 'lhair' in t else np.log((t.bpe+0.5)/t['pop']*1000)],axis=1))
    qa=Xa.quantile([.25,.75])
    effs={v:[round(float((np.exp(fall.params[v]*(qa.loc[.75,v]-qa.loc[.25,v]))-1)*100),1),round(float(fall.tvalues[v]),1)] for v in Xa.columns}
    out[k]={'label':lab,'total':int(cnt.sum()),'r2_base_slim':round(base,3),'candidates':rows,'kept':keep,'r2_full':round(rall,3),'r2_in_full':round(fall.rsquared,3),
            'r2_full_plus_hair_density':round(rh,3),'effects_full':effs}
    print(k,lab,'base',round(base,3),'full',round(rall,3),'+hair',round(rh,3)); print(pd.DataFrame(rows).to_string(index=False))
out['corr_targets_log_density']=round(float(np.corrcoef(np.log((t.A507_beauty_institut_beaute_onglerie+.5)/t['pop']),np.log((t.beauty+.5)/t['pop']))[0,1]),3)
json.dump(out,open(f'{R}/data/derived/beauty/model_v1.json','w'),indent=1,default=float)
