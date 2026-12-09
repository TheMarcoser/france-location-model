import json,numpy as np,pandas as pd
t=pd.read_pickle('/home/claude/model/towns_multi.pkl')
t['pred_n']=np.exp(t.oos_slim)*t['pop']/1000-0.5; t['pred_in']=np.exp(t.fit_slim)*t['pop']/1000-0.5
t['city']=t.parent.astype(str)
g=t.groupby('city').agg(pred_n=('pred_n','sum'),pred_in=('pred_in','sum'),bpe=('bpe','sum'),pop=('pop','sum'))
d=pd.read_json('rank_final3.json',dtype={'c':str}); d['rank_v3']=d['robust_rank']; d4=pd.read_json('rank_final4.json',dtype={'c':str}).set_index('c'); d['rank_v4']=d.c.map(d4.robust_rank); d['gap_old']=d.gap_pct
d=d.join(g,on='c'); print('missing',d.pred_n.isna().sum())
d['gap_pct']=((d.pred_n-d.bpe)/d.bpe*100).round(1)
print('corr old/new gap',round(np.corrcoef(d.gap_old,d.gap_pct)[0,1],2))
y=np.log(d.bpe/d['pop']); print('R2 of new model on the 99 cities (out-of-sample):',round(1-np.sum((y-np.log(d.pred_n/d['pop']))**2)/np.sum((y-y.mean())**2),3),' in-sample:',round(1-np.sum((y-np.log(d.pred_in/d['pop']))**2)/np.sum((y-y.mean())**2),3))
Z=lambda x,sg=1:np.clip((x-x.mean())/x.std(),-2,2)*sg
Zd=pd.DataFrame(dict(room=0.6*Z(d.gap_pct)+0.4*Z(d.men_per10k_young,-1),
 survival=(Z(d.ssurv_s)+Z(d.close5_s,-1)+Z(d.close_s,-1))/3,
 value=Z(np.log(d.inc)),young=(Z(d.young)+Z(d.spr.fillna(d.spr.median())))/2,growth=Z(d.g),
 momentum=(Z(d.net5_s)+Z(d.net1_s)+Z(d.net))/3))
W=dict(room=.25,survival=.25,value=.20,young=.15,growth=.10,momentum=.05);keys=list(W)
d['score']=sum(W[k]*Zd[k] for k in W)
rng=np.random.default_rng(99);N=3000;ranks=np.zeros((N,len(d)))
for i in range(N):
    w=rng.dirichlet(np.ones(6)*3);sc=sum(wi*Zd[k].values for wi,k in zip(w,keys));ranks[i,np.argsort(-sc)]=np.arange(1,len(d)+1)
d['mean_rank']=ranks.mean(0);d['rank_p10']=np.percentile(ranks,10,0).astype(int);d['rank_p90']=np.percentile(ranks,90,0).astype(int);d['top5pct']=(ranks<=5).mean(0)*100;d['top10pct']=(ranks<=10).mean(0)*100
for k in Zd:d['z_'+k]=Zd[k].round(2)
d=d.sort_values('mean_rank').reset_index(drop=True);d['robust_rank']=d.index+1
d['in_all_top12']=(d.robust_rank<=12)&(d.rank_v1<=12)&(d.rank_v2<=12)&(d.rank_v3<=12)&(d.rank_v4<=12)
for _,x in d.head(12).iterrows():print(x.robust_rank,x.ville,x.dep,'mean',round(x.mean_rank,1),x.rank_p10,'-',x.rank_p90,'prev',x.rank_v3,'gap old',x.gap_old,'new',x.gap_pct,'consistent' if x.in_all_top12 else '')
print('bottom',list(d.tail(5).ville)); print('consistent',list(d[d.in_all_top12].ville))
print(d.sort_values('gap_pct',ascending=False)[['ville','gap_pct','gap_old']].head(8).to_string()); print(d.sort_values('gap_pct')[['ville','gap_pct','gap_old']].head(6).to_string())
d.to_json('rank_final5.json',orient='records',force_ascii=False)
