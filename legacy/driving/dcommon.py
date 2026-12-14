"""Shared loader for the driving-school model: towns of 5,000+ (communes, Paris/Lyon/Marseille arrondissements instead of
the parent city) with static covariates, SIRENE point-in-time panel, BPE 2025 and the official register.
Targets (counts):
  a_YYYY   all SIRENE establishments NAF 85.53Z (companies + sole traders) at 1 Jan YYYY (2026 = 1 May)
  c_YYYY   companies only (≈ schools with premises), s_YYYY sole traders (mostly self-employed instructors)
  bpe      BPE 2025 'école de conduite' (A304)
  reg      approved schools in the official register (excluding online-only)
  cand     first-attempt car-test candidates (register; schools without a published figure get the median of their département)"""
import pandas as pd, numpy as np, os, sys
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import importlib.util as _u
_s=_u.spec_from_file_location('beauty_common',f'{R}/beauty/common.py'); _m=_u.module_from_spec(_s); _s.loader.exec_module(_m); bload=_m.load
BASE=['lpop','sh014','sh1524','sh65','sh_imm','sh_nocar','sh_sec','ljpr','ltour','ld_pole50k','is_top10','cadres_10']
NEW=['sh1519','unemp','students15','lycees','higher','stations','transit','lmed','apprent','ftravail']
def load(minpop=5000):
    c,t=bload(0)   # all communes, beauty loader already joins census / BPE beauty extras
    P=pd.read_parquet(f'{R}/data/derived/driving/panel.parquet')
    b=pd.read_csv(f'{R}/data/raw/driving/bpe2025_driving_commune.csv',dtype={'com':str}).set_index('com')
    f=pd.read_csv(f'{R}/data/raw/driving/census2023_driving_feats.csv',dtype={'com':str}).set_index('com')
    S=pd.read_parquet(f'{R}/data/derived/driving/register_schools.parquet'); S=S[(S.online==0)&S.com.notna()].copy()
    med=S.groupby('dep').b_n1.median(); S['cand']=S.b_n1.fillna(S.dep.map(med)).where(S.b_flag==1,0)
    g=S.groupby('com'); reg=pd.DataFrame({'reg':g.size(),'cand':g.cand.sum(),'cand_rep':g.b_n1.sum(),'n_rep':g.b_n1.count(),
        'reg_label':g.label.sum(),'cand_med':g.b_n1.median(),'pass1':(S.b_rate1*S.b_n1).groupby(S.com).sum()/S[S.b_rate1.notna()].groupby('com').b_n1.sum()})
    t=t.drop(columns=[k for k in t.columns if k.startswith(('b_','h_','bo_','bs3_','bc_'))])
    t=t.join(P,on='com').join(b.add_prefix('bpe_'),on='com').join(f[['unemp','students15','sh1519']],on='com').join(reg,on='com')
    # spatial lag: density in the other communes within 15 km (all sizes), for each count target
    import warnings; warnings.filterwarnings('ignore'); t=t.copy()
    from scipy.spatial import cKDTree
    xy=t[['x','y']].astype(float).fillna(0).values; tree=cKDTree(xy); nb=tree.query_ball_point(xy,15.0)
    popv=t['pop'].fillna(0).values
    for k in ['a_2026','c_2026','s_2026','a_2019','a_2016','a_2022','a_2025','c_2016','c_2019','c_2022','c_2025','bpe_driving_school','reg','cand']:
        v=t[k].fillna(0).values; sv=np.array([v[i].sum() for i in nb])-v; sp=np.array([popv[i].sum() for i in nb])-popv
        t['nb_'+k]=np.log((sv+0.5)/np.maximum(sp,1000)*1000)
    t['nb_pop']=np.log1p(np.array([popv[i].sum() for i in nb])-popv)
    t=t[t['pop']>=minpop].copy()
    plm=t.com.str.match(r'^(751\d\d|6938\d|132\d\d)$')
    def nm(r):
        c_=r.com
        if c_.startswith('751'): n=int(c_[-2:]); return f"Paris {n}{'er' if n==1 else 'e'}"
        if c_.startswith('6938'): n=int(c_[-1]); return f"Lyon {n}{'er' if n==1 else 'e'}"
        if c_.startswith('132'): n=int(c_[-2:]); return f"Marseille {n}{'er' if n==1 else 'e'}"
        return r.nom_standard
    t['name']=t.apply(nm,axis=1)
    cities=set(pd.read_json(f'{R}/data/derived/analysis/rank_final4.json',dtype={'c':str}).c)
    t['unit']=(plm|t.com.isin(cities)).astype(int); t['city99']=t.parent.astype(str).where(t.parent.astype(str).isin(cities),'')
    for k in list(P.columns)+['reg','cand','cand_rep','n_rep','reg_label']+[f'bpe_{k}' for k in b.columns]: t[k]=t[k].fillna(0)
    t['bpe']=t.bpe_driving_school
    L=lambda s:np.log1p(1000*s/t['pop'])
    t['lycees']=L(t.bpe_lycee_gen+t.bpe_lycee_pro+t.bpe_lycee_agri+t.bpe_sep)
    t['higher']=L(t.bpe_ufr+t.bpe_iut+t.bpe_engineering+t.bpe_private_higher+t.bpe_other_higher+t.bpe_sts_cpge+t.bpe_postbac_other)
    t['stations']=L(t.bpe_station_nat+t.bpe_station_reg+t.bpe_station_loc); t['apprent']=L(t.bpe_apprentice_cfa)
    t['ftravail']=(t.bpe_france_travail>0).astype(float); t['colleges']=L(t.bpe_college)
    for k in ['pov','lmed','cadres','ouvriers','sh_appt','movers','lrent']: t[k]=t[k]
    for y in ['2016','2019','2022','2025','2026']:
        t[f'ret{y}']=L(t[f'ret_{y}']); t[f'food{y}']=L(t[f'food_{y}'])
    for k in BASE+NEW+['pov','cadres','ouvriers','sh_appt','movers','lrent','colleges','sh2539','women','physio','hyper','parttime','sh80']:
        t[k]=t[k].astype(float).fillna(t[k].astype(float).median())
    return t

