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

## Ranking with arrondissements (rank_arr.py, current, Dec 3 2026)
- 141 places: the 96 largest cities, plus the 45 arrondissements of Paris, Lyon and Marseille in place of those three cities.
- 12-month flows now come from SIRENE for every place; Étude Locale has no arrondissement data. Students are median-filled for arrondissements.
- Accuracy, out of sample: R² 83%, median miss ±10%, 75% within ±20%; arrondissements alone ±13%.
- Top 10: Toulouse, Cergy, Rennes, Villeurbanne, Paris 15e, Clamart, Noisy-le-Grand, Pessac, Villejuif, Rueil-Malmaison. Then Paris 13e and Paris 12e.
- Toulouse has no arrondissements; splitting it needs IRIS-level data (see TASK_survival.md, open question).

## Caveats
- A gap between expected and actual salons does not predict later openings or survival (r = −0.002 to +0.006 across 92,288 openings).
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

---

## Mathematical & Econometric Upgrade (v2 — Dec 2026)

### 1. Address-level survival & competing risks (`survival/`, full details in `survival/REPORT.md`)
- **Cohort**: 92,288 mainland openings (2012–2021), censored at `2025-11-01` (6 months before May 2026 snapshot to remove late-closure lag), 100% matched to `unites_legales`.
- **Three leakage traps caught and eliminated**:
  - SIRENE NAF25 (`96.21G`/`96.21H`) is populated for 99.98% of active salons vs 5.98% of closed ones, inflating legacy home-hairdresser 5y survival by +9.1 pp (`47.5% → 56.6%`). Replaced with Craft Register (`9602AA`/`9602AB`) + legal form.
  - Stock `caractereEmployeur` creates `0.607` fake solo AUC (immortal-time bias); excluded.
  - BAN geocoding (`has_coords`) creates `0.594` fake solo AUC (2024–25 refresh bias); excluded from predictors and corrected via Prentice–Pyke prior offset in `survival/score_address.py`.
- **Competing risks verified against official BODACC court notices (n = 992 RCS company salons)**:
  - 38.8% of raw SIRENE "closures" are NOT failures: **29.5%** are relocations (same SIREN reopens within ±90 days; BODACC liquidation rate **4.0%** vs **26.8%** for clean closures) and **9.3%** are same-address handovers (different SIREN opens in the exact same premises within [−60, +180] days; **46.4%** verified BODACC business sales, median €40,000, liquidation rate **10.0%**).
  - True 3y / 5y **economic survival** (excluding moves & handovers): incorporated salons (`SARL/SAS + 9602AA`) **94.2% / 89.0%**; sole-trader home hairdressers (`9602AB`) **78.5% / 68.8%**.
- **Out-of-time validation (Train 2012–2018 → Test 2019–2021)**:
  - Home hairdressers (`9602AB`): location predicts nothing (`L3` AUC = `0.505`).
  - Physical salons (`9602AA`, n = 28,855): pure address location (commune + 200 m–1 km street) achieves **AUC = 0.594** linear / **0.599** LightGBM (+5.8 to +6.7 pp top-vs-bottom decile lift); firm-only `0.666`; full model **0.681** linear / **0.695** LightGBM (**+1.5 to +2.9 AUC pts** over firm-only; Cox OOS C-index `0.609 → 0.625`; decile calibration error < 0.5 pp; **9.4× failure-rate separation** from Decile 1 `14.6%` to Decile 10 `1.55%`; holds through 2020 COVID AUC `0.702`).
  - Incorporated shops (`SARL/SAS`, n = 26,394): pure location `0.561` / `0.568`; full `0.620` / `0.629` (strict survival `+2.3` pts: `0.586 → 0.609`).
