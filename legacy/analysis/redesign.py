import re
p='/home/claude/site/index.html'; L=open(p).read().split('\n')
def blk(a,b): return '\n'.join(L[a-1:b])
head='\n'.join(L[:73]); tail='\n'.join(L[263:])
hero=blk(74,94); top10=blk(96,113); drivers=blk(114,120); model=blk(121,155); review=blk(156,182); sim=blk(183,193)
surp=blk(194,197); flows=blk(198,211); ranking=blk(212,222)
south=blk(223,229); expact=blk(230,234); churn=blk(235,239); resale=blk(240,244); web=blk(245,249); spots=blk(250,251)
cannot=blk(252,259); cta=blk(260,262)
mid=blk(263,263)
def kick(s,k,sid=None,alt=None):
    s=s.replace('<h2>','<div class="kick">'+k+'</div><h2>',1)
    if sid and 'id="' not in s.split('>')[0]: s=s.replace('<section class="band','<section id="'+sid+'" class="band',1)
    if alt is not None:
        first=s.split('>')[0]+'>'
        cls=re.search(r'class="([^"]*)"',first).group(1); base=' '.join(c for c in cls.split() if c!='alt'); new=base+(' alt' if alt else '')
        s=s.replace('class="'+cls+'"','class="'+new+'"',1)
    return s
def part(n,title,sub,pid):
    return f'<section class="part" id="{pid}"><div class="wrap"><div class="pnum">Part {n}</div><div class="ptitle">{title}</div><p class="psub">{sub}</p></div></section>'
out=[head,
'<nav class="topnav" aria-label="Sections"><div class="wrap navin"><a href="#top" class="brand">100<span>horizon</span></a><div class="links"><a href="#summary">Summary</a><a href="#top10">Top 10</a><a href="#sim">Simulator</a><a href="#flows">Openings</a><a href="#ranking">Ranking</a><a href="#market">Market</a><a href="#method">Method</a><a href="#sources">Sources</a></div></div><div class="prog" id="prog"></div></nav>',
hero.replace('<header class="band">','<header class="band" id="top">',1), mid if mid.strip() else '',
kick(surp,'The short version','summary',False),
part(1,'Where to open','The ten best large cities, a simulator for any town of 5,000+, and the full ranking.','p1'),
kick(top10,'01 · Top 10 cities',None,False),
kick(sim,'02 · Simulator',None,True),
kick(ranking,'03 · Full ranking',None,False),
part(2,'How the market moves','Openings and closures, crowded and under-served areas, what salons sell for.','market'),
kick(flows,'04 · Openings and closures',None,True),
kick(south,'05 · Crowded areas','south',False),
kick(expact,'06 · Cities vs expectations','expact',True),
kick(churn,'07 · Churn','s-churn',False),
kick(resale,'08 · Buying a salon','resale',True),
kick(web,'09 · Online presence and long-term growth','s-web',False),
part(3,'How we know','The model behind the numbers, how well it predicts, and its limits. For readers who want to check our work.','method'),
kick(model,'10 · The model',None,False),
kick(drivers,'11 · Age and the city model',None,True),
kick(review,'12 · Econometric review',None,False),
kick(cannot,'13 · Limits','limits',True),
'<section class="band" id="minor"><div class="wrap"><details class="more"><summary>Minor findings: Caen and Poitiers up close (click to open)</summary>'+spots.replace('<section class="band"><div class="wrap">','<div>').replace('</div></div></section>','</div></div>')+'</details></div></section>',
kick(cta,'Next step','cta',False),
tail.replace('<footer class="band">','<footer class="band" id="sources">',1)]
html='\n'.join(out)
css='''
.more{background:var(--bg2);border:1px solid var(--line);border-radius:12px;padding:6px 20px}.more>summary{cursor:pointer;padding:14px 0;color:var(--mute);font-size:16px}.more[open]>summary{color:var(--ink)}
html{scroll-behavior:smooth}body{font-size:17px;line-height:1.65}
section[id],header[id],footer[id]{scroll-margin-top:64px}
.band{padding:88px 0}.band p{max-width:72ch}
h2{font-size:clamp(28px,3.4vw,42px);line-height:1.15;letter-spacing:-.015em;margin:0 0 18px;max-width:28ch}
h3{font-size:20px;letter-spacing:-.005em}
.kick{display:inline-block;color:var(--gold);font-size:13px;font-weight:600;letter-spacing:.12em;text-transform:uppercase;margin:0 0 14px;padding:4px 10px;border:1px solid rgba(205,171,79,.35);border-radius:999px}
.part{padding:110px 0 70px;background:radial-gradient(1200px 300px at 10% 0%,rgba(205,171,79,.10),transparent 60%),var(--bg);border-top:1px solid var(--line)}
.pnum{color:var(--gold);font-size:14px;font-weight:600;letter-spacing:.14em;text-transform:uppercase}
.ptitle{font-size:clamp(40px,6vw,72px);font-weight:600;letter-spacing:-.03em;line-height:1;margin:10px 0 16px;color:var(--ink)}
.psub{font-size:19px;color:var(--mute);max-width:60ch;margin:0}
.topnav{position:sticky;top:0;z-index:50;background:rgba(21,22,26,.86);backdrop-filter:blur(10px);-webkit-backdrop-filter:blur(10px);border-bottom:1px solid var(--line)}
.navin{display:flex;align-items:center;gap:22px;height:56px}.topnav .brand{font-weight:600;color:#f3ecdc;text-decoration:none;font-size:18px;white-space:nowrap}.topnav .brand span{color:#e2cfa3}
.topnav .links{display:flex;gap:4px;overflow-x:auto;scrollbar-width:none}.topnav .links::-webkit-scrollbar{display:none}
.topnav .links a{color:var(--mute);text-decoration:none;font-size:14px;padding:6px 10px;border-radius:8px;white-space:nowrap}.topnav .links a:hover,.topnav .links a.on{color:var(--ink);background:var(--bg3)}
.prog{position:absolute;left:0;bottom:-1px;height:2px;background:var(--gold);width:0}
table{border-collapse:collapse}tbody tr:hover td{background:rgba(255,255,255,.025)}th{font-weight:500;color:var(--mute);font-size:13px;letter-spacing:.02em}
.note{border-left:3px solid var(--gold);border-radius:10px;padding:18px 20px}
.cards>*{transition:transform .15s ease,border-color .15s ease}.cards>*:hover{transform:translateY(-2px)}
.cty{transition:border-color .15s}.cty:hover{border-color:#4a4434}.cty[open]{border-color:#4a4434}
@media(max-width:700px){.band{padding:60px 0}.part{padding:72px 0 40px}body{font-size:16px}.navin{gap:12px}}
'''
html=html.replace('</style></head>',css+'</style></head>',1)
js='''<script>(()=>{const pr=document.getElementById('prog'),ls=[...document.querySelectorAll('.topnav .links a')],ts=ls.map(a=>document.querySelector(a.getAttribute('href')));
addEventListener('scroll',()=>{const h=document.documentElement;pr.style.width=(h.scrollTop/(h.scrollHeight-h.clientHeight)*100)+'%';let k=-1;ts.forEach((t,i)=>{if(t&&t.getBoundingClientRect().top<120)k=i});ls.forEach((a,i)=>a.classList.toggle('on',i===k))},{passive:true})})();</script></body></html>'''
html=html.rstrip()
assert html.endswith('</body></html>')
html=html[:-len('</body></html>')]+js
open(p,'w').write(html); print(len(html))
