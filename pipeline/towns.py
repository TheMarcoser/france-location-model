import pandas as pd, numpy as np, statsmodels.api as sm, json, warnings; warnings.filterwarnings('ignore')
from sklearn.model_selection import GroupKFold
c=pd.read_pickle('model_data.pkl')
t=c[c['pop']>=5000].copy(); print('towns',len(t))
t['ldens']=np.log((t.bpe+0.5)/t['pop']*1000); t['lshop']=np.log((t.shops+0.5)/t['pop']*1000)
V={'age & sex':['sh014','sh1524','sh65','sh80','male2064'],'class & income':['cadres','ouvriers','lmed','pov'],'mobility':['movers','sh_nocar'],
 'housing & origin':['sh_sec','sh_appt','sh_imm'],'jobs & tourism':['ljpr','ltour','lrent'],
 'catchment':['lpop','lpopr_0_2','lpopr_2_5','lpopr_5_10','lpopr_10_20','ld_pole50k','is_top10','sh65_10','lmed_10','cadres_10'],
 'high street (small shops, cafés and restaurants per resident)':['lret','lfood','rshare']}
gkf=GroupKFold(5); out={}
for yv in ['ldens','lshop']:
    X=[]; steps=[]
    for k,v in V.items():
        X+=v; Xm=sm.add_constant(t[X].astype(float)); y=t[yv].values
        f=sm.OLS(y,Xm).fit(cov_type='HC1'); pr=np.zeros(len(t))
        for tr,te in gkf.split(Xm,y,t.dep_code): pr[te]=sm.OLS(y[tr],Xm.iloc[tr]).fit().predict(Xm.iloc[te])
        steps.append({'block':k,'r2':f.rsquared,'r2_adj':f.rsquared_adj,'r2_oos':1-np.sum((y-pr)**2)/np.sum((y-y.mean())**2)})
        print(yv,steps[-1])
    sd=t[X].astype(float).std(); co=pd.DataFrame({'coef':f.params,'t':f.tvalues}); co['pct_per_sd']=(np.exp(co.coef*sd.reindex(co.index))-1)*100
    print(co.round(3).to_string()); out[yv]={'steps':steps,'coefs':co.reset_index().rename(columns={'index':'var'}).to_dict('records'),'n':len(t)}
    t['fit_'+yv]=f.fittedvalues; t['oos_'+yv]=pr
# without centrality: what demographics alone say (for interpretation)
Xd=sum([v for k,v in V.items() if not k.startswith('high street')],[])
f2=sm.OLS(t.ldens,sm.add_constant(t[Xd].astype(float))).fit(cov_type='HC1'); out['no_centrality_coefs']={k:[float(f2.params[k]),float(f2.tvalues[k])] for k in Xd}
print('without centrality: sh65',f2.params['sh65'],f2.tvalues['sh65'],'lmed',f2.params['lmed'],f2.tvalues['lmed'],'sh_imm',f2.params['sh_imm'],f2.tvalues['sh_imm'])
json.dump(out,open('towns_results.json','w'),default=float,indent=1); t.to_pickle('towns.pkl')
