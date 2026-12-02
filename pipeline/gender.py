import pandas as pd,numpy as np,re,json
m=pd.read_parquet('/home/claude/sirene_raw/coiffure_9602A_full.parquet')
import pyarrow.dataset as ds,pyarrow.compute as pc
x=ds.dataset('/home/claude/sirene_raw/etab.parquet').to_table(columns=['siret','activitePrincipaleNAF25Etablissement','activitePrincipaleRegistreMetiersEtablissement'],filter=pc.field('activitePrincipaleEtablissement')=='96.02A').to_pandas()
m=m.merge(x,on='siret',how='left');sx=pd.read_parquet('/home/claude/sirene_raw/ul_sex.parquet')[['siren','sexeUniteLegale']].drop_duplicates('siren');m=m.merge(sx,on='siren',how='left')
biz=m[['enseigne1Etablissement','enseigne2Etablissement','enseigne3Etablissement','denominationUsuelleEtablissement','denominationUniteLegale','denominationUsuelle1UniteLegale']].fillna('').agg(' '.join,axis=1).str.upper()
biz=biz.str.normalize('NFKD').str.encode('ascii','ignore').str.decode('ascii')
MEN=r"\b(BARBER\w*|BARBIER\w*|BARBERIA|BARBERO|BARBE|HOMMES?|MEN|MENS|MAN|GENTLEMAN|GENTLEMEN|GENTS?|MONSIEUR|MESSIEURS|MASCULIN|BOYS?|MR)\b"
WOM=r"\b(FEMMES?|WOMEN|WOMAN|LADY|LADIES|MADAME|MESDAMES|DAMES?|FEMININ\w*|GIRLS?|MISS)\b"
MIX=r"\b(MIXTE|UNISEXE?|HOMMES? ET FEMMES?|FEMMES? ET HOMMES?|H ?/ ?F|F ?/ ?H)\b"
AFRO=r"\b(AFRO|TRESSES?|BRAIDS?|LOCKS?|LOCS|NATTES?|DEFRISAGE)\b"
mm=biz.str.contains(MEN,regex=True);ww=biz.str.contains(WOM,regex=True);mx=biz.str.contains(MIX,regex=True)
m['clientele']=np.select([mx|(mm&ww),mm,ww],['mixed','men','women'],'unknown')
m['afro']=biz.str.contains(AFRO,regex=True)
m['named']=biz.str.strip()!=''
m['place']=np.select([m.activitePrincipaleNAF25Etablissement=='96.21G',m.activitePrincipaleNAF25Etablissement=='96.21H'],['salon','home'],np.where(m.activitePrincipaleRegistreMetiersEtablissement=='9602AA','salon',np.where(m.activitePrincipaleRegistreMetiersEtablissement=='9602AB','home','unknown')))
m['cre']=pd.to_datetime(m.dateCreationEtablissement,errors='coerce');m['closed']=m.etatAdministratifEtablissement=='F';m['clo']=pd.to_datetime(m.dateDebut,errors='coerce').where(m.closed)
a=m[~m.closed]
print('ACTIVE by place',a.place.value_counts().to_dict())
print('ACTIVE salons clientele',a[a.place=='salon'].clientele.value_counts().to_dict(),' named salons',int(a[(a.place=='salon')].named.sum()))
print('ACTIVE all clientele',a.clientele.value_counts().to_dict(),'afro',int(a.afro.sum()))
print('owner sex sole traders active by place',pd.crosstab(a.place,a.sexeUniteLegale).to_dict())
print('owner sex among men-named active',a[a.clientele=='men'].sexeUniteLegale.value_counts().to_dict(),'women-named',a[a.clientele=='women'].sexeUniteLegale.value_counts().to_dict())
ser=[]
for y in range(2012,2026):
    o=m[(m.cre>=f'{y}-01-01')&(m.cre<f'{y+1}-01-01')];c=m[m.closed&(m.clo>=f'{y}-01-01')&(m.clo<f'{y+1}-01-01')]
    ser.append(dict(y=y,open=len(o),open_salon=int((o.place=='salon').sum()),open_home=int((o.place=='home').sum()),open_men=int((o.clientele=='men').sum()),open_women=int((o.clientele=='women').sum()),open_mixed=int((o.clientele=='mixed').sum()),close=len(c),close_men=int((c.clientele=='men').sum()),open_maleowner=int((o.sexeUniteLegale=='M').sum()),open_femaleowner=int((o.sexeUniteLegale=='F').sum())))
for s in ser:print(s)
# survival by type, cohort May2020-Apr2021 and pooled 2019-21
co=m[(m.cre>='2019-05-01')&(m.cre<'2021-05-01')]
for k,g in [('all',co),('salon',co[co.place=='salon']),('home',co[co.place=='home']),('men',co[co.clientele=='men']),('women',co[co.clientele=='women']),('mixed',co[co.clientele=='mixed']),('unknown',co[co.clientele=='unknown']),('employer',co[co.caractereEmployeurEtablissement=='O'])]:print('surv5+',k,len(g),round((~g.closed).mean()*100,1))
m[['siret','codeCommuneEtablissement','place','clientele','afro','named','sexeUniteLegale','caractereEmployeurEtablissement','cre','closed','clo','trancheEffectifsEtablissement']].to_parquet('/home/claude/sirene_raw/coiffure_classified.parquet')
json.dump(ser,open('/home/claude/barbershops/sirene/yearly_by_type.json','w'))
