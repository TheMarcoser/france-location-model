"""Builds site_driving/data.json and injects it into site_driving/template.html -> site_driving/index.html."""
import pandas as pd, numpy as np, json, os, sys, warnings; warnings.filterwarnings('ignore')
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from dcommon import load, vintage_frame, BASE, NEW, R
from sklearn.linear_model import LinearRegression, RidgeCV
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.preprocessing import StandardScaler
from scipy.stats import spearmanr
import statsmodels.api as sm
DD=f'{R}/data/derived/driving'; t=load().reset_index(drop=True); pop=t['pop'].values; G=t.dep_code.values; U1=t.unit.values==1
out={}
# headline facts
S=pd.read_parquet(f'{DD}/register_schools.parquet'); P=pd.read_parquet(f'{DD}/panel.parquet'); sv=json.load(open(f'{DD}/survival.json'))
out['facts']={'reg':int(len(S)),'reg_online':int(S.online.sum()),'cand':int(S.b_n1.sum()),'pass':round(float((S.b_rate1*S.b_n1).sum()/S.b_n1[S.b_rate1.notna()].sum()*100),1),
  'label':int(S.label.sum()),'a26':int(P.a_2026.sum()),'c26':int(P.c_2026.sum()),'s26':int(P.s_2026.sum()),'s19':int(P.s_2019.sum()),'c19':int(P.c_2019.sum()),
  'surv_c':sv['form'][0][1],'surv_s':sv['form'][1][1],'cand_med':float(S.b_n1.median())}
out['flows']=json.load(open(f'{DD}/flows.json'))
# tournament
T=pd.read_csv(f'{DD}/model_tournament.csv'); out['tour']=T.to_dict('records')
# backtest (all towns) + markets with 10+ establishments (strictly vintage-matched <= origin!)
B=pd.read_json(f'{DD}/backtest.json'); out['bt']=B.to_dict('records')
V_DRV={o:vintage_frame(t,o,'a') for o in ('2016','2019','2022')}
def X(o,p):
    vf=V_DRV[o]
    D=pd.DataFrame({'ld':vf['ld'],'nb':vf['nb'],'ret':vf['ret'],'food':vf['food']})
    if p: D['mom']=np.log((t[f'a_{o}']+.5)/(t[f'a_{p}']+.5))
    for k in BASE+NEW: D[k]=vf[k]
    return D
def ridge_lodo(Xd,y):
    pr=np.zeros(len(y)); Xv=Xd.values
    for g in np.unique(G):
        te=G==g; s=StandardScaler().fit(Xv[~te]); pr[te]=RidgeCV(alphas=np.logspace(-2,3,20)).fit(s.transform(Xv[~te]),y[~te]).predict(s.transform(Xv[te]))
    return pr
val=[]
for o,e,p,lab in [('2019','2023','2016','2019 → 2023'),('2019','2026','2016','2019 → May 2026'),('2022','2026','2019','2022 → May 2026'),('2016','2019',None,'2016 → 2019')]:
    y=np.log((t[f'a_{e}']+.5)/(t[f'a_{o}']+.5)).values; pr=ridge_lodo(X(o,p),y); m=U1&(t[f'a_{o}'].values>=10); n=m.sum(); od=np.argsort(pr[m]); yy=y[m]
    q=[round(float((np.exp(yy[od[int(i*n/5):int((i+1)*n/5)]].mean())-1)*100),1) for i in range(5)]
    val.append({'k':lab,'n':int(n),'rho':round(float(spearmanr(pr[m],y[m]).correlation),2),'q':q,'max_covariate_year':int(o)})
    print(val[-1])
out['val']=val
out['surv']=sv
# ranking
rb_all=json.load(open(f'{R}/data/derived/rank_bootstrap.json'))
rb_rk=rb_all['driving_rank']; rb_sh=rb_all['driving_shortlist']
Uj=pd.read_json(f'{DD}/rank_units.json',dtype={'com':str})
Uj['b10']=Uj['com'].map(lambda c:rb_rk['by_id'][c]['boot_p10'])
Uj['b90']=Uj['com'].map(lambda c:rb_rk['by_id'][c]['boot_p90'])
out['units']=Uj.to_dict('records'); out['n_units']=int(len(Uj))
out['small']=pd.read_json(f'{DD}/rank_small.json',dtype={'com':str}).to_dict('records')
Sj=pd.read_json(f'{DD}/shortlist.json',dtype={'com':str})
Sj['b10']=Sj['com'].map(lambda c:rb_sh['by_id'][c]['shortlist_boot_p10'])
Sj['b90']=Sj['com'].map(lambda c:rb_sh['by_id'][c]['shortlist_boot_p90'])
Sj['fb10']=Sj['com'].map(lambda c:rb_sh['by_id'][c]['forecast_boot_p10'])
Sj['fb90']=Sj['com'].map(lambda c:rb_sh['by_id'][c]['forecast_boot_p90'])
Sj['rec_pct']=Sj['com'].map(lambda c:rb_sh['by_id'][c]['recommended_3checks_pct'])
out['short']=Sj.to_dict('records'); out['short_meta']=json.load(open(f'{DD}/shortlist_meta.json'))
out['boot']={'n_boot':200,'rank_top10_in_top20':rb_rk['n_top10_stay_top20_in_80pct'],'short_top10_in_top20':rb_sh['n_top10_stay_top20_in_80pct']}
arr={}
for c,pat in [('Paris','^751'),('Lyon','^6938'),('Marseille','^132')]:
    a=Uj[Uj.com.str.match(pat)].sort_values('rank'); arr[c]=a[['name','rank','forecast_pct','per10k_all','reg','cps','pass1']].to_dict('records')
