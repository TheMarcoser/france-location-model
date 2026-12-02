p='/home/claude/site/index.html'; t=open(p).read()
def rep(a,b):
    global t
    assert t.count(a)==1,(t.count(a),a[:70]); t=t.replace(a,b)
sec='''<section class="band" id="top10"><div class="wrap">
<h2>The 10 best of France's 99 largest cities to open a barbershop</h2>
<p style="max-width:860px">We scored the 99 largest cities on room left (salons per resident compared with what the model expects), how long new salons last, spending power, young customers, growth and recent openings. To avoid depending on our own weights, we re-ran the ranking 3,000 times with random weights. The range shows where each city lands 8 times out of 10. Full method and table <a href="#ranking" style="color:#cdab4f">further down</a>.</p>
<div class="t10" id="t10"></div>
<div class="grid2" style="gap:36px;align-items:start;margin-top:40px">
<div><h3 style="margin-top:0">How accurate is the model on these 99 cities?</h3>
<p>For each city the model predicts how many hairdressers it should have from its people, its high street and its surroundings. Each prediction is made by a version of the model that never saw that city's département, so it can't cheat. Then we compare with the real number:</p>
<div class="acc"><div><div class="bigN" style="font-size:44px">81%</div><div class="small mute">of the differences between cities explained (R²)</div></div>
<div><div class="bigN" style="font-size:44px">±9%</div><div class="small mute">typical miss (median city)</div></div>
<div><div class="bigN" style="font-size:44px">84%</div><div class="small mute">of cities within ±20%</div></div></div>
<ul class="small" style="line-height:1.6;padding-left:18px">
<li>Half the cities are within ±10% of the prediction, 84% within ±20% and 91% within ±30%.</li>
<li>For comparison, assuming every city has the national average per resident would miss by 23% for the typical city. The model cuts that error by more than half.</li>
<li>The biggest misses are useful too. Aulnay-sous-Bois, Montreuil and Cherbourg have 35–45% fewer salons than predicted; Drancy and Cannes about 30% more. Those are the cities to look at first, in both directions.</li>
<li>What it doesn't prove: a city with fewer salons than predicted is not automatically a safe bet. Across the 99 cities, the gap alone doesn't predict more openings or better survival. That's why the ranking also weighs survival, spending power and customers, and why the next step is a survival model.</li></ul></div>
<div><div class="fig" style="min-height:420px"><svg id="accS" role="img" aria-label="Predicted against actual salons per 10,000 residents, 99 largest cities"></svg></div>
<p class="small mute">Each dot is a city: salons per 10,000 residents, predicted (across) vs actual (up). On the line = exactly as predicted. Below the line = fewer salons than predicted (possible room). Gold = top 10. Hover for names.</p></div></div>
</div></section>
'''
rep('<section class="band alt" id="drivers">',sec+'<section class="band alt" id="drivers">')
css='''.t10{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:14px;margin-top:22px}
.t10 .c{background:#1d1f24;border:1px solid #2c2f36;border-radius:12px;padding:16px 18px}.t10 .c b.r{color:#cdab4f;font-size:28px;font-weight:600;margin-right:10px}
.t10 .c h3{display:inline;font-size:21px;margin:0}.t10 .c p{margin:8px 0 10px;font-size:14px;color:#d9d3c4}.t10 .kv{display:flex;flex-wrap:wrap;gap:4px 14px;font-size:13px;color:#a39d90}.t10 .kv b{color:#f3ecdc;font-weight:500}
.acc{display:flex;gap:28px;flex-wrap:wrap;margin:16px 0 18px}
'''
rep("</style></head>",css+"</style></head>")
js=r''' const W10={'Clamart':'The model expects 35% more salons than it has, only 2 men\'s salons, almost no closures last year, and the fastest population growth in the top 10.','Cergy':'27% fewer salons than expected, the youngest customer base in the top 5 (43% aged 15–39) and shop salons up from 27 to 44 in five years.','Toulouse':'Already about as many salons as expected, but the strongest numbers on survival (76% of 2019–21 shops still open) and a very young, growing city.','Rennes':'18% fewer salons than expected, nearly half the residents aged 15–39, and 72% of 2019–21 shops still open.','Rueil-Malmaison':'The richest city in the top 10 (€37,700 median), only 4 men\'s salons, steady growth and few failures.','Villejuif':'27% fewer salons than expected and just 1 men\'s salon, around a fast-growing new district. Watch out: 9.4% of salons closed last year.','Noisy-le-Grand':'10% fewer salons than expected, few closures (4.7% last year) and growing almost 2% a year.','Antony':'29% fewer salons than expected, rich (€36,500 median) and only 2 men\'s salons.','Villeurbanne':'Young (45% aged 15–39) and growing, at about the expected number of salons. Busy market: 9.9% closed last year.','Pessac':'The steadiest result: in the top 12 in every version of the ranking. Close to the expected number of salons, average-to-good survival.'};
 $('t10').innerHTML=D.rank.slice(0,10).map(x=>'<div class="c"><b class="r">'+x.robust_rank+'</b><h3>'+esc(x.ville)+'</h3> <span class="mute">'+esc(x.dep)+'</span><p>'+esc(W10[x.ville]||'')+'</p><div class="kv"><span>Range <b>#'+x.rank_p10+'–'+x.rank_p90+'</b></span><span>Residents per salon <b>'+fmt(x.rps)+'</b></span><span>Salons vs expected <b>'+(x.gap_pct>0?'−':'+')+Math.abs(Math.round(x.gap_pct/(1+x.gap_pct/100)))+'%</b></span><span>Closed last year <b>'+f1(x.close)+'%</b></span><span>Men\'s salons <b>'+x.men_shops+'</b></span></div></div>').join('');
 const asv=$('accS');const adr=()=>{const W=asv.clientWidth,H=asv.clientHeight,L=40,B=36,R=12,Tp=12,mn=4,mx=32;const X=v=>L+(v-mn)/(mx-mn)*(W-L-R),Y=v=>H-B-(v-mn)/(mx-mn)*(H-B-Tp);let g='<line x1="'+X(mn)+'" y1="'+Y(mn)+'" x2="'+X(mx)+'" y2="'+Y(mx)+'" stroke="#8a8578" stroke-dasharray="4 4"/>';
 for(const v of [5,10,15,20,25,30]){g+='<text x="'+X(v)+'" y="'+(H-B+16)+'" fill="#8a8578" font-size="11" text-anchor="middle">'+v+'</text><text x="'+(L-6)+'" y="'+(Y(v)+4)+'" fill="#8a8578" font-size="11" text-anchor="end">'+v+'</text>'}
 g+='<text x="'+(W/2)+'" y="'+(H-4)+'" fill="#a39d90" font-size="12" text-anchor="middle">Predicted salons per 10,000</text><text transform="translate(12,'+(H/2)+') rotate(-90)" fill="#a39d90" font-size="12" text-anchor="middle">Actual</text>';
 const top=new Set(D.rank.slice(0,10).map(x=>x.ville));for(const x of [...D.rank].sort((a,b)=>top.has(a.ville)-top.has(b.ville))){const t=top.has(x.ville);g+='<circle cx="'+X(x.pred)+'" cy="'+Y(x.dens)+'" r="'+(t?6:4)+'" fill="'+(t?'#cdab4f':'#8a8578')+'" fill-opacity="'+(t?1:.6)+'"><title>'+esc(x.ville)+': '+f1(x.dens)+' actual, '+f1(x.pred)+' predicted</title></circle>'}
 for(const n of ['Clamart','Cergy','Rennes','Aulnay-sous-Bois','Drancy','Cannes','Paris']){const x=D.rank.find(r=>r.ville===n);if(x)g+='<text x="'+(X(x.pred)+8)+'" y="'+(Y(x.dens)+4)+'" fill="'+(top.has(n)?'#cdab4f':'#c9c3b5')+'" font-size="11">'+esc(n)+'</text>'}
 asv.innerHTML=g};adr();new ResizeObserver(adr).observe(asv);
'''
rep(" const M2=D.model2;",js+" const M2=D.model2;")
open(p,'w').write(t); print('ok')
