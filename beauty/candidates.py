"""Local deep dive for the top-ranked cities: supply vs expected, flows, who opens, chains, main beauty streets.
Street names are public road names; no business or personal names are output."""
import pandas as pd, numpy as np, statsmodels.api as sm, json, re, unicodedata, warnings; warnings.filterwarnings('ignore')
from sklearn.model_selection import LeaveOneGroupOut
from common import load, STATIC, R
c,t=load()
y=t.ld_b2026.values; X=sm.add_constant(t[STATIC].assign(ret=t.ret2026,food=t.food2026)); pr=np.zeros(len(t))
for tr,te in LeaveOneGroupOut().split(X,y,t.dep_code): pr[te]=sm.OLS(y[tr],X.iloc[tr]).fit().predict(X.iloc[te])
t['expected']=np.exp(pr)*t['pop']/1000-0.5
rk=pd.read_json(f'{R}/data/derived/beauty/rank_cities.json',dtype={'index':str}); rk=rk.set_index('index')
q=pd.read_json(f'{R}/data/derived/beauty/city_quality.json',dtype={'index':str}); q=q.set_index(q.columns[0]); q.index=q.index.astype(str)
top=list(rk.head(15).index)
d=pd.read_parquet(f'{R}/data/raw/sirene/etablissements/naf_96.parquet',columns=['codeCommuneEtablissement','dateCreationEtablissement','etatAdministratifEtablissement','dateDebut','activitePrincipaleEtablissement','typeVoieEtablissement','libelleVoieEtablissement','enseigne1Etablissement','denominationUsuelleEtablissement'])
d=d[d.activitePrincipaleEtablissement=='96.02B']; d['city']=d.codeCommuneEtablissement.map(c.set_index('com').parent.astype(str))
d['cl']=pd.to_datetime(d.dateDebut,errors='coerce').where(d.etatAdministratifEtablissement=='F')
act=d[d.etatAdministratifEtablissement=='A'].copy()
def norm(s): s=unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().lower(); return re.sub(r'[^a-z0-9 ]',' ',s).strip()
act['sign']=(act.enseigne1Etablissement.fillna('')+' '+act.denominationUsuelleEtablissement.fillna('')).map(norm)
CH={'body minute':'Body Minute','esthetic center':'Esthetic Center','qipao':'Qipao','un temps pour soi':'Un Temps Pour Soi','depil tech':'Dépil Tech','yves rocher':'Yves Rocher','passage bleu':'Passage Bleu','sephora':'Sephora','nocibe':'Nocibé','beauty success':'Beauty Success'}
act['chain']=act.sign.map(lambda s:next((v for k,v in CH.items() if k in s),None))
act['street']=(act.typeVoieEtablissement.fillna('')+' '+act.libelleVoieEtablissement.fillna('')).str.strip().str.title()
TY={'Av':'Avenue','Bd':'Boulevard','Pl':'Place','Rte':'Route','Che':'Chemin','All':'Allée','Imp':'Impasse','Crs':'Cours','Qu':'Quai'}
act['street']=act.street.map(lambda s:' '.join([TY.get(w,w) for w in s.split()]) if s else '')
out=[]
for city in top+['75056']:
    tc=t[t.parent.astype(str)==city]; a=act[act.city==city]; dd=d[d.city==city]
    cl=dd[dd.cl.notna()&(dd.cl>='2021-01-01')&(dd.cl<'2026-01-01')]
    r=rk.loc[city] if city in rk.index else None
    rec={'city':city,'ville':(r.ville if r is not None else 'Paris'),'rank':int(r['rank']) if r is not None else None,
     'active':int(tc.b_2026.sum()),'expected_now':int(round(tc.expected.sum())),'pop':int(tc['pop'].sum()),
     'per10k':round(tc.b_2026.sum()/tc['pop'].sum()*1e4,1),'forecast_growth_pct':float(r.forecast_growth_pct) if r is not None else None,
     'rank_range':[int(r.rank_best),int(r.rank_worst)] if r is not None else None,
     'openings_2023_25':int(tc.bo_2023_2025.sum()),'closures_2021_25':int(len(cl)),'closures_dec31_share':round(float(((cl.cl.dt.month==12)&(cl.cl.dt.day==31)).mean()),2) if len(cl) else None,
     'growth_2019_26_pct':round(float((tc.b_2026.sum()/max(tc.b_2019.sum(),1)-1)*100),0),
     'hair_per10k':round(tc.h_2026.sum()/tc['pop'].sum()*1e4,1),'median_income':int(round((tc.med*tc['pop']).sum()/tc['pop'].sum())),
     'women_share_2064':round(float((tc.women*tc['pop']).sum()/tc['pop'].sum()),3)}
    if city in q.index: rec.update({k:(None if pd.isna(v) else round(float(v),3)) for k,v in q.loc[city].items() if k in ['employer_share_active','nails_share_active','sole_share_2325','surv_1921','n_1921']})
    rec['chains']=a.chain.value_counts().to_dict()
    st=a[(a.street!='')&~a.street.str.contains(r'\[Nd\]',regex=True)].street.value_counts(); rec['top_streets']=[[k,int(v)] for k,v in st.head(5).items() if v>=2]
    out.append(rec)
    print(rec['rank'],rec['ville'],rec['active'],'exp',rec['expected_now'],'per10k',rec['per10k'],'fc',rec['forecast_growth_pct'],'open',rec['openings_2023_25'],'close',rec['closures_2021_25'],'dec31',rec['closures_dec31_share'],'emp',rec.get('employer_share_active'),'nails',rec.get('nails_share_active'),'inc',rec['median_income'],rec['chains'],rec['top_streets'][:3])
json.dump(out,open(f'{R}/data/derived/beauty/candidates_local.json','w'),ensure_ascii=False,indent=1)