out['arr']=arr
# drivers: growth (ridge 2019->26, standardised) and register density (OLS, robust t)
LAB={'lpop':'Residents','sh014':'Children under 15','sh1524':'Aged 15–24','sh65':'Aged 65+','sh_imm':'Immigrant residents','sh_nocar':'Households without a car',
 'sh_sec':'Second homes','ljpr':'Jobs per resident','ltour':'Tourist lodgings','ld_pole50k':'Distance to a city of 50k+','is_top10':'Biggest town within 10 km',
 'cadres_10':'Managers within 10 km','sh1519':'Aged 15–19','unemp':'Unemployment rate','students15':'Students (of residents 15+)','lycees':'Sixth-form colleges per 1,000',
 'higher':'Higher-education sites per 1,000','stations':'Railway stations per 1,000','transit':'Commute by public transport','lmed':'Median income','apprent':'Apprentice training centres per 1,000',
 'ftravail':'Job centre (France Travail) in town','ld':'Driving schools per 1,000 at start','mom':'Momentum (previous 3 years)','nb':'Driving schools per 1,000 in towns within 15 km',
 'ret':'Shops per 1,000','food':'Cafés and restaurants per 1,000','nb_pop':'Population within 15 km'}
NEWK=set(NEW)|{'nb','nb_pop','mom','ld'}
Xg=X('2019','2016'); yg=np.log((t.a_2026+.5)/(t.a_2019+.5)).values; s=StandardScaler().fit(Xg); m=sm.OLS(yg,sm.add_constant(s.transform(Xg))).fit(cov_type='HC1')
q=Xg.quantile(.75)-Xg.quantile(.25); q=q.where(q>0,Xg.quantile(.9)-Xg.quantile(.1)); q[q==0]=1
yrs=(pd.Timestamp('2026-05-01')-pd.Timestamp('2019-01-01')).days/365.25
eff=[{'v':LAB.get(k,k),'e':round(float((np.exp(m.params[i+1]/s.scale_[i]*q[k]*4/yrs)-1)*100),1),'t':round(float(m.tvalues[i+1]),1),'new':k in NEWK} for i,k in enumerate(Xg.columns)]
out['eff_g']=sorted([e for e in eff if abs(e['t'])>=2],key=lambda e:-abs(e['e']))
cols=BASE+['ret2026','food2026']+NEW+['nb_reg','nb_pop']; Xd=t[cols]; yd=np.log((t.reg+.5)/pop*1000)
md=sm.OLS(yd,sm.add_constant(Xd)).fit(cov_type='HC1'); qd=Xd.quantile(.75)-Xd.quantile(.25); qd=qd.where(qd>0,Xd.quantile(.9)-Xd.quantile(.1)); qd[qd==0]=1
nm=lambda k:LAB.get(k.replace('2026','').replace('nb_reg','nb'),k)
out['eff_d']=sorted([{'v':nm(k),'e':round(float((np.exp(md.params[k]*qd[k])-1)*100),1),'t':round(float(md.tvalues[k]),1),'new':k in NEW or k.startswith('nb')} for k in cols if abs(md.tvalues[k])>=2],key=lambda e:-abs(e['e']))
# density score by town size (blend OLS+GB, F3), all SIRENE and register
def blend(tg,nbk):
    c=BASE+['ret2026','food2026']+NEW+[nbk,'nb_pop']; y=np.log((t[tg]+.5)/pop*1000).values; Xv=t[c].values; p=np.zeros(len(t))
    for g in np.unique(G):
        te=G==g; gb=HistGradientBoostingRegressor(max_iter=300,learning_rate=0.05,max_leaf_nodes=15,min_samples_leaf=20,l2_regularization=1.0,random_state=0)
        p[te]=(LinearRegression().fit(Xv[~te],y[~te]).predict(Xv[te])+gb.fit(Xv[~te],y[~te]).predict(Xv[te]))/2
    return y,p
r2=lambda a,b:1-((a-b)**2).sum()/((a-a.mean())**2).sum()
size=[]
for tg,nbk,lab in [('a_2026','nb_a_2026','All establishments (SIRENE)'),('reg','nb_reg','Approved schools (register)')]:
    y,p=blend(tg,nbk); row={'k':lab}
    for lo,hi,bl in [(5000,10000,'5–10k'),(10000,20000,'10–20k'),(20000,50000,'20–50k'),(50000,1e9,'50k+')]:
        mm=(pop>=lo)&(pop<hi); row[bl]=round(float(r2(y[mm],p[mm])),3); row['n'+bl]=int(mm.sum())
    size.append(row); print(row)
out['size']=size
json.dump(out,open(f'{R}/site_driving/data.json','w'),default=lambda o:None if (isinstance(o,float) and np.isnan(o)) else (o.item() if hasattr(o,'item') else str(o)),separators=(',',':'))
s=open(f'{R}/site_driving/data.json').read().replace('NaN','null'); open(f'{R}/site_driving/data.json','w').write(s)
tpl=f'{R}/site_driving/template.html'
if os.path.exists(tpl): open(f'{R}/site_driving/index.html','w').write(open(tpl).read().replace('__LABJS__',open(f'{R}/site_driving/lab.js').read()).replace('__DATA__',s)); print('page ok')
print(len(s)//1000,'KB data')
