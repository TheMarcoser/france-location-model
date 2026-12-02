import json, glob, re, csv
D='/tmp/claude-tool-results/373897bf-8abf-534a-a227-432f2f9cd234/'
rows={}
pages=set()
for f in glob.glob(D+'toolu_*.json'):
    try:
        data=json.load(open(f,encoding='utf-8'))
    except Exception:
        continue
    if not isinstance(data,list) or not data or 'Resource ID: dce0547e' not in data[0].get('text',''):
        continue
    txt=data[0]['text']
    m=re.search(r'Retrieved: \d+ row\(s\) from page (\d+)',txt)
    if m: pages.add(int(m.group(1)))
    for blk in re.split(r'\n\s+Row \d+:\n',txt)[1:]:
        d={}
        for line in blk.split('\n'):
            mm=re.match(r'^\s{4}(\w+): ?(.*)$',line)
            if mm: d[mm.group(1)]=mm.group(2).strip()
            elif line.strip()=='' : break
        if '__id' in d: rows[int(d['__id'])]=d
cols=['__id','code_insee','commune','code_departement','code_type','type_activite','nombre_2025','population_municipale_2023','nombre_pour_1000_habitants','departement_pour_1000_habitants','france_pour_1000_habitants']
out='/home/claude/barbershops/bpe_equipements/coiffure_communes_2025_full.csv'
with open(out,'w',newline='',encoding='utf-8') as fh:
    w=csv.writer(fh); w.writerow(cols)
    for i in sorted(rows): w.writerow([rows[i].get(c,'') for c in cols])
print('pages:',sorted(pages),'rows:',len(rows))
print('sum nombre_2025:',sum(int(rows[i]['nombre_2025']) for i in rows if rows[i]['nombre_2025'].isdigit()))
depts=sorted(set(rows[i]['code_departement'] for i in rows))
print('depts:',depts)
print('last commune:',rows[max(rows)]['commune'],rows[max(rows)]['code_departement'])
import collections
codes=[rows[i]['code_insee'] for i in rows]
dup=[c for c,n in collections.Counter(codes).items() if n>1]
print('distinct commune codes:',len(set(codes)),'duplicates:',len(dup), dup[:10])
print('distinct depts:',len(depts))
print('total salons (sum nombre_2025):',sum(int(rows[i]['nombre_2025']) for i in rows))
missing=[p for p in range(1,82) if p not in pages]
print('pages not retrieved:',missing)
