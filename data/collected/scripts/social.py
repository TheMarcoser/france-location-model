import asyncio
from playwright.async_api import async_playwright
OUT='/home/claude/social/'
CSS='''@font-face{font-family:DMS;src:url(dm.woff2) format('woff2');font-weight:100 1000;unicode-range:U+0000-00FF,U+2000-206F,U+20AC,U+2192,U+2212,U+202F}
@font-face{font-family:DMS;src:url(dmx.woff2) format('woff2');font-weight:100 1000;unicode-range:U+0100-024F}
*{box-sizing:border-box;margin:0}html,body{width:1080px;height:1350px}
body{background:#15161a;color:#f3ecdc;font-family:DMS,sans-serif;padding:84px 84px 72px;display:flex;flex-direction:column;position:relative;overflow:hidden}
.top{display:flex;justify-content:space-between;align-items:center;font-size:26px;color:#a7a296}
.wm{font-size:34px;font-weight:800;letter-spacing:-.01em}.wm b{color:#f3ecdc}.wm span{color:#e2cfa3;font-weight:600}
h1{font-size:96px;line-height:1.02;font-weight:600;letter-spacing:-.025em;margin-top:70px}
h2{font-size:74px;line-height:1.05;font-weight:600;letter-spacing:-.02em;margin-top:56px}
.g{color:#cdab4f}.sub{font-size:34px;line-height:1.35;color:#e2cfa3;margin-top:30px;max-width:880px}
.mute{color:#a7a296}.main{flex:1;display:flex;flex-direction:column;justify-content:center;padding-bottom:40px}.main>*:first-child{margin-top:0}.foot{display:flex;justify-content:space-between;align-items:flex-end;font-size:21px;color:#8b877d;line-height:1.35;gap:30px}
.foot .pg{font-size:24px;color:#cdab4f;white-space:nowrap}
.rows{margin-top:44px;display:flex;flex-direction:column;gap:20px}
.row{display:grid;grid-template-columns:360px 1fr 180px;align-items:center;gap:22px;font-size:35px}
.row .bar{height:34px;border-radius:4px}.row .v{text-align:right;font-weight:600;font-variant-numeric:tabular-nums}
.big{font-size:200px;font-weight:600;line-height:.9;letter-spacing:-.04em;color:#cdab4f;margin-top:60px}
.note{border-left:4px solid #cdab4f;padding-left:24px;font-size:31px;line-height:1.4;color:#c9c3b5;margin-top:44px;max-width:860px}
.pair{display:grid;grid-template-columns:1fr 1fr;gap:28px;margin-top:60px}.box{background:#1f2026;border-radius:18px;padding:34px}
.box b{display:block;font-size:96px;font-weight:600;letter-spacing:-.03em;line-height:1}.box span{display:block;font-size:30px;color:#c9c3b5;margin-top:14px;line-height:1.3}
table{border-collapse:collapse;width:100%;margin-top:44px;font-size:31px}td{padding:15px 6px;border-bottom:1px solid #2f3138}td.n{text-align:right;font-variant-numeric:tabular-nums}td.d{color:#8b877d;font-size:24px}
th{font-size:22px;color:#8b877d;font-weight:500;text-align:right;padding:0 6px 10px}th:first-child{text-align:left}
.cta{display:inline-block;background:#cdab4f;color:#15161a;font-weight:600;font-size:38px;padding:24px 44px;border-radius:999px;margin-top:56px}
#mapc{width:912px;height:760px;margin-top:20px}
.leg{display:flex;gap:18px;font-size:22px;color:#c9c3b5;align-items:center;flex-wrap:wrap}.leg i{display:inline-block;width:28px;height:18px;border-radius:3px;margin-right:8px;vertical-align:-3px}
'''
TOP='<div class="top"><div class="wm"><b>100</b><span>horizon</span></div><div>{t}</div></div>'
def page(body,t='Barbershops en France'):
    i=body.rfind('<div class="foot">');main,ft=(body[:i],body[i:]) if i>=0 else (body,'')
    return '<!DOCTYPE html><html><head><meta charset="utf-8"><style>'+CSS+'</style></head><body>'+TOP.format(t=t)+'<div class="main">'+main+'</div>'+ft+'</body></html>'
