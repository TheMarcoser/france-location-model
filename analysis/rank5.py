import json,numpy as np,pandas as pd,math
f=json.load(open('final_rank.json'));R=pd.DataFrame(f['rows'])
c=pd.read_csv('/home/claude/barbershops/sirene/flows_cities_99.csv',dtype={'code':str})
d=R.merge(c,left_on='c',right_on='code')
d['open5r']=d.open5/d.active_2021*100;d['close5r']=d.close5/d.active_2021*100;d['net5r']=(d.open5-d.close5)/d.active_2021*100
d['open1r']=d.open1/d.active_2025*100;d['close1r']=d.close1/d.active_2025*100;d['net1r']=(d.open1-d.close1)/d.active_2025*100
d['barb_young']=d.barbers_active/(d.p*d.young/100)*1e4
C=lambda a,b:round(float(np.corrcoef(d[a],d[b])[0,1]),2)
print('SIRENE 1y close vs EL 1y close',C('close1r','close'),' net1 vs EL net',C('net1r','net'))
for k in ['inc','pov','o65','young','spr','gap_pct','g']:print(k,'~surv5',C(k,'surv5'),'~close5r',C(k,'close5r'),'~net5r',C(k,'net5r'))
print('gap~net5r',C('gap_pct','net5r'),'surv5 ~ close1r',C('surv5','close1r'),'close5r~close1(EL)',C('close5r','close'))
# shrink surv5 toward national mean by cohort size; close5r toward fitted mean
k=40;ms=0.57
d['surv5_s']=(d.cohort5*d.surv5+k*ms)/(d.cohort5+k)
k2=200;mc=d.close5r.mean();mn=d.net5r.mean()
d['close5_s']=(d.active_2021*d.close5r+k2*mc)/(d.active_2021+k2);d['net5_s']=(d.active_2021*d.net5r+k2*mn)/(d.active_2021+k2)
Zs=lambda s,sign=1:np.clip((s-s.mean())/s.std(),-2,2)*sign
Zd=pd.DataFrame(dict(room=0.7*Zs(d.gap_pct)+0.3*Zs(d.barb_young,-1),survival=0.6*Zs(d.surv5_s)+0.4*Zs(d.close5_s,-1),value=Zs(np.log(d.inc)),young=(Zs(d.young)+Zs(d.spr.fillna(d.spr.median())))/2,growth=Zs(d.g),momentum=0.7*Zs(d.net5_s)+0.3*Zs(d.net,1)))
W=dict(room=.25,survival=.25,value=.20,young=.15,growth=.10,momentum=.05)
keys=list(W);rng=np.random.default_rng(11);N=2000;ranks=np.zeros((N,len(d)))
for t in range(N):
    w=rng.dirichlet(np.ones(len(keys))*3);s=sum(wi*Zd[k_].values for wi,k_ in zip(w,keys));ranks[t,np.argsort(-s)]=np.arange(1,len(d)+1)
d['score']=sum(W[k_]*Zd[k_] for k_ in W);d['mean_rank']=ranks.mean(0);d['rank_p10']=np.percentile(ranks,10,0).astype(int);d['rank_p90']=np.percentile(ranks,90,0).astype(int)
d=d.sort_values('mean_rank').reset_index(drop=True);d['robust_rank']=d.index+1
for _,x in d.head(12).iterrows():print(x.robust_rank,x.ville,x.dep,'mean',round(x.mean_rank,1),x.rank_p10,'-',x.rank_p90,'| surv5',round(x.surv5*100),'(',int(x.cohort5),') close5',round(x.close5r,1),'net5',round(x.net5r,1),'net1',round(x.net1r,1),'barb',int(x.barbers_active),'barb/10k young',round(x.barb_young,1),'gap',x.gap_pct,'inc',x.inc)
print('bottom',list(d.tail(5).ville))
for z in Zd.columns:d['z_'+z]=Zd[z].reindex(d.index) if False else None
d.to_json('rank5.json',orient='records',force_ascii=False)
# store z properly
