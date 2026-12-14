"""Hair site, Dec 8 2026: apply the corrected ranking and rewrite the v2 sections in plain language.

- Ranking: data/derived/analysis/rank_arr.json from analysis/rank_arr_fix.py (consistent shop definition).
- National shop flows and survival by type: consistent definition (company or craft-register salon),
  3-year survival where moves and changes of owner are not closures (survival/cohort.parquet).
- Top-10 city profiles rewritten with the corrected numbers; five new places researched.
- v2 sections (econometric review bullets, entry thresholds, survival) rewritten for clients.
Run after rank_arr_fix.py, rank_v2.py and update_site_v2.py, from the repo root.
"""
import json, os
import pandas as pd

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DP, HP = f'{R}/site/data.json', f'{R}/site/index.html'
D = json.load(open(DP))

# ---------- ranking
r = pd.read_json(f'{R}/data/derived/analysis/rank_arr.json', dtype={'c': str})
D['rank'] = json.loads(r.to_json(orient='records', force_ascii=False))

# ---------- national shop flows and survival (consistent definition)
u = pd.read_parquet(f'{R}/data/derived/survival/universe_9602A.parquet')
u['closed'] = u.clo.notna()
ph = u[(u.is_company == 1) | (u.place_rm == 'salon')]
S, Y5 = pd.Timestamp('2026-05-01'), pd.Timestamp('2021-05-01')
SN = D['sirene']
SN['shops_open5'] = int(((ph.cre >= Y5) & (ph.cre < S)).sum())
SN['shops_close5'] = int((ph.closed & (ph.clo >= Y5) & (ph.clo < S)).sum())
SN['shops2021'] = int(((ph.cre < Y5) & (~ph.closed | (ph.clo >= Y5))).sum())
SN['shops_consistent'] = int(((ph.cre < S) & ~ph.closed).sum())
c = pd.read_parquet(f'{R}/data/derived/survival/cohort.parquet',
                    columns=['open_year', 'surv_3y_econ', 'is_company', 'place_rm', 'clientele'])
k = c[c.open_year >= 2019]
pct = lambda g: round(float(g.surv_3y_econ.mean()) * 100, 1)
SN['surv'] = dict(all=pct(k), shop=pct(k[(k.is_company == 1) | (k.place_rm == 'salon')]),
                  home=pct(k[(k.is_company == 0) & (k.place_rm == 'home')]), men=pct(k[k.clientele == 'men']),
                  company=pct(k[k.is_company == 1]), sole=pct(k[k.is_company == 0]))
print('surv', SN['surv'], 'shops', SN['shops2021'], '->', SN['shops_consistent'])

# ---------- v2 labels in plain language
V = D['v2']
AB = {'Historical commune failure rate': "The town's past failure rate",
      'Commune macro features only': 'The town (people, income, size)',
      'Street micro-location only (200 m–1 km)': 'The street (shops and salons within 1 km)',
      'All address location (no firm structure)': 'Town + street (location only)',
      'Firm structure at founding only': 'The business only (legal form, sign, branch)',
      'Full linear model (Firm + Street + Commune)': 'Business + town + street',
      'Full gradient boosting (LightGBM)': 'Business + town + street, machine learning'}
for x in V['survival_ablation']: x['label'] = AB.get(x['label'], x['label'])
DR = {'SARL / EURL (vs sole trader)': 'Company (SARL/EURL) rather than sole trader',
      'SAS / SASU (vs sole trader)': 'Company (SAS/SASU) rather than sole trader',
      'Commercial sign on storefront': 'Has a shop sign name',
      'Dominant town within 10 km': 'Biggest town within 10 km',
      'Retail shops within 200 m (25th→75th)': 'More shops within 200 m',
      'Managers within 10 km (25th→75th)': 'More managers and professionals within 10 km',
      'Premises takeover (reprise)': 'Takes over an existing salon',
      'Bakeries within 200 m (25th→75th)': 'More bakeries within 200 m',
      'Salon competitors 100–300 m (25th→75th)': 'More salons 100–300 m away',
      'Larger city population (25th→75th)': 'Bigger city',
      'Secondary branch (vs standalone)': 'Second branch of an existing business',
      "Density-model 'room' residual": "'Room' from the density model"}
SG = {'Physical salons': 'Salon shops', 'Companies': 'Companies', "Men's barbers": "Men's salons", 'All salons': 'All'}
for x in V['survival_drivers']: x['name'] = DR.get(x['name'], x['name']); x['seg'] = SG.get(x['seg'], x['seg'])

