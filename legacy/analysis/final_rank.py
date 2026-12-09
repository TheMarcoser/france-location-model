import csv,json,numpy as np
D='/home/claude/barbershops/demographie2/'
r=json.load(open('city_model.json'))
st={x['code']:x for x in csv.DictReader(open(D+'students_cities.csv'))}
MISS={'75056','13055','69123','06004'}
for x in r:
    s=st.get(x['c']);x['spr']=None if (x['c'] in MISS or not s) else float(s['students'])/x['p']*100
    x['young']=x['y1539']
def fit(y,xs,R):
    X=np.column_stack([np.ones(len(R))]+[[x[k] for x in R] for k in xs]);Y=np.array([x[y] for x in R]);b=np.linalg.lstsq(X,Y,rcond=None)[0];P=X@b;n,k=X.shape;ss=((Y-P)**2).sum()
    se=np.sqrt(np.diag(ss/(n-k)*np.linalg.inv(X.T@X)));return b,{nm:(round(bb,3),round(bb/s,1)) for nm,bb,s in zip(['c']+xs,b,se)},round(1-ss/((Y-Y.mean())**2).sum(),2)
R1=[x for x in r if x['spr'] is not None]
xs=['o65','jpr','inc_c','pov_c','spr'];b,t,R2=fit('r',xs,R1);print('DENSITY w/ students',t,'R2',R2,'n',len(R1))
b0,t0,R20=fit('r',['o65','jpr','inc_c','pov_c'],r)
for x in r:
    x['pred']=(b[0]+sum(bb*x[k] for bb,k in zip(b[1:],xs))) if x['spr'] is not None else (b0[0]+sum(bb*x[k] for bb,k in zip(b0[1:],['o65','jpr','inc_c','pov_c'])))
    x['gap_pct']=(x['pred']-x['r'])/x['pred']*100;x['missing']=(x['pred']-x['r'])*x['p']/1e4
print('corr students~density',round(float(np.corrcoef([x['spr'] for x in R1],[x['r'] for x in R1])[0,1]),2))
bc,tc,R2c=fit('close',['inc_c','pov_c','o65'],r);print('CLOSURE model',tc,'R2',R2c)
mc=np.mean([x['close'] for x in r]);mn=np.mean([x['net'] for x in r]);K=60
for x in r:
    pc=bc[0]+bc[1]*x['inc_c']+bc[2]*x['pov_c']+bc[3]*x['o65'];w=x['el']/(x['el']+K)
    x['close_s']=w*x['close']+(1-w)*pc;x['net_s']=w*x['net']+(1-w)*mn;x['spr0']=x['spr'] if x['spr'] is not None else np.median([y['spr'] for y in R1])
import math
for x in r:x['linc']=math.log(x['inc_c'])
F={'gap_pct':1,'close_s':-1,'linc':1,'young':1,'spr0':1,'g':1,'net_s':1}
Z={}
for k in F:
    v=np.array([x[k] for x in r]);Z[k]=np.clip((v-v.mean())/v.std(),-2,2)*F[k]
Zd=dict(room=Z['gap_pct'],survival=Z['close_s'],value=Z['linc'],young=(Z['young']+Z['spr0'])/2,growth=Z['g'],momentum=Z['net_s'])
W=dict(room=.25,survival=.25,value=.20,young=.15,growth=.10,momentum=.05)
S=sum(W[k]*Zd[k] for k in W)
order=np.argsort(-S)
rng=np.random.default_rng(42);keys=list(W);top5=np.zeros(len(r));top10=np.zeros(len(r));N=2000
for _ in range(N):
    w=rng.dirichlet(np.ones(len(keys))*3);s=sum(wi*Zd[k] for wi,k in zip(w,keys));o=np.argsort(-s);top5[o[:5]]+=1;top10[o[:10]]+=1
out=[]
for rank,i in enumerate(order[:15]):
    x=r[i];print(rank+1,x['ville'],x['dep'],'S',round(float(S[i]),2),'top10%',round(top10[i]/N*100),'top5%',round(top5[i]/N*100),'| rps',round(x['rps']),'dens',round(x['r'],1),'pred',round(x['pred'],1),'gap%',round(x['gap_pct']),'close',x['close'],'close_s',round(x['close_s'],1),'inc',x['inc_c'],'pov',x['pov_c'],'young',round(x['young'],1),'stud%',None if x['spr'] is None else round(x['spr'],1),'g',round(x['g'],2),'net',x['net'],'emp',x['emp'])
for rank,i in enumerate(order):
    x=r[i];out.append(dict(rank=rank+1,c=x['c'],ville=x['ville'],dep=x['dep'],p=x['p'],n=x['n'],rps=round(x['rps']),dens=round(x['r'],2),pred=round(x['pred'],2),gap_pct=round(x['gap_pct'],1),missing=round(x['missing']),o=x['o'],f=x['f'],el=x['el'],net=x['net'],close=x['close'],close_s=round(x['close_s'],1),inc=x['inc_c'],pov=x['pov_c'],o65=x['o65'],young=round(x['young'],1),spr=None if x['spr'] is None else round(x['spr'],1),jpr=round(x['jpr'],2),g=round(x['g'],2),emp=x['emp'],fonds=x['fonds'],score=round(float(S[i]),2),top10=round(top10[i]/N*100),top5=round(top5[i]/N*100),z={k:round(float(Zd[k][i]),2) for k in Zd}))
json.dump(dict(rows=out,density_model=t,density_r2=R2,closure_model=tc,closure_r2=R2c,weights=W),open('final_rank.json','w'),ensure_ascii=False)
print('last',[ (x['ville'],x['rank']) for x in out[-5:]])
ranks=np.zeros((N,len(r)))
rng=np.random.default_rng(7)
for t_ in range(N):
    w=rng.dirichlet(np.ones(len(keys))*3);s=sum(wi*Zd[k] for wi,k in zip(w,keys));ranks[t_,np.argsort(-s)]=np.arange(1,len(r)+1)
med=np.median(ranks,0);p10=np.percentile(ranks,10,0);p90=np.percentile(ranks,90,0);avg=ranks.mean(0)
od=np.argsort(avg)
print('ROBUST ORDER (mean rank over 2000 weightings)')
for j,i in enumerate(od[:10]):print(j+1,r[i]['ville'],'mean',round(avg[i],1),'median',med[i],'80% range',int(p10[i]),'-',int(p90[i]),'base#',int(np.where(order==i)[0][0])+1)
fr=json.load(open('final_rank.json'))
m={x['c']:x for x in fr['rows']}
for j,i in enumerate(od):
    m[r[i]['c']].update(robust_rank=j+1,mean_rank=round(float(avg[i]),1),rank_p10=int(p10[i]),rank_p90=int(p90[i]))
fr['rows']=sorted(m.values(),key=lambda x:x['robust_rank']);json.dump(fr,open('final_rank.json','w'),ensure_ascii=False)
