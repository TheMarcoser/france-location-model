"""Model tournament for driving schools. Every score is out of sample: leave-one-département-out (96 folds).
Targets: log density per 1,000 residents of 5 counts. Feature sets F0-F4. Models: OLS, ridge, lasso (inner CV), Poisson and
negative-binomial GLMs on counts with a log-population offset, gradient boosting, random forest, and two blends.
Scores: R² on the 2,198 towns, on the 141 ranked markets, and on the 99 cities (arrondissements summed to their city)."""
import pandas as pd, numpy as np, json, os, sys, time, warnings; warnings.filterwarnings('ignore')
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from dcommon import load, BASE, NEW, R
from sklearn.linear_model import LinearRegression, RidgeCV, LassoCV
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.preprocessing import StandardScaler
import statsmodels.api as sm
t=load().reset_index(drop=True); G=t.dep_code.values; pop=t['pop'].values
T={'a_2026':'All SIRENE (May 2026)','c_2026':'Companies (SIRENE)','bpe':'BPE 2025','reg':'Official register','cand':'Test candidates'}
NB={'a_2026':'nb_a_2026','c_2026':'nb_c_2026','bpe':'nb_bpe_driving_school','reg':'nb_reg','cand':'nb_cand'}
EXTRA=['pov','cadres','ouvriers','sh_appt','movers','lrent','colleges','sh2539','sh80']
def fsets(tg): R0=['ret2026','food2026']; return {'F0 population only':['lpop'],'F1 barbershop model':BASE+R0,'F2 + driving variables':BASE+R0+NEW,
    'F3 + neighbouring towns':BASE+R0+NEW+[NB[tg],'nb_pop'],'F4 everything':BASE+R0+NEW+[NB[tg],'nb_pop']+EXTRA}
def ols(X,y,Xt): return LinearRegression().fit(X,y).predict(Xt)
def ridge(X,y,Xt): s=StandardScaler().fit(X); return RidgeCV(alphas=np.logspace(-2,3,20)).fit(s.transform(X),y).predict(s.transform(Xt))
def lasso(X,y,Xt): s=StandardScaler().fit(X); return LassoCV(cv=5,alphas=30,max_iter=5000).fit(s.transform(X),y).predict(s.transform(Xt))
def hgb(X,y,Xt): return HistGradientBoostingRegressor(max_iter=300,learning_rate=0.05,max_leaf_nodes=15,min_samples_leaf=20,l2_regularization=1.0,random_state=0).fit(X,y).predict(Xt)
def rf(X,y,Xt): return RandomForestRegressor(n_estimators=200,min_samples_leaf=5,max_features=0.4,n_jobs=-1,random_state=0).fit(X,y).predict(Xt)
def glm(fam):
    def f(X,y,Xt,cnt,off,offt):
        s=StandardScaler().fit(X); A=sm.add_constant(s.transform(X)); At=sm.add_constant(s.transform(Xt),has_constant='add')
        m=sm.GLM(cnt,A,family=fam,offset=off).fit(); return np.log((np.exp(At@m.params+offt)+0.5)/np.exp(offt)*1000)  # back to log density
    return f
LOG={'OLS':ols,'Ridge':ridge,'Lasso':lasso,'Gradient boosting':hgb,'Random forest':rf}
CNT={'Poisson':glm(sm.families.Poisson()),'Negative binomial':glm(sm.families.NegativeBinomial(alpha=0.15))}
def lodo(tg,cols,models):
    cnt=t[tg].values.astype(float); y=np.log((cnt+0.5)/pop*1000); X=t[cols].values.astype(float); off=np.log(pop)
    out={m:np.zeros(len(t)) for m in models}
    for g in np.unique(G):
        te=G==g; tr=~te
        for m in models:
            if m in LOG: out[m][te]=LOG[m](X[tr],y[tr],X[te])
            else: out[m][te]=CNT[m](X[tr],y[tr],X[te],cnt[tr],off[tr],off[te])
    if 'OLS' in out and 'Gradient boosting' in out: out['Blend OLS+GB']=(out['OLS']+out['Gradient boosting'])/2
    if all(k in out for k in ['Ridge','Gradient boosting','Negative binomial']): out['Blend ridge+GB+NB']=(out['Ridge']+out['Gradient boosting']+out['Negative binomial'])/3
    return y,out
def r2(a,b): return 1-((a-b)**2).sum()/((a-a.mean())**2).sum()
U=t.unit.values==1; key=t.city99.where(t.city99!='',t.com).values
def scores(tg,y,p):
    cnt=t[tg].values.astype(float); e=np.exp(p)*pop/1000
    d=pd.DataFrame({'k':key[U],'e':e[U],'n':cnt[U],'p':pop[U]}).groupby('k').sum()
    return {'towns':round(r2(y,p),3),'markets141':round(r2(y[U],p[U]),3),'cities99':round(r2(np.log((d.n+.5)/d.p*1000),np.log(d.e/d.p*1000)),3),
            'rmse':round(float(np.sqrt(((y-p)**2).mean())),3)}
res=[]; ALL=list(LOG)+list(CNT)
for tg in T:
    for fs,cols in fsets(tg).items():
        ms=ALL if fs!='F0 population only' else ['OLS']
        t0=time.time(); y,out=lodo(tg,cols,ms)
        for m,p in out.items(): res.append({'target':tg,'fset':fs,'model':m,'k':len(cols),**scores(tg,y,p)})
        print(tg,fs,f'{time.time()-t0:.0f}s',{m:res[-len(out)+i]['towns'] for i,m in enumerate(out)},flush=True)
D=pd.DataFrame(res); os.makedirs(f'{R}/data/derived/driving',exist_ok=True); D.to_csv(f'{R}/data/derived/driving/model_tournament.csv',index=False)
pd.set_option('display.width',220)
for tg in T: print('\n',T[tg]); print(D[D.target==tg].pivot_table(index='model',columns='fset',values='towns').round(3).to_string())
print(D.sort_values('towns',ascending=False).groupby('target').head(3).to_string())
