import json,numpy as np,pandas as pd
R=pd.DataFrame(json.load(open('final_rank.json'))['rows'])
s=pd.read_csv('/home/claude/barbershops/sirene/shops_cities_99.csv',dtype={'code':str})
d=R.merge(s,left_on='c',right_on='code')
d['young_pop']=d.p*d.young/100
d['men_per10k_young']=d.men_shops/d.young_pop*1e4
d['shop_close5']=d.sclose5/d.shops21*100;d['shop_net5']=(d.sopen5-d.sclose5)/d.shops21*100;d['shop_net1']=(d.sopen1-d.sclose1)/d.shops25*100
d['shops_per10k']=d.shops/d.p*1e4
NS=0.646
d['ssurv_s']=(d.scoh*d.ssurv.fillna(NS)+30*NS)/(d.scoh+30)
K=150;d['close5_s']=(d.shops21*d.shop_close5+K*d.shop_close5.mean())/(d.shops21+K);d['net5_s']=(d.shops21*d.shop_net5+K*d.shop_net5.mean())/(d.shops21+K);d['net1_s']=(d.shops25*d.shop_net1+K*d.shop_net1.mean())/(d.shops25+K)
C=lambda a,b:round(float(np.corrcoef(d[a],d[b])[0,1]),2)
print('checks: men_per10k_young~inc',C('men_per10k_young','inc'),'~young',C('men_per10k_young','young'),'| ssurv_s~inc',C('ssurv_s','inc'),'~pov',C('ssurv_s','pov'),'| close5_s~pov',C('close5_s','pov'),'~inc',C('close5_s','inc'))
Z=lambda x,sg=1:np.clip((x-x.mean())/x.std(),-2,2)*sg
Zd=pd.DataFrame(dict(room=0.6*Z(d.gap_pct)+0.4*Z(d.men_per10k_young,-1),survival=0.6*Z(d.ssurv_s)+0.4*Z(d.close5_s,-1),value=Z(np.log(d.inc)),young=(Z(d.young)+Z(d.spr.fillna(d.spr.median())))/2,growth=Z(d.g),momentum=0.6*Z(d.net5_s)+0.4*Z(d.net1_s)))
W=dict(room=.25,survival=.25,value=.20,young=.15,growth=.10,momentum=.05);keys=list(W)
d['score']=sum(W[k]*Zd[k] for k in W)
rng=np.random.default_rng(2026);N=3000;ranks=np.zeros((N,len(d)))
for t in range(N):
    w=rng.dirichlet(np.ones(6)*3);sc=sum(wi*Zd[k].values for wi,k in zip(w,keys));ranks[t,np.argsort(-sc)]=np.arange(1,len(d)+1)
d['mean_rank']=ranks.mean(0);d['rank_p10']=np.percentile(ranks,10,0).astype(int);d['rank_p90']=np.percentile(ranks,90,0).astype(int);d['top5pct']=(ranks<=5).mean(0)*100
for k in Zd:d['z_'+k]=Zd[k].round(2)
d=d.sort_values('mean_rank').reset_index(drop=True);d['robust_rank']=d.index+1
d['base_rank']=d.score.rank(ascending=False).astype(int)
for _,x in d.head(12).iterrows():print(x.robust_rank,x.ville,x.dep,'mean',round(x.mean_rank,1),x.rank_p10,'-',x.rank_p90,'top5%',round(x.top5pct),'base',x.base_rank,'| shops',x.shops,'men',x.men_shops,'men/10k young',round(x.men_per10k_young,1),'surv',round(x.ssurv_s*100),'(n',x.scoh,') close5',round(x.shop_close5,1),'net5',round(x.shop_net5,1),'net1',round(x.shop_net1,1),'gap',x.gap_pct,'inc',x.inc)
print('bottom',list(d.tail(5).ville))
print('NAT men per 10k young', round(5032/ (68.35e6*0.31)*1e4,1))
d.drop(columns=['z']).to_json('rank_final2.json',orient='records',force_ascii=False)