# ---------- top-10 city profiles (numbers from rank_arr.json, May 2026 register)
P = 'https://www.paris.fr/pages/bercy-charenton-12eme-2364'
C = D['cities']
keep = {k: C[k] for k in ['Paris 15e', 'Rennes', 'Clamart', 'Villejuif', 'Cergy'] if k in C}
keep['Paris 15e'].update(
    why="Paris's most populous arrondissement (about 230,000 residents), with a median income of €37,160. It has about as many hairdressers as expected (792 residents per salon), so it ranks on quality, not on an empty market: 97% of the 58 shop salons opened in 2019–21 were still running three years later, 5.0% closed in the last 12 months, and shop salons grew from 278 to 325 in five years.",
    w="The population is flat (0.0% a year in 2019–22), rents are Paris rents, and there are already 25 men's salons. Choose the street, not just the arrondissement.")
keep['Rennes'].update(
    why="243 hairdressers against about 286 expected (15% fewer). 48% of residents are aged 15–39 and there are 32 students per 100 residents. 94% of the 51 shop salons opened in 2019–21 were still running three years later, and shop salons grew from 210 to 231 in five years.",
    ch=[["EuroRennes, the station district: about 1,500 homes and 16,300 m² of shops and restaurants planned (Territoires Rennes public developer).", "https://www.territoires-rennes.fr/les-projets/eurorennes"],
        ["Blosne Est: major urban renewal with new housing and shops under way until 2030 (Rennes Métropole).", "https://ici.rennes.fr/actualites/2025-07-08-le-projet-urbain-du-blosne/"],
        ["A city study presented in September 2026 counted 5.9 million unique visitors to the city centre in 2025 (local press report).", "https://www.economiematin.fr/veille-locale-35-rennes-une-etude-estime-a-5-9-millions-le-nombre-de-visiteurs-du-centre"],
        ["In summer 2025, 53% of surveyed city-centre merchants saw fewer visitors and blamed roadworks (local press report).", "https://www.breizh-info.com/2025/07/25/249414/bilan-des-soldes-a-rennes-ete/"]],
    w="Already 46 men's salons, and 64 shop salons closed in five years: a real, contested market. Income is below the national median, and city-centre roadworks hit footfall in 2025.")
keep['Clamart'].update(
    why="The model expects about 53 hairdressers; Clamart has 39, so 26% fewer than towns like it. Only 3 men's salons for about 19,000 residents aged 15–39. Population grew 3.3% a year in 2019–22, the fastest in the top 10.",
    ch=[["ZAC Panorama, on the former EDF research site, is built around shops at the foot of buildings; a second phase (Panorama 2) went through environmental review in June 2025.", "https://www.mrae.developpement-durable.gouv.fr/IMG/pdf/2025-06-11_clamart_92_-_amenagement_zac_panorama_2_avis_signe_.pdf"],
        ["A project to finish Panorama adds about 435 flats and 18 houses, with shops on the ground floor.", "https://www.drieat.ile-de-france.developpement-durable.gouv.fr/IMG/pdf/f01122p0250.pdf"],
        ["Trivaux-Garenne renewal: 700+ homes for sale and 350+ social homes, last buildings due December 2027, about 1,000 m² of shops (2021 plan).", "https://www.clamart.fr/sites/default/files/LA_MAIRIE/Democratie_locale/Copil/Trivaux/CR%20Copil%20TG%2011%20fevrier%202021.pdf"],
        ["Grand Paris Express line 15 Sud (station Fort d'Issy–Vanves–Clamart) is scheduled to open in 2027 (official Société des grands projets calendar, November 2026).", "https://www.grandparisexpress.fr/gpe-avance"]],
    w="Salon shops have barely grown in five years (44 in 2021, 46 now) and 4.4% closed in the last 12 months. 6 of the 7 opened in 2019–21 lasted three years: small numbers, so treat with care. Few students, and many residents work in Paris and may get their hair cut there.")
