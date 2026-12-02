import json
p='/home/claude/site/index.html'; t=open(p).read()
def rep(a,b):
    global t
    assert t.count(a)==1,(t.count(a),a[:70]); t=t.replace(a,b)
C={
'Clamart':dict(v='The biggest gap in the top 10: a well-off, fast-growing commuter town with too few salons and almost no barbers.',
 why='The model expects about 53 hairdressers; Clamart has 39, so 26% fewer than towns like it. Only 2 men\'s salons for about 19,000 residents aged 15–39. Only 1 salon in 38 closed last year, the lowest closure rate in the top 10, and population grew 3.3% a year in 2019–22, the fastest here.',
 ch=[['ZAC Panorama, on the former EDF research site, is built around shops at the foot of buildings; a second phase (Panorama 2) went through environmental review in June 2025.','https://www.mrae.developpement-durable.gouv.fr/IMG/pdf/2025-06-11_clamart_92_-_amenagement_zac_panorama_2_avis_signe_.pdf'],
     ['A project to finish Panorama adds about 435 flats and 18 houses, with shops on the ground floor.','https://www.drieat.ile-de-france.developpement-durable.gouv.fr/IMG/pdf/f01122p0250.pdf'],
     ['Trivaux-Garenne renewal: 700+ homes for sale and 350+ social homes, last buildings due December 2027, about 1,000 m² of shops (2021 plan).','https://www.clamart.fr/sites/default/files/LA_MAIRIE/Democratie_locale/Copil/Trivaux/CR%20Copil%20TG%2011%20fevrier%202021.pdf'],
     ['Grand Paris Express line 15 Sud (station Fort d\'Issy–Vanves–Clamart) is scheduled to open in autumn 2027.','https://www.bagneux92.fr/Statics/Actus/Actuellement_2026/07-08_juillet_aout-26/20260702_-_Reunion_360_quartier_Nord.pdf']],
 w='The number of salon shops hasn\'t grown in five years (29 in 2021, 29 now), and only 3 of the 6 opened in 2019–21 are still open (small numbers, so treat with care). Few students, and many residents work in Paris and may get their hair cut there.',
 fit='A premium barbershop for working adults and families, in Panorama or near the future line 15 station.'),
'Cergy':dict(v='Young, student-heavy and fast-moving, with a large city-centre project on the way.',
 why='About 49 hairdressers against 62 expected (21% fewer). The youngest customer base in the top 5: 43% of residents aged 15–39 and 34 students per 100 residents. Shop salons went from 27 to 38 in five years, with 28 openings and 11 closures.',
 ch=[['ZAC Grand Centre: 3,000 homes, 60,000 m² of offices and 25,000 m² of shops planned in the city centre.','https://www.mrae.developpement-durable.gouv.fr/IMG/pdf/2024-09-18_cergy_95_zac_grand_centre_avis_delibere.pdf'],
     ['146 homes being built at 5 boulevard de l\'Oise next to the Cergy-Préfecture RER station, delivery March 2029.','https://info.fr/cergy-travaux-lances-146-logements-5-boulevard-oise/'],
     ['Les 3 Fontaines is the largest shopping centre its owner Hammerson holds in France, at the heart of the Grand Centre.','https://www.lsa-conso.fr/herve-deniau-prend-la-direction-du-centre-commercial-les-3-fontaines,298506'],
     ['Neighbourhood shopping is fragile: the Franprix in Les Touleuses only reopened in October 2026, after three years closed.','https://www.economiematin.fr/?p=236075']],
 w='Income is below the national median (€22,560) and a quarter of residents are poor: prices have to fit students. There are already 9 men\'s salons, more barber competition than Clamart or Rueil. Much of the shopping sits in one mall, so the exact premises matter more than the town average.',
 fit='A fast, affordable barber for students and young workers, near Grand Centre and the RER.'),
'Toulouse':dict(v='The safest big market: salons last, customers are young, but competition is real.',
 why='Toulouse already has about the number of hairdressers the model expects (811 residents per salon). It ranks high for other reasons. 76% of the 51 shop salons opened in 2019–21 are still open, the best survival among big cities. 48% of residents are aged 15–39, and shop salons rose from 323 to 409 in five years (+27%).',
 ch=[['Metro line C (27 km, 21 stations, about 200,000 passengers a day) is due to open at the end of 2028.','https://metropole.toulouse.fr/3e-ligne'],
     ['City-owned shops leased in autumn 2026 went for about €200–210 per m² per year (45 m² at €9,450; 148 m² at €29,600).','https://metropole.toulouse.fr/sites/toulouse-fr/files/2026-09/baux_automne2026.pdf']],
 w='9.6% of salons closed in the last year and 63 men\'s salons already exist: it\'s a competitive city where the neighbourhood decides everything. Line C works will disrupt some streets until 2028.',
 fit='A barbershop in a growing district on the future line C, or near student areas, rather than the saturated centre.'),
'Rennes':dict(v='A young university city with fewer salons than expected and good survival.',
 why='243 hairdressers against about 286 expected (15% fewer). 48% of residents are aged 15–39 and there are 32 students per 100 residents. 72% of shop salons opened in 2019–21 are still open, and shop salons grew from 148 to 164.',
 ch=[['Eurorennes, the station district: about 1,500 homes and 16,300 m² of shops and restaurants planned (figures from a property site).','https://www.rennesimmo9.com/actualites/urbanisme-architecture/quartier-eurorennes-2026'],
     ['Blosne Est: about 1,300 homes under construction until 2030 (property site).','https://www.rennesimmo9.com/actualites/urbanisme-architecture/zac-blosne-est-rennes'],
     ['A city study counted 5.9 million unique visitors to the city centre in 2025.','https://www.economiematin.fr/veille-locale-35-rennes-une-etude-estime-a-5-9-millions-le-nombre-de-visiteurs-du-centre'],
     ['In summer 2025, 53% of surveyed city-centre merchants saw fewer visitors and blamed roadworks.','https://www.breizh-info.com/2025/07/25/249414/bilan-des-soldes-a-rennes-ete/']],
 w='Already 44 men\'s salons, and 50 shop salons closed in five years: a real, contested market. Income is below the national median, and city-centre roadworks hit footfall in 2025.',
 fit='A barbershop in Eurorennes or a growing district, aimed at students and young workers.'),
'Rueil-Malmaison':dict(v='The richest city in the top 10, with few barbers and a new district still filling up.',
 why='Median income of €37,730, the highest here. About as many hairdressers as expected, but only 4 men\'s salons. 6 of the 8 shop salons opened in 2019–21 are still open, and population grew 1.9% a year in 2019–22.',
 ch=[['The Arsenal eco-district is planned for 2,500 homes: about 800 were delivered in 2021–23, plus 238 more in the High Garden programme. Its 3,200 m² food hall is still to open.','https://www.villederueil.fr/app/uploads/2026/03/428-supplement-ETE-13-villages_compressed.pdf'],
     ['Line 15 Ouest station Rueil–Suresnes Mont-Valérien is due by 2031; the T1 tram is due in Rueil around late 2031.','https://www.sortiraparis.com/en/news/in-paris/articles/351301-extension-of-tram-line-t1-with-new-stations-toward-rueil-malmaison-by-2031'],
     ['A barber-and-hairdresser chain has opened in the town centre (rue de Maurepas): premium competition already exists.','https://www.planity.com/les-barboristes-coiffeurs-barbiers-rueil-malmaison-92500']],
 w='The oldest customer base of the top 5 (31% aged 15–39, 17% over 65) and almost no students. The new metro and tram only arrive around 2031.',
 fit='A premium barbershop for affluent men, in Arsenal or the town centre.'),
'Villejuif':dict(v='A clear gap and a new metro, but salons there have struggled to last.',
 why='36 hairdressers against about 46 expected (21% fewer), with only 1 men\'s salon for about 24,000 residents aged 15–39. Population grew 2.2% a year.',
 ch=[['Line 14 has served Villejuif–Gustave Roussy since 18 January 2025.','https://www.iledefrance-mobilites.fr/actualites/metro-ligne-14-villejuif-gustave-roussy'],
     ['Campus Grand Parc: 100,000 m² of labs and offices, with 2,000–7,000 jobs expected, main buildings from December 2025.','https://www.actu-juridique.fr/medecine/a-villejuif-100-000-m2-de-laboratoires-doivent-ouvrir-en-2025/'],
     ['About 300 homes are starting at the foot of the Gustave Roussy metro station (city 2025 plan).','https://www.villejuif.fr/Statics/Rubriques/Ma_ville/info_presse/Communiques_2024/2024-12-16_Communique_de_Presse_Grandsprojets2025.pdf'],
     ['Shop rents average about €327 per m² per year (range €177–555), from listings.','https://unemplacement.com/local-commercial/val-de-marne-94/villejuif-94800']],
 w='9.4% of salons closed last year and the number of shop salons hasn\'t grown in five years (23 then and now). Resale prices in Val-de-Marne are among the highest (median €62,000).',
 fit='A barbershop by the Gustave Roussy station, aimed at the new campus workers and residents.'),
'Noisy-le-Grand':dict(v='Steady growth, few closures, and a major transport hub arriving in 2027.',
 why='61 hairdressers against about 67 expected (9% fewer). Only 4.7% closed last year. Shop salons grew from 29 to 41 in five years, and population grew 1.9% a year.',
 ch=[['Noisy-Pôle Gare: about 1,620 homes over 15 years, first deliveries at the end of 2027, with several thousand m² of shops (documents give 4,500 to 11,200 m²).','https://www.metropolegrandparis.fr/sites/default/files/media/document/ZAC%20Noisy-P%C3%B4le%20Gare%20-%20Synth%C3%A8se%20de%20la%20PPVE%20et%20motifs%20de%20la%20d%C3%A9cision.pdf'],
     ['Line 15 Sud ends at Noisy-Champs, opening planned for autumn 2027.','https://www.sortiraparis.com/en/news/in-paris/articles/343880-lines-15-16-17-and-18-of-the-grand-paris-express-a-shift-in-the-projected-timetable-for-putting-the-lines-into-service']],
 w='Only 1 of the 4 shop salons opened in 2019–21 is still open (too few to conclude much). Strong openings recently may mean the gap is closing fast.',
 fit='A barbershop near Noisy-Champs, ahead of the line 15 opening and the new homes.'),
'Antony':dict(v='Rich and under-served, with a new district and metro station in 2027.',
 why='45 hairdressers against about 58 expected (22% fewer), median income €36,480, and only 2 men\'s salons.',
 ch=[['Antonypole: a new mixed district with about 259,000 m² of housing planned in the ZAC.','https://www.valleesud.fr/app/uploads/2025/02/Antonypole_Reunion-publique_10-fevrier.pdf'],
     ['The Antonypole station on line 18 was planned for 1 October 2027 (February 2025 public meeting); line 18 Massy–Orly is set for autumn 2027.','https://www.sortiraparis.com/en/news/in-paris/articles/343880-lines-15-16-17-and-18-of-the-grand-paris-express-a-shift-in-the-projected-timetable-for-putting-the-lines-into-service'],
     ['Shop rents in listings run about €202–450 per m² per year.','https://unemplacement.com/local-commercial/hauts-de-seine-92/antony-92160?p=2']],
 w='Slow growth (+0.7% a year), no growth in shop salons in five years (25 then and now), and only 1 of the 4 opened in 2019–21 still open. An older customer base.',
 fit='A premium barbershop in the centre or near Antonypole once the station opens.'),
'Villeurbanne':dict(v='A young, growing city with a new centre and a new tram, but high churn.',
 why='About as many hairdressers as expected (969 residents per salon). It ranks on its customers: 45% aged 15–39 and 20 students per 100 residents. 71% of shop salons opened in 2019–21 are still open, and population grew 1.9% a year.',
 ch=[['The Gratte-Ciel centre extension will hold 913 homes and 40 shops, with works until 2030. Lot B (226 homes, 4,500 m² of shops) is due in spring 2027.','https://www.grandlyon.com/fileadmin/user_upload/media/pdf/espace-presse/cp/2025/20250715_cp_point-avancement-villeurbanne-grand-centre.pdf'],
     ['The T6 tram extension opened on 14 February 2026, adding 10 stations to the La Doua campus.','https://www.lyonmag.com/article/150129/tram-t6'],
     ['A 700 m² Decathlon City opened in Gratte-Ciel in June 2026, a sign the new centre is attracting retailers.','https://info.fr/villeurbanne-decathlon-city-gratte-ciel-ouverture-24/']],
 w='9.9% of salons closed last year, the highest in the top 10: easy to open, hard to last. Residents were tired of the long centre works in 2025.',
 fit='A barbershop in the new Gratte-Ciel shops (2027) or along the T6 towards La Doua.'),
'Pessac':dict(v='The steadiest pick: in the top 12 in every version of the ranking.',
 why='About as many hairdressers as expected, so its rank comes from consistency. A big student population (44 per 100 residents, with the Bordeaux university campus), solid income (€28,840) and only 5.9% closed last year. Shop salons grew from 34 to 40.',
 ch=[['Saige renewal: 260 new homes, 1,003 renovated and 373 social homes demolished, running to 2032.','https://info.fr/pessac-quartier-saige-rehabilitation-mixite-sociale-2026/'],
     ['The bus network changed in December 2025 (Liane 4 split off, new express line H); tram A still links Pessac to Bordeaux.','https://www.bordeaux.fr/le-mag/bus-tramways-et-bateaux-du-nouveau-sur-le-reseau-de-transports-en-commun-bordelais'],
     ['Shop rents are estimated at about €240 per m² per year.','https://unemplacement.com/recherches/local-commercial/pessac-33600-60-m2/MV8R0']],
 w='Already slightly more salons than expected (6%), slow growth (+0.7% a year), and students spend less and leave in summer.',
 fit='An affordable, quick barber near the campus or the tram.')}
