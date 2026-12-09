"""Collect beauty results into site_beauty/data for the page."""
import json, os
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); d=f'{R}/data/derived/beauty'
f=json.load(open(f'{d}/flows.json')); s=json.load(open(f'{d}/survival.json')); g=json.load(open(f'{d}/beauty_segments.json'))
v0=json.load(open(f'{d}/model_v0.json')); v1=json.load(open(f'{d}/model_v1.json'))
yrs=sorted(f['by_year'])
flows=[{'y':int(y),'o':f['by_year'][y]['open_total'],'c':f['by_year'][y]['close_total'],'h':f['comparison_96_02A_totals'][y]['open_total']} for y in yrs]
import pandas as _pd
cr_b=json.load(open(f'{d}/competing_risks.json'))['groups']
hc=_pd.read_parquet(f'{R}/data/derived/survival/cohort.parquet',columns=['place_rm','is_company','elig_5y','surv_3y_econ','surv_5y_econ'])
h_masks={'all':hc.index==hc.index,'shop':hc.place_rm=='salon','home':hc.place_rm=='home','company':hc.is_company==1,'sole_trader':hc.is_company==0}
# Excluded employer/non_employer (immortal-time leak); using competing-risks economic survival (moves & same-address handovers excluded) for both Beauty and Hair (2012-2021).
grp=[('all','All new businesses'),('shop','With a shop'),('home','Home or mobile'),('company','Company'),('sole_trader','Sole trader')]
surv=[]
for k,lab in grp:
    hm=hc[h_masks[k]]; hm5=hm[hm.elig_5y==1]
    surv.append({'g':lab,'b3':cr_b[k]['surv_3y_econ_pct'],'a3':round(float(hm.surv_3y_econ.mean()*100),1),
                 'b5':cr_b[k]['surv_5y_econ_pct'],'a5':round(float(hm5.surv_5y_econ.mean()*100),1),
                 'b3_strict':cr_b[k]['surv_3y_strict_pct'],'b5_strict':cr_b[k]['surv_5y_strict_pct'],'n':cr_b[k]['n']})
segl={'nails':'Nail bars','spa_massage':'Spa and massage','lashes_brows':'Lashes and brows','makeup':'Make-up','hair_removal_laser':'Hair removal and laser','aesthetic_medical':'Aesthetic medicine','tanning':'Tanning'}
B=s['results']['96.02B']
segs=[{'s':l,'n':g[k]['active'],'s3':B['3y']['segment'].get(k,{}).get('share_active')} for k,l in segl.items()]
lab={'hs_shops':'Small shops per resident','lfood':'Cafés and restaurants per resident','sh014':'Children under 15','sh1524':'Aged 15–24','sh65':'Aged 65+','sh80':'Aged 80+','sh_imm':'Immigrant share',
 'sh_nocar':'Households without a car','sh_sec':'Second homes','ljpr':'Jobs per resident','ltour':'Tourist accommodation','ld_pole50k':'Distance to a city of 50k+','is_top10':'Biggest town within 10 km',
 'cadres_10':'Managers within 10 km','lpop':'Town population','physiotherapists':'Physiotherapists per resident','women share of adults 20-64':'Women among adults 20–64','fewer men 20-64 (old proxy)':'Share of residents not men aged 20–64 (old proxy)','hypermarket present':'Hypermarket in town',
 'clothes shops':'Clothes shops per resident','commute by public transport':'Commute by public transport','dermatologists':'Dermatologists per resident','part-time share of local jobs':'Part-time share of local jobs'}
newv={'physiotherapists','women share of adults 20-64','hypermarket present','clothes shops','commute by public transport','dermatologists','part-time share of local jobs'}
eff=[{'v':lab[k],'e':e,'t':t,'new':k in newv} for k,(e,t) in v1['sirene']['effects_full'].items()]
eff.sort(key=lambda z:-abs(z['e']))
cl={'physiotherapists':'Physiotherapists per resident','women share of adults 20-64':'Women among adults 20–64','fewer men 20-64 (old proxy)':'Share of residents not men aged 20–64 (old proxy)','hypermarket present':'Hypermarket in town','clothes shops':'Clothes shops per resident',
 'commute by public transport':'Commute by public transport','dermatologists':'Dermatologists per resident','part-time share of local jobs':'Part-time share of local jobs','flats':'Flats share','cadres':'Managers share',
 'women share of local jobs':'Women share of local jobs','gyms':'Gyms per resident','perfume shops':'Perfume and cosmetics shops','income (median)':'Median income','daytime population ratio (log)':'Daytime population ratio',
 'in-commuters per resident (log)':'In-commuters per resident','commute on foot':'Commute on foot','jewellers':'Jewellers per resident','women at home':'Women at home','women employed (of non-retired 15+)':'Women in work'}
src={'physiotherapists':'BPE 2025','dermatologists':'BPE 2025','hypermarket present':'BPE 2025','clothes shops':'BPE 2025','gyms':'BPE 2025','perfume shops':'BPE 2025','jewellers':'BPE 2025',
 'income (median)':'Filosofi 2023','flats':'Census 2023','cadres':'Census 2023','women share of adults 20-64':'Census 2023','fewer men 20-64 (old proxy)':'Census 2023'}