keep['Villejuif'].update(
    v="A clear gap and a new metro, but few salons have opened there yet.",
    why="36 hairdressers against about 46 expected (21% fewer), with only 1 men's salon for about 24,000 residents aged 15–39. Population grew 2.2% a year in 2019–22.",
    ch=[["Line 14 has served Villejuif–Gustave Roussy since 18 January 2025; Line 15 Sud is scheduled to join the station in 2027.", "https://www.grandparisexpress.fr/gpe-avance"],
        ["Campus Grand Parc: an 82-hectare health and research district around Gustave Roussy; its first flagship lab building (The Hive, ~25,000 m²) was delivered in October 2025 and opened its innovation centre in March 2026.", "https://www.villejuif.fr/vie-municipale/urbanisme-et-grands-projets/grands-projets-durbanisme/campus-grand-parc"],
        ["About 300 homes (Lot D1B, first residential block of Campus Grand Parc) launched at the foot of the Gustave Roussy metro station (city 2025 plan).", "https://www.villejuif.fr/presse/les-grands-projets-2025"],
        ["Shop rents average about €327 per m² per year (range €177–555), from listings.", "https://unemplacement.com/local-commercial/val-de-marne-94/villejuif-94800"]],
    w="Shop salons barely grew in five years (35 in 2021, 37 now). Only 4 opened in 2019–21; all lasted three years, but that is too few to judge. Resale prices in Val-de-Marne are among the highest (median €62,000).")
keep['Cergy'].update(
    why="About 49 hairdressers against 62 expected (21% fewer). A very young customer base: 43% of residents aged 15–39 and 34 students per 100 residents. Shop salons went from 39 to 47 in five years, with 25 openings and 17 closures.",
    ch=[["ZAC Grand Centre: 3,000 homes, 60,000 m² of offices and 25,000 m² of shops planned in the city centre.", "https://www.mrae.developpement-durable.gouv.fr/IMG/pdf/2024-09-18_cergy_95_zac_grand_centre_avis_delibere.pdf"],
        ["146 homes under construction at 5 boulevard de l'Oise next to the Cergy-Préfecture RER station, delivery scheduled for March 2029 (Cergy-Pontoise agglomeration).", "https://13commeune.fr/actualite/top-depart-pour-les-travaux-du-projet-residentiel-boulevard-de-loise/"],
        ["Les 3 Fontaines is the largest shopping centre its owner Hammerson holds in France, at the heart of the Grand Centre (trade press).", "https://www.lsa-conso.fr/herve-deniau-prend-la-direction-du-centre-commercial-les-3-fontaines,298506"],
        ["Neighbourhood shopping is fragile: the Franprix in Les Touleuses only reopened in October 2026, after three years closed (press report).", "https://www.economiematin.fr/?p=236075"]],
    w="6.5% of shop salons closed in the last 12 months, the highest in the top 10. Income is below the national median (€22,560) and a quarter of residents are poor: prices have to fit students. There are already 9 men's salons. Much of the shopping sits in one mall, so the exact premises matter more than the town average.")
keep['Paris 12e'] = dict(
    v="Well-off and steady: salons opened there have lasted, and a large new district is planned.",
    why="About 138,000 residents with a median income of €33,680. 206 hairdressers against about 224 expected (8% fewer). All 43 shop salons opened in 2019–21 were still running three years later, the best record in the top 10, and shop salons grew from 183 to 212 in five years. Only 4.5% closed in the last 12 months.",
    ch=[["Bercy-Charenton: a new district of about 70 hectares in the south of the arrondissement. The city planned to start works in 2026, subject to environmental approval.", P],
        ["The 2022 plan included about 6,000 m² of shops and services; the project has since been revised.", "https://cdn.paris.fr/presse/2022/04/21/73de80c6f6bfafd7241300ac66e228ff.pdf"],
        ["Bercy Encore, a temporary site on the land, hosts activities until the end of October 2028.", P]],
    w="The population is shrinking slightly (−0.6% a year in 2019–22) and there are already 20 men's salons. Bercy-Charenton is years away: its shops won't help a salon opening now.",
    fit="A barbershop for working adults on one of its established shopping streets, with Bercy-Charenton as a later option.")
keep["Villeneuve-d'Ascq"] = dict(
    v="A university town with too few salons, where new ones have lasted.",
    why="53 hairdressers against about 64 expected (17% fewer). It hosts large university campuses: 65 students per 100 residents, the most in the top 10. All 11 shop salons opened in 2019–21 lasted three years, and only 2.3% closed in the last 12 months.",
    ch=[["Grand Angle, the city-centre renewal around the Hôtel de Ville district, has works running through 2026 and into 2027.", "https://www.villeneuvedascq.fr/sites/default/files/2026-08/chantiers_dete_2026.pdf"],
        ["The V2 shopping centre reopened after 13 months of renovation; its owners present it as a driver of Grand Angle (trade press).", "https://www.lsa-conso.fr/le-centre-commercial-v2-devoile-sa-nouvelle-identite-home-sweet-home-a-villeneuve-d-ascq,295811"],
        ["The neighbouring Leroy Merlin site is planned to become a 4-hectare mixed district, Novéa Parc (works starting 2026, phased delivery to 2031).", "https://www.nhood.fr/actus-presse/novea-parc-un-demonstrateur-du-savoir-faire-d-aventim-de-ceetrus-et-de-nhood-en-matiere-de-regeneration-urbaine"]],
    w="Income is below the national median (€23,900) and students leave in summer. Much of the shopping is in the V2 centre, so the premises matter more than the town average.",
    fit="An affordable barbershop for students and young workers, near the campuses or the Hôtel de Ville metro.")
