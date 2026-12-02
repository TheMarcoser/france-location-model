import csv, json, collections, math
B='/home/claude/barbershops/'
ARR=lambda c: c.startswith('751') or c.startswith('6938') or (c.startswith('132') and c!='13200')
sal=[r for r in csv.DictReader(open(B+'bpe_equipements/coiffure_communes_2025_full.csv'))]
arr=[r for r in sal if ARR(r['code_insee'])]; sal=[r for r in sal if not ARR(r['code_insee'])]
print('dropped arrondissement rows',len(arr),'salons',sum(int(r['nombre_2025']) for r in arr))
S={r['code_insee']:int(r['nombre_2025']) for r in sal}
pop={r['code_commune']:r for r in csv.DictReader(open(B+'demographie/communes_population_2025.csv'))}
COM=lambda c:c[:3] in ('975','977','978','986','987','988','989')
com={}
for c,r in pop.items():
    if COM(c):continue
    com[c]={'n':r['nom'],'d':r['departement'],'p':int(r['population'] or 0),'s':S.get(c,0)}
miss=[c for c in S if c not in com];print('salon communes missing from pop file',miss)
tot_s=sum(S.values());tot_p=sum(v['p'] for v in com.values())
assert tot_s==sum(v['s'] for v in com.values())
print('TOTAL salons',tot_s,'pop',tot_p,'per10k',round(tot_s/tot_p*1e4,2),'res/salon',round(tot_p/tot_s))
# check against source's own dept ratios
src={}
for r in sal:
    if r['departement_pour_1000_habitants']:src[r['code_departement']]=float(r['departement_pour_1000_habitants'])
D=collections.defaultdict(lambda:{'s':0,'p':0})
for v in com.values():D[v['d']]['s']+=v['s'];D[v['d']]['p']+=v['p']
bad=[(d,round(D[d]['s']/D[d]['p']*1e3,3),src[d]) for d in src if abs(D[d]['s']/D[d]['p']*1e3-src[d])>0.01]
print('dept ratio mismatches vs source (>0.01/1000):',bad)
json.dump({'com':com},open('com_v2.json','w'),ensure_ascii=False)
