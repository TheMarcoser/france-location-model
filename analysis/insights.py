import csv, json, collections, math, statistics as st
B='/home/claude/barbershops/'
com=json.load(open('com_v2.json'))['com']
deps={r['DEP']:r['NOM_DEP'] for r in csv.DictReader(open(B+'demographie/departements_reference.csv'))}
fil={r['DEP']:r for r in csv.DictReader(open(B+'demographie/filosofi2021_dep_med_pauvrete.csv'))}
tot_s=sum(v['s'] for v in com.values());tot_p=sum(v['p'] for v in com.values());nat=tot_s/tot_p*1e4
out={'tot':{'s':tot_s,'p':tot_p,'r':round(nat,2),'rps':round(tot_p/tot_s),'communes':len(com),'zero':sum(1 for v in com.values() if not v['s']),'zero_pop':sum(v['p'] for v in com.values() if not v['s'])}}
print(out['tot'], 'zero share',round(out['tot']['zero']/out['tot']['communes']*100,1),'zero pop share',round(out['tot']['zero_pop']/tot_p*100,1))
# dept
D=collections.defaultdict(lambda:{'s':0,'p':0})
for v in com.values():D[v['d']]['s']+=v['s'];D[v['d']]['p']+=v['p']
dep=[]
for d,v in D.items():
    f=fil.get(d,{});dep.append({'d':d,'n':deps.get(d,d),'s':v['s'],'p':v['p'],'r':round(v['s']/v['p']*1e4,2) if v['p'] else None,'med':int(f['MED_SL_2021_EUR_AN']) if f.get('MED_SL_2021_EUR_AN') else None,'pov':float(f['PR_MD60_2021_PCT']) if f.get('PR_MD60_2021_PCT') else None})
dep.sort(key=lambda x:-(x['r'] or 0));out['dep']=dep
print('TOP dep',[(x['n'],x['r']) for x in dep[:10]]);print('BOTTOM dep',[(x['n'],x['r']) for x in dep[-10:]])
def corr(a,b):
    n=len(a);ma=sum(a)/n;mb=sum(b)/n;return sum((x-ma)*(y-mb) for x,y in zip(a,b))/math.sqrt(sum((x-ma)**2 for x in a)*sum((y-mb)**2 for y in b))
m=[x for x in dep if x['med'] and x['r'] and len(x['d'])==2];m2=[x for x in m if x['pov'] is not None]
out['corr_inc']=round(corr([x['r'] for x in m],[x['med'] for x in m]),2);out['corr_pov']=round(corr([x['r'] for x in m2],[x['pov'] for x in m2]),2);out['corr_n']=len(m)
print('corr income',out['corr_inc'],'pov',out['corr_pov'],len(m),len(m2))
idf=['75','92','93','94','77','78','91','95'];print('IDF',[(x['n'],x['r']) for x in dep if x['d'] in idf])
# size classes
cls=[(0,500),(500,1000),(1000,2000),(2000,5000),(5000,10000),(10000,20000),(20000,50000),(50000,100000),(100000,10**8)]
sz=[]
for a,b in cls:
    g=[v for v in com.values() if a<=v['p']<b];s=sum(v['s'] for v in g);p=sum(v['p'] for v in g)
    sz.append({'a':a,'b':b,'n':len(g),'with':round(sum(1 for v in g if v['s'])/len(g)*100,1),'s':s,'r':round(s/p*1e4,2)})
out['sizes']=sz;[print(x) for x in sz]
# towns >=20k: rank
big=[dict(c=c,**v,r=round(v['s']/v['p']*1e4,2),rps=round(v['p']/v['s']) if v['s'] else None) for c,v in com.items() if v['p']>=20000]
big.sort(key=lambda x:-x['r']);out['big']=big
print('n big',len(big));print('TOP big',[(x['n'],x['d'],x['r']) for x in big[:12]]);print('BOTTOM big metro',[(x['n'],x['d'],x['r'],x['rps']) for x in big if len(x['d'])==2][-15:])
# opportunity: metro towns 10k-100k with lowest density (most residents per salon)
opp=[x for x in big if len(x['d'])==2]
# communes >= 2000 with zero salons
z2=sorted([dict(c=c,**v) for c,v in com.items() if v['p']>=2000 and v['s']==0],key=lambda x:-x['p'])
out['zero2k']=z2;print('communes >=2000 without salon',len(z2),[(x['n'],x['d'],x['p']) for x in z2[:12]])
# 5k+ with 1 salon
one5=sorted([dict(c=c,**v) for c,v in com.items() if v['p']>=5000 and v['s']<=2],key=lambda x:-x['p']);print('5k+ with <=2 salons',len(one5),[(x['n'],x['d'],x['p'],x['s']) for x in one5[:10]])
out['low5k']=one5
# spotlights
for c in ['14118','86194','75056','13055','69123','31555','33063','44109','59350','67482','06088','34172','35238','30189']:
    v=com[c];print('spot',v['n'],v['s'],v['p'],round(v['s']/v['p']*1e4,2),round(v['p']/v['s']))
json.dump(out,open('insights.json','w'),ensure_ascii=False)