keep['Strasbourg'] = dict(
    v="A big, competitive city where salons last and few closed last year.",
    why="A large city (about 294,000 residents) where shop salons grew from 384 to 436 in five years and only 2.1% closed in the last 12 months. 94% of the 86 shop salons opened in 2019–21 lasted three years. 42% of residents are aged 15–39.",
    ch=[["Deux-Rives: work started in September 2025 on 516 homes, with residents due by 2029; about 9,000 homes and 8,500 jobs are planned in the long run.", "https://www.strasbourg.eu/zac-deux-rives"],
        ["The Esplanade shopping centre is being modernised: the council approved the plan in December 2025, with actions set for 2026–2032.", "https://www.strasbourg.eu/redynamisation-centre-commercial-esplanade"],
        ["The Rosa-Luxemburg footbridge, due to open in early 2027, will link the city centre and the Deux-Rives districts on foot and by bike.", "https://www.strasbourg.eu/-/la-passerelle-rosa-luxembourg-prend-forme"]],
    w="It already has more hairdressers than the model expects (405 against about 374) and 36 men's salons, and income is low (€21,980 median). It ranks on survival and momentum, not on room: the neighbourhood decides.",
    fit="A barbershop in a growing district such as Deux-Rives, or near the Esplanade campus, aimed at students and young workers.")
keep['Versailles'] = dict(
    v="The richest place in the top 10: few closures, but little movement.",
    why="The highest median income in the top 10 (€38,530). 82 hairdressers against about 92 expected (10% fewer), and only 1.2% of shop salons closed in the last 12 months, the lowest in the top 10.",
    ch=[["The Versailles-Chantiers station area is being redeveloped as a mixed district alongside the future Grand Paris Express Line 18 station (scheduled for 2030; civil works running 2023–2026).", "https://www.versailles.fr/1397/decouvrir-versailles/les-grands-projets/la-ligne-18-du-grand-paris-sur-les-rails.htm"],
        ["About 16,500 m² of homes around a new square facing the station are planned for 2026–2032 (neighbourhood council, November 2023).", "https://www.versailles.fr/fileadmin/www.versailles.fr/MEDIA/Mairie/Conseils_de_quartiers/Chantiers/Comptes-rendus/2023/CR-Chantiers_09-11-23.pdf"],
        ["Terres de Versailles: a 20-hectare garden-city district on the former Pion barracks.", "https://www.icade.fr/newsroom/communiques/presentation-du-projet-terres-de-versailles-laureat-de-l-appel-a-projet-pour-l-amenagement-de-l-ancienne-caserne-de-versailles-pion.pdf"]],
    w="A quiet market: shop salons barely moved in five years (86 to 87), with 16 openings and 15 closures, and 10 of the 12 opened in 2019–21 lasted three years. Fewer young residents (34% aged 15–39) than the other top places.",
    fit="A premium barbershop for well-off adults, in the centre or near Versailles-Chantiers station.")
keep['Paris 13e'] = dict(
    v="A large arrondissement that keeps growing, with fewer hairdressers per resident than the 12e or 15e.",
    why="About 181,000 residents and 1,092 residents per salon, against 670 in the 12e and 792 in the 15e. Shop salons grew from 153 to 172 in five years, and 93% of the 28 opened in 2019–21 lasted three years.",
    ch=[["Paris Rive Gauche, the city's largest urban project (130 hectares), plans 405,000 m² of business and retail space.", "https://www.paris.fr/pages/paris-rive-gauche-13e-la-plus-grande-transformation-urbaine-de-la-capitale-28851"],
        ["The Bruneseau project, the last sector of Paris Rive Gauche, went to the arrondissement council in June 2026.", "https://cdn.paris.fr/paris/2026/06/11/ordre-du-jour-definitif-ca-du-8-juin-2026-CUoO.pdf"],
        ["Works on avenue de France and rue Bruneseau run from November 2026 to March 2027 for the Tzen 5 bus line (service opening scheduled for late 2027).", "https://mairie13.paris.fr/pages/les-travaux-de-voirie-en-cours-dans-le-13e-13084"]],
    w="4.7% of shop salons closed in the last 12 months, and income (€28,570) is lower than in western Paris. The model expects only slightly more salons than it has (166 against about 173).",
    fit="A barbershop for students and young workers near Paris Rive Gauche or Place d'Italie.")