- **Street-level drivers (commune-clustered SEs)**: 200 m retail footfall raises survival (companies OR `1.67`, `p = 0.017`, `+1.9 pp`) while 100–300 m direct salon competition lowers it (`9602AA` OR `0.57`, `p = 0.019`, `−2.7 pp`); affluent 10 km catchment (`cadres_10`) raises survival (OR `1.34–1.50`, `p < 0.02`); premises takeover (`reprise`) improves survival (OR `1.20`, `p = 0.049`), cuts relocations 41%, and raises future resale liquidity 32–72%; for men's barbershops, bakeries within 200 m (OR `2.80`, `p = 0.010`) and recent 300 m competitor closures (OR `2.15`, `p = 0.054`) are the strongest micro-signals.

### 2. Spatial, Multilevel & Count Density Model v2 (`pipeline/model_v2.py`)
- **Fixed age collinearity**: mutually exclusive `sh65_79 = sh65 - sh80` cuts max VIF from `17.14 → 7.56` (`sh80`: `9.12 → 4.13`).
- **Exposed & fixed spatial-lag target leakage**: legacy `diag.py` OLS `lagy` used held-out départements' own `y` (62% of its apparent OOS gain was leakage) and suffered +25% simultaneity bias (`0.314` vs ML SAR `ρ = 0.251`).
- **Exact ML Spatial Error Model (SEM)** whitens residual Moran's I from `0.0939 (p=0.002)` to `-0.0063 (p=0.486)` (`LR = 75.3, p < 10⁻¹⁶`). Honest Conley/cluster SEs inflate HC1 SEs by `1.08–1.37×`, exposing `sh_nocar` as non-significant (`p_SEM = 0.963`).
- **Leak-free SLX (`WX`) + Universal Kriging** lifts OOS R² on `bpe` from `0.504 → 0.538` (96-fold LODO) and **`0.511 → 0.552`** (Within-France, closing 58% of the gap to the 0.581 département-FE ceiling); on `shops` from `0.377 → 0.404` (REML) / `0.401` (Kriging).
- **Exact ML NB2 count model** ($\hat{\alpha} = 0.0104$ `bpe`, `0.0158` `shops`, `0.0530` `men` — 5× tighter than hardcoded `0.05`) beats OLS on count RMSE and fixes Duan smearing underprediction (`−3.4%` `bpe`, `−3.7%` `shops`, `−24.6%` `men`).
- **Urban/suburban/rural slope heterogeneity**: Chow test `p < 10⁻⁹` across all 3 DVs (`cadres_10` flips from `−1.74` in cities/suburbs to `+0.57` in rural towns).

### 3. Structural Bresnahan–Reiss Entry Model v2 (`pipeline/br_v2.py`)
- **Removed endogenous `lret`**: legacy `br.py`'s apparent 1.40× competition gradient was largely manufactured by endogenous retail density (`s6/s1` drops `1.401 → 1.105` once `lret` is removed).
- **Estimated catchment decay**: neighbouring 0–5 km residents carry only **$\lambda_1 = 0.146$** `[0.023, 0.277]` weight (not `1.0`) and 5–10 km carry **$\lambda_2 = 0.000$** (`+67.3` log-likelihood gain).
- **True BR(1991) nonlinear profit MLE (isolated `shops`, n = 877, 450-rep bootstrap)**: monopoly survives at **$s_1 = 452$** `[238, 714]` effective residents; duopoly through 6th salon flatten at **~850–920 effective residents/salon** ($s_5/s_1 = 1.87$ `[1.19, 3.57]`, `p < 0.001`; $s_5/s_2 = 0.98$ `[0.88, 1.10]`).
- **Suburban / non-isolated markets (n = 7,799)**: spillover collapses to $\lambda_1 = 0.000$ and per-salon local threshold jumps **+35–45% higher to ~1,120–1,275 local residents/salon**.
- **Men's barbershops (semi-isolated poles, n = 1,538)**: 1st barbershop needs **$S_1 = 7,477$** `[6,782, 8,430]` effective residents (~**1,899 adult men 20–64**); 2nd $S_2 = 16,728$ ($s_2 = 8,364$); 3rd $S_3 = 31,914$ ($s_3 = 10,638$, $s_3/s_1 = 1.42$ `[1.20, 1.78]`).