D=json.load(open('/home/claude/site/data.json')); D['cities']=C
json.dump(D,open('/home/claude/site/data.json','w'),ensure_ascii=False,separators=(',',':'))
s=t.index(" const W10={"); e=t.index("join('');",s)+len("join('');")
js=r''' const RS={'92':54000,'95':45000,'31':55000,'35':50000,'94':62000,'93':43000,'69':48000,'33':55000},CI=D.cities;
 const sm=(n,d)=>d<10?' <span class="mute">('+n+' of '+d+', small sample)</span>':'';
 $('t10').innerHTML=D.rank.slice(0,10).map((x,i)=>{const c=CI[x.ville]||{},ex=Math.round(x.dens*(1+x.gap_pct/100)*x.p/1e4),gp=Math.round(x.gap_pct/(1+x.gap_pct/100));
 const row=(a,b)=>'<tr><td>'+a+'</td><td class="n">'+b+'</td></tr>';
 return '<details class="cty"'+(i<3?' open':'')+'><summary><b class="r">'+x.robust_rank+'</b><span class="nm">'+esc(x.ville)+' <span class="mute">'+esc(x.dep)+'</span></span><span class="vd">'+esc(c.v||'')+'</span></summary><div class="cb">'+
 '<div class="cgrid"><div><h4>Why it ranks</h4><p>'+esc(c.why||'')+'</p><h4>What\'s changing</h4><ul>'+(c.ch||[]).map(z=>'<li>'+esc(z[0])+' <a href="'+z[1]+'" target="_blank" rel="noopener">source</a></li>').join('')+'</ul><h4>Watch out</h4><p>'+esc(c.w||'')+'</p><p class="fit"><b>Best fit:</b> '+esc(c.fit||'')+'</p></div>'+
 '<div><h4>The numbers</h4><table class="kvT"><tbody>'+row('Rank range (8 in 10 weightings)','#'+x.rank_p10+'–'+x.rank_p90)+row('In the top 5 / top 10','in '+Math.round(x.top5pct)+'% / '+Math.round(x.top10pct)+'% of runs')+row('Residents (2023)',fmt(x.p))+row('Population growth 2019–22',(x.g>0?'+':'')+x.g.toFixed(1)+'% a year')+row('Hairdressers (INSEE 2025)',fmt(x.bpe))+row('Expected by the model',fmt(ex)+' ('+(gp>0?'−':'+')+Math.abs(gp)+'% vs actual)')+row('Residents per salon',fmt(x.rps))+row('Shop salons 2021 → 2026',x.shops21+' → '+x.shops25)+row('Opened / closed, 5 years',x.sopen5+' / '+x.sclose5)+row('2019–21 shops still open',Math.round(x.ssurv*100)+'%'+sm(Math.round(x.ssurv*x.scoh),x.scoh))+row('Closed in the last 12 months',f1(x.close)+'%')+row('Men\'s salons now',x.men_shops)+row('Median income 2023',eur(Math.round(x.inc*1000)))+row('Poverty rate',f1(x.pov)+'%')+row('Aged 15–39 / 65+',f1(x.young)+'% / '+f1(x.o65)+'%')+row('Students per 100 residents',x.spr==null?'n/a':f1(x.spr))+row('Median salon resale, département',RS[x.dep]?eur(RS[x.dep]):'n/a')+'</tbody></table></div></div></div></details>'}).join('');'''