top10 = [x['ville'] for x in D['rank'][:10]]
assert set(top10) == set(keep), (top10, list(keep))
D['cities'] = keep
json.dump(D, open(DP, 'w'), ensure_ascii=False, separators=(',', ':'))

# ---------- page text (one-time v1 -> v2 HTML migration; already applied if 'Salons with staff' is absent)
t = open(HP).read()
if "const svv=[['Salons with staff'" not in t:
    print('top10', top10, '(HTML already migrated; site/data.json updated)')
    raise SystemExit(0)
def rep(a, b):
    global t
    assert t.count(a) == 1, (t.count(a), a[:90]); t = t.replace(a, b)

# survival by type
rep("const svv=[['Salons with staff',SN.surv.employer],['Shop salons',SN.surv.shop],['Men\\'s salons',SN.surv.men],['Home or mobile hairdressers',SN.surv.home],['All hairdressing',SN.surv.all]];",
    "const svv=[['Companies (SARL, SAS…)',SN.surv.company],['Salon shops',SN.surv.shop],['Men\\'s salons',SN.surv.men],['Sole traders',SN.surv.sole],['Home or mobile hairdressers',SN.surv.home],['All hairdressing',SN.surv.all]];")
rep('<h3>Still open five years later</h3><p class="small">Share of businesses opened between May 2019 and April 2021 that are still active in May 2026.</p>',
    '<h3>Still running three years later</h3><p class="small">Share of businesses opened in 2019–2021 still running three years later. A move to new premises or a change of owner is not counted as a closure.</p>')
rep("$('f5').textContent='Counting shop salons only, over the same five years: '+fmt(SN.shops_open5)+' opened and '+fmt(SN.shops_close5)+' closed.';",
    "$('f5').textContent='Counting shop salons only, over the same five years: '+fmt(SN.shops_open5)+' opened and '+fmt(SN.shops_close5)+' closed, so the number of salon shops barely changed ('+fmt(SN.shops2021)+' to '+fmt(SN.shops_consistent)+'). Nearly all the growth is home and mobile hairdressing.';")
# ranking
rep("row('2019–21 shops still open',", "row('Shops opened 2019–21 still running after 3 years',")
rep("survival:['Survival','Share of shop salons opened in 2019–21 still open in 2026, share of shops closed over five years, and share of salons closed in the last 12 months. All corrected for small towns.'",
    "survival:['Survival','Share of shop salons opened in 2019–21 still running three years later (a move or a change of owner is not a closure), share of shops closed over five years, and share closed in the last 12 months. All corrected for small towns.'")
rep("These places are in the top 12 both in the earlier city-only ranking and in this one with arrondissements:",
    "These places are in the top 12 both before and after we corrected how shop salons are counted (see Sources):")
rep("Shop vs home from the 2025 activity code (96.21G / 96.21H) or the artisan register code (9602AA / 9602AB).",
    "Shop salons: companies, or businesses registered as salons in the craft register (code 9602AA), a code fixed when the business is registered. The 2025 activity code (96.21G / 96.21H) is used only to count today's shops: it is filled in almost only for businesses still open, so using it for openings, closures or survival would make closed salons vanish and flatter every survival rate. An earlier version of this report did that; the ranking and survival figures here are corrected.")
rep("Survival: businesses opened May 2019 – April 2021, still active at the snapshot.</li>",
    "Survival: businesses opened 2019–2021, still running three years later; moves and changes of owner are not counted as closures.</li>")
# top-5 cards use the city profiles (one source of truth)
a = t.index(" const why={Toulouse:"); b = t.index("};", a) + 2
t = t[:a] + " const why=Object.fromEntries(Object.entries(CI).map(([k,c])=>[k,[c.v,c.w]]));" + t[b:]

# econometric review
rep("Adding neighbours' density fixes part of it (53%). We don't use it for \"room\": if a whole area is short of salons, that would hide the gap.",
    "Adding neighbours' salon density seemed to fix part of it (53%), but that check partly used the hidden towns' own salon counts. A clean version, using neighbouring towns' people, jobs and high streets instead, reaches 54% (below). We don't use either for \"room\": if a whole area is short of salons, that would hide the gap.")
