import json,numpy as np,pandas as pd
t=pd.read_pickle('/home/claude/model/towns_multi.pkl')
cities=pd.read_csv('/home/claude/barbershops/demographie2/cities_99.csv',dtype=str)
PLM={'75056','69123','13055'}
arr=t[t.parent.astype(str).isin(PLM)&(t.com!=t.parent)].com.tolist()
units=[c for c in cities.code_commune if c not in PLM]+arr
u=t.set_index('com').loc[units].copy(); u['c']=u.index
print('units',len(u),'cities',len(units)-len(arr),'arr',len(arr))
# names
u['ville']=u['name']; u['dep']=u.dep_code.astype(str)
# model
u['p']=u['pop']; u['pred_n']=np.exp(u.oos_slim)*u.p/1000-0.5; u['gap_pct']=((u.pred_n-u.bpe)/u.bpe*100).round(1)
u['dens']=(u.bpe/u.p*1e4).round(2); u['pred']=(u.pred_n/u.p*1e4).round(2); u['rps']=(u.p/u.bpe).round()
# shops flows from SIRENE at raw commune/arrondissement code
m=pd.read_parquet('/home/claude/sirene_raw/coiffure_classified.parquet'); sh=m[m.place=='salon']
S=pd.Timestamp('2026-05-01');Y5=pd.Timestamp('2021-05-01');Y1=pd.Timestamp('2025-05-01')
def F(g):
    a21=((g.cre<Y5)&(~g.closed|(g.clo>=Y5))).sum();a25=((g.cre<Y1)&(~g.closed|(g.clo>=Y1))).sum();co=g[(g.cre>='2019-05-01')&(g.cre<Y5)]
    return dict(shops=int((~g.closed).sum()),shops21=int(a21),shops25=int(a25),sopen5=int(((g.cre>=Y5)&(g.cre<S)).sum()),sclose5=int((g.closed&(g.clo>=Y5)&(g.clo<S)).sum()),
      sopen1=int(((g.cre>=Y1)&(g.cre<S)).sum()),sclose1=int((g.closed&(g.clo>=Y1)&(g.clo<S)).sum()),scoh=int(len(co)),ssurv=float((~co.closed).mean()) if len(co) else np.nan,
      men_shops=int(((g.clientele=='men')&~g.closed).sum()))
G=sh.groupby('codeCommuneEtablissement')
fl=pd.DataFrame({c:F(G.get_group(c)) if c in G.groups else F(sh.iloc[:0]) for c in units}).T
for k in fl: u[k]=pd.to_numeric(fl[k])
# demographics
u['young']=((u.sh1524+u.sh2539)*100).round(1); u['o65']=(u.sh65*100).round(1); u['inc']=(u.med/1000).round(2); u['pov']=u.pov.round(1)
st=pd.read_csv('/home/claude/barbershops/demographie2/students_cities.csv',dtype={'code':str}).set_index('code').students
u['spr']=(u.c.map(st)/u.p*100).round(1); u.loc[u.spr<=0,'spr']=np.nan
# growth 2019->2022 current boundaries
def pops(v):
    c=json.load(open(f'/tmp/da/v{v}/package/data/communes.json')); out={}
    for x in c:
        if 'population' not in x: continue
        key=x['code'] if x.get('type') in ('commune-actuelle','arrondissement-municipal') else x.get('chefLieu') or x.get('commune')
        if key: out[key]=out.get(key,0)+x['population']
    return out
