"""Official register of approved driving schools (Sécurité routière, 'carte officielle des auto-écoles'), file auto-ecoles.csv
downloaded 2026-12-08 from autoecoles.securite-routiere.gouv.fr (listed on data.gouv.fr dataset 619e3ea5f653cb96ca6a4d4c).
One row per approved school: flags (quality label, association, online, accompanied driving), number of first-attempt car (B)
candidates and pass rates. Matched to INSEE commune / arrondissement codes by postcode + name.
Output: data/derived/driving/register_schools.parquet (school level, no names) and register_communes.parquet."""
import pandas as pd, numpy as np, os, re, unicodedata
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
r=pd.read_csv(f'{R}/data/raw/driving/auto-ecoles.csv',sep=';',dtype=str)
m=pd.read_pickle(f'{R}/data/derived/model/model_data.pkl')
def nm(s):
    s=unicodedata.normalize('NFD',str(s)).encode('ascii','ignore').decode().lower()
    s=re.sub(r'\bst\b','saint',re.sub(r'\bste\b','sainte',re.sub(r"[^a-z0-9]+",' ',s))); return re.sub(r'\s+','-',s.strip())
m['nk']=m.nom_sans_accent.map(nm)
pc={}
for _,x in m[m.codes_postaux.notna()].iterrows():
    for p in str(x.codes_postaux).split(','): pc.setdefault(p.strip(),[]).append((x.com,x.nk,x['pop']))
def match(p,c):
    p=str(p).strip().zfill(5)
    if p.startswith('750') or p=='75116': n=int(p[3:]) if p!='75116' else 16; return f'751{n:02d}' if 1<=n<=20 else None
    if re.match(r'^6900[1-9]$',p): return f'6938{p[-1]}'
    if re.match(r'^130(0[1-9]|1[0-6])$',p): return f'132{p[-2:]}'
    k=nm(c); cand=pc.get(p,[])
    if k=='pierrefitte-sur-seine': return '93066'  # merged into Saint-Denis on 1 Jan 2025 (2025 geography)
    for com,nk,_ in cand:
        if nk==k: return com
    for com,nk,_ in cand:
        if nk.startswith(k) or k.startswith(nk): return com
    allk=m[m.nk==k]
    if len(allk)==1: return allk.com.iloc[0]
    allk=allk[allk.com.str[:2]==p[:2]]
    if len(allk)>=1: return allk.sort_values('pop').com.iloc[-1]
    return max(cand,key=lambda z:z[2])[0] if cand else None
r['com']=[match(p,c) for p,c in zip(r.aue_codepostal,r.aue_commune)]
num=lambda s:pd.to_numeric(s.str.replace(',','.'),errors='coerce')
f=lambda s:(s=='TRUE').astype(int)
S=pd.DataFrame({'id':r.raf_numero,'com':r.com,'dep':r.dpt_id,'label':f(r.aue_labelqualite_flag),'assoc':f(r.aue_ecoleasso_flag),
  'online':f(r.aue_enligne_flag),'aac':f(r.aue_aac_flag),'moto':f(r.A_flag),'heavy':f(r.C_flag)|f(r.D_flag),'b_flag':f(r.B_flag),
  'b_n1':num(r.B_nombre_1pra),'b_rate1':num(r.B_taux_1pra),'b_ratex':num(r.B_taux_xpra),'b_all':num(r.optionnel_nombre_examen_total_tout_passage_BC)})
print('unmatched',S.com.isna().sum(),'of',len(S)); print(r[S.com.isna()][['aue_codepostal','aue_commune']].head(10).to_string())
S.to_parquet(f'{R}/data/derived/driving/register_schools.parquet')
g=S[S.online==0].groupby('com')
C=pd.DataFrame({'reg':g.size(),'reg_label':g.label.sum(),'reg_assoc':g.assoc.sum(),'reg_moto':g.moto.sum(),'reg_heavy':g.heavy.sum(),
  'b_cand':g.b_n1.sum(min_count=1).fillna(0),'b_reported':g.b_n1.count(),
  'b_pass':(S[S.online==0].assign(w=lambda x:x.b_rate1*x.b_n1).groupby('com').w.sum()/g.b_n1.sum())})
C.to_parquet(f'{R}/data/derived/driving/register_communes.parquet')
print(C.sum(numeric_only=True).round(0).to_string()); print('schools reporting B candidates',S.b_n1.notna().mean().round(3),'median cand/school',S.b_n1.median(),
 'national 1st-attempt pass',(S.b_rate1*S.b_n1).sum()/S.b_n1[S.b_rate1.notna()].sum())
