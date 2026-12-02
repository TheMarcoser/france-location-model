import csv,json,numpy as np
D='/home/claude/barbershops/demographie2/';B='/home/claude/barbershops/'
age={r['code']:r for r in csv.DictReader(open(D+'age_dep.csv'))}
jobs={r['code']:r for r in csv.DictReader(open(D+'jobs_dep.csv'))}
inc={r['DEP']:r for r in csv.DictReader(open(B+'demographie/revenus_pauvrete_dep_2023.csv'))}
d=json.load(open('/home/claude/site/data.json'));dep={x['d']:x for x in d['dep']}
fd={x['code']:x for x in d['fonds'] if x['perimetre']=='Département'}
rows=[]
for c,x in dep.items():
    if len(c)!=2 or c not in age or not age[c]['share_65plus'] or not jobs.get(c,{}).get('jobs') or not inc.get(c,{}).get('mediane_niveau_vie_2023_eur'):continue
    a=age[c];rows.append(dict(d=c,n=x['n'],r=x['r'],o65=float(a['share_65plus']),y1539=float(a['share_15_24'])+float(a['share_25_39']),jpr=float(jobs[c]['jobs'])/x['p'],inc=int(inc[c]['mediane_niveau_vie_2023_eur'])/1000,pov=float(inc[c]['taux_pauvrete_2023_pct']),price=int(fd[c]['prix_median_eur'])/1000 if c in fd and int(fd[c]['ventes'])>=40 else None))
print('n',len(rows))
def corr(k1,k2,R=rows):
    R=[r for r in R if r[k1] is not None and r[k2] is not None];a=np.array([r[k1] for r in R]);b=np.array([r[k2] for r in R]);return round(np.corrcoef(a,b)[0,1],2),len(R)
for k in ['o65','y1539','jpr','inc','pov']:print('density ~',k,corr('r',k))
def ols(y,xs,R=rows):
    R=[r for r in R if r[y] is not None];X=np.column_stack([np.ones(len(R))]+[[r[k] for r in R] for k in xs]);Y=np.array([r[y] for r in R])
    b,res,_,_=np.linalg.lstsq(X,Y,rcond=None);pred=X@b;ss=((Y-pred)**2).sum();st=((Y-Y.mean())**2).sum();n,k=X.shape
    se=np.sqrt(np.diag(ss/(n-k)*np.linalg.inv(X.T@X)));return {nm:(round(bb,3),round(bb/s,1)) for nm,bb,s in zip(['const']+xs,b,se)},'R2',round(1-ss/st,2),'n',n
print('DENSITY model',ols('r',['o65','jpr','inc']))
print('DENSITY model+pov',ols('r',['o65','jpr','inc','pov']))
print('PRICE model',ols('price',['inc','r','o65','jpr']))
print('corr o65~inc',corr('o65','inc'),'o65~jpr',corr('o65','jpr'))
s=sorted(rows,key=lambda r:-r['o65']);print('oldest',[(r['n'],r['o65'],r['r']) for r in s[:5]],'youngest',[(r['n'],r['o65'],r['r']) for r in s[-5:]])
json.dump(rows,open('dep_demo.json','w'),ensure_ascii=False)
