"""Final shortlist: validated growth forecast (rank_units.json) + three explicit checks.
1. Stable: worst rank across the 5 forecast variants <= 40.
2. Spending power: median disposable income per consumption unit >= 20,000 EUR (Filosofi 2023). A business
   judgement for a salon's price point; it is NOT a model result (income did not predict density or survival).
3. Catalyst 2026-2028: a confirmed transport opening, shopping-centre or town-centre renewal, or housing deliveries
   inside the window, from the field research in data/collected/beauty/candidates/*.md.
Order: number of checks passed, then forecast rank."""
import pandas as pd, json, os
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
U=pd.read_json(f'{R}/data/derived/beauty/rank_units.json',dtype={'unit':str})
# field evidence (summaries of the candidate files; dates as reported by public sources, to re-check before a decision)
F={
'Aubervilliers':(False,'Line 15 East station only in 2031; Le Millénaire mall has lost tenants','aubervilliers.md'),
'Champigny-sur-Marne':(True,'Line 15 South station Bry-Villiers-Champigny announced for 2027; town-centre renewal with new retail space','champigny-sur-marne.md'),
'Pantin':(False,'Line 15 East station in 2031; Quatre-Chemins eco-district timetable not confirmed','pantin.md'),
'Saint-Denis':(True,'Pleyel hub: housing and shops from 2027 (Lumières Pleyel, Landy-Pleyel); Paris 8 university (about 23k students)','saint-denis.md'),
'Le Blanc-Mesnil':(True,'Line 16 phase 1 terminus Parc du Blanc-Mesnil scheduled for 2028 (SGP Nov 2026) and ZAC Centre-Ville renewal through 2028; most of La Molette housing after 2030','le-blanc-mesnil.md'),
'Roubaix':(True,'ZAC de l\'Union lots from 2026 and shop-revival measures on Grand\'Rue','roubaix.md'),
'Drancy':(False,'Line 16 (Le Bourget) delayed to 2028 and Line 15 East (Drancy–Bobigny) only in 2031; Gaston-Roulaud housing runs to 2032; Seine-Saint-Denis vacancy is the highest in the region','drancy.md'),
'Saint-Nazaire':(True,'Moulin du Pé housing under way (94+65 homes starting winter 2026–27; Hélyce bus line 3 opened Jan 2026); centre rents about 110–170 €/m²/yr, far below Nantes','saint-nazaire.md'),
'Colombes':(False,'No new station before 2030; central market hall works start 2029 (opening 2032); most Petit-Colombes housing after 2028','colombes.md'),
'Aulnay-sous-Bois':(False,'Line 16 station Aulnay–Val Francilia slipped to 2029 (SGP Nov 2026); ZAC Savigny just created (Dec 2026) with main housing post-2028','aulnay-sous-bois.md'),
'Vitry-sur-Seine':(True,'Line 15 South stations scheduled for 2027 (SGP Nov 2026); Ardoines and Seine Gare Vitry districts (thousands of homes to about 2030)','vitry-sur-seine.md'),
'Clichy':(True,'Line 14 already open; ZAC Seine/Liberté housing deliveries through 2028 near the town hall','clichy-la-garenne.md'),
'Créteil':(True,'Line 15 South station Créteil-L\'Échat scheduled for 2027 (SGP Nov 2026); Créteil Soleil regional mall (about 270 brands); UPEC university (about 42k students)','creteil.md'),
'Évry-Courcouronnes':(True,'Renovated Le Spot centre and 2026–2029 town-centre public-space renewal (Grand Paris Sud); university campus and new student housing','evry-courcouronnes.md'),
'Nantes':(True,'Tram lines 6 and 7 confirmed for late 2027 (Nantes Métropole Dec 2026); Île de Nantes, République and Pirmil-Les Isles housing; centre rents high (about 375–570 €/m²/yr)','nantes.md'),
'Paris 20e':(False,'Population falling; dense existing supply on the boulevards','paris-18-19-20.md'),
}
extra=f'{R}/data/derived/beauty/field_extra.json'
if os.path.exists(extra):
    for k,v in json.load(open(extra)).items(): F[k]=tuple(v)
U=U[U.ville.isin(F)].copy()
U['c_stable']=U.worst<=40; U['c_income']=U.wmed>=20000
U['c_catalyst']=U.ville.map(lambda v:F[v][0]); U['field_note']=U.ville.map(lambda v:F[v][1]); U['file']=U.ville.map(lambda v:F[v][2])
U['checks']=U[['c_stable','c_income','c_catalyst']].sum(1)
U['watch']=U.apply(lambda r:'Recent growth slow (+%.0f%% 2023–26 vs +33%% nationally)'%r.g2326 if r.g2326<20 else '',axis=1)
U=U.sort_values(['checks','rank'],ascending=[False,True]).reset_index(drop=True); U['final']=U.index+1
U['tier']=U.checks.map({3:'Recommended',2:'Conditional',1:'Downgraded',0:'Downgraded'})
print(U[['final','tier','ville','rank','worst','wmed','c_catalyst','checks','watch']].to_string(index=False))
U.to_json(f'{R}/data/derived/beauty/shortlist.json',orient='records',force_ascii=False)