a = t.index('<h3 style="margin-top:34px">v2 econometric upgrades (completed below)</h3>'); b = t.index('</ul>', a) + 5
t = t[:a] + '''<h3 style="margin-top:34px">A second, stricter check</h3>
<ul class="small" style="max-width:900px;line-height:1.6">
<li><b>Accuracy: 54% instead of 50%.</b> Adding what neighbouring towns look like (their people, jobs and high streets) and smoothing what is left over by area lifts the score on unseen départements by about 3 points (from 50% to 54% on the 2,198 towns of that test). A modest gain, and an honest one: it never looks at the hidden towns' salon counts.</li>
<li><b>Age, read one by one.</b> Splitting the over-65s into 65–79 and 80+ removes the overlap between the two age shares, so each can be read on its own.</li>
<li><b>Households without a car: no clear effect.</b> Once nearby towns' errors are allowed to move together, this variable is no longer significant. We keep it as a control only.</li>
<li><b>Counting salons, not just rates.</b> Converting the model's log rates back to salon counts slightly under-predicts them: by about 4% for salon shops and 25% for men's salons. A count model fixes this; the "expected" figures in the ranking are unaffected because they compare towns with each other.</li></ul>''' + t[b:]
rep('<div><p class="small" style="margin-top:0"><b>Reading it.</b> A first salon appears with about 900 people within 5 km. Each further salon needs a little more: the sixth needs about 1,260 people per salon, 40% more than the first. That is a mild competition effect. Salons compete, but a new one doesn\'t need a much bigger town to survive. That matches a trade with low entry costs and loyal local clients. Population (z = 22) and the high street (z = 8) drive entry; age, income and second homes add nothing clear in small towns.</p>\n<p class="small mute">For a founder in a small town: below roughly 1,000 people per salon within 5 km, the market is at its usual limit.</p></div>',
    '<div><p class="small" style="margin-top:0"><b>Reading it.</b> The table is a first pass: it counts everyone within 5 km fully and controls for the high street, which itself follows salons. A stricter version lets the data decide how much neighbours count and leaves the high street out. Neighbours 0–5 km away count for only about 15% of a resident of the town itself. On that basis, in isolated towns a first salon needs about 450 residents, and each further salon about 850–920. The big step is from one salon to two; after that the bar barely rises. Salons compete, but a third or fourth doesn\'t need a much bigger town. In suburbs, neighbours count for nothing and each salon needs about 1,100–1,300 local residents.</p>\n<p class="small mute">For a founder in a small town: below about 900 residents per salon in an isolated town, or 1,100–1,300 in a suburb, the market is at its usual limit. A first men\'s barbershop needs about 7,500 residents (about 1,900 men aged 20–64), a second about 8,400 per shop, a third about 10,600 per shop.</p></div>')

# survival section
rep('<div class="kick">13 · Address-level survival &amp; competing risks</div><h2>Will a new salon last here?</h2>',
    '<div class="kick">13 · Survival</div><h2>Will a new salon last here?</h2>')
rep('<p style="max-width:880px">Density shows where salons already sit; a founder needs to know whether a new salon at a specific address will last. Across <b>92,288 mainland openings (2012–2021)</b> censored 6 months before the May 2026 register snapshot, we built a strictly point-in-time survival engine (43.3M establishments scanned for exact 200 m high-street and 100 m–1 km competition on each salon\'s opening date), separated genuine failures from relocations and business sales, and validated every model out of time (trained on 2012–2018, tested on 2019–2021).</p>',
    '<p style="max-width:880px">Where salons are today doesn\'t tell you whether a new one will last. We followed <b>92,288 hairdressing businesses opened in mainland France in 2012–2021</b>. For each one we recorded the shops and salons around it on the day it opened, then checked whether it was still running three years later. Models learned from the 2012–2018 openings and were tested on 2019–2021 openings they had never seen.</p>')
rep('<p class="small mute">Competing-risks split across 48,810 exits verified against 992 date-aligned official DILA BODACC commercial court notices (RCS company salons). Moves have 6.7× fewer court liquidations than clean closures; same-address handovers carry 3.6× more verified business sales (median €40,000).</p>',
    '<p class="small mute">Of 48,810 closures in the business register, 30% are moves (the same business reopens elsewhere within three months) and 9% are handovers (a new business opens in the same premises). Official court and sales notices for 992 salon companies confirm it: moves end in liquidation 4% of the time, against 27% for real closures, and handovers are sales of the business 3.6 times as often (median price €40,000). Everywhere in this section, a move or a handover is not counted as a failure.</p>')
