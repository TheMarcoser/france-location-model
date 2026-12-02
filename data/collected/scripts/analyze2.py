import csv, json, collections, math
B='/home/claude/barbershops/'
agg=json.load(open('salons_by_commune.json'))
pop={r['code_commune']:r for r in csv.DictReader(open(B+'demographie/communes_population_2025.csv'))}
deps={r['DEP']:r for r in csv.DictReader(open(B+'demographie/departements_reference.csv'))}
fil={r['DEP']:r for r in csv.DictReader(open(B+'demographie/filosofi2021_dep_med_pauvrete.csv'))}
geo=json.load(open('com_geo.json'))
# commune table: all communes from pop file (2025 COG); population from pop file; salons from agg
com={}
for c,r in pop.items():
    p=int(r['population'] or 0); s=agg.get(c,{}).get('s',0)
    com[c]={'n':r['nom'],'d':r['departement'],'p':p,'s':s}
unmatched=[c for c in agg if c not in com]
print('salon communes not in pop file:',len(unmatched),sum(agg[c]['s'] for c in unmatched))
for c in unmatched:  # keep them with their own pop
    com[c]={'n':c,'d':c[:3] if c.startswith('97') else c[:2],'p':agg[c]['p'],'s':agg[c]['s']}
tot_s=sum(v['s'] for v in com.values()); tot_p=sum(v['p'] for v in com.values())
print('total salons',tot_s,'pop',tot_p,'per 10k',round(tot_s/tot_p*1e4,2))
# deserts
no=[v for v in com.values() if v['s']==0]
print('communes without salon',len(no),'of',len(com),'pop in them',sum(v['p'] for v in no),round(sum(v['p'] for v in no)/tot_p*100,1),'%')
# size classes
cls=[(0,500),(500,1000),(1000,2000),(2000,5000),(5000,10000),(10000,20000),(20000,50000),(50000,100000),(100000,10**8)]
sizes=[]
for a,b in cls:
    g=[v for v in com.values() if a<=v['p']<b]
    s=sum(v['s'] for v in g);p=sum(v['p'] for v in g)
    sizes.append({'cls':f'{a}-{b}','communes':len(g),'with_salon_pct':round(sum(1 for v in g if v['s'])/len(g)*100,1),'salons':s,'per10k':round(s/p*1e4,2) if p else None})
for x in sizes:print(x)
# departements
D=collections.defaultdict(lambda:{'s':0,'p':0})
for v in com.values(): D[v['d']]['s']+=v['s'];D[v['d']]['p']+=v['p']
dep=[]
for d,v in D.items():
    if d not in deps: continue
    f=fil.get(d,{})
    med=f.get('MED_SL_2021_EUR_AN');pr=f.get('PR_MD60_2021_PCT')
    dep.append({'d':d,'n':deps[d]['NOM_DEP'],'s':v['s'],'p':v['p'],'r':round(v['s']/v['p']*1e4,2) if v['p'] else None,'med':int(med) if med else None,'pov':float(pr) if pr else None})
dep.sort(key=lambda x:-(x['r'] or 0))
print('top',[(x['n'],x['r']) for x in dep[:8]]);print('bottom',[(x['n'],x['r']) for x in dep[-8:]])
def corr(xs,ys):
    n=len(xs);mx=sum(xs)/n;my=sum(ys)/n
    return sum((a-mx)*(b-my) for a,b in zip(xs,ys))/math.sqrt(sum((a-mx)**2 for a in xs)*sum((b-my)**2 for b in ys))
m=[x for x in dep if x['med'] and x['r'] and not x['d'].startswith('97')]
print('corr density~median income',round(corr([x['r'] for x in m],[x['med'] for x in m]),2), 'n',len(m))
m2=[x for x in m if x['pov']]
print('corr density~poverty',round(corr([x['r'] for x in m2],[x['pov'] for x in m2]),2))
# cities >=20k
big=sorted([dict(c=c,**v,r=round(v['s']/v['p']*1e4,2)) for c,v in com.items() if v['p']>=20000],key=lambda x:-x['r'])
print('big cities n',len(big));print('top',[(x['n'],x['d'],x['r']) for x in big[:10]]);print('bottom',[(x['n'],x['d'],x['r']) for x in big[-10:]])
json.dump({'com':com,'dep':dep,'sizes':sizes,'big':big,'tot':{'s':tot_s,'p':tot_p,'no_salon_communes':len(no),'communes':len(com),'no_salon_pop':sum(v['p'] for v in no)}},open('analysis.json','w'),ensure_ascii=False)
