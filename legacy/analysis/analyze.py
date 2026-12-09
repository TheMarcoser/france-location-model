import csv, json, statistics as st, collections
B='/home/claude/barbershops/'
sal=list(csv.DictReader(open(B+'bpe_equipements/coiffure_communes_2025_full.csv')))
pop={r['code_commune']:r for r in csv.DictReader(open(B+'demographie/communes_population_2025.csv'))}
deps={r.get('DEP') or r.get('dep'):r for r in csv.DictReader(open(B+'demographie/departements_reference.csv'))}
fil={r.get('DEP') or r.get('CODGEO') or list(r.values())[0]:r for r in csv.DictReader(open(B+'demographie/filosofi2021_dep_med_pauvrete.csv'))}
print(list(sal[0].keys())); print(list(next(iter(deps.values())).items())[:6]); print(list(next(iter(fil.values())).items()))
PARENT=lambda c: '75056' if c.startswith('751') else '69123' if c.startswith('6938') else '13055' if c.startswith('132') else c
agg=collections.defaultdict(lambda:{'s':0,'p':0})
for r in sal:
    c=PARENT(r['code_insee']); agg[c]['s']+=int(r['nombre_2025'])
    if r['population_municipale_2023']: agg[c]['p']+=int(r['population_municipale_2023'])
print('aggregated communes with salons', len(agg), 'salons', sum(v['s'] for v in agg.values()))
json.dump({k:v for k,v in agg.items()}, open('salons_by_commune.json','w'))