rep('<div><h3>Out-of-time validation (2019–2021 openings)</h3>', '<div><h3>How well can survival be predicted?</h3>')
rep('<p class="small mute">3-year economic survival ROC-AUC (excluding moves and handovers) and top-10% vs bottom-10% realized survival spread. Home hairdressers close mostly for personal reasons (location AUC 0.505). For physical salons (9602AA), pure address location reaches 0.594–0.599 (+5.8 to +6.7 pp lift), firm structure 0.666, and the full model 0.681–0.695 (Cox C-index 0.625; 9.4× failure-rate spread from bottom decile 14.6% to top decile 1.55%).</p>',
    '<p class="small mute">Score: how well the model sorts salons that lasted three years from those that didn\'t, on 2019–2021 openings it never saw. 0.5 is a coin toss, 1 is perfect. For salon shops, location alone scores 0.59–0.60, the type of business alone 0.67, and everything together 0.68–0.70. The 10% of new salons the model rates safest closed 1.6% of the time; the 10% it rates riskiest, 14.6%. Most of what location tells you is already in the town; street-level detail adds very little. For home hairdressers, location tells you nothing (0.505): they close for personal reasons.</p>')
rep('<div><h3>What actually moves 3-year survival (clustered SEs)</h3>', '<div><h3>What changes the odds of lasting three years</h3>')
rep('<p class="small mute">25th→75th percentile or binary Odds Ratio on 3-year economic survival (commune-clustered SEs). High-street retail within 200 m lifts survival while direct salon competition within 100–300 m lowers it. Affluent surrounding catchments raise survival even though they had fewer salons per capita. The old density model\'s "room" has zero correlation with survival (r ≈ 0.00).</p>',
    '<p class="small mute">For each factor: a typical low value against a typical high one (or yes against no). Above 1 means better odds of lasting. Being a company rather than a sole trader matters most. Shops within 200 m help; other salons 100–300 m away hurt; a well-off wider area helps. Fewer salons than expected ("room") has no link with survival, which is why the ranking also scores survival directly.</p>')
rep('<div><h3>Ranking backtest &amp; Toulouse sub-city sectors</h3>', '<div><h3>Would our ranking have worked in 2019?</h3>')
rep('<p class="small mute">Strict historical backtest across 141 cities/arrondissements using pre-2019 data only, evaluated on realized 2019–2021 shop survival and 2019–2024 net shop growth. Density "room" alone fails to predict survival (+0.65 pp, p = 0.51), while the evidence-based v2 ranking separates Top-25 vs Bottom-25 by +5.3 pp (nearly half the failure rate, p = 0.027).</p>',
    '<p class="small mute">We rebuilt each ranking with only what was known on 1 January 2019 — 2019 salon and high-street counts, 2019 census demographics, 2017 housing shares and 2018 Filosofi income — including a "room" model refitted strictly on 2019 data, then checked what happened: three-year survival of salon shops opened in 2019–2021 in the top 25 and bottom 25 places, and the link with salon growth 2019–2024 (rank correlation, 0 = none). The ranking method on this page picks places where new salons lasted longer: 94% against 88%. An alternative weighted more heavily towards survival does about as well (93% against 88%), so there is no reason to switch. Recent growth predicts later growth a little; "room" alone barely does, and neither reliably predicts survival.</p>')
rep('<p class="small mute">Splitting Toulouse into its 6 postal sectors shows why city-wide averages mislead: hyper-centre 31000 (223 shops) shrank −0.4% over 5 years with the lowest survival (91.5%), whereas 31500 Côte Pavée (+15.5%, 94.2% survival) and 31100 Sud-Ouest (+19.1%, 17.0% 5y closures) are far healthier.</p>',
    '<p class="small mute">Big cities aren\'t one market. In Toulouse, split by postcode, the hyper-centre (31000, 223 shops) shrank by 0.4% in five years and has the lowest survival (91.5%). Côte Pavée (31500) grew 15.5% with 94.2% survival, and the south-west (31100) grew 19.1%. Survival is smoothed towards the city average where there are few salons.</p>')