def foot(src,pg):return f'<div class="foot"><div>{src}</div><div class="pg">{pg}</div></div>'
def rows(items,mx,col):return '<div class="rows">'+''.join(f'<div class="row"><span>{n}</span><div class="bar" style="width:{max(2,v/mx*100):.1f}%;background:{c if c else col}"></div><span class="v">{s}</span></div>' for n,v,s,c in items)+'</div>'
G='#cdab4f';B='#5f7fb0';N='#4a4c55'
nb=lambda x:f'{x:,}'.replace(',',' ')
slides={}
slides['carrousel_01']=page('<h1>95 049 salons de coiffure en France.<br><span class="g">Où reste-t-il de la place pour ton barbershop ?</span></h1><p class="sub">On a croisé les données publiques sur les 35 000 communes. Voilà ce qu\'elles disent.</p>'+foot('Données INSEE 2025, data.gouv.fr','Glisse →'))
slides['carrousel_02']=page('<h2>1 salon pour <span class="g">719 habitants</span> en moyenne.</h2><canvas id="mapc" width="1824" height="1520"></canvas><div class="leg"><span><i style="background:#4f6fa3"></i>peu de salons</span><span><i style="background:#8a8578"></i>moyenne</span><span><i style="background:#f0d98f"></i>beaucoup</span><span><i style="background:#26282e;outline:1px solid #3a3d45"></i>aucun salon</span></div>'+foot('Salons pour 10 000 habitants par commune. INSEE BPE 2025, populations légales.','2/8'))
slides['carrousel_03']=page('<h2>Le Sud est le marché <span class="g">le plus saturé</span>.</h2><p class="sub">Salons pour 10 000 habitants, par département.</p>'+rows([('Var',20.4,'20,4',G),('Alpes-Maritimes',20.1,'20,1',G),('Vaucluse',19.5,'19,5',G),('France',13.9,'13,9','#8a8578'),('Val-de-Marne',9.5,'9,5',B),('Hauts-de-Seine',8.5,'8,5',B),('Seine-Saint-Denis',8.4,'8,4',B)],20.4,G)+'<p class="note">Trois départements du Sud dépassent 19 salons pour 10 000 habitants, 40 % de plus que la moyenne.</p>'+foot('INSEE BPE 2025, populations légales.','3/8'))
slides['carrousel_04']=page('<h2>Paris a <span class="g">2 fois plus</span> de salons par habitant que sa petite couronne.</h2><div class="pair"><div class="box"><b class="g">16,9</b><span>salons pour 10 000 habitants à Paris</span></div><div class="box"><b style="color:#8197bb">8,4</b><span>en Seine-Saint-Denis<br>(8,5 dans les Hauts-de-Seine)</span></div></div><p class="note">Une partie des habitants se fait couper les cheveux près du travail. Un taux bas, c\'est une piste à vérifier sur le terrain, pas une preuve de demande.</p>'+foot('INSEE BPE 2025, populations légales.','4/8'))
slides['carrousel_05']=page('<h2>Le marché grandit encore.</h2><p class="sub">Dans les 100 plus grandes villes, sur les 12 derniers mois :</p><div class="pair"><div class="box"><b class="g">1 965</b><span>salons ouverts</span></div><div class="box"><b style="color:#8197bb">1 449</b><span>salons fermés</span></div></div><p class="note">Solde : +516 salons. Mais 1 salon sur 13 a fermé dans l\'année, et 27 villes sur 100 en ont perdu.</p>'+foot('Étude Locale (registre SIRENE), données au 1er novembre 2026.','5/8'))
slides['carrousel_06']=page('<h2>Racheter un salon coûte <span class="g">45 000 €</span> (prix médian).</h2><p class="sub">Prix médian de vente d\'un fonds de commerce, France.</p>'+rows([('Boulangerie',160000,'160 k€',N),('Bar',140000,'140 k€',N),('Restaurant',115000,'115 k€',N),('Restauration rapide',63000,'63 k€',N),('Salon de coiffure',45000,'45 k€',G),('Institut de beauté',40000,'40 k€',N)],160000,N)+'<p class="note">53 % des salons se sont vendus moins de 50 000 €. Le prix va de 30 000 € (Sarthe, Oise) à 62 000 € (Val-de-Marne), parmi les départements avec 40 ventes ou plus.</p>'+foot('Étude Locale d\'après le BODACC, 6 308 ventes, nov. 2021 à nov. 2026.','6/8'))
slides['carrousel_07']=page('<h2>À Paris, <span class="g">1 coiffeur sur 3</span> n\'a aucun lien sur sa fiche Google Maps.</h2>'+rows([('Site web',48.7,'48,7 %',G),('Réservation / réseau',18.4,'18,4 %','#8a8578'),('Aucun lien',32.9,'32,9 %',B)],60,G)+'<p class="note">Chez les plombiers et les restaurants, plus de 80 % ont un site. Être facile à trouver et à réserver reste un vrai avantage.</p>'+foot('Baromètre Linkuma, 1 671 fiches de coiffeurs parisiens, octobre 2026.','7/8'))
slides['carrousel_08']=page('<h2>La carte dit où regarder.<br><span class="g">Pas où signer.</span></h2><p class="sub">Loyer, passage, concurrents de la rue, prix pratiqués, profil du quartier : on étudie ton adresse et on te donne un verdict clair, en 72 h.</p><div><span class="cta">100horizon.com</span></div><p class="sub mute" style="font-size:30px;margin-top:40px">« 100 heures gagnées, un nouvel horizon. »</p>'+foot('Sources : INSEE, Étude Locale, Linkuma, via data.gouv.fr.','8/8'))
low=[('Grigny (91)',26842,10),('Carrières-sous-Poissy (78)',20825,8),('Garges-lès-Gonesse (95)',41791,17),('Bobigny (93)',56927,27),('Bagneux (92)',44572,22),('Romainville (93)',37152,19),('Bagnolet (93)',43086,24),('Villepinte (93)',41470,24)]
slides['post_villes']=page('<h2 style="font-size:60px">Les villes de 20 000+ habitants avec <span class="g">le moins de salons</span> par habitant.</h2><table><tr><th>Ville</th><th>Salons</th><th>Habitants par salon</th></tr>'+''.join(f'<tr><td>{n}</td><td class="n">{s}</td><td class="n g" style="font-weight:600">{nb(round(p/s))}</td></tr>' for n,p,s in low)+'<tr><td class="mute">Moyenne France</td><td></td><td class="n mute">719</td></tr></table><p class="note" style="margin-top:34px">Toutes en Île-de-France. Beaucoup d\'habitants se font couper ailleurs : une piste à vérifier, pas une garantie.</p>'+foot('INSEE BPE 2025, populations légales.',''),'Où ouvrir ?')
hi=[('Val-de-Marne',62000,88),('Calvados',60000,136),('Haute-Savoie',60000,114),('Yvelines',60000,145),('Pyrénées-Atlantiques',60000,53)];lo=[('Seine-Maritime',34000,139),('Mayenne',34000,46),('Drôme',31000,53),('Oise',30000,65),('Sarthe',30000,59)]
slides['post_prix']=page('<h2 style="font-size:60px">Le prix d\'un salon <span class="g">selon le département</span>.</h2><p class="sub">Prix médian de vente du fonds de commerce.</p>'+rows([(n,v,nb(v)+' €',G) for n,v,_ in hi],62000,G)+'<div style="height:8px"></div>'+rows([(n,v,nb(v)+' €',B) for n,v,_ in lo],62000,B)+'<p class="note">France : 45 000 €. Le prix du fonds seulement, sans les murs. Départements avec au moins 40 ventes.</p>'+foot('Étude Locale d\'après le BODACC, nov. 2021 à nov. 2026.',''),'Racheter ou créer ?')
MAPJS='''<script>(async()=>{const G=await (await fetch('../geo.json')).json(),D=await (await fetch('../data.json')).json();const c=document.getElementById('mapc'),x=c.getContext('2d');
const DB=[[8,'#4f6fa3'],[12,'#8197bb'],[16,'#8a8578'],[20,'#b39350'],[30,'#cdab4f'],[1e9,'#f0d98f']];let X0=1e9,Y0=1e9,X1=-1e9,Y1=-1e9;
const dec=(rings,cb)=>{for(const r of rings){let a=r[0],b=-r[1];cb('m',a,b);for(let i=2;i<r.length;i+=2){a+=r[i];b-=r[i+1];cb('l',a,b)}}};
for(const r of Object.values(G.d))dec(r,(t,a,b)=>{X0=Math.min(X0,a);X1=Math.max(X1,a);Y0=Math.min(Y0,b);Y1=Math.max(Y1,b)});
const k=Math.min(c.width/(X1-X0),c.height/(Y1-Y0))*.97,ox=(c.width-(X1-X0)*k)/2-X0*k,oy=(c.height-(Y1-Y0)*k)/2-Y0*k;
const path=r=>{x.beginPath();dec(r,(t,a,b)=>{t==='m'?x.moveTo(a*k+ox,b*k+oy):x.lineTo(a*k+ox,b*k+oy)});x.closePath()};
for(const [code,r] of Object.entries(G.c)){const cc=D.alias[code]||code,v=D.com[cc];let col='#26282e';if(v&&v[3]){const d=v[3]/v[2]*1e4;col=DB.find(b=>d<b[0])[1]}path(r);x.fillStyle=col;x.fill('evenodd')}
x.strokeStyle='#15161a';x.lineWidth=2.2;for(const r of Object.values(G.d)){path(r);x.stroke()}document.body.dataset.done=1})()</script>'''
slides['carrousel_02']=slides['carrousel_02'].replace('</body>',MAPJS+'</body>')
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox'])
        pg=await b.new_page(viewport={'width':1080,'height':1350})
        for name,html in slides.items():
            open(f'/home/claude/site/_social/{name}.html','w').write(html)
            await pg.goto(f'http://localhost:8765/_social/{name}.html');await pg.wait_for_timeout(600)
            if name=='carrousel_02':await pg.wait_for_selector('body[data-done]',timeout=60000)
            await pg.evaluate('document.fonts.ready');await pg.screenshot(path=OUT+name+'.png')
            ov=await pg.evaluate('document.body.scrollHeight>1350||document.body.scrollWidth>1080')
            print(name,'overflow' if ov else 'ok')
        await b.close()
asyncio.run(main())
