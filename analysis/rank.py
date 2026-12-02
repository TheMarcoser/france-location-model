import csv,json,math,statistics as st
B='/home/claude/barbershops/'
ARR=lambda c: c.startswith('751') or c.startswith('6938') or (c.startswith('132') and c!='13200')
sal={r['code_insee']:r for r in csv.DictReader(open(B+'bpe_equipements/coiffure_communes_2025_full.csv')) if not ARR(r['code_insee'])}
old={e['code']:e.get('population') for e in json.load(open('/tmp/dold/etalab-decoupage-administratif-0.7.0/package/data/communes.json')) if e.get('type')=='commune-actuelle'}
new={e['code']:e.get('population') for e in json.load(open('/tmp/dadl/package/data/communes.json')) if e.get('type')=='commune-actuelle'}
inc={r['DEP']:r for r in csv.DictReader(open(B+'demographie/revenus_pauvrete_dep_2023.csv'))}
el=json.load(open('el.json'));fd={x['code']:x for x in el['fonds'] if x['perimetre']=='Département'}
rows=[]
for v in el['villes']:
    c=v['code_commune'];s=sal.get(c)
    if not s or v['e']<30:continue
    p23=int(s['population_municipale_2023']);n=int(s['nombre_2025'])
    g=(new[c]/old[c])**(1/6)-1 if old.get(c) and new.get(c) else None
    d=s['code_departement'];i=inc.get(d,{})
    rows.append(dict(c=c,ville=v['ville'],dep=d,p=p23,n=n,rps=p23/n,el=v['e'],o=v['o'],f=v['f'],net=v['net_pct'],close=v['close_pct'],emp=v['emp_pct'],g=g*100 if g is not None else None,inc=int(i['mediane_niveau_vie_2023_eur']) if i.get('mediane_niveau_vie_2023_eur') else None,pov=float(i['taux_pauvrete_2023_pct']) if i.get('taux_pauvrete_2023_pct') else None,fonds=int(fd[d]['prix_median_eur']) if d in fd else None,fv=int(fd[d]['ventes']) if d in fd else None))
rows=[r for r in rows if r['g'] is not None and r['inc']]
print('cities scored',len(rows))
def z(k,f=lambda x:x):
    vals=[f(r[k]) for r in rows];m=st.mean(vals);sd=st.pstdev(vals)
    for r in rows:r['z_'+k]=(f(r[k])-m)/sd
z('rps',math.log);z('net');z('close');z('g');z('inc')
W={'rps':.30,'net':.20,'close':-.20,'g':.15,'inc':.15}
for r in rows:r['score']=sum(W[k]*r['z_'+k] for k in W);r['score_eq']=(r['z_rps']+r['z_net']-r['z_close']+r['z_g']+r['z_inc'])/5
rows.sort(key=lambda r:-r['score'])
for i,r in enumerate(rows[:15]):print(i+1,r['ville'],r['dep'],'rps',round(r['rps']),'net',r['net'],'close',r['close'],'g%/yr',round(r['g'],2),'inc',r['inc'],'pov',r['pov'],'emp',r['emp'],'fonds',r['fonds'],r['fv'],'score',round(r['score'],2),'eqrank',sorted(rows,key=lambda x:-x['score_eq']).index(r)+1)
print('bottom',[(r['ville'],round(r['score'],2)) for r in rows[-5:]])
json.dump(rows,open('rank.json','w'),ensure_ascii=False)