rep('<div class="note" style="margin-top:22px"><b>Honest boundary for feasibility work:</b> even with exact 200 m street-level commercial footfall and 100 m competition, public open data reaches AUC ~0.68–0.70 (location alone ~0.57–0.60). The rest depends on commercial lease rent per m², storefront visibility, haircut pricing, staff quality, and online reviews — the factors verified on site in a 100horizon feasibility study.</div>',
    '<div class="note" style="margin-top:22px"><b>What this means for a feasibility study:</b> even knowing every shop and salon around the door on opening day, public data only gets so far (a score of about 0.70; location alone about 0.60). The rest is the rent, the shopfront, prices, the team and reviews: what a 100horizon site visit checks.</div>')
# survival table headers and rows
rep("const blab={'0_censored_alive':'Active (control)','1_clean_closure':'Clean closure','2_move':'Relocation (move)','3_same_address_handover':'Same-address handover'};",
    "const blab={'0_censored_alive':'Still open (for comparison)','1_clean_closure':'Real closure','2_move':'Move to new premises','3_same_address_handover':'New owner, same premises'};")
rep("<th>Exit category</th><th class=\"num\">Liquidations</th><th class=\"num\">Business sales</th><th class=\"num\">Radiations</th><th class=\"num\">Median price</th>",
    "<th>What happened</th><th class=\"num\">Liquidation</th><th class=\"num\">Business sold</th><th class=\"num\">Struck off</th><th class=\"num\">Median sale price</th>")
rep("<th>Feature set (2019–2021 test)</th><th class=\"num\">Physical salons</th><th class=\"num\">Companies</th><th class=\"num\">Home</th><th class=\"num\">Top vs bot 10%</th>",
    "<th>What the model knows</th><th class=\"num\">Salon shops</th><th class=\"num\">Companies</th><th class=\"num\">Home</th><th class=\"num\">Safest vs riskiest 10%</th>")
rep("<th>Driver</th><th>Segment</th><th class=\"num\">Odds ratio</th><th class=\"num\">3y Δ</th><th class=\"num\">p</th>",
    "<th>Factor</th><th>Salons</th><th class=\"num\">Odds of lasting</th><th class=\"num\">3-year survival</th><th class=\"num\">Evidence (p)</th>")
rep("const btRows=[['Density \"room\" only (pre-2019)',V.backtest.density_room_only_pre2019],['Legacy v1 score (pre-2019)',V.backtest.legacy_v1_pre2019],['Upgraded v2 score (pre-2019)',V.backtest.upgraded_v2_pre2019]];",
    "const btRows=[['Our ranking (this page)',V.backtest.legacy_v1_pre2019],['Alternative weighted to survival',V.backtest.upgraded_v2_pre2019],['Past survival only',V.backtest.past_survival_only_pre2019],['\"Room\" only',V.backtest.density_room_only_pre2019],['Past growth only',V.backtest.past_net_growth_only_pre2019]];")
a = t.index("$('svBt').innerHTML="); b = t.index("\n", a)
t = t[:a] + "$('svBt').innerHTML='<thead><tr><th>Ranking built in 2019</th><th class=\"num\">Top 25</th><th class=\"num\">Bottom 25</th><th class=\"num\">Difference</th><th class=\"num\">Link with growth</th></tr></thead><tbody>'+btRows.map(([nm,x])=>'<tr><td>'+esc(nm)+'</td><td class=\"num\">'+f1(x.top25_surv3_econ_pct)+'%</td><td class=\"num\">'+f1(x.bot25_surv3_econ_pct)+'%</td><td class=\"num\"><b>'+(x.spread_surv3_econ_pp>=0?'+':'')+f1(x.spread_surv3_econ_pp)+' pts</b></td><td class=\"num\">'+(x.spearman_net_growth.rho>=0?'+':'')+x.spearman_net_growth.rho.toFixed(2)+'</td></tr>').join('')+'</tbody>';" + t[b:]
rep("<th>Toulouse postal sector</th><th class=\"num\">Shops</th><th class=\"num\">5y net</th><th class=\"num\">5y close</th><th class=\"num\">3y surv (EB)</th><th class=\"num\">200 m retail+food</th>",
    "<th>Toulouse, by postcode</th><th class=\"num\">Shops</th><th class=\"num\">Change, 5 years</th><th class=\"num\">Closed, 5 years</th><th class=\"num\">Lasting 3 years</th><th class=\"num\">Shops and cafés within 200 m</th>")
t = t.replace("+f1(r.rm_lift)+' pp</td>", "+f1(r.rm_lift)+' pts</td>")
rep("esc(r.pp)", "esc(r.pp.replace(' pp',' pts'))")
open(HP, 'w').write(t)
print('top10', top10)