### 4. Evidence-Based Location Scoring v2, Historical Backtest & Sub-City Sectors (`analysis/rank_v2.py`)
- Replaces BPE/SIRENE mixing and ad-hoc shrinkage (`K=30/150`) with consistent physical-shop NB2 headroom, clean competing-risks economic survival, resale/handover liquidity, and data-driven DerSimonian–Laird Empirical Bayes shrinkage (`K_eb = 59.5` for 3y survival, `135.0` for handover liquidity, `184.3` for 5y closure).
- **Strict pre-2019 historical backtest across 141 places (realized 2019–2021 survival & 2019–2024 net growth)**:
  - Density "room" alone: Top-25 vs Bottom-25 3y economic survival `90.6% vs 89.9%` (`+0.65 pp`, `rho = +0.06, p = 0.51` — zero survival signal), though it predicts net openings (`+20.5% vs +11.2%`, `rho = +0.24`).
  - Upgraded v2 score: Top-25 vs Bottom-25 3y economic survival **`93.2% vs 87.9%`** (**+5.3 pp** spread, nearly half the failure rate, `rho = +0.20, p = 0.027`).
- **Top places (v2)**: Paris 15e, 6e, 5e, 2e, 13e, 12e, 4e; top non-Paris cities: **Boulogne-Billancourt (#8), La Rochelle (#9, 95.3% surv), Nantes (#10, 95.9% surv, +14.7% NB2 headroom), Courbevoie (#11), Mulhouse (#12), Reims (#14), Montpellier (#15), Strasbourg (#17)**. Legacy #7 Noisy-le-Grand drops to #110 once NAF25/BPE bias is removed (`87.1%` 3y surv, `−5.5%` NB2 shop headroom).
- **Toulouse 6-sector decomposition** (plus 25 sectors across Nice, Nantes, Montpellier, Strasbourg, Bordeaux, Lille, Rennes): Toulouse hyper-centre `31000` (223 shops) has negative 5y net growth (`−0.4%`) and lowest survival (`91.5%`), whereas `31500` Côte Pavée (`+15.5%` net, `94.2%` surv, `24.5%` handover liquidity) and `31100` Sud-Ouest (`+19.1%` net, `17.0%` 5y closure) outperform dramatically.


## Ranking corrected: consistent shop definition (Dec 8, 2026, current)
- rank_arr.py took "shop salon" from the 2025 activity code (NAF25) when present. That code is filled for 100% of open but 5% of closed establishments, so closed shops were undercounted. Shop growth and survival were inflated: Toulouse showed +40% shop salons (323 -> 452), but on a consistent definition it is +7.5% (508 -> 546).
- Fixed in `analysis/rank_arr_fix.py`: shop = company or craft-register salon (9602AA); survival = 3-year survival of 2019-21 openings, with moves and handovers not counted as failures. Method, weights and seed unchanged. The old output is kept as `rank_arr_naf25.json`.
- New top 10: Paris 15e, Rennes, Clamart, Villejuif, Paris 12e, Cergy, Villeneuve-d'Ascq, Strasbourg, Versailles, Paris 13e. Toulouse falls to #24 and Noisy-le-Grand to #28.
- Backtest with only data known on 1 Jan 2019 (2019-22 growth removed from the scores): this method gives top-25 vs bottom-25 3-year survival of 93.8% vs 87.8% (+6.0 pts, rho 0.23, p 0.012). The survival-weighted v2 alternative gives +5.2 pts. The page keeps this method; v2's own ranking (rank_v2.json) is not used client-side.
- National: salon shops barely changed in five years (67,205 -> 68,386; 24,507 opened, 23,326 closed). Growth is home/mobile hairdressing. Three-year survival of 2019-21 openings: companies 92.7%, salon shops 92.0%, sole traders 82.4%, home 80.5%.