_V_CACHE = {}

def vintage_frame(t, year, tg='a'):
    """Return strictly vintage-matched (<= year) BASE + NEW + pop_v + ret + food + ld + nb for driving backtests."""
    import json as _json
    from scipy.spatial import cKDTree
    yr = str(year)
    if 'meta' not in _V_CACHE:
        _V_CACHE['meta'] = _json.load(open(f'{R}/data/derived/insee_hist_meta.json'))['variables']
        _V_CACHE['h_all'] = pd.read_parquet(f'{R}/data/derived/insee_hist_features.parquet')
        t0 = load(0)
        xy = t0[['x','y']].astype(float).fillna(0).values
        _V_CACHE['t0'] = t0
        _V_CACHE['nb'] = cKDTree(xy).query_ball_point(xy, 15.0)
        _V_CACHE['h0'] = _V_CACHE['h_all'].reindex(t0['com'].values)
    meta, h_all, t0, nb, h0 = _V_CACHE['meta'], _V_CACHE['h_all'], _V_CACHE['t0'], _V_CACHE['nb'], _V_CACHE['h0']
    if f'sp_{yr}' not in _V_CACHE:
        pv0 = h0[f'v{yr}_pop'].fillna(0).values
        _V_CACHE[f'sp_{yr}'] = np.array([pv0[i].sum() for i in nb]) - pv0
    sp0 = _V_CACHE[f'sp_{yr}']
    v_cnt = t0[f'{tg}_{yr}'].fillna(0).values
    sv0 = np.array([v_cnt[i].sum() for i in nb]) - v_cnt
    nb_ser = pd.Series(np.log((sv0 + 0.5) / np.maximum(sp0, 1000.0) * 1000.0), index=t0['com'].values)

    h = h_all.reindex(t['com'].values)
    h.index = t.index
    assert meta[f'v{yr}_pop']['max_year'] <= int(yr), f'Look-ahead in v{yr}_pop'
    pop_v = h[f'v{yr}_pop'].clip(lower=1.0)
    out = pd.DataFrame(index=t.index)
    out['pop_v'] = pop_v
    out['ld'] = np.log((t[f'{tg}_{yr}'] + 0.5) / pop_v * 1000.0)
    out['nb'] = nb_ser.reindex(t['com'].values).values
    out['nb_pop'] = np.log1p(pd.Series(sp0, index=t0['com'].values).reindex(t['com'].values).values)
    out['ret'] = np.log1p(1000.0 * t[f'ret_{yr}'].fillna(0) / pop_v)
    out['food'] = np.log1p(1000.0 * t[f'food_{yr}'].fillna(0) / pop_v)
    for k in BASE + NEW:
        col = f'v{yr}_{k}'
        assert meta[col]['max_year'] <= int(yr), f'Look-ahead in {col}'
        s = h[col].astype(float)
        out[k] = s.fillna(s.median())
    return out

if __name__=='__main__':
    t=load(); print(t.shape); print(t[['a_2026','c_2026','s_2026','bpe','reg','cand']].sum().round(0).to_string())
    print(t[t.com.str.match(r'^(75056|69123|13055)$')].shape, t[t.com.str.startswith('751')].shape)
    print(t[BASE+NEW].describe().T[['mean','std','min','max']].round(3))
