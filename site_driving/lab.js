{
const $=id=>document.getElementById(id);
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const fmt=n=>Math.round(n).toLocaleString('en-GB');
const norm=s=>s.normalize('NFD').replace(/[̀-ͯ]/g,'').toLowerCase();
// variable catalogue: key, label, group, natural-unit converters, default on
const sh=[v=>v*100,x=>x/100,x=>x.toFixed(1)+'%'], l1=[v=>Math.expm1(v),x=>Math.log1p(x),x=>x.toFixed(2)];
const VARS=[
['lpop','Residents','Barbershop model',[v=>Math.exp(v),x=>Math.log(x),x=>fmt(x)],1],
['sh014','Children under 15','Barbershop model',sh,1],['sh1524','Aged 15–24','Barbershop model',sh,1],['sh65','Aged 65+','Barbershop model',sh,1],
['sh_imm','Immigrant residents','Barbershop model',sh,1],['sh_nocar','Households without a car','Barbershop model',sh,1],['sh_sec','Second homes','Barbershop model',sh,1],
['ljpr','Jobs per resident','Barbershop model',[v=>Math.exp(v),x=>Math.log(x),x=>x.toFixed(2)],1],
['ltour','Hotels and tourist lodgings per 1,000','Barbershop model',l1,1],
['ld_pole50k','Distance to a city of 50k+','Barbershop model',[v=>Math.exp(v)-1,x=>Math.log(x+1),x=>x.toFixed(0)+' km'],1],
['is_top10','Biggest town within 10 km','Barbershop model','bin',1],
['cadres_10','Managers within 10 km','Barbershop model',sh,1],
['ret','Shops per 1,000 (high street)','Barbershop model',l1,1],['food','Cafés and restaurants per 1,000','Barbershop model',l1,1],
['sh1519','Aged 15–19','New for driving',sh,1],['unemp','Unemployment rate','New for driving',sh,1],['students15','Students (of residents 15+)','New for driving',sh,1],
['lycees','Sixth-form colleges per 1,000','New for driving',[v=>Math.expm1(v),x=>Math.log1p(x),x=>x.toFixed(3)],1],
['higher','Higher-education sites per 1,000','New for driving',[v=>Math.expm1(v),x=>Math.log1p(x),x=>x.toFixed(3)],1],
['stations','Railway stations per 1,000','New for driving',[v=>Math.expm1(v),x=>Math.log1p(x),x=>x.toFixed(3)],1],
['transit','Commute by public transport','New for driving',sh,1],
['lmed','Median income','New for driving',[v=>Math.exp(v),x=>Math.log(x),x=>'€'+fmt(x)],1],
['apprent','Apprentice training centres per 1,000','New for driving',[v=>Math.expm1(v),x=>Math.log1p(x),x=>x.toFixed(3)],1],
['ftravail','Job centre (France Travail) in town','New for driving','bin',1],
['nb','Schools per 1,000 in towns within 15 km','Neighbouring towns',[v=>Math.exp(v),x=>Math.log(x),x=>x.toFixed(2)],1],
['nb_pop','Population within 15 km','Neighbouring towns',[v=>Math.expm1(v),x=>Math.log1p(x),x=>fmt(x)],1],
['pov','Poverty rate','Extra (set F4)',[v=>v,x=>x,x=>x.toFixed(0)+'%'],0],
['cadres','Managers and professionals','Extra (set F4)',sh,0],['ouvriers','Manual workers','Extra (set F4)',sh,0],['sh_appt','Flats','Extra (set F4)',sh,0],
['movers','Moved in the last year','Extra (set F4)',sh,0],['lrent','Rent per m²','Extra (set F4)',[v=>Math.exp(v),x=>Math.log(x),x=>'€'+x.toFixed(1)],0],
['colleges','Secondary schools (collèges) per 1,000','Extra (set F4)',[v=>Math.expm1(v),x=>Math.log1p(x),x=>x.toFixed(3)],0],
['sh2539','Aged 25–39','Extra (set F4)',sh,0],['sh80','Aged 80+','Extra (set F4)',sh,0],
['ld','Driving schools per 1,000 at the start','Growth only',[v=>Math.exp(v),x=>Math.log(x),x=>x.toFixed(2)],1],
['mom','Momentum: growth over the previous 3 years','Growth only',[v=>(Math.exp(v)-1)*100,x=>Math.log(1+x/100),x=>x.toFixed(0)+'%'],1]];
const VK=Object.fromEntries(VARS.map(v=>[v[0],v]));
let on=new Set(VARS.filter(v=>v[4]).map(v=>v[0])), mode='D', S,C,ix,rows,town,X0,X,add=0, fitD=null, fitG=null;
const pub={};
// ---------- linear algebra ----------
function chol(A,k){const L=Array.from({length:k},()=>new Float64Array(k));for(let i=0;i<k;i++)for(let j=0;j<=i;j++){let s=A[i*k+j];for(let p=0;p<j;p++)s-=L[i][p]*L[j][p];if(i===j)L[i][i]=Math.sqrt(Math.max(s,1e-12));else L[i][j]=s/L[j][j]}return L}
function solve(A,b,k){const L=chol(A,k),y=new Float64Array(k),x=new Float64Array(k);for(let i=0;i<k;i++){let s=b[i];for(let p=0;p<i;p++)s-=L[i][p]*y[p];y[i]=s/L[i][i]}for(let i=k-1;i>=0;i--){let s=y[i];for(let p=i+1;p<k;p++)s-=L[p][i]*x[p];x[i]=s/L[i][i]}return x}
function inv(A,k){const out=new Float64Array(k*k);for(let j=0;j<k;j++){const e=new Float64Array(k);e[j]=1;const c=solve(A,e,k);for(let i=0;i<k;i++)out[i*k+j]=c[i]}return out}
function xtx(Xs,y,idx,k){const A=new Float64Array(k*k),b=new Float64Array(k);for(const r of idx){const x=Xs[r];for(let i=0;i<k;i++){b[i]+=x[i]*y[r];for(let j=0;j<=i;j++)A[i*k+j]+=x[i]*x[j]}}for(let i=0;i<k;i++)for(let j=0;j<i;j++)A[j*k+i]=A[i*k+j];return[A,b]}
// fit OLS with standardised columns (stable), leave-one-département-out predictions, HC1 t-stats
function fit(feat,y,idx,groups){const k=feat[0].length+1,n=idx.length;
 const mu=new Float64Array(k-1),sd=new Float64Array(k-1);for(const r of idx)for(let j=0;j<k-1;j++)mu[j]+=feat[r][j]/n;for(const r of idx)for(let j=0;j<k-1;j++)sd[j]+=(feat[r][j]-mu[j])**2/n;for(let j=0;j<k-1;j++)sd[j]=Math.sqrt(sd[j])||1;
 const Z=feat.map(f=>{const z=new Float64Array(k);z[0]=1;for(let j=0;j<k-1;j++)z[j+1]=(f[j]-mu[j])/sd[j];return z});
 const [A,b]=xtx(Z,y,idx,k);const lam=Math.max(1e-6,+($('lLam')?$('lLam').value:0));for(let i=1;i<k;i++)A[i*k+i]+=lam;const beta=solve(A,b,k);
 const pred=r=>{let s=0;for(let j=0;j<k;j++)s+=beta[j]*Z[r][j];return s};
 let ssr=0,sst=0,my=0;for(const r of idx)my+=y[r]/n;const res={};for(const r of idx){const e=y[r]-pred(r);res[r]=e;ssr+=e*e;sst+=(y[r]-my)**2}
 // robust (HC1) covariance
 const Ai=inv(A,k),M=new Float64Array(k*k);for(const r of idx){const e2=res[r]**2,z=Z[r];for(let i=0;i<k;i++)for(let j=0;j<k;j++)M[i*k+j]+=z[i]*z[j]*e2}
 const T=new Float64Array(k*k);for(let i=0;i<k;i++)for(let j=0;j<k;j++){let s=0;for(let p=0;p<k;p++)s+=Ai[i*k+p]*M[p*k+j];T[i*k+j]=s}
 const se=[];for(let i=0;i<k;i++){let s=0;for(let p=0;p<k;p++)s+=T[i*k+p]*Ai[p*k+i];se.push(Math.sqrt(s*n/(n-k)))}
 // leave one département out
 const byG={};for(const r of idx)(byG[groups[r]]=byG[groups[r]]||[]).push(r);const oos={};
 for(const g in byG){const [Ag,bg]=xtx(Z,y,byG[g],k);const A2=A.slice(),b2=b.slice();for(let i=0;i<A.length;i++)A2[i]-=Ag[i];for(let i=0;i<k;i++)b2[i]-=bg[i];const bt=solve(A2,b2,k);for(const r of byG[g]){let s=0;for(let j=0;j<k;j++)s+=bt[j]*Z[r][j];oos[r]=s}}
 let sso=0;for(const r of idx)sso+=(y[r]-oos[r])**2;
 let smear=0;for(const r of idx)smear+=Math.exp(res[r])/n;const sdr=Math.sqrt(ssr/(n-k));
 return{beta,se,mu,sd,k,r2in:1-ssr/sst,r2oos:1-sso/sst,oos,smear,sdr,predict:f=>{let s=beta[0];for(let j=0;j<k-1;j++)s+=beta[j+1]*(f[j]-mu[j])/sd[j];return s}}}
const r2=(a,b)=>{const m=a.reduce((s,x)=>s+x,0)/a.length;let u=0,v=0;a.forEach((x,i)=>{u+=(x-b[i])**2;v+=(x-m)**2});return 1-u/v};
const rankcorr=(a,b)=>{const rk=z=>{const o=z.map((v,i)=>[v,i]).sort((p,q)=>p[0]-q[0]),r=new Array(z.length);o.forEach((p,i)=>r[p[1]]=i);return r};const ra=rk(a),rb=rk(b),n=a.length,m=(n-1)/2;let s=0,u=0,v=0;for(let i=0;i<n;i++){s+=(ra[i]-m)*(rb[i]-m);u+=(ra[i]-m)**2;v+=(rb[i]-m)**2}return s/Math.sqrt(u*v)};
// ---------- features ----------
const g=(r,c)=>r[ix[c]];
const NBT={reg:'nb_reg',a_2026:'nb_a_2026',c_2026:'nb_c_2026',bpe:'nb_bpe_driving_school',cand:'nb_cand'};
function staticVal(r,k){if(k==='ret')return g(r,'ret2026');if(k==='food')return g(r,'food2026');if(k==='nb')return g(r,NBT[$('lTarget').value]);return g(r,k)}
const GT=()=>$('lGT').value;
function growthVal(r,k,o,p,ov){if(ov&&k in ov)return ov[k];const T=GT();const pv=('v'+o+'_pop' in ix)?g(r,'v'+o+'_pop'):g(r,'pop');
 if(k==='ld')return Math.log((g(r,T+'_'+o)+.5)/pv*1000);if(k==='mom')return Math.log((g(r,T+'_'+o)+.5)/(g(r,T+'_'+p)+.5));
 if(k==='nb')return ('v'+o+'_nb_'+T in ix)?g(r,'v'+o+'_nb_'+T):g(r,'nb_'+T+'_'+o);
 if(k==='ret')return ('v'+o+'_ret' in ix)?g(r,'v'+o+'_ret'):g(r,'ret'+o);if(k==='food')return ('v'+o+'_food' in ix)?g(r,'v'+o+'_food'):g(r,'food'+o);
 const vk='v'+o+'_'+k;return (vk in ix)?g(r,vk):g(r,k)}
const dVars=()=>VARS.filter(v=>on.has(v[0])&&v[2]!=='Growth only').map(v=>v[0]);
function gVars(){const[,,p]=$('lPer').value.split(',');return VARS.filter(v=>on.has(v[0])&&!(v[0]==='mom'&&!p)).map(v=>v[0])}
function sample(){const m=+$('lMin').value;return rows.map((r,i)=>i).filter(i=>g(rows[i],'pop')>=m)}
function runD(){const vs=dVars(),tg=$('lTarget').value,y=rows.map(r=>Math.log((g(r,tg)+.5)/g(r,'pop')*1000));
 const feat=rows.map(r=>vs.length?vs.map(k=>staticVal(r,k)):[0]);const idx=sample(),grp=rows.map(r=>g(r,'dep_code'));
 const f=fit(feat,y,idx,grp);f.vs=vs;f.y=y;f.feat=feat;f.tg=tg;
 // predictions for every row (OOS for fitted rows; full-model for the rest)
 f.p=rows.map((r,i)=>i in f.oos?f.oos[i]:f.predict(feat[i]));
 const U=rows.map((r,i)=>i).filter(i=>g(rows[i],'unit'));f.U=U;f.r2u=r2(U.map(i=>y[i]),U.map(i=>f.p[i]));
 // 99 cities: aggregate expected counts of arrondissements to their city
 const agg={};for(const i of U){const r=rows[i],c=g(r,'city99')||g(r,'com');const a=agg[c]=agg[c]||{e:0,n:0,p:0};a.e+=Math.exp(f.p[i])*g(r,'pop')/1000;a.n+=g(r,tg);a.p+=g(r,'pop')}
 const A=Object.values(agg);f.r2c=r2(A.map(a=>Math.log((a.n+.5)/a.p)),A.map(a=>Math.log(a.e/a.p)));f.nc=A.length;
 // naive: population only
 const f0=fit(rows.map(r=>[g(r,'lpop')]),y,idx,grp);f.r2pop=f0.r2oos;fitD=f}
function runG(){const[o,e,p]=$('lPer').value.split(',');const vs=gVars();const T=GT();const y=rows.map(r=>Math.log((g(r,T+'_'+e)+.5)/(g(r,T+'_'+o)+.5)));
 const feat=rows.map(r=>vs.length?vs.map(k=>growthVal(r,k,o,p)):[0]);const idx=sample(),grp=rows.map(r=>g(r,'dep_code'));
 const f=fit(feat,y,idx,grp);f.vs=vs;f.y=y;f.feat=feat;f.o=o;f.e=e;f.p_=p;
 const f0=fit(rows.map(r=>[growthVal(r,'ld',o,p)]),y,idx,grp);f.r2naive=f0.r2oos;
 const q5=(pr,act)=>{const o_=pr.map((v,i)=>[v,i]).sort((a,b)=>a[0]-b[0]),n=o_.length,out=[];for(let q=0;q<5;q++){const s=o_.slice(Math.floor(q*n/5),Math.floor((q+1)*n/5));out.push((Math.exp(s.reduce((t,[,i])=>t+act[i],0)/s.length)-1)*100)}return out};
 const ii=idx;f.qt=q5(ii.map(i=>f.oos[i]),ii.map(i=>y[i]));
 const U=rows.map((r,i)=>i).filter(i=>g(rows[i],'unit')&&g(rows[i],T+'_'+o)>=10);const pu=U.map(i=>i in f.oos?f.oos[i]:f.predict(feat[i]));f.qu=q5(pu,U.map(i=>y[i]));f.rho=rankcorr(pu,U.map(i=>y[i]));
 // forecast from 2025 for the 141 markets (momentum 2022->2025)
 const fut=i=>f.predict(vs.map(k=>growthVal(rows[i],k,'2026','2023')));const yrs=e==='2026'?(+e-+o)+4/12:(+e-+o);
 const U2=rows.map((r,i)=>i).filter(i=>g(rows[i],'unit')&&g(rows[i],'a_2026')>=10);
 f.rank=U2.map(i=>({i,fc:(Math.exp(fut(i)*4/yrs)-1)*100})).sort((a,b)=>b.fc-a.fc);f.fut=fut;f.yrs=yrs;fitG=f}
// ---------- render ----------
function kp(items){$('lK').innerHTML=items.map(([b,s,c])=>`<div class="kpi"><b${c?' style="color:var(--ink)"':''}>${esc(b)}</b><span>${esc(s)}</span></div>`).join('')}
const P=x=>Math.round(x*100)+'%';const T_=()=>GT();
function coef(f,vals){const rowsIdx=sample();const q=(j,a)=>{const z=rowsIdx.map(r=>f.feat[r][j]).sort((x,y)=>x-y);return z[Math.floor(a*(z.length-1))]};
 const list=f.vs.map((k,j)=>{const b=f.beta[j+1]/f.sd[j],iq=(q(j,.75)-q(j,.25))||(VK[k][3]==='bin'?1:0);return{k,e:(Math.exp(b*iq)-1)*100,t:f.beta[j+1]/f.se[j+1]}}).sort((a,b)=>Math.abs(b.t)-Math.abs(a.t));
 const tm=Math.max(4,...list.map(x=>Math.abs(x.t)));
 $('lCoef').querySelector('tbody').innerHTML=list.map(x=>`<tr><td>${esc(VK[x.k][1])}</td><td class="n">${x.e>0?'+':''}${x.e.toFixed(1)}%</td><td class="n">${x.t.toFixed(1)}</td><td><div class="tbar"><i style="width:${(100*Math.min(Math.abs(x.t),tm)/tm).toFixed(0)}%;background:${Math.abs(x.t)<2?'var(--rule)':x.e<0?'var(--neg)':'var(--gold)'}"></i></div></td></tr>`).join('')||'<tr><td colspan="4" class="small">No variables on.</td></tr>'}
function nameOf(i){return g(rows[i],'name')}
function renderD(){const f=fitD;kp([[P(f.r2oos),'out of sample, towns ('+fmt(sample().length)+')'],[P(f.r2in),'in sample (flattering)',1],[P(f.r2u),'141 markets, out of sample'],[P(f.r2c),f.nc+' cities (arrondissements summed)']]);
 coef(f);
 const U=f.U.map(i=>({i,a:Math.exp(f.y[i])*10,e:Math.exp(f.p[i])*10,r:f.y[i]-f.p[i]}));U.sort((a,b)=>a.r-b.r);
 const li=a=>a.map(u=>`<div class="lrow"><span>${esc(nameOf(u.i))}</span><span class="val">${u.a.toFixed(1)} vs ${u.e.toFixed(1)} expected</span></div>`).join('');
 $('lUnder').innerHTML=li(U.slice(0,6));$('lOver').innerHTML=li(U.slice(-6).reverse());drawSc()}
function renderG(){const f=fitG;kp([[P(f.r2oos),'out of sample, towns'],[P(f.r2naive),'naive: start density only',1],[P(f.r2in),'in sample (flattering)',1],['ρ '+f.rho.toFixed(2),'rank correlation, markets with 10+']]);
 coef(f);
 const bars=(id,q)=>{const mx=Math.max(...q,1);$(id).innerHTML=q.map((x,i)=>`<div class="${i===4?'top':''}" style="height:${Math.max(2,88*Math.max(x,0)/mx).toFixed(0)}%"><span>${x>0?'+':''}${x.toFixed(0)}%</span></div>`).join('')};bars('gQt',f.qt);bars('gQu',f.qu);
 $('gRank').querySelector('tbody').innerHTML=f.rank.slice(0,20).map((u,j)=>`<tr${rows[u.i]===town?' class="sel"':''}><td class="n">${j+1}</td><td>${esc(nameOf(u.i))}</td><td class="n"><b>${u.fc>0?'+':''}${u.fc.toFixed(0)}%</b></td><td class="n">${(g(rows[u.i],T_()+'_2026')/g(rows[u.i],'pop')*1e4).toFixed(1)}</td><td class="n">${pub[nameOf(u.i)]??'–'}</td></tr>`).join('')}
function drawSc(){const s=$('sc'),f=fitD;if(!f||$('paneD').hidden)return;const W=s.clientWidth,H=s.clientHeight,m={l:46,r:14,t:12,b:34};
 const pts=f.U.map(i=>({i,x:Math.exp(f.p[i])*10,y:Math.exp(f.y[i])*10}));const lo=Math.max(.5,Math.min(...pts.map(p=>Math.min(p.x,p.y)))*.85),hi=Math.max(...pts.map(p=>Math.max(p.x,p.y)))*1.1;
 const sx=v=>m.l+(Math.log(v)-Math.log(lo))/(Math.log(hi)-Math.log(lo))*(W-m.l-m.r),sy=v=>H-m.b-(Math.log(v)-Math.log(lo))/(Math.log(hi)-Math.log(lo))*(H-m.t-m.b);
 let h='';for(const v of [2,5,10,20,50,100])if(v>=lo&&v<=hi)h+=`<line x1="${sx(v)}" x2="${sx(v)}" y1="${m.t}" y2="${H-m.b}" stroke="var(--rule)"/><line x1="${m.l}" x2="${W-m.r}" y1="${sy(v)}" y2="${sy(v)}" stroke="var(--rule)"/><text x="${sx(v)}" y="${H-m.b+16}" text-anchor="middle">${v}</text><text x="${m.l-6}" y="${sy(v)+4}" text-anchor="end">${v}</text>`;
 h+=`<line x1="${sx(lo)}" y1="${sy(lo)}" x2="${sx(hi)}" y2="${sy(hi)}" stroke="var(--mute)" stroke-dasharray="4 4"/><text x="${W-m.r}" y="${H-4}" text-anchor="end">Expected per 10k →</text><text x="${m.l+4}" y="${m.t+12}">↑ Actual per 10k</text>`;
 const sel=rows.indexOf(town);for(const p of pts)h+=`<circle cx="${sx(p.x).toFixed(1)}" cy="${sy(p.y).toFixed(1)}" r="${p.i===sel?6:3.5}" fill="${p.y>p.x?'var(--neg)':'var(--gold)'}" fill-opacity="${p.i===sel?1:.6}" stroke="${p.i===sel?'var(--ink)':'none'}" stroke-width="2"/>`;
 const lab=[...pts].sort((a,b)=>(b.y/b.x)-(a.y/a.x));const L=W<520?[]:[...lab.slice(0,3),...lab.slice(-3)];if(sel>=0&&pts.find(p=>p.i===sel))L.push(pts.find(p=>p.i===sel));
 for(const p of L)h+=`<text x="${(sx(p.x)+8).toFixed(1)}" y="${(sy(p.y)+4).toFixed(1)}" style="fill:var(--ink)">${esc(nameOf(p.i))}</text>`;s.innerHTML=h}
// ---------- town simulator ----------
function setTown(r){town=r;X0={};for(const v of VARS)if(v[2]!=='Growth only')X0[v[0]]=staticVal(r,v[0]);X0.pop=g(r,'pop');X={...X0};add=0;$('tQ').value=g(r,'name');sliders();simOut();if(mode==='D')drawSc();else renderG()}
function sliders(){const f=fitD,vs=f.vs;const idx=sample();
 const html=vs.map(k=>{const [key,lab,,cv]=VK[k];if(cv==='bin')return `<div class="sl"><label><input type="checkbox" data-k="${k}" ${X[k]?'checked':''}> ${esc(lab)}</label><span></span></div>`;
  const z=idx.map(i=>staticVal(rows[i],k)).sort((a,b)=>a-b);let lo=Math.min(z[Math.floor(.02*z.length)],X[k]),hi=Math.max(z[Math.floor(.98*z.length)],X[k]);if(k==='lpop'){lo=Math.log(5000);hi=Math.max(hi,X[k]+Math.log(1.5))}
  const nl=cv[0](lo),nh=cv[0](hi),nv=cv[0](X[k]);return `<div class="sl"><label for="sl_${k}">${esc(lab)}</label><output id="o_${k}">${cv[2](nv)}</output><input type="range" id="sl_${k}" data-k="${k}" min="${nl}" max="${nh}" step="${(nh-nl)/200}" value="${nv}"></div>`}).join('');
 $('tSl').innerHTML=html+`<div class="sl"><label for="sl_add">Schools you add (opening yours)</label><output id="o_add">0</output><input type="range" id="sl_add" min="0" max="10" step="1" value="0"></div>`;
 $('tSl').querySelectorAll('input[type=range][data-k]').forEach(el=>el.oninput=e=>{const k=el.dataset.k,cv=VK[k][3],x=+el.value;X[k]=cv[1](x);if(k==='lpop')X.pop=x;$('o_'+k).textContent=cv[2](x);$('o_'+k).classList.add('chg');simOut()});
 $('tSl').querySelectorAll('input[type=checkbox]').forEach(el=>el.onchange=()=>{X[el.dataset.k]=el.checked?1:0;simOut()});
 $('sl_add').oninput=e=>{add=+e.target.value;$('o_add').textContent=add;simOut()}}
function simOut(){const f=fitD,r=town,tg=f.tg;const pop=X.pop;const yh=f.predict(f.vs.map(k=>X[k]));const p=pop/1000;
 const e=Math.max(0,Math.exp(yh)*f.smear*p-.5),lo=Math.max(0,Math.exp(yh-1.2816*f.sdr)*p-.5),hi=Math.exp(yh+1.2816*f.sdr)*p-.5;
 const y0=f.predict(f.vs.map(k=>X0[k]));const chg=Math.abs(yh-y0)>1e-6||pop!==X0.pop;const act=g(r,tg)+add;
 const verdict=act>hi?'More than towns like it: crowded.':act<lo?'Fewer than towns like it: possible room.':'Within the normal range for towns like it.';
 // drivers vs the average fitted town
 const dr=f.vs.map((k,j)=>({k,c:f.beta[j+1]*(X[k]-f.mu[j])/f.sd[j]})).sort((a,b)=>b.c-a.c);const pc=x=>(x>0?'+':'−')+Math.abs(Math.round((Math.exp(x)-1)*100))+'%';
 // growth forecast for this town (growth model, 2025 start, with the simulator's changes)
 let gtxt='';if(fitG){const G=fitG,ov={};for(const k of G.vs){if(k==='ld')ov.ld=Math.log((g(r,GT()+'_2026')+add+.5)/pop*1000);else if(k==='mom'||k==='nb')continue;else if(k==='ret'||k==='food')ov[k]=g(r,k+'2026')+(X[k]-X0[k]);else if(k in X)ov[k]=X[k]}
  const v=G.predict(G.vs.map(k=>growthVal(r,k,'2026','2023',ov)));gtxt=`<div class="small" style="margin-top:12px">Growth forecast, next 4 years (${esc($('lPer').selectedOptions[0].text.replace(' (default)',''))} model): <b style="color:var(--ink)">${(Math.exp(v*4/G.yrs)-1)*100>0?'+':''}${((Math.exp(v*4/G.yrs)-1)*100).toFixed(0)}%</b></div>`}
 $('tOut').innerHTML=`<h3 style="margin:0">${esc(g(r,'name'))} <span class="small">${esc(g(r,'dep_code'))} · ${fmt(pop)} residents</span></h3><p class="small" style="margin:2px 0 12px">${esc($('lTarget').selectedOptions[0].text)}</p>
 <div class="nums"><div><div class="small">Expected${chg?' with your changes':''}</div><div class="bigN">${fmt(e)}</div><div class="small">8 in 10 similar towns: ${fmt(lo)}–${fmt(hi)}</div></div><div><div class="small">Actual${add?' + yours':''}</div><div class="bigN" style="color:var(--gold)">${fmt(act)}</div><div class="small">${(act/pop*1e4).toFixed(1)} per 10,000</div></div></div>
 <p style="margin:12px 0 6px"><b>${esc(verdict)}</b></p>
 <div class="small">Pushing it up vs the average town: ${dr.slice(0,3).filter(d=>d.c>.01).map(d=>esc(VK[d.k][1])+' '+pc(d.c)).join(', ')||'nothing notable'}.</div>
 <div class="small">Holding it down: ${dr.slice(-3).reverse().filter(d=>d.c<-.01).map(d=>esc(VK[d.k][1])+' '+pc(d.c)).join(', ')||'nothing notable'}.</div>${gtxt}`}
// ---------- controls ----------
function varsUI(){const gs=[...new Set(VARS.map(v=>v[2]))];$('lVars').innerHTML=gs.map(gn=>`<fieldset class="vg${gn==='Growth only'?' gonly':''}"><legend>${esc(gn)}</legend>${VARS.filter(v=>v[2]===gn).map(v=>`<label class="vt"><input type="checkbox" data-v="${v[0]}" ${on.has(v[0])?'checked':''}> ${esc(v[1])}</label>`).join('')}</fieldset>`).join('');
 $('lVars').querySelectorAll('input').forEach(el=>el.onchange=()=>{el.checked?on.add(el.dataset.v):on.delete(el.dataset.v);refresh()});
 document.querySelectorAll('.gonly').forEach(e=>e.hidden=mode!=='G');$('nOn').textContent=mode==='D'?dVars().length:gVars().length}
function refresh(keepTown){runD();runG();$('nOn').textContent=mode==='D'?dVars().length:gVars().length;if(mode==='D')renderD();else renderG();if(town){sliders();simOut()}}
function setMode(m){mode=m;$('tabD').classList.toggle('on',m==='D');$('tabG').classList.toggle('on',m==='G');$('tabD').setAttribute('aria-selected',m==='D');$('tabG').setAttribute('aria-selected',m==='G');
 $('paneD').hidden=m!=='D';$('paneG').hidden=m!=='G';$('gOnly').hidden=m!=='G';varsUI();if(m==='D')renderD();else renderG()}
(async()=>{try{const res=await fetch('lab.json');if(!res.ok)throw new Error(res.status);S=await res.json();C=S.cols;ix=Object.fromEntries(C.map((c,i)=>[c,i]));rows=S.rows;
 $('lN').textContent=fmt(rows.length);
 (window.__SHORT||[]).forEach(s=>pub[s.ville]=s.rank);(window.__UNITS||[]).forEach(u=>pub[u.ville]=u.rank);
 $('tL').innerHTML=rows.map(r=>`<option value="${esc(g(r,'name'))}">`).join('');
 const chips=(window.__CHIPS||['Marseille 3e','Ivry-sur-Seine','Sarcelles','Argenteuil','Paris 13e','Lyon 9e','Toulouse','Nice']);
 $('tChips').innerHTML=chips.map(c=>`<button data-t="${esc(c)}">${esc(c)}</button>`).join('');
 $('tChips').querySelectorAll('button').forEach(b=>b.onclick=()=>{const r=rows.find(x=>g(x,'name')===b.dataset.t);if(r)setTown(r)});
 $('tQ').onchange=()=>{const q=norm($('tQ').value.trim());const r=rows.find(x=>norm(g(x,'name'))===q)||rows.find(x=>norm(g(x,'name')).startsWith(q));if(r)setTown(r)};
 ['lTarget','lMin','lPer','lLam','lGT'].forEach(id=>$(id).onchange=()=>refresh());
 $('tabD').onclick=()=>setMode('D');$('tabG').onclick=()=>setMode('G');
 $('vReset').onclick=()=>{on=new Set(VARS.filter(v=>v[4]).map(v=>v[0]));varsUI();refresh()};
 $('vNone').onclick=()=>{on=new Set(['lpop','ld','mom']);varsUI();refresh()};
 $('vAll').onclick=()=>{on=new Set(VARS.map(v=>v[0]));varsUI();refresh()};
 $('tReset').onclick=()=>setTown(town);
 runD();runG();varsUI();$('lLoad').remove();$('lBody').hidden=false;setMode('D');
 setTown(rows.find(r=>g(r,'name')===chips[0])||rows[0]);
 const roS=new ResizeObserver(()=>drawSc());roS.observe($('sc'));
}catch(err){$('lLoad').textContent='Could not load the model data: '+err.message}})();
}
