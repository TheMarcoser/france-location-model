import pandas as pd, numpy as np, statsmodels.api as sm, json, warnings; warnings.filterwarnings('ignore')
from sklearn.model_selection import GroupKFold
from sklearn.linear_model import LassoCV
from statsmodels.miscmodels.ordinal_model import OrderedModel
t=pd.read_pickle('towns_multi.pkl'); gkf=GroupKFold(5)
y=np.log((t.n_hair+0.5)/t['pop']*1000).values
def oos(X):
    Xm=sm.add_constant(t[X].astype(float)); pr=np.zeros(len(t))
    for tr,te in gkf.split(Xm,y,t.dep_code): pr[te]=sm.OLS(y[tr],Xm.iloc[tr]).fit().predict(Xm.iloc[te])
    return 1-np.sum((y-pr)**2)/np.sum((y-y.mean())**2)
slim=['hs_hair','lfood','sh014','sh1524','sh65','sh80','sh_imm','sh_nocar','sh_sec','ljpr','ltour','ld_pole50k','is_top10','cadres_10','lpop']
print('slim',len(slim),round(oos(slim),3))
full=json.load(open('multi_results.json'))['hair']['X']; full=['hs_hair' if v=='hs_shops' else v for v in full]
from sklearn.preprocessing import StandardScaler
Z=StandardScaler().fit_transform(t[full].astype(float)); las=LassoCV(cv=list(gkf.split(Z,y,t.dep_code))).fit(Z,y)
kept=[v for v,c in zip(full,las.coef_) if abs(c)>1e-6]; print('lasso keeps',len(kept),'dropped',[v for v in full if v not in kept],'oos',round(oos(kept),3))
# ---- Bresnahan-Reiss entry thresholds on isolated markets (all communes)
c=pd.read_pickle('model_data.pkl')
iso=c[(c.d_pole10k>=20)&(c.is_top10==1)&(c['pop']>=300)&(c['pop']<=20000)].copy()
iso['S']=iso['pop']+iso.popr_0_2+iso.popr_2_5   # people within 5 km
iso['N']=iso.shops.clip(upper=6).astype(int)
print('isolated markets',len(iso), iso.N.value_counts().sort_index().to_dict())
Xo=pd.DataFrame({'lS':np.log(iso.S),'sh65':iso.sh65,'sh014':iso.sh014,'lmed':np.log(iso.med),'sh_sec':iso.sh_sec,'lret':iso.lret})
m=OrderedModel(iso.N,Xo,distr='probit').fit(method='bfgs',disp=False,maxiter=2000)
print(m.summary().tables[1])
b=m.params[Xo.columns]; cuts=m.model.transform_threshold_params(m.params)[1:-1]
xb_bar=(Xo.drop(columns='lS').mean()*b.drop('lS')).sum()
S=np.exp((cuts-xb_bar)/b['lS']); out=[]
for n in range(1,7):
    s=float(S[n-1]); out.append({'n':n,'S':s,'per':s/n}); print(n,'salons need about',round(s),'people within 5 km; per salon',round(s/n))
ratios=[out[i]['per']/out[i-1]['per'] for i in range(1,5)]; print('per-firm ratios',[round(r,2) for r in ratios])
json.dump({'slim_oos':oos(slim),'lasso_kept':kept,'lasso_oos':oos(kept),'br':{'n_markets':int(len(iso)),'dist':iso.N.value_counts().sort_index().to_dict(),'thresholds':out,'coef':{k:[float(m.params[k]),float(m.tvalues[k])] for k in Xo.columns}}},open('br.json','w'),indent=1,default=int)