t=t[:s]+js+t[e:]
css='''.cty{background:#1d1f24;border:1px solid #2c2f36;border-radius:12px;margin:0 0 12px}.cty summary{cursor:pointer;list-style:none;display:flex;gap:14px;align-items:baseline;flex-wrap:wrap;padding:16px 18px}
.cty summary::-webkit-details-marker{display:none}.cty summary .r{color:#cdab4f;font-size:28px;font-weight:600;min-width:30px}.cty .nm{font-size:22px;font-weight:600}.cty .vd{flex:1;min-width:240px;color:#d9d3c4;font-size:15px}
.cty .cb{padding:0 18px 18px}.cgrid{display:grid;grid-template-columns:1.4fr 1fr;gap:28px}@media(max-width:760px){.cgrid{grid-template-columns:1fr}}
.cty h4{margin:14px 0 6px;font-size:14px;color:#cdab4f;text-transform:uppercase;letter-spacing:.04em}.cty p,.cty li{font-size:15px;line-height:1.55;color:#e6e0d2}.cty ul{padding-left:18px;margin:0}.cty a{color:#cdab4f}
.cty .fit{background:#26282e;border-radius:8px;padding:10px 12px}.kvT td{font-size:13.5px;padding:6px 4px}.kvT td:first-child{color:#a39d90}
'''
rep("</style></head>",css+"</style></head>")
rep('<div class="t10" id="t10"></div>','<p class="small mute" style="margin:-4px 0 14px">Click a city to open or close its profile. Local projects and figures were researched on 2 December 2026; each links to its source.</p><div id="t10" style="margin-top:8px"></div>')
# fix earlier ranking texts
rep("shop salons up 39% in five years.","shop salons up from 323 to 409 in five years (+27%).")
rep("The Arsenal eco-district on the Mont-Valérien plateau is nearly complete and adds thousands of residents in an area with few shops.","The Arsenal eco-district (2,500 homes planned, over 1,000 delivered so far) is still filling up, and the new metro and tram only arrive around 2031.")
open(p,'w').write(t); print('ok')
