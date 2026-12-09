p='/home/claude/site/index.html'; t=open(p).read()
def rep(a,b):
    global t
    assert t.count(a)==1,(t.count(a),a[:70]); t=t.replace(a,b)
rep("<h2>What explains where salons are: a model of every town in France</h2>","""<h2>What explains where salons are: a model of every town in France</h2>
<div class="note" style="max-width:900px;margin:0 0 26px"><b style="color:#cdab4f">In one minute.</b> The model guesses how many hairdressers a town should have, given who lives there and what the town is like. Its score (R²) is the share of the real differences between towns it gets right. We test it on towns it has never seen, so the score is honest.
<div class="scroll" style="margin-top:14px"><table><thead><tr><th></th><th>Old model</th><th>New model</th></tr></thead><tbody>
<tr><td>Places used</td><td>99 largest cities</td><td>All 34,770 communes and arrondissements; scored on the 2,198 towns of 5,000+</td></tr>
<tr><td>What it knows</td><td>5 things: over-65 share, jobs per resident, income, poverty, students</td><td>34 things: age, sex, class, income, movers, housing, origin, jobs, tourism, rents, surroundings, high street</td></tr>
<tr><td>Score, all hairdressers</td><td>66%, checked only on the same 99 cities (flattering)</td><td><b>49%</b> on towns of 5,000+ it never saw; <b>76%</b> on the 99 big cities it never saw</td></tr>
<tr><td>Score, salons with a shop</td><td>not tested</td><td><b>37%</b> (home hairdressers excluded)</td></tr>
<tr><td>Score, men's salons by name</td><td>not tested</td><td><b>16%</b>: weak, because most barbers don't say it in their name and most small towns have none</td></tr>
<tr><td>Biggest single factor</td><td>Over-65 share</td><td>The high street: small shops, cafés and restaurants per resident</td></tr></tbody></table></div>
<p class="small" style="margin:12px 0 0">So for a barbershop: about half of why one town has more salons than another is explained by data you can look up. The other half is the street, the premises, the owner and the price. You can try it on any town in the simulator below.</p></div>""")
end_model='linear model on log salons per resident for towns of 5,000+, robust standard errors.</p>\n</div></section>'
sim='''
<section class="band alt" id="sim"><div class="wrap">
<h2>Simulator: how many salons should this town have?</h2>
<p style="max-width:860px">Pick a town of 5,000+ residents. The model gives the number of salons a town like it usually has, next to the real number. Then move the sliders to see what changes the answer: a younger town, more cafés, a new district. It's the same model as above, with each town's own data loaded.</p>
<div class="simtop"><label class="small mute">Model<select id="sB"></select></label>
<label class="small mute" style="flex:1;min-width:220px">Town<div class="search" style="position:relative"><input id="sQ" type="search" placeholder="Type a town, e.g. Poitiers, Paris 11e…" autocomplete="off"><div class="res" id="sRes"></div></div></label>
<button id="sReset" class="btnS">Reset to real values</button></div>
<div class="grid2" style="gap:36px;align-items:start;margin-top:22px">
<div id="sOut"></div>
<div><h3 style="margin-top:0">What if…</h3><div id="sSl"></div></div></div>
<p class="small mute" style="margin-top:22px">How to read it: "expected" is what towns with the same profile have on average, after testing on towns the model never saw. The range is where 8 in 10 similar towns fall. A town above its range is crowded; below it, there may be room, but the model can't see the street, rents or competitors' quality. The sliders change one thing and keep the rest of the town as it is. That's a what-if, not a forecast: real towns rarely change one thing alone.</p>
</div></section>'''
rep(end_model,end_model+sim)
css='''.simtop{display:flex;gap:16px;flex-wrap:wrap;align-items:end}.simtop label{display:flex;flex-direction:column;gap:6px}
.simtop select,.simtop input{font:inherit;background:#1d1f24;color:#f3ecdc;border:1px solid #3a3d45;border-radius:8px;padding:9px 10px;min-width:200px}
.btnS{font:inherit;background:transparent;color:#cdab4f;border:1px solid #cdab4f;border-radius:8px;padding:9px 14px;cursor:pointer}
.sl{display:grid;grid-template-columns:1fr 92px;gap:2px 12px;align-items:center;margin:0 0 12px}.sl label{font-size:14px}.sl output{text-align:right;font-variant-numeric:tabular-nums;font-size:14px}
.sl input[type=range]{grid-column:1/3;width:100%;accent-color:#cdab4f}.sl .chg{color:#cdab4f}
.bigN{font-size:56px;font-weight:600;line-height:1;color:#f3ecdc}.gapP{font-size:20px;margin:10px 0 0}
.push{display:grid;grid-template-columns:1fr 60px;gap:4px 10px;font-size:14px}.push .u{color:#cdab4f}.push .d{color:#c9c3b5}
'''
rep("</style></head>",css+"</style></head>")
js=r'''<script>
(async()=>{try{
const S=await (await fetch('sim.json')).json(),C=S.cols,ix=Object.fromEntries(C.map((c,i)=>[c,i])),rows=S.rows,M=S.models;
const $=id=>document.getElementById(id),esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])),fmt=n=>Number(n).toLocaleString('en-GB');
const norm=s=>s.normalize('NFD').replace(/[̀-ͯ]/g,'').toLowerCase();
let B='hair',town=rows.find(r=>r[0]==='Poitiers')||rows[0],X={};
$('sB').innerHTML=Object.entries(M).map(([k,m])=>'<option value="'+k+'">'+esc(m.label)+' · score '+Math.round(m.r2.full*100)+'%</option>').join('');
const pc=v=>(v*100).toFixed(1)+'%';
// sliders in natural units: key, label, toModel(x), fromModel(v), fmt, step
const SL=[
['lpop','Residents',x=>Math.log(x),v=>Math.exp(v),x=>fmt(Math.round(x)),'pop'],
['sh014','Children under 15',x=>x/100,v=>v*100,x=>x.toFixed(1)+'%'],
['sh1524','Aged 15–24',x=>x/100,v=>v*100,x=>x.toFixed(1)+'%'],
['sh65','Aged 65+',x=>x/100,v=>v*100,x=>x.toFixed(1)+'%'],
['lmed','Median income (per person, yearly)',x=>Math.log(x),v=>Math.exp(v),x=>'€'+fmt(Math.round(x/100)*100)],
['pov','Poverty rate',x=>x,v=>v,x=>x.toFixed(1)+'%'],
['movers','Moved in during the last year',x=>x/100,v=>v*100,x=>x.toFixed(1)+'%'],
['sh_imm','Immigrant residents',x=>x/100,v=>v*100,x=>x.toFixed(1)+'%'],
['sh_appt','Homes that are flats',x=>x/100,v=>v*100,x=>x.toFixed(0)+'%'],
['sh_nocar','Households without a car',x=>x/100,v=>v*100,x=>x.toFixed(0)+'%'],
['sh_sec','Second homes',x=>x/100,v=>v*100,x=>x.toFixed(1)+'%'],
['ljpr','Jobs per resident',x=>Math.log(x),v=>Math.exp(v),x=>x.toFixed(2)],
['hs','Small shops per 1,000 residents',x=>Math.log1p(x),v=>Math.expm1(v),x=>x.toFixed(0)],
['lfood','Cafés and restaurants with staff, per 1,000',x=>Math.log1p(x),v=>Math.expm1(v),x=>x.toFixed(1)],
['ltour','Hotels and tourist lodgings, per 1,000',x=>Math.log1p(x),v=>Math.expm1(v),x=>x.toFixed(2)],
['ld_pole50k','Distance to a city of 50,000+ (km)',x=>Math.log(x+1),v=>Math.exp(v)-1,x=>x.toFixed(0)+' km']];
const colOf=k=>k==='hs'?'hs_'+B:k, rngOf=k=>S.range[colOf(k)];
const mean={};for(const c of C.slice(3))if(typeof rows[0][ix[c]]==='number'){let s=0;for(const r of rows)s+=r[ix[c]];mean[c]=s/rows.length}
function load(){X={};for(const c of C.slice(3))X[c]=town[ix[c]];X.hs=town[ix['hs_'+B]];X.pop=town[ix.pop]}
function predict(x){const m=M[B];let y=m.coef.const;for(const v of m.X){const key=v==='hs_shops'?'hs':v;y+=m.coef[v]*x[key]}
 const p=x.pop/1000;return{e:Math.max(0,Math.exp(y)*m.smear*p-.5),lo:Math.max(0,Math.exp(y-1.2816*m.sd)*p-.5),hi:Math.exp(y+1.2816*m.sd)*p-.5,y}}
function sliders(){ $('sSl').innerHTML=SL.map(([k,lab,to,fr,f],i)=>{const r=rngOf(k)||[X[k],X[k]];let lo=fr(Math.min(r[0],X[k])),hi=fr(Math.max(r[1],X[k]));if(k==='lpop'){lo=5000;hi=Math.max(hi,fr(X[k])*1.5)}
 const v=fr(X[k]),st=(hi-lo)/200;return '<div class="sl"><label for="s'+i+'">'+lab+'</label><output id="o'+i+'">'+f(v)+'</output><input type="range" id="s'+i+'" min="'+lo+'" max="'+hi+'" step="'+st+'" value="'+v+'"></div>'}).join('')+
 '<div class="sl"><label><input type="checkbox" id="sTop" '+(X.is_top10?'checked':'')+'> Biggest town within 10 km</label><span></span></div>'+
 '<div class="sl"><label for="sAdd">Salons you add (opening yours)</label><output id="oAdd">0</output><input type="range" id="sAdd" min="0" max="10" step="1" value="0"></div>';
 SL.forEach(([k,lab,to,fr,f],i)=>{$('s'+i).oninput=e=>{const x=+e.target.value;X[k]=to(x);if(k==='lpop')X.pop=x;$('o'+i).textContent=f(x);$('o'+i).classList.add('chg');out()}});
 $('sTop').onchange=e=>{X.is_top10=e.target.checked?1:0;out()};$('sAdd').oninput=e=>{$('oAdd').textContent=e.target.value;out()}}
function out(){const m=M[B],p=predict(X),real0={};load.call;const act=town[ix['n_'+B]]+ +($('sAdd')?$('sAdd').value:0);
 const base={};for(const c of C.slice(3))base[c]=town[ix[c]];base.hs=town[ix['hs_'+B]];base.pop=town[ix.pop];const p0=predict(base);
 const changed=Math.abs(p.e-p0.e)>.05;const gap=p.e-act;
 // drivers vs average town of 5,000+
 const contrib=m.X.map(v=>{const key=v==='hs_shops'?'hs':v,mu=v==='hs_shops'?mean['hs_'+B]:mean[v];return[v,m.coef[v]*(X[key]-mu)]});
 const lab={hs_shops:'Small shops',lfood:'Cafés and restaurants',sh65:'Over-65s',sh80:'Over-80s',sh014:'Children',sh1524:'Aged 15–24',sh_imm:'Immigrant share',ljpr:'Jobs per resident',sh_nocar:'Households without a car',sh_sec:'Second homes',cadres_10:'Managers in the area',is_top10:'Biggest town around',ld_pole50k:'Distance to a big city',lpop:'Town size',lmed:'Income',pov:'Poverty',movers:'New arrivals',sh_appt:'Flats',cadres:'Managers',ouvriers:'Blue-collar workers',male2064:'Men aged 20–64',ltour:'Tourism',lrent:'Rents',sh65_10:'Over-65s in the area',lmed_10:'Income in the area',lpopr_0_2:'Population 0–2 km',lpopr_2_5:'Population 2–5 km',lpopr_5_10:'Population 5–10 km',lpopr_10_20:'Population 10–20 km'};
 contrib.sort((a,b)=>b[1]-a[1]);const up=contrib.slice(0,4).filter(x=>x[1]>.01),dn=contrib.slice(-4).reverse().filter(x=>x[1]<-.01);
 const pct=x=>(x>0?'+':'−')+Math.abs(Math.round((Math.exp(x)-1)*100))+'%';
 const verdict=act>p.hi?'More salons than towns like it: crowded.':act<p.lo?'Fewer salons than towns like it: possible room.':'Within the normal range for towns like it.';
 $('sOut').innerHTML='<h3 style="margin-top:0">'+esc(town[0])+' <span class="mute" style="font-weight:400">'+esc(town[1])+'</span></h3><p class="small mute" style="margin:0 0 14px">'+esc(m.label)+'</p>'+
 '<div style="display:flex;gap:34px;flex-wrap:wrap"><div><div class="small mute">Expected'+(changed?' (with your changes)':'')+'</div><div class="bigN">'+Math.round(p.e)+'</div><div class="small mute">8 in 10 similar towns: '+Math.round(p.lo)+'–'+Math.round(p.hi)+'</div></div>'+
 '<div><div class="small mute">Actual'+(+$('sAdd')?.value?' (+ yours)':'')+'</div><div class="bigN" style="color:#cdab4f">'+fmt(act)+'</div><div class="small mute">'+(act?fmt(Math.round(X.pop/act))+' residents each':'none')+'</div></div></div>'+
 '<p class="gapP">'+(gap>=0.5?'Room for about <b>'+Math.round(gap)+'</b> more':gap<=-0.5?'<b>'+Math.round(-gap)+'</b> more than expected':'Right on what\'s expected')+'. '+verdict+'</p>'+
 (changed?'<p class="small" style="margin:6px 0 0">Real town: expected '+Math.round(p0.e)+'. Your changes move it by '+(p.e-p0.e>0?'+':'')+Math.round(p.e-p0.e)+'.</p>':'')+
 '<h3 style="margin-top:22px">Why, compared with an average town of 5,000+</h3><div class="push">'+up.map(x=>'<span>'+esc(lab[x[0]]||x[0])+'</span><span class="u" style="text-align:right">'+pct(x[1])+'</span>').join('')+dn.map(x=>'<span>'+esc(lab[x[0]]||x[0])+'</span><span class="d" style="text-align:right">'+pct(x[1])+'</span>').join('')+'</div>'+
 '<p class="small mute" style="margin-top:8px">Effect on salons per resident of how this town differs from the average, other things equal. Model score: '+Math.round(m.r2.full*100)+'% of differences between towns predicted (out of sample).</p>'}
function setTown(r){town=r;load();sliders();out();$('sQ').value=r[0]}
$('sB').onchange=e=>{B=e.target.value;setTown(town)};$('sReset').onclick=()=>setTown(town);
const nm=rows.map(r=>[norm(r[0]),r]);$('sQ').oninput=e=>{const q=norm(e.target.value.trim());if(q.length<2){$('sRes').innerHTML='';return}
 const hit=nm.filter(([n])=>n.startsWith(q)).concat(nm.filter(([n])=>!n.startsWith(q)&&n.includes(q))).slice(0,8);
 $('sRes').innerHTML=hit.map(([n,r],i)=>'<button data-i="'+rows.indexOf(r)+'">'+esc(r[0])+' <span class="mute">'+esc(r[1])+' · '+fmt(r[2])+'</span></button>').join('');
 $('sRes').querySelectorAll('button').forEach(b=>b.onclick=()=>{setTown(rows[+b.dataset.i]);$('sRes').innerHTML=''})};
setTown(town);
}catch(e){document.getElementById('sOut').textContent='Could not load the simulator: '+e.message}})();
</script></body></html>'''
assert t.endswith('</script></body></html>') or t.rstrip().endswith('</script></body></html>')
t=t.rstrip()[:-len('</body></html>')]+js[len('<script>')-8:] if False else t.rstrip()[:-len('</body></html>')]+js
open(p,'w').write(t); print('ok')
