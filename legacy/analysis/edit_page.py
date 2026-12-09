p='/home/claude/site/index.html';s=open(p).read()
def rep(a,b):
    global s
    assert a in s,a[:60];s=s.replace(a,b)
rep('<h1>France has <em>95,049</em> hair salons. Where is there still room for a barbershop?</h1>','<h1>France has <em>95,049</em> hair salons. Where can a new barbershop still work?</h1>')
rep('<p class="lead">One salon for every 719 residents on average, but the spread is wide: the south coast is crowded, the inner Paris suburbs and big western cities are thin, and the market is still adding more salons than it loses.</p>',
'<p class="lead">One salon for every 719 residents on average. Most of the difference between towns comes down to one thing, age: older towns have far more salons. Once you account for who lives where, the best bets are a handful of well-off, growing suburbs where salons survive.</p>')
NEW='''
<section class="band alt" id="drivers"><div class="wrap grid2">
<div><h2>Age, not money, decides how many salons a town has</h2>
<p>We tested five things against salon density in France's 99 largest cities. The share of residents aged 65 and over explains more than half of the differences on its own. Each extra point of over-65s goes with about 0.75 more salons per 10,000 residents. Together the five factors explain <span id="r2"></span> of the differences.</p>
<div class="scroll"><table id="drvT"></table></div>
<p class="small mute">Strength is how sure the model is of the effect (t statistic): above 2 is clear, below 1 is noise. Each effect holds the other four constant.</p></div>
<div><div class="fig" style="min-height:380px"><svg id="ages" role="img" aria-label="Share of residents aged 65 and over against salons per 10,000 residents, 99 largest cities"></svg></div><p class="small mute">99 largest cities, 2025 salon counts, 2023 age structure. Gold: more salons than the national rate.</p></div>
</div></section>

<section class="band"><div class="wrap"><h2>Six things the data says that you wouldn't guess</h2>
<div class="cards" id="surp"></div></div></section>

<section class="band alt" id="ranking"><div class="wrap">
<h2>Where a new barbershop has the best odds: the ranking</h2>
<p>We scored the 99 largest cities, the ones where openings and closures over the last 12 months are published, on six things an investor would look at. Each one is turned into a score relative to the other cities, then weighted.</p>
<div class="scroll"><table id="methT"></table></div>
<p>Two corrections keep the ranking honest. Closure rates from a town with only 30 salons are noisy, so each town's rate is pulled toward what its income, poverty and age would predict, more strongly when the town is small. Income counts on a log scale, so very rich towns don't win on income alone. Weights are a judgement call, so we re-ran the ranking with 2,000 random sets of weights. The order below is each town's average position across all of them, with the range it lands in 8 times out of 10.</p>
<div class="cards" id="top5" style="margin-top:28px"></div>
<h3 style="margin-top:36px">Full table: top 20 and bottom 5</h3>
<div class="scroll"><table id="rankT"></table></div>
<p class="small mute" style="margin-top:10px">Expected vs actual: salons per 10,000 residents the model expects from the town's age, jobs, income, poverty and students, against the real figure. Closures: share of salons that closed in the 12 months to Nov 2026 (Étude Locale). Income: 2023 median standard of living.</p>
<div class="note" style="margin-top:18px">What this ranking is not: a recommendation to sign a lease. It cannot see rents, the street, competitors' prices or the share of men aged 15–44, and the salon counts mix barbers with every other hair salon. It says where the odds look better before that work starts.</div>
</div></section>
'''
rep('''</div></section>

<section class="band alt"><div class="wrap grid2">
<div><h2>The south coast''','''</div></section>
'''+NEW+'''
<section class="band"><div class="wrap grid2">
<div><h2>The south coast''')
rep('Many suburban residents probably get their hair cut near work, so a low rate there is a lead to check on the ground, not proof of unmet demand.','The inner suburbs are young: about 13–15% of residents are over 65, against 21% in Paris. Age explains most of this gap, so a low rate there is expected, not proof of unmet demand.')
rep('''<section class="band"><div class="wrap">
<h2>Towns of 20,000+ with the most and fewest salons per resident</h2><p>National benchmark: 719 residents per salon. Where a town has 2,000+ residents per salon, either demand goes elsewhere or there is a gap. That is the question a feasibility study answers.</p>
<div class="grid2" style="gap:28px"><div><h3>Fewest salons per resident (mainland)</h3><div class="scroll"><table id="lowT"></table></div></div><div><h3>Most salons per resident</h3><div class="scroll"><table id="hiT"></table></div></div></div>
</div></section>''','''<section class="band alt"><div class="wrap">
<h2>Big cities with fewer, and more, salons than their population predicts</h2><p>Raw counts mislead: a young town naturally has fewer salons. These lists compare each city with what its age, jobs, income, poverty and students predict. A shortfall is not automatically an opening: across the 99 cities, it does not predict more openings or fewer closures.</p>
<div class="grid2" style="gap:28px"><div><h3>Fewer than expected</h3><div class="scroll"><table id="lowT"></table></div></div><div><h3>More than expected</h3><div class="scroll"><table id="hiT"></table></div></div></div>
</div></section>''')
rep('<section class="band alt"><div class="wrap"><h2>What the national numbers can\'t tell you</h2>','''<section class="band"><div class="wrap"><h2>What we could not test, and why</h2>
<ul>
<li><b>Origin and nationality.</b> Barbershop demand is strong in some communities, so the share of immigrant residents would likely matter. INSEE publishes it for 2023, but only as file downloads we could not reach here.</li>
<li><b>Income by age and men aged 15–44.</b> The core barbershop customer. Also only available as INSEE downloads; we used the share aged 15–39, both sexes, instead.</li>
<li><b>Barbers on their own.</b> Official counts lump them in with all hair salons. The business register would let us count shops named "barber" or "barbier", but it could not be downloaded from here.</li>
<li><b>Rent and footfall.</b> Not in any open dataset at street level. Advertised commercial rents in Levallois-Perret, for example, run from roughly €250 to €450 per m² a year.</li>
</ul></div></section>
<section class="band alt"><div class="wrap"><h2>What the national numbers can't tell you</h2>''')
rep('<li><b>Recency:</b>','''<li><b>Age structure 2023, jobs located in each town 2023, median standard of living and poverty 2023 by commune:</b> Tableau de bord des mobilités durables (INSEE data), data.gouv.fr. <b>Students:</b> Ministry of Higher Education, enrolments 2025-26 by commune (missing for Paris, Lyon, Marseille and Antibes, which use a model without students). <b>Population growth:</b> legal populations 2016 and 2022 from successive commune references.</li>
<li><b>Ranking method:</b> six standardised factors capped at ±2, closure rates shrunk toward a model prediction with weight salons/(salons+60), log income, 2,000 Dirichlet weightings for robustness. Density model R² 0.66 across 95 cities with student data.</li>
<li><b>Recency:</b>''')
# JS
rep("const big=Object.entries(D.com).filter(([c,r])=>r[2]>=20000&&r[3]).map(([c,r])=>({n:r[0],d:r[1],p:r[2],s:r[3],r:r[3]/r[2]*1e4}));",
"const RK=D.rank;")
rep("""const head='<thead><tr><th>Town</th><th class="n">Residents</th><th class="n">Salons</th><th class="n">Per salon</th></tr></thead>';""",
"""const head='<thead><tr><th>City</th><th class="n">Actual</th><th class="n">Expected</th><th class="n">Difference</th></tr></thead>';""")
rep("""const tr=x=>'<tr><td>'+esc(x.n)+' <span class="mute">'+esc(x.d)+'</span></td><td class="n">'+fmt(x.p)+'</td><td class="n">'+fmt(x.s)+'</td><td class="n">'+fmt(Math.round(x.p/x.s))+'</td></tr>';""",
"""const tr=x=>'<tr><td>'+esc(x.ville)+' <span class="mute">'+esc(x.dep)+'</span></td><td class="n">'+f1(x.dens)+'</td><td class="n">'+f1(x.pred)+'</td><td class="n">'+(x.gap_pct>0?'−':'+')+Math.abs(Math.round(x.gap_pct))+'%</td></tr>';""")
rep("const lo=big.filter(x=>x.d.length===2).sort((a,b)=>a.r-b.r).slice(0,12),hi=[...big].sort((a,b)=>b.r-a.r).slice(0,12);",
"const lo=[...RK].sort((a,b)=>b.gap_pct-a.gap_pct).slice(0,10),hi=[...RK].sort((a,b)=>a.gap_pct-b.gap_pct).slice(0,10);")
JS=r'''
 const M=D.model;$('r2').textContent=Math.round(M.r2*100)+'%';
 const dn={o65:['Share aged 65+','per extra point','salons /10k'],jpr:['Jobs per resident','per extra job per resident',''],inc_c:['Median income','per extra €1,000',''],pov_c:['Poverty rate','per extra point',''],spr:['Students per 100 residents','per extra student per 100','']};
 const sv=t=>Math.abs(t)>=3?'Very clear':Math.abs(t)>=2?'Clear':Math.abs(t)>=1?'Weak':'None';
 $('drvT').innerHTML='<thead><tr><th>Factor</th><th class="n">Effect on salons per 10,000</th><th class="n">Strength</th></tr></thead><tbody>'+Object.keys(dn).map(k=>{const v=M.density[k];return '<tr><td>'+esc(dn[k][0])+'<br><span class="mute small">'+esc(dn[k][1])+'</span></td><td class="n">'+(v[0]>0?'+':'')+v[0].toFixed(2)+'</td><td class="n">'+sv(v[1])+' ('+v[1].toFixed(1)+')</td></tr>'}).join('')+'</tbody>';
 const ag=$('ages');const adraw=()=>{const W=ag.clientWidth,H=ag.clientHeight,L=40,B=34,R=14,Tp=12;const x0=8,x1=32,y1=32;const X=v=>L+(v-x0)/(x1-x0)*(W-L-R),Y=v=>H-B-v/y1*(H-B-Tp);let g='';
  for(const v of [0,10,20,30])g+='<line x1="'+L+'" x2="'+(W-R)+'" y1="'+Y(v)+'" y2="'+Y(v)+'" stroke="#2f3138"/><text x="'+(L-6)+'" y="'+(Y(v)+4)+'" text-anchor="end" font-size="12" fill="#a7a296">'+v+'</text>';
  for(const v of [10,15,20,25,30])g+='<text x="'+X(v)+'" y="'+(H-B+17)+'" text-anchor="middle" font-size="12" fill="#a7a296">'+v+'%</text>';
  g+='<text x="'+(W-R)+'" y="'+(H-3)+'" text-anchor="end" font-size="12" fill="#a7a296">Share of residents aged 65+ →</text><text x="'+L+'" y="'+Tp+'" font-size="12" fill="#a7a296">salons /10k</text>';
  g+=RK.map(x=>'<circle cx="'+X(x.o65).toFixed(1)+'" cy="'+Y(Math.min(x.dens,32)).toFixed(1)+'" r="4.5" fill="'+(x.dens>=13.9?'#cdab4f':'#5f7fb0')+'" fill-opacity=".85"><title>'+esc(x.ville)+': '+f1(x.dens)+' per 10k, '+f1(x.o65)+'% aged 65+</title></circle>').join('');
  if(W>480)for(const n of ['Cannes','Vichy','Saint-Denis','Cergy','Nice','Clamart']){const x=RK.find(e=>e.ville===n);if(!x)continue;const rt=X(x.o65)>W-120;g+='<text x="'+(X(x.o65)+(rt?-8:8))+'" y="'+(Y(Math.min(x.dens,32))+4)+'" text-anchor="'+(rt?'end':'start')+'" font-size="12" fill="#f3ecdc">'+esc(n)+'</text>'}
  ag.innerHTML=g};new ResizeObserver(adraw).observe(ag);
 const pes=RK.find(x=>x.ville==='Pessac'),sar=RK.find(x=>x.ville==='Sarcelles'),mea=RK.find(x=>x.ville==='Meaux');
 const S=[['Older towns have far more salons','56%','of the difference between big cities is explained by the share of residents over 65 alone. Traditional salons live on regular, older clients, so a young town with few salons is normal, not a gap.'],
 ['Rich towns have fewer salons, but bigger ones worth more','+€2,100','in median resale price for every extra €1,000 of median income in a département, holding salon density, age and jobs constant. In richer cities more salons employ staff (correlation +0.39), so each one serves more clients.'],
 ['Students don\'t fill salons','−0.09','correlation between students per resident and salon density. Pessac has '+Math.round(pes.spr)+' students per 100 residents and a perfectly ordinary salon density.'],
 ['Room on paper isn\'t filled faster','0.07','correlation between a city\'s salon shortfall (versus what its population predicts) and its net openings last year. Gaps don\'t close by themselves, which suggests many reflect habits rather than missed demand.'],
 ['Poorer towns lose more salons','+0.33','correlation between a city\'s poverty rate and its closure rate. Sarcelles closed '+f1(sar.close)+'% of its salons in a year, Meaux '+f1(mea.close)+'%, against 7.9% across the 100 largest cities.'],
 ['A salon costs less to buy than a snack bar','€45,000','median sale price of a hair salon business, against €63,000 for fast food and €140,000 for a bar. Only beauty salons are cheaper.']];
 $('surp').innerHTML=S.map(x=>'<div class="card"><div class="big">'+esc(x[1])+'</div><h3 style="margin-top:12px">'+esc(x[0])+'</h3><p class="small" style="margin:0;color:#c9c3b5">'+esc(x[2])+'</p></div>').join('');
 const Wt=M.weights,mn={room:['Room','Salons per resident compared with what the town\'s age, jobs, income, poverty and students predict.'],survival:['Survival','Share of salons that closed in the last 12 months (lower is better), corrected for small towns.'],value:['Spending power','Median standard of living (log). Richer towns pay more per cut and salons resell for more.'],young:['Young customers','Share of residents aged 15–39 and students per resident: the barbershop customer base.'],growth:['Growth','Population growth per year, 2016–2022.'],momentum:['Momentum','Net openings in the last 12 months (corrected for small towns). Kept light: one year is noisy.']};
 $('methT').innerHTML='<thead><tr><th>Factor</th><th>What it measures</th><th class="n">Weight</th></tr></thead><tbody>'+Object.keys(Wt).map(k=>'<tr><td><b>'+esc(mn[k][0])+'</b></td><td>'+esc(mn[k][1])+'</td><td class="n">'+Math.round(Wt[k]*100)+'%</td></tr>').join('')+'</tbody>';
 const why={Clamart:['Fewest salons per resident of any well-off suburb, with almost no closures and fast growth.','Few younger residents and students, so it suits a premium barbershop for working adults more than a student price point. Line 15 Sud (Fort d\'Issy–Vanves–Clamart station) is due in autumn 2027.'],
 Cergy:['Youngest customer base in the top five (43% aged 15–39, 34 students per 100 residents) and the strongest net openings: 9 opened, 2 closed.','Income is below the national median, so prices have to fit. Salon numbers already match what its young population predicts: the case is momentum and customers, not a gap.'],
 'Levallois-Perret':['Lowest closure rate of any big city (1 in 74 last year), high income and steady growth.','Already more salons than its population predicts, and commercial rents are among the highest in the suburbs. A place to win on quality, not on a gap.'],
 Antony:['A quarter fewer salons than expected, the highest income of the five, and 78% of salons employ staff.','Older and slower-growing. The Antonypole redevelopment plans about 45,600 m² of new shops and services around a future line 18 station.'],
 'Créteil':['29% fewer salons than expected, about 33,000 students enrolled in the town, and positive net openings.','Lower income and 23% poverty, so price-sensitive. The Créteil-L\'Échat station on line 15 Sud is due in autumn 2027.']};
 const t5=RK.slice(0,5);$('top5').innerHTML=t5.map(x=>'<div class="card"><p class="small mute" style="margin:0">#'+x.robust_rank+' · in the top '+x.rank_p90+' in 8 of 10 weightings</p><h3 style="font-size:24px;margin:6px 0 10px">'+esc(x.ville)+' <span class="mute" style="font-weight:400;font-size:16px">'+esc(x.dep)+'</span></h3><dl class="dl"><dt>Salons per 10,000, actual / expected</dt><dd>'+f1(x.dens)+' / '+f1(x.pred)+'</dd><dt>Residents per salon</dt><dd>'+fmt(x.rps)+'</dd><dt>Opened / closed, 12 months</dt><dd>'+x.o+' / '+x.f+'</dd><dt>Median income 2023</dt><dd>'+eur(Math.round(x.inc*1000))+'</dd><dt>Aged 15–39 · 65+</dt><dd>'+f1(x.young)+'% · '+f1(x.o65)+'%</dd><dt>Growth per year</dt><dd>'+(x.g>0?'+':'')+x.g.toFixed(1)+'%</dd></dl>'+(why[x.ville]?'<p class="small" style="margin:14px 0 6px"><b class="g" style="color:#cdab4f">Why it ranks: </b>'+esc(why[x.ville][0])+'</p><p class="small mute" style="margin:0"><b>Watch out: </b>'+esc(why[x.ville][1])+'</p>':'')+'</div>').join('');
 const rrow=x=>'<tr><td class="n">'+x.robust_rank+'</td><td>'+esc(x.ville)+' <span class="mute">'+esc(x.dep)+'</span></td><td class="n">'+x.rank_p10+'–'+x.rank_p90+'</td><td class="n">'+f1(x.dens)+' / '+f1(x.pred)+'</td><td class="n">'+f1(x.close)+'%</td><td class="n">'+eur(Math.round(x.inc*1000))+'</td><td class="n">'+f1(x.young)+'%</td><td class="n">'+(x.g>0?'+':'')+x.g.toFixed(1)+'%</td></tr>';
 $('rankT').innerHTML='<thead><tr><th class="n">#</th><th>City</th><th class="n">Range</th><th class="n">Salons /10k actual / expected</th><th class="n">Closed</th><th class="n">Income</th><th class="n">Aged 15–39</th><th class="n">Growth</th></tr></thead><tbody>'+RK.slice(0,20).map(rrow).join('')+'<tr><td colspan="8" class="mute small">…</td></tr>'+RK.slice(-5).map(rrow).join('')+'</tbody>';
'''
rep(" $('lowT').innerHTML=head", JS+" $('lowT').innerHTML=head")
# Caen spotlight wording relies on residents per salon; fine.
open(p,'w').write(s);print('ok')
