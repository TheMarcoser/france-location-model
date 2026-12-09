import json,numpy as np,pandas as pd
d=pd.read_json('rank_final2.json',dtype={'c':str})
old=pd.DataFrame(json.load(open('final_rank.json'))['rows'])[['c','robust_rank']].assign(c=lambda x:x.c.astype(str).str.zfill(5)).rename(columns={'robust_rank':'rank_v1'})
d=d.drop(columns=[c for c in d.columns if c.startswith('z_')]).merge(old,on='c')
d['rank_v2']=d['robust_rank']
Z=lambda x,sg=1:np.clip((x-x.mean())/x.std(),-2,2)*sg
Zd=pd.DataFrame(dict(room=0.6*Z(d.gap_pct)+0.4*Z(d.men_per10k_young,-1),
 survival=(Z(d.ssurv_s)+Z(d.close5_s,-1)+Z(d.close_s,-1))/3,
 value=Z(np.log(d.inc)),young=(Z(d.young)+Z(d.spr.fillna(d.spr.median())))/2,growth=Z(d.g),
 momentum=(Z(d.net5_s)+Z(d.net1_s)+Z(d.net))/3))
W=dict(room=.25,survival=.25,value=.20,young=.15,growth=.10,momentum=.05);keys=list(W)
d['score']=sum(W[k]*Zd[k] for k in W)
rng=np.random.default_rng(99);N=3000;ranks=np.zeros((N,len(d)))
for t in range(N):
    w=rng.dirichlet(np.ones(6)*3);sc=sum(wi*Zd[k].values for wi,k in zip(w,keys));ranks[t,np.argsort(-sc)]=np.arange(1,len(d)+1)
d['mean_rank']=ranks.mean(0);d['rank_p10']=np.percentile(ranks,10,0).astype(int);d['rank_p90']=np.percentile(ranks,90,0).astype(int);d['top5pct']=(ranks<=5).mean(0)*100;d['top10pct']=(ranks<=10).mean(0)*100
for k in Zd:d['z_'+k]=Zd[k].round(2)
d=d.sort_values('mean_rank').reset_index(drop=True);d['robust_rank']=d.index+1
d['in_all_top12']=(d.robust_rank<=12)&(d.rank_v1<=12)&(d.rank_v2<=12)
for _,x in d.head(15).iterrows():print(x.robust_rank,x.ville,x.dep,'mean',round(x.mean_rank,1),x.rank_p10,'-',x.rank_p90,'top10%',round(x.top10pct),'v1',x.rank_v1,'v2',x.rank_v2,'consistent' if x.in_all_top12 else '','| surv',round(x.ssurv_s*100),'n',x.scoh,'close5',round(x.shop_close5,1),'EL close',x.close,'net5',round(x.shop_net5,1),'men/10ky',round(x.men_per10k_young,1),'gap',x.gap_pct,'inc',x.inc,'young',x.young,'g',x.g)
print('bottom',list(d.tail(5).ville))
d.to_json('rank_final3.json',orient='records',force_ascii=False)
