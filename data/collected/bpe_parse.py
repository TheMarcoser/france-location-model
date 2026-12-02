import re, sys, glob, csv, os
files = sorted(glob.glob('/tmp/claude-tool-results/373897bf-8abf-534a-a227-432f2f9cd234/*.txt'))
rows = {}
for f in files:
    txt = open(f, encoding='utf-8').read()
    if 'Resource ID: e33f6a55' not in txt:
        continue
    blocks = re.split(r'\n\s+Row \d+:\n', txt)
    for b in blocks[1:]:
        d = {}
        for line in b.split('\n'):
            m = re.match(r'^\s{4}(\w+): ?(.*)$', line)
            if m:
                d[m.group(1)] = m.group(2).strip()
            elif line.strip() == '' or line.startswith('⚠') or line.startswith('Data'):
                if d: break
        if '__id' in d:
            rows[d['__id']] = d
print('unique rows parsed:', len(rows), 'from files:', len(files))
ids = sorted(rows, key=int)
cols = ['__id','departement','departement_commune','libelle_de_commune','arrondissement','population_2010','coiffure','soins_de_beaute','restaurant','geo_point_2d']
out = '/home/claude/barbershops/bpe_equipements/bpe_idf_services_particuliers_communes.csv'
with open(out,'w',newline='',encoding='utf-8') as fh:
    w = csv.writer(fh); w.writerow(cols)
    for i in ids:
        w.writerow([rows[i].get(c,'') for c in cols])
print('wrote', out)
tot = sum(int(rows[i]['coiffure']) for i in ids if rows[i].get('coiffure','').lstrip('-').isdigit())
print('total coiffure count parsed:', tot)