bp={r['var']:r for r in v1['bpe']['candidates']}
cand=[{'v':cl[r['var']],'src':src.get(r['var'],'Census 2023 (new)'),'g':r['gain_pts'],'gb':bp[r['var']]['gain_pts'],'e':r['effect_iqr_pct'],'t':r['t'],'keep':r['var'] in v1['sirene']['kept']} for r in v1['sirene']['candidates']]
r2=[{'k':'Town population only','s':v0['pop only']['r2_oos']},{'k':'Hairdresser model, unchanged','s':v1['sirene']['r2_base_slim'],'b':v1['bpe']['r2_base_slim']},
    {'k':'+ 7 new beauty variables','s':v1['sirene']['r2_full'],'b':v1['bpe']['r2_full']},{'k':'+ hairdresser density','s':v1['sirene']['r2_full_plus_hair_density'],'b':v1['bpe']['r2_full_plus_hair_density']}]
out={'flows':flows,'last12':f['last_12_months'],'surv':surv,'segs':segs,'eff':eff,'cand':cand,'r2':r2,'n_towns':v1['n_towns'],'bpe_total':int(__import__('pandas').read_csv(f'{R}/data/raw/beauty/bpe2025_totals.csv').set_index('TYPEQU').loc['A507','n_equipements']),'corr':v1['corr_targets_log_density']}
os.makedirs(f'{R}/site_beauty',exist_ok=True); json.dump(out,open(f'{R}/site_beauty/data.json','w'),ensure_ascii=False)
print(json.dumps(out,ensure_ascii=False)[:600])

t=open(f'{R}/site_beauty/template.html').read(); open(f'{R}/site_beauty/index.html','w').write(t.replace('__DATA__',json.dumps(out,ensure_ascii=False)))

# ---- v2 additions: validation, ranking, shortlist ----
bt=json.load(open(f'{d}/backtest.json')); rb=json.load(open(f'{d}/robust.json')); sm_=json.load(open(f'{d}/survival_micro.json')); meta=json.load(open(f'{d}/rank_meta.json'))
val=[{'k':'2016 → 2019','sub':'towns of 5,000+','q':rb['2016->2019 towns 5000+']['full: actual growth by predicted quintile %']},
     {'k':'2019 → 2023','sub':'towns of 5,000+','q':rb['2019->2023 towns 5000+']['full: actual growth by predicted quintile %']},
     {'k':'2019 → 2023','sub':'the 99 largest cities','q':meta['backtest_99_quintiles']},
     {'k':'2019 → 2026','sub':'towns of 20,000+','q':rb['2019->2026 towns 20000+']['full: actual growth by predicted quintile %']}]
g=bt['outcomes']['growth']
base=[{'k':'Low density only (catch-up to the national average)','v':g['r2: naive: low density (national mean reversion)']},{'k':'+ recent momentum','v':g['r2: naive + momentum 2016-19']},
      {'k':'+ model room (expected minus actual)','v':g['r2: + model gap']},{'k':'Full forecast (all town variables)','v':g['r2: + all town covariates directly']}]
micro={'auc':{k:sm_[k]['auc_logit'] for k in ['business type only','+ town features','+ micro-location']},'auc_gb':{k:sm_[k]['auc_boosting'] for k in ['business type only','+ town features','+ micro-location']},
       'town_deciles':bt['outcomes']['surv3']['deciles_gap_low_to_high'],'dose':sm_['surv3_by_beauty_within_300m'],'n_test':sm_['n_test'],'n_train':sm_['n_train']}
import pandas as pd
U=pd.read_json(f'{d}/rank_units.json',dtype={'unit':str})
rb_boot=json.load(open(f'{R}/data/derived/rank_bootstrap.json'))['beauty']
b_by_id=rb_boot['by_id']; b_by_nm=rb_boot['by_name']
U['b10']=U['unit'].map(lambda x:b_by_id[x]['boot_p10'])
U['b90']=U['unit'].map(lambda x:b_by_id[x]['boot_p90'])
units=U.head(30)[['rank','ville','dep','pop','b26','per10k','forecast_pct','best','worst','b10','b90','wmed','g2326']].round(1).to_dict('records')
arr={}
for city,p in [('Paris','751'),('Lyon','6938'),('Marseille','132')]:
    a=U[U.unit.str.startswith(p)&(U.unit.str.len()==5)].sort_values('rank').head(4)
    arr[city]=a[['ville','rank','forecast_pct','per10k','wmed']].round(1).to_dict('records')
S=pd.read_json(f'{d}/shortlist.json')
S['b10']=S['ville'].map(lambda x:b_by_nm[x]['boot_p10'])
S['b90']=S['ville'].map(lambda x:b_by_nm[x]['boot_p90'])
short=S[['final','tier','ville','dep','rank','worst','b10','b90','forecast_pct','per10k','b26','wmed','c_stable','c_income','c_catalyst','field_note','watch','surv']].round(1).to_dict('records')
boot_meta={'n_boot':200,'top10_in_top20':rb_boot['n_top10_stay_top20_in_80pct'],'med_width_top30':rb_boot['median_80pct_width_top30']}
out.update({'val':val,'base':base,'micro':micro,'units':units,'arr':arr,'short':short,'boot':boot_meta,'n_units':int(len(U)),'allrank':dict(zip(U.ville,U['rank'].astype(int)))})
t=open(f'{R}/site_beauty/template.html').read(); open(f'{R}/site_beauty/index.html','w').write(t.replace('__DATA__',json.dumps(out,ensure_ascii=False)))
json.dump(out,open(f'{R}/site_beauty/data.json','w'),ensure_ascii=False)
print('v2 ok',len(short),len(units))
