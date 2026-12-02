import pandas as pd, numpy as np, statsmodels.api as sm, json, warnings; warnings.filterwarnings('ignore')
from sklearn.model_selection import GroupKFold
from sklearn.ensemble import HistGradientBoostingRegressor
c=pd.read_pickle('feats3.pkl').copy(); c=c[c.P23.notna()&c.cadres.notna()&c.sh_sec.notna()&c.sh_foreign.notna()].copy(); c['lmed_10']=np.log(c.med_10)
L=np.log; c['lpop']=L(c['pop']); c['ljpr']=L((c.jobs+1)/c['pop']); c['lmed']=L(c.med); c['lrent']=L(c.rent.fillna(c.rent.median()))
c['ltour']=np.log1p(1000*(c.hotel+c.tourlodg)/c['pop']); c['lret']=np.log1p(1000*(c.retail-c.barbers.clip(upper=0))/c['pop'])
c['rshare']=c.retail/c.ret10.clip(lower=1)
for k in [k for k in c if k.startswith('popr_')]: c['l'+k]=np.log1p(c[k])
for k in [k for k in c if k.startswith('salr_')]: c['l'+k]=np.log1p(c[k])
c['ld_salon']=L(c.d_salon+.5); c['ld_pole10k']=L(c.d_pole10k+1); c['ld_pole50k']=L(c.d_pole50k+1)
c['gd']=pd.to_numeric(c.grille_densite,errors='coerce').fillna(5).astype(int)
G=pd.get_dummies(c.gd,prefix='gd',drop_first=True).astype(float); c=pd.concat([c,G],axis=1)
blocks={'Population only':['lpop'],
 '+ age, sex, social class, movers, income':['sh014','sh1524','sh65','sh80','male2064','movers','cadres','ouvriers','lmed','pov','inc_missing'],
 '+ housing and origin: second homes, households without a car, flats, foreign and immigrant residents':['sh_sec','sh_nocar','sh_appt','sh_foreign','sh_imm'],
 '+ jobs per resident, tourism, rent':['ljpr','ltour','lrent'],
 '+ catchment: population by distance ring, distance to salons and towns, density class':['lpopr_0_2','lpopr_2_5','lpopr_5_10','lpopr_10_20','lpopr_20_40','ld_salon','ld_pole10k','ld_pole50k','is_top10','sh65_10','sh1524_10','lmed_10','sh_foreign_10','cadres_10','sh_sec_10']+list(G.columns),
 '+ shopping centrality (shops per resident, share of the 10 km area\'s shops)':['lret','rshare']}
ys={'bpe':'All hairdressers (INSEE BPE 2025)','shops':'Salons with a shop (SIRENE May 2026)'}
out={}
gkf=GroupKFold(n_splits=5); grp=c.dep_code.values
def dev_expl(y,mu): 
    y=np.asarray(y); mu=np.clip(mu,1e-9,None); d=2*np.sum(np.where(y>0,y*np.log(y/mu),0)-(y-mu)); d0=2*np.sum(np.where(y>0,y*np.log(y/y.mean()),0)-(y-y.mean())); return 1-d/d0
big=c['pop']>=5000
def r2dens(y,mu,m): a=(y/c['pop'])[m]; b=(mu/c['pop'])[m]; return 1-np.sum((a-b)**2)/np.sum((a-a.mean())**2)
for yv,yn in ys.items():
    res=[]; X=[]
    for name,v in blocks.items():
        X=X+v; Xm=sm.add_constant(c[X].astype(float)); y=c[yv].values
        fit=sm.GLM(y,Xm,family=sm.families.Poisson()).fit(cov_type='HC0')
        mu_oos=np.zeros(len(c))
        for tr,te in gkf.split(Xm,y,grp):
            f=sm.GLM(y[tr],Xm.iloc[tr],family=sm.families.Poisson()).fit(); mu_oos[te]=f.predict(Xm.iloc[te])
        res.append({'model':name,'k':len(X),'dev_in':dev_expl(y,fit.mu),'dev_oos':dev_expl(y,mu_oos),'r2dens_5k_in':r2dens(y,fit.mu,big),'r2dens_5k_oos':r2dens(y,mu_oos,big)})
        print(yn,'|',name,{k:round(v,3) for k,v in res[-1].items() if k not in('model',)},flush=True)
    # departement FE upper bound
    D=pd.get_dummies(c.dep_code,prefix='d',drop_first=True).astype(float)
    fe=sm.GLM(y,sm.add_constant(pd.concat([c[X].astype(float),D],axis=1)),family=sm.families.Poisson()).fit()
    res.append({'model':'+ département fixed effects (in-sample only)','k':len(X)+D.shape[1],'dev_in':dev_expl(y,fe.mu),'dev_oos':None,'r2dens_5k_in':r2dens(y,fe.mu,big),'r2dens_5k_oos':None})
    # boosting oos (nonlinear check)
    mu_b=np.zeros(len(c)); Xa=c[X].astype(float).values
    for tr,te in gkf.split(Xa,y,grp):
        pp=c['pop'].values; h=HistGradientBoostingRegressor(loss='poisson',max_iter=500,learning_rate=.05,max_leaf_nodes=31,min_samples_leaf=40).fit(Xa[tr],y[tr]/pp[tr],sample_weight=pp[tr]); mu_b[te]=h.predict(Xa[te])*pp[te]
    res.append({'model':'Same variables, nonlinear (gradient boosting)','k':len(X),'dev_in':None,'dev_oos':dev_expl(y,mu_b),'r2dens_5k_in':None,'r2dens_5k_oos':r2dens(y,mu_b,big)})
    print(res[-2:],flush=True)
    co=pd.DataFrame({'coef':fit.params,'se':fit.bse,'z':fit.tvalues}); sd=c[X].astype(float).std()
    co['pct_per_sd']=(np.exp(co.coef*sd.reindex(co.index))-1)*100
    out[yv]={'name':yn,'steps':res,'coefs':co.reset_index().rename(columns={'index':'var'}).to_dict('records'),'n':len(c)}
    c['pred_'+yv]=fit.mu
json.dump(out,open('model_results.json','w'),default=float,indent=1)
c.to_pickle('model_data.pkl')
print(pd.DataFrame(out['bpe']['coefs']).round(3).to_string())
