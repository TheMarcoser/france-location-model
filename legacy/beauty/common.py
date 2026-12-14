"""Shared loader: towns of 5,000+ with static covariates, point-in-time SIRENE panel and BPE/census extras."""
import pandas as pd, numpy as np, os
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATIC=['sh014','sh1524','sh65','sh80','sh_imm','sh_nocar','sh_sec','ljpr','ltour','ld_pole50k','is_top10','cadres_10','lpop',
        'physio','women','hyper','clothes','transit','derm','parttime']
def load(minpop=5000):
    c=pd.read_pickle(f'{R}/data/derived/model/model_data.pkl')
    b=pd.read_csv(f'{R}/data/raw/beauty/bpe2025_selected_commune.csv',dtype={'depcom':str,'DEP':str}).set_index('depcom')
    n=pd.read_csv(f'{R}/data/raw/insee_beauty/beauty_new_features.csv',dtype={'com':str}).set_index('com')
    p=pd.read_parquet(f'{R}/data/derived/beauty/panel.parquet')
    rp=pd.read_parquet(f'{R}/data/raw/insee/rp2023_struct_pop_communes_arm.parquet').set_index('Code géographique')
    ws=(rp['Pop Femmes 20-64 ans (princ)']/(rp['Pop Femmes 20-64 ans (princ)']+rp['Pop Hommes 20-64 ans (princ)'])).rename('women_2064')
    c=c.join(b.drop(columns=['DEP','LIBCOM','population_rp2023']),on='com').join(n,on='com').join(p,on='com').join(ws,on='com')
    t=c[c['pop']>=minpop].copy()
    for k in p.columns: t[k]=t[k].fillna(0)
    L=lambda s:np.log1p(1000*s.fillna(0)/t['pop'])
    t['physio']=L(t.D279_masseur_kinesitherapeute); t['derm']=L(t.D267_dermatologie_venereologie); t['clothes']=L(t.B302_magasin_vetements)
    t['hyper']=(t.B104_hypermarche_grand_magasin.fillna(0)>0).astype(float); t['women']=t.women_2064  # women as a share of adults aged 20-64 (census 2023)
    t['transit']=t['commute by public transport']; t['parttime']=t['part-time share of local jobs']
    for y in ['2016','2019','2022','2025','2026']:
        t[f'ret{y}']=L(t[f'ret_{y}']); t[f'food{y}']=L(t[f'food_{y}'])
        t[f'ld_b{y}']=np.log((t[f'b_{y}']+0.5)/t['pop']*1000); t[f'ld_h{y}']=np.log((t[f'h_{y}']+0.5)/t['pop']*1000)
    for k in STATIC: t[k]=t[k].astype(float).fillna(t[k].median())
    return c,t

def vintage_frame(t, year):
    """Return strictly vintage-matched (<= year) STATIC + pop + ret + food + ld_b + ld_h DataFrame."""
    import json as _json
    yr = str(year)
    meta = _json.load(open(f'{R}/data/derived/insee_hist_meta.json'))['variables']
    h = pd.read_parquet(f'{R}/data/derived/insee_hist_features.parquet').reindex(t['com'].values)
    h.index = t.index
    pop_v = h[f'v{yr}_pop'].clip(lower=1.0)
    assert meta[f'v{yr}_pop']['max_year'] <= int(yr), f'Look-ahead in v{yr}_pop'
    out = pd.DataFrame(index=t.index)
    out['pop_v'] = pop_v
    for k in STATIC:
        col = f'v{yr}_{k}'
        assert meta[col]['max_year'] <= int(yr), f'Look-ahead in {col}'
        s = h[col].astype(float)
        out[k] = s.fillna(s.median())
    L = lambda s: np.log1p(1000.0 * s.fillna(0) / pop_v)
    out[f'ret{yr}'] = L(t[f'ret_{yr}'])
    out[f'food{yr}'] = L(t[f'food_{yr}'])
    out[f'ld_b{yr}'] = np.log((t[f'b_{yr}'] + 0.5) / pop_v * 1000.0)
    out[f'ld_h{yr}'] = np.log((t[f'h_{yr}'] + 0.5) / pop_v * 1000.0)
    return out

