import csv,json,numpy as np,math
D='/home/claude/barbershops/demographie2/'
r=json.load(open('rank2.json'))
age={x['code']:x for x in csv.DictReader(open(D+'age_cities.csv'))}
jobs={x['code']:x for x in csv.DictReader(open(D+'jobs_cities.csv'))}
inc={x['code_commune']:x for x in csv.DictReader(open(D+'income_cities_2023.csv'))}
bad=[]
for x in r:
    a=age.get(x['c']);j=jobs.get(x['c']);i=inc.get(x['c'])
    if not(a and j and i):bad.append(x['ville']);continue
    s=sum(float(a[k]) for k in a if k.startswith('share_'))
    x['agesum']=s;x['o65']=float(a['share_65plus']);x['y1539']=float(a['share_15_24'])+float(a['share_25_39'])
    x['jpr']=float(j['jobs'])/x['p'];x['inc_c']=int(i['median_niveau_vie_eur'])/1000;x['pov_c']=float(i['taux_pauvrete_pct']);x['r']=x['n']/x['p']*1e4
print('missing',bad);r=[x for x in r if 'o65' in x]
print('n',len(r),'age sums',round(min(x['agesum'] for x in r),1),round(max(x['agesum'] for x in r),1))
C=lambda k1,k2:round(float(np.corrcoef([x[k1] for x in r],[x[k2] for x in r])[0,1]),2)
for k in ['o65','y1539','jpr','inc_c','pov_c']:print('density~',k,C('r',k),' net~',k,C('net',k),' close~',k,C('close',k),' emp~',k,C('emp',k))
def ols(y,xs):
    X=np.column_stack([np.ones(len(r))]+[[x[k] for x in r] for k in xs]);Y=np.array([x[y] for x in r]);b=np.linalg.lstsq(X,Y,rcond=None)[0];P=X@b;ss=((Y-P)**2).sum();st=((Y-Y.mean())**2).sum();n,k=X.shape
    se=np.sqrt(np.diag(ss/(n-k)*np.linalg.inv(X.T@X)));return b,P,{nm:(round(bb,3),round(bb/s,1)) for nm,bb,s in zip(['c']+xs,b,se)},round(1-ss/st,2)
for xs in [['o65'],['o65','jpr'],['o65','jpr','inc_c'],['o65','jpr','inc_c','pov_c']]:
    b,P,t,R2=ols('r',xs);print('MODEL',xs,t,'R2',R2)
b,P,t,R2=ols('r',['o65','jpr','inc_c','pov_c'])
for x,p in zip(r,P):x['pred']=p;x['gap']=p-x['r'];x['missing']=(p-x['r'])*x['p']/1e4
print('gap~net',C('gap','net'),'gap~close',C('gap','close'),'gap~open',round(float(np.corrcoef([x['gap'] for x in r],[x['o']/x['el'] for x in r])[0,1]),2))
s=sorted(r,key=lambda x:-x['gap'])
print('BIGGEST GAPS');[print(' ',x['ville'],x['dep'],'actual',round(x['r'],1),'pred',round(x['pred'],1),'missing',round(x['missing']),'o65',x['o65'],'jpr',round(x['jpr'],2),'inc',x['inc_c'],'net',x['net'],'close',x['close']) for x in s[:12]]
print('MOST OVERSUPPLIED');[print(' ',x['ville'],round(x['r'],1),round(x['pred'],1),round(x['missing'])) for x in s[-6:]]
json.dump(r,open('city_model.json','w'),ensure_ascii=False)