p19,p22=pops('2.3.1'),pops('5.3.0')
gf={x['c']:x['g_new'] for x in json.load(open('growth_fixed.json'))}
u['g']=[gf.get(c, ((p22[c]/p19[c])**(1/3)-1)*100 if c in p19 and c in p22 else np.nan) for c in u.c]
print('missing g',u.g.isna().sum(), u[u.c.str.startswith('751')][['ville','g']].head(4).values.tolist())
# derived + shrinkage
u['young_pop']=u.p*u.young/100; u['men_per10k_young']=u.men_shops/u.young_pop*1e4
u['shop_close5']=u.sclose5/u.shops21.clip(lower=1)*100; u['shop_net5']=(u.sopen5-u.sclose5)/u.shops21.clip(lower=1)*100
u['close']=(u.sclose1/u.shops25.clip(lower=1)*100).round(1); u['shop_net1']=(u.sopen1-u.sclose1)/u.shops25.clip(lower=1)*100
NS=0.646; u['ssurv_s']=(u.scoh*u.ssurv.fillna(NS)+30*NS)/(u.scoh+30)
K=150
for a,b,n in [('close5_s','shop_close5','shops21'),('net5_s','shop_net5','shops21'),('net1_s','shop_net1','shops25'),('close1_s','close','shops25')]:
    u[a]=(u[n]*u[b]+K*u[b].mean())/(u[n]+K)
Z=lambda x,sg=1:np.clip((x-x.mean())/x.std(),-2,2)*sg
Zd=pd.DataFrame(dict(room=0.6*Z(u.gap_pct)+0.4*Z(u.men_per10k_young,-1),survival=(Z(u.ssurv_s)+Z(u.close5_s,-1)+Z(u.close1_s,-1))/3,
 value=Z(np.log(u.inc)),young=(Z(u.young)+Z(u.spr.fillna(u.spr.median())))/2,growth=Z(u.g.fillna(u.g.median())),momentum=(Z(u.net5_s)+Z(u.net1_s))/2),index=u.index)
W=dict(room=.25,survival=.25,value=.20,young=.15,growth=.10,momentum=.05);keys=list(W)
u['score']=sum(W[k]*Zd[k] for k in W)
rng=np.random.default_rng(99);N=3000;R=np.zeros((N,len(u)))
for i in range(N):
    w=rng.dirichlet(np.ones(6)*3);sc=sum(wi*Zd[k].values for wi,k in zip(w,keys));R[i,np.argsort(-sc)]=np.arange(1,len(u)+1)
u['mean_rank']=R.mean(0);u['rank_p10']=np.percentile(R,10,0).astype(int);u['rank_p90']=np.percentile(R,90,0).astype(int);u['top5pct']=(R<=5).mean(0)*100;u['top10pct']=(R<=10).mean(0)*100
for k in Zd:u['z_'+k]=Zd[k].round(2)
u=u.sort_values('mean_rank').reset_index(drop=True);u['robust_rank']=u.index+1
old=pd.read_json('rank_final5.json',dtype={'c':str}).set_index('c').robust_rank
u['rank_prev']=u.c.map(old)
u['in_all_top12']=(u.robust_rank<=12)&(u.rank_prev.fillna(99)<=12)
u['is_arr']=u.c.isin(arr)
for _,x in u.head(15).iterrows(): print(x.robust_rank,x.ville,x.dep,round(x.mean_rank,1),x.rank_p10,'-',x.rank_p90,'prev',x.rank_prev,'gap',x.gap_pct,'shops',x.shops,'surv',round(x.ssurv,2) if x.ssurv==x.ssurv else None,x.scoh,'close1',x.close,'inc',x.inc,'young',x.young)
print('bottom',list(u.tail(6).ville))
print('arr ranks',u[u.is_arr][['ville','robust_rank']].head(10).values.tolist())
keep=['c','ville','dep','p','bpe','pred_n','gap_pct','dens','pred','rps','shops','shops21','shops25','sopen5','sclose5','sopen1','sclose1','scoh','ssurv','men_shops','young','o65','inc','pov','spr','g','close','men_per10k_young','ssurv_s','close5_s','close1_s','net5_s','net1_s','score','mean_rank','rank_p10','rank_p90','top5pct','top10pct','robust_rank','rank_prev','in_all_top12','is_arr']+['z_'+k for k in Zd]
u[keep].to_json('rank_arr.json',orient='records',force_ascii=False)
