"""Growth backtest for driving schools (SIRENE NAF 85.53Z, point-in-time stocks rebuilt from creation/closure dates).
Fit on data known at the start year, predict growth to the end year, leave-one-département-out. Compare with naive baselines.
Targets: all establishments (a_) and companies (c_, schools with premises)."""
import pandas as pd, numpy as np, json, os, sys, warnings; warnings.filterwarnings('ignore')
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from dcommon import load, BASE, NEW, R
from sklearn.linear_model import LinearRegression, RidgeCV
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.preprocessing import StandardScaler
from scipy.stats import spearmanr
t=load().reset_index(drop=True); G=t.dep_code.values; pop=t['pop'].values; U=t.unit.values==1
PER=[('2019','2023','2016'),('2016','2019',None),('2019','2026','2016'),('2022','2026','2019')]
def feats(tg,o,p,set_):
    X=pd.DataFrame({'ld':np.log((t[f'{tg}_{o}']+.5)/pop*1000)})
    if set_=='naive': return X
    if p: X['mom']=np.log((t[f'{tg}_{o}']+.5)/(t[f'{tg}_{p}']+.5))
    if set_=='momentum': return X
    X['nb']=t[f'nb_{tg}_{o}'] if f'nb_{tg}_{o}' in t else t[f'nb_a_{o}']
    X['ret']=t[f'ret{o}']; X['food']=t[f'food{o}']
    for k in BASE+NEW: X[k]=t[k]
    return X
def ols(X,y,Xt): return LinearRegression().fit(X,y).predict(Xt)
def ridge(X,y,Xt): s=StandardScaler().fit(X); return RidgeCV(alphas=np.logspace(-2,3,20)).fit(s.transform(X),y).predict(s.transform(Xt))
def hgb(X,y,Xt): return HistGradientBoostingRegressor(max_iter=250,learning_rate=0.04,max_leaf_nodes=12,min_samples_leaf=30,l2_regularization=1.0,random_state=0).fit(X,y).predict(Xt)
def lodo(X,y,f):
    p=np.zeros(len(y)); X=X.values
    for g in np.unique(G): te=G==g; p[te]=f(X[~te],y[~te],X[te])
    return p
r2=lambda a,b:1-((a-b)**2).sum()/((a-a.mean())**2).sum()
def q5(p,y):
    o=np.argsort(p); return [round(float((np.exp(y[o[int(q*len(o)/5):int((q+1)*len(o)/5)]].mean())-1)*100),1) for q in range(5)]
out=[]
for tg in ['a','c']:
    for o,e,p in PER:
        y=np.log((t[f'{tg}_{e}']+.5)/(t[f'{tg}_{o}']+.5)).values; row={'target':tg,'period':f'{o}-{e}'}
        P={}
        P['Naive: start density']=lodo(feats(tg,o,p,'naive'),y,ols)
        if p: P['Start density + momentum']=lodo(feats(tg,o,p,'momentum'),y,ols)
        X=feats(tg,o,p,'full'); P['OLS full']=lodo(X,y,ols); P['Ridge full']=lodo(X,y,ridge); P['Gradient boosting']=lodo(X,y,hgb)
        P['Blend ridge+GB']=(P['Ridge full']+P['Gradient boosting'])/2
        for m,pr in P.items():
            out.append({**row,'model':m,'r2':round(r2(y,pr),3),'rho141':round(spearmanr(pr[U],y[U]).correlation,3),'q_towns':q5(pr,y),'q_141':q5(pr[U],y[U])})
        print(tg,o,e,{m:out[-len(P)+i]['r2'] for i,m in enumerate(P)},flush=True)
D=pd.DataFrame(out); D.to_json(f'{R}/data/derived/driving/backtest.json',orient='records',indent=1)
pd.set_option('display.width',250); print(D.to_string())
