# How this was built: decisions, fixes and dead ends

Everything below happened while building the report (Nov–Dec 2026). Read it before changing the pipeline.

## Data decisions
- **Most recent data everywhere:**
  - BPE 2025, SIRENE stock 1 May 2026 (Hugging Face mirror Data-Gouv-ML, because static.data.gouv.fr was blocked)
  - census 2023, Filosofi 2023, Iris 2022 (latest at Iris level), URSSAF 2025, rents 2023
- **Arrondissements:** BPE lists Paris, Lyon and Marseille both as whole cities and by arrondissement.
  - City totals exclude arrondissement codes: 751xx, 6938x, 132xx except 13200. The first total was inflated to 100,559 before this fix; the true total is 95,049.
  - The commune model uses the 45 arrondissements instead of the 3 cities.
- **Population growth:** measured 2019→2022 on today's boundaries. Évry-Courcouronnes (merged 2019) otherwise showed a false +3.4%/yr.
- **Students per resident:** missing for Paris, Lyon, Marseille and Antibes (source coding issue), treated as missing.
- **Men's vs women's salons:** no official field, so classification uses business names only (regex in analysis/gender.py). Personal names are never used or published.
- **Closure date:** SIRENE `dateDebut` of the last period when `etatAdministratifEtablissement == 'F'`.
- **Salon vs home:** NAF25 96.21G = salon, 96.21H = home/mobile. Craft-register codes 9602AA / 9602AB are also used.

## Model evolution
1. **99-city regression**, 5 variables: R² 0.66, in sample only, so flattering.
2. **Commune-level Poisson** on 34,770 places, plus a towns-of-5,000+ linear model on log density, scored out of sample by leaving out one département at a time:
   - all 29 variables: 49%
   - final 15 variables: 51% (LASSO confirmed the selection)
3. **Robustness checks:**
   - Poisson and negative binomial: about 50%
   - gradient boosting: 45%
   - adding neighbouring towns' density (spatial lag): 53%
   - in-sample ceiling with département dummies: about 58%
   - residual Moran's I = 0.094, significant
   - age-share VIF up to 17
4. **Bresnahan–Reiss** entry thresholds on 877 isolated markets.
5. **Ranking versions:** v1 (Étude Locale 1-year), v2 (SIRENE 5-year), v3 (combined, old model), v4 (full commune model), v5 (slim model, current).

## Findings that changed on review
- "Retiree-heavy" and "rents among the highest" claims were removed (unsupported).
- Age: positive on its own, but in the full model every age group is compared with adults aged 25–64.
- The high street (small shops, cafés) is the strongest predictor. It is correlation, not cause.
- The model's "room" (expected minus actual salons) does NOT predict later openings or survival (|r| ≤ 0.2). This is why the next step is a survival model (TASK_survival.md).

## Environment notes (the cloud workspace where this was built)
- Blocked there: static.data.gouv.fr, recherche-entreprises.
- Reachable: insee.fr (after allowlisting), Hugging Face, GitHub, PyPI and npm.
- Scripts still use absolute paths from that workspace. See the path map in README.md.

## Brand constraint (100horizon)
- Client-facing material never names specific AI providers.
- Fonts: DM Sans. Colours: #15161a background, #cdab4f gold, #f3ecdc cream, #e2cfa3 champagne.

## v2 Mathematical & Econometric Overhaul (Dec 8, 2026)
- **Three SIRENE survival leakage traps caught and fixed**:
  1. `activitePrincipaleNAF25Etablissement` (`96.21G`/`96.21H`) is populated for 99.98% of active establishments vs 5.98% of closed ones, causing +9.1 pp upward survivorship bias in legacy `place == 'home'` survival and 99.9% mortality in `unknown`. Fixed by using strictly time-of-registration Craft Register codes (`9602AA`/`9602AB`) + founding legal form (`categorieJuridiqueUniteLegale`).
  2. Stock `caractereEmployeurEtablissement` is end-of-life status (0.607 fake solo AUC). Excluded from predictors.
  3. BAN geocoding (`has_coords`) was refreshed unevenly in 2024–25 (89.9% active vs 58.8% closed companies; 0.594 fake solo AUC). Excluded from predictors; street models evaluated within geocoded sample + exact Prentice–Pyke prior offset + full 92,288 unfiltered robustness audit.
- **Competing risks + BODACC verification (`survival/`)**: decomposed 48,810 exits into clean closures (61.2%), relocations/moves (29.5%), and same-address handovers (9.3%); verified via date-aligned DILA BODACC API on 992 RCS company salons (46.4% verified business sales on handovers vs 12.8% on clean closures; 4.0% liquidations on moves vs 26.8% on clean closures).
- **Address-level point-in-time survival engine (`survival/build_cohort.py`, `build_features.py`, `train_models.py`, `score_address.py`)**: exact point-in-time 100 m–1 km competition and 200 m high-street footfall across all 43.3M SIRENE rows (30.4M pairs); full-rank separation-free commune-clustered Logit, Cox PH, Discrete-Time Competing-Risks MNLogit, and LightGBM validated strictly out-of-time (2012–2018 → 2019–2021).
- **Density model v2 (`pipeline/model_v2.py`)**: fixed nested age VIF (17.14 → 7.56 via `sh65_79`), exposed 62% held-out target leakage & +25% simultaneity bias in legacy `diag.py` OLS spatial lag, added exact ML SEM/SAR/SLX/SDEM, Conley 30/50 km HAC SEs, REML random intercepts, Dubrule exact Universal Kriging (WF5 R² 0.552), exact ML NB2 dispersion ($\hat{\alpha}=0.0104$ vs hardcoded 0.05), Duan smearing audit, splines, and urban/suburban/rural Chow tests.
- **Bresnahan–Reiss v2 (`pipeline/br_v2.py`)**: removed endogenous `lret`, estimated exact BR(1991) nonlinear profit MLE with free spatial decay weights ($\lambda_1=0.146, \lambda_2=0$), 450-rep i.i.d. + dep-clustered bootstrap CIs, dedicated men's barbershop thresholds (~7,477 residents / ~1,899 adult men), and non-isolated suburban thresholds (~1,200/salon, $\lambda_1=0$).
- **Evidence-based ranking v2 (`analysis/rank_v2.py`)**: consistent physical-shop NB2 basis, clean competing-risks survival, DerSimonian–Laird Empirical Bayes shrinkage, strict pre-2019 historical backtest, fixed Lyon arrondissement naming bug (`69381`–`69389` → `Lyon 1er`–`9e`), and 31 sub-city postal sectors for Toulouse + 7 other largest non-PLM cities.

