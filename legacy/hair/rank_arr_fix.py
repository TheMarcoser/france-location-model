"""Ranking of 141 places with a consistent definition of shop salons (Dec 8, 2026).

Why: rank_arr.py took "shop" from the NAF 2025 code when present, else from the craft register.
NAF25 is filled for open establishments only, so open and closed salons were classified by
different rules: shop survival was inflated and closures undercounted.

Fix (same definition as survival/ and rank_v2.py):
- shop salon = company (SARL/SAS/other) or craft-register code 9602AA, from universe_9602A.parquet
- stocks and openings use register closure dates (a move out of town is a loss for that town)
- closures are register closures (moves out of town count: they are a loss for that town)
- survival = 3-year survival of shop salons opened 2019-2021 (cohort.parquet, moves/handovers not failures)
Everything else (model gap, demographics, growth, weights, 3,000 random weightings, seed) is
unchanged and read from data/derived/analysis/rank_arr.json.

Run from the repo root: python3 analysis/rank_arr_fix.py
"""
import json, os
import numpy as np, pandas as pd

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A = f'{R}/data/derived/analysis'
old = pd.read_json(f'{A}/rank_arr_naf25.json', dtype={'c': str}).set_index('c')
units = list(old.index)

un = pd.read_parquet(f'{R}/data/derived/survival/universe_9602A.parquet')
sh = un[(un.is_company == 1) | (un.place_rm == 'salon')].copy()
sh['com'] = sh.codeCommuneEtablissement.astype(str)
sh['closed'] = sh.clo.notna()
coh = pd.read_parquet(f'{R}/data/derived/survival/cohort.parquet',
                      columns=['com', 'open_year', 'surv_3y_econ', 'is_company', 'place_rm'])
coh = coh[((coh.is_company == 1) | (coh.place_rm == 'salon')) & (coh.open_year >= 2019)]
coh['com'] = coh.com.astype(str)

S, Y5, Y1 = pd.Timestamp('2026-05-01'), pd.Timestamp('2021-05-01'), pd.Timestamp('2025-05-01')
def alive(g, t): return ((g.cre < t) & (~g.closed | (g.clo >= t))).sum()
def F(g, c):
    k = coh[coh.com == c]
    real = g.closed_clean.astype(bool)
    return dict(shops=int(alive(g, S)), shops21=int(alive(g, Y5)), shops25=int(alive(g, Y1)),
                sopen5=int(((g.cre >= Y5) & (g.cre < S)).sum()),
                sclose5=int((real & (g.clo >= Y5) & (g.clo < S)).sum()),
                sopen1=int(((g.cre >= Y1) & (g.cre < S)).sum()),
                sclose1=int((real & (g.clo >= Y1) & (g.clo < S)).sum()),
                sraw5=int((g.closed & (g.clo >= Y5) & (g.clo < S)).sum()),
                sraw1=int((g.closed & (g.clo >= Y1) & (g.clo < S)).sum()),
                scoh=int(len(k)), ssurv=float(k.surv_3y_econ.mean()) if len(k) else np.nan,
                men_shops=int(((g.clientele == 'men') & (g.cre < S) & ~g.closed).sum()))
G = sh.groupby('com')
fl = pd.DataFrame({c: F(G.get_group(c) if c in G.groups else sh.iloc[:0], c) for c in units}).T
u = old.copy()
for k in fl: u[k] = pd.to_numeric(fl[k])

u['men_per10k_young'] = u.men_shops / (u.p * u.young / 100) * 1e4
u['shop_close5'] = u.sclose5 / u.shops21.clip(lower=1) * 100
u['shop_net5'] = (u.shops - u.shops21) / u.shops21.clip(lower=1) * 100
u['close'] = (u.sclose1 / u.shops25.clip(lower=1) * 100).round(1)
u['shop_net1'] = (u.shops - u.shops25) / u.shops25.clip(lower=1) * 100
NS = float(coh.surv_3y_econ.mean())
u['ssurv_s'] = (u.scoh * u.ssurv.fillna(NS) + 30 * NS) / (u.scoh + 30)
K = 150
for a, b, n in [('close5_s', 'shop_close5', 'shops21'), ('net5_s', 'shop_net5', 'shops21'),
                ('net1_s', 'shop_net1', 'shops25'), ('close1_s', 'close', 'shops25')]:
    u[a] = (u[n] * u[b] + K * u[b].mean()) / (u[n] + K)
Z = lambda x, sg=1: np.clip((x - x.mean()) / x.std(), -2, 2) * sg
Zd = pd.DataFrame(dict(
    room=0.6 * Z(u.gap_pct) + 0.4 * Z(u.men_per10k_young, -1),
    survival=(Z(u.ssurv_s) + Z(u.close5_s, -1) + Z(u.close1_s, -1)) / 3,
    value=Z(np.log(u.inc)),
    young=(Z(u.young) + Z(u.spr.fillna(u.spr.median()))) / 2,
    growth=Z(u.g.fillna(u.g.median())),
    momentum=(Z(u.net5_s) + Z(u.net1_s)) / 2), index=u.index)
W = dict(room=.25, survival=.25, value=.20, young=.15, growth=.10, momentum=.05); keys = list(W)
u['score'] = sum(W[k] * Zd[k] for k in W)
rng = np.random.default_rng(99); N = 3000; Rk = np.zeros((N, len(u)))
for i in range(N):
    w = rng.dirichlet(np.ones(6) * 3); sc = sum(wi * Zd[k].values for wi, k in zip(w, keys))
    Rk[i, np.argsort(-sc)] = np.arange(1, len(u) + 1)
u['mean_rank'] = Rk.mean(0); u['rank_p10'] = np.percentile(Rk, 10, 0).astype(int)
u['rank_p90'] = np.percentile(Rk, 90, 0).astype(int)
u['top5pct'] = (Rk <= 5).mean(0) * 100; u['top10pct'] = (Rk <= 10).mean(0) * 100
for k in Zd: u['z_' + k] = Zd[k].round(2)
u['rank_prev'] = old.robust_rank  # rank before the shop-definition fix
u = u.reset_index().sort_values('mean_rank').reset_index(drop=True); u['robust_rank'] = u.index + 1
u['in_all_top12'] = (u.robust_rank <= 12) & (u.rank_prev.fillna(99) <= 12)
for _, x in u.head(15).iterrows():
    print(x.robust_rank, x.ville, 'prev', x.rank_prev, f'{x.rank_p10}-{x.rank_p90}', 'shops', x.shops21, '->', x.shops,
          'surv', None if x.ssurv != x.ssurv else round(x.ssurv, 3), int(x.scoh), 'close1', x.close, 'gap', x.gap_pct)
print('bottom', list(u.tail(6).ville))
u.to_json(f'{A}/rank_arr.json', orient='records', force_ascii=False)
