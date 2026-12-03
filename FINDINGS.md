# Findings: hairdressers and barbershops in France (Dec 2026)

Live report (artifact): https://claude.ai/artifact/Q8nxpQ6ESsBHkaD59tXBxw. Its source is in `site/`.

## Market size
- 95,049 hairdressers (INSEE BPE 2025), about 719 residents each. Arrondissement rows excluded to avoid double counting.
- SIRENE (1 May 2026): 113,610 active 96.02A establishments, 49% of them home or mobile hairdressers without a shop (57,826 shops, 55,463 home).
- Last 5 years: 54,897 opened, 42,285 closed. Last 12 months: 11,354 opened, 8,128 closed.
- Still open about 5 years later (2019–21 cohorts): employer salons 71%, shops 65%, men's salons 60%, home hairdressers 57%.

## Men's salons
- No official gender field. Salons were classified by business name only (barber/barbier/homme/men/gentleman…).
- 6,591 active men's salons (5,032 with a shop). Openings rose from 66 in 2012 to 1,443 in 2025 (×22). Women's-named salons: 351; mixed: 410.
- Men now start 26.6% of new solo hairdressing businesses (10.9% in 2012).

## What explains salon density (model, pipeline/model.py and towns.py)
- Unit: 34,770 communes plus the PLM arrondissements. Judged out of sample, leaving out one département at a time.
- Towns of 5,000+ (n=2,198), share of differences in salons per resident predicted:
  - age and sex: 22%
  - + social class and income: 30%
  - + housing and origin: 30%
  - + jobs, tourism and rent: 32%
  - + catchment: 35%
  - + high street: 49%
- Ceiling with département fixed effects: 59%. Gradient boosting: 50%, so it is not better.
- 99 largest cities: 76% out of sample. The old 5-factor model reached 66%, and only in sample.
- Drivers, as % per one standard deviation:
  - cafés and restaurants with staff per resident: +15%
  - small shops per resident: +13%
  - biggest town within 10 km: +7%
  - farther from a city of 50k+: +3%
  - immigrant share: −7%
  - households without a car: −6%
  - second homes: −4%
  - income: no effect
  - population 2–20 km away: no effect
- Age: the over-65 share alone explains 20% in towns of 5k+ and stays positive with controls. It flips only when all age groups enter together (collinearity).
- Travel: 91% of people live in a commune with a hairdresser. For communes without one, the nearest commune with one is within 3.6 km for half of them and within 6.2 km for 90%.
- Men's salons follow jobs per resident (+27%), the high street, and blue-collar share (+18%). The immigrant share is not significant once these are controlled.

## Final model (Dec 2026, econometric review)
- 15 variables kept out of 34 tested; the full set scores 49% out of sample, the slim set 51% (LASSO agrees).
- Dropped for no evidence: income, poverty, rents, flats, new arrivals, rings 2–20 km, area income/age.
- Effects for a 25th→75th percentile gap:
  - small shops: +17%
  - cafés and restaurants: +19%
  - managers within 10 km: −11%
  - children: −14%
  - 65+: −15%, read with the 80+ term (+9%): age shares are relative to ages 25–64
  - jobs per resident: −6%
  - immigrant share: −6%
  - tourism: −4%
  - second homes: −1%
  - no car: −3%
  - distance to a 50k city: +4%
  - biggest town within 10 km: +4%
- 99 cities: 81% out of sample.
- Other estimators: Poisson 50%, negative binomial 50%, boosting 45%, + neighbours' density 53%, ceiling with département effects ≈58%.
- Residuals are spatially correlated (Moran's I 0.094). The age variance inflation factor (VIF) is up to 17.
- Bresnahan–Reiss entry thresholds, 877 isolated markets, people within 5 km per salon with a shop:
  - 1st salon: about 900
  - 2nd: about 960
  - 3rd: about 1,060
  - 4th: about 1,070
  - 5th: about 1,180
  - 6th: about 1,260
  - The competition effect is mild.
- Next steps, best first:
  - a survival model per salon
  - street-level variables within 200 m
  - spatial or multilevel models
  - entry models by area type

## Ranking (analysis in rank_final4.py, data in data/derived/analysis/rank_final4.json)
- Six factors: room 25%, survival 25%, spending power 20%, young customers 15%, growth 10%, momentum 5%. Robustness checked over 3,000 random weightings.
- Top 5 (rank_final5, slim model): Clamart, Cergy, Toulouse, Rennes, Rueil-Malmaison.
- Top 12 in all four versions: Clamart, Cergy, Rennes, Rueil-Malmaison, Noisy-le-Grand, Pessac.
- Bottom: Grenoble, Aubervilliers, Montauban, Vénissieux, Roubaix.

## Caveats
- A gap between expected and actual salons does not predict later openings or survival (|r| ≤ 0.2).
- BPE counts include home hairdressers.
- Shop counts and salons both follow footfall, so the high-street effect is predictive, not causal.

## Beauty salons (NAF 96.02B), Dec 2026: first pass
Report (artifact): https://claude.ai/artifact/Hvp9qTJqDPfdT6e8NbStHM. Source in `site_beauty/`, code in `beauty/`, data in `data/derived/beauty/`, `data/raw/beauty/`, `data/raw/insee_beauty/`.
- 113,972 active (SIRENE May 2026); 85,613 in BPE 2025 (A507 institut de beauté-onglerie).
- Openings 8,789 (2017) → 23,455 (2025). 3-year survival 58.5% (hair 72.7%), 5-year 43.1% (hair 60.5%). Nail bars 56% at 3 years.
- Model (towns 5k+, out of sample by département): hair model unchanged 31%; + 7 new variables 38%; + hairdresser density 42%. Hair itself: 51%.
- Kept: physiotherapists per resident (+), women among adults 20–64 (+), hypermarket in town (−), clothes shops (−), public-transport commuting (−), dermatologists (+), part-time job share (−).
- Rejected: women's employment, daytime population, in-commuters, gyms, perfume shops, jewellers, income (SIRENE target).
- Candidate sources and gaps: `data/collected/beauty/VARIABLES.md`. Census 2023 ménages and diplômes downloads stalled; not yet tested.

### Beauty: real test and city ranking (Dec 2026)
- Backtest (fit on 1 Jan 2019, leave-one-département-out): forecast growth of the beauty stock 2019→23, top vs bottom fifth of towns +110% vs +31% (Spearman 0.52); 2016→19 +37% vs 0%; 99 cities +80% vs +46%. Beats naive catch-up (R² 21%) with 31%.
- Survival is not predictable from location: business-level AUC 0.56 (type only) and no gain from town or 300 m features (train 2016–18, test 2019–21). Town survival rates do not persist (99 cities, Spearman 0.06). More beauty competitors within 300 m go with higher survival (65% → 76%).
- Ranking of 141 markets (96 cities + 45 PLM arrondissements) by the mean of 5 validated forecast variants: `data/derived/beauty/rank_units.json`. Shortlist with 3 checks (stable, income ≥ €20k, catalyst 2026–28): `data/derived/beauty/shortlist.json`.
- Recommended: Champigny-sur-Marne, Lyon 7e, Saint-Nazaire, Aulnay-sous-Bois, Créteil. Field notes: `data/collected/beauty/candidates/`.
- Fix: the "women 20–64" variable is now the true census share of women among adults 20–64 (was 1 − men 20–64 share of all residents).
