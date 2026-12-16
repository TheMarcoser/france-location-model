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

## Driving schools (NAF 85.53Z), Dec 2026
- New pipeline in `driving/` (see `data/raw/driving/README.md` for the run order). Site in `site_driving/` (static: index.html + lab.json; deployed on Vercel at driving-schools-france.vercel.app).
- Targets: SIRENE all / companies / sole traders, BPE 2025 A304, official register of approved schools (with first-attempt candidates and pass rates).
- Model tournament (`model_tournament.csv`): 9 models × 5 variable sets × 5 targets, leave-one-département-out. Density is weakly predictable in small towns (integer counts), ~50% in towns of 50k+ and at city level. Blend OLS+GB / random forest win for density; ridge wins for growth.
- Ranking uses the growth forecast of all establishments; markets with <10 establishments are not ranked (backtest rho rises from 0.58 to 0.62–0.67 without them).
- Candidates per school uses the median school (one very large school inflated the Paris 13e mean).
- Pierrefitte-sur-Seine merged into Saint-Denis on 1 Jan 2025: mapped 93059 -> 93066. The beauty panel does not remap it (14 driving / few beauty businesses; minor).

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


## Review of the v2 overhaul (Dec 8, 2026, merged into claude/dreamy-hamilton-a7fm50)
- v2 was pushed to `main` from a base without the beauty and driving studies. It is merged here; `main` still lacks beauty/driving.
- Re-run and reproduced exactly: rank_v2 backtest, model_v2 (bpe LODO 0.504 -> Kriging 0.538, WF5 0.552), survival train_models (salons: location 0.594/0.599, firm 0.666, full 0.681/0.695).
- Verified: the NAF25 field is filled for 100% of open 96.02A establishments vs 5.1% of closed ones.
- Look-ahead in the "strict pre-2019" backtest: the score uses `g` (growth 2019-22) and NB2 headroom fitted on May 2026 counts. Removing both leaves the survival result unchanged (+5.1 pp, rho 0.22).
- The v2 ranking is not better than v1 on survival (+5.3 vs +5.75 pp). It has no growth signal (rho 0.02 vs 0.31 for pre-2019 net growth alone). Past survival alone (+5.45 pp) carries all of v2's survival edge.
- The hair site now shows the v1 top 10 (e.g. Noisy-le-Grand #7) next to v2 text saying Noisy drops to #110. Decide on one ranking before the hair site is redeployed.
- The has-coordinates leak also affected our other studies. Driving survival: competitors' apparent gain (0.614 -> 0.635) was the flag; honest gain +0.001. Beauty: location-only AUC 0.557 -> 0.521. Both now evaluate on geocoded units only.
- v2 needs lightgbm and lifelines, which are missing from requirements.txt. lifelines needs autograd-gamma, which fails to build from source on Python 3.13; copy its pure-Python package onto PYTHONPATH.
- Follow-up (same day): the hair site's ranking had the same NAF25 leak. Corrected with `analysis/rank_arr_fix.py`; the page was rebuilt with `analysis/edit_v2_plain.py`. That script applies the new ranking, the national shop flows and survival on a consistent definition, plain-language v2 sections, and rewritten top-10 profiles: 5 new places researched with sources. The rank_v2 backtest no longer uses 2019-22 growth. The "Salons with staff" survival bar (end-of-life employer flag) was replaced by companies vs sole traders. Pipeline order for the hair site: rank_arr_fix -> rank_v2 -> update_site_v2 -> edit_v2_plain. Note that edit_v2_plain patches index.html, so run it once, on the pre-patch page.

## 2026-12-09: Round 2 review (Antigravity, missions 0–5) audited and merged

- Re-ran here: 25/25 tests, 1,330/1,330 page checks, three sites render without JS errors, no personal names in the new data files, no AI names on client pages.
- Beauty/driving economic survival checked by hand: counting a moved business's new address as a fresh opening changes 3-year economic survival by under 1 point (beauty 73.0 → 73.3 first-time only; driving 84.5 → 85.4), so the headline numbers stand.
- Follow-through gap fixed: the hair page's 2019 ranking backtest still used "room" from the model fitted on 2026 counts, although the review had built a 2019-only version. `analysis/backtest_hair_pre2019.py` now writes `data/derived/analysis/room_pit2019.parquet` and `analysis/rank_v2.py` reads it (run backtest_hair_pre2019 first). Our ranking: 94.2% vs 88.0% (+6.2 pts); alternative weighted to survival +5.7; room alone +2.5, not significant. With the stricter spec without any 2023 census variable the two rankings swap places (+5.5 vs +5.8): treat them as equal.

## 2026-12-15: Round 3 review (Antigravity, missions 0–6) audited and merged

- Re-ran here:
  - 39/39 tests and 1,330/1,330 page checks pass
  - the three sites render without JS errors
  - no AI names on client pages and no personal names in the new data files
- The historical census and income extracts match INSEE's official figures (Paris 2016 2,190,327; Toulouse 2016 475,438 and 2019 493,465).
- `python3 -m locmodel build` reproduces the beauty and hair pages byte for byte, but only with pandas 2 (pandas 3 crashes the beauty build: now pinned `<3`). The driving backtest bars move by up to 3 points under scikit-learn 1.9.1 with the same seeds. Headline numbers are unchanged, but exact versions should be pinned. The `lab.json` row order is unstable on ties; the content is identical.
- Wording fixed:
  - The backtests use census and income figures for the start year, which INSEE published two to three years later. "Known on 1 January 2019" and "strictly pre-cut-off" were therefore not literally true. All three sites now say "data describing the start of the period or earlier" and note the publication lag.
  - Removed "Universal Kriging" from the hair page body.
- Not checked here (this session cannot reach those sites): the new Line 16 calendar behind the beauty tier changes (Aulnay-sous-Bois Recommended → Conditional, Le Blanc-Mesnil Downgraded → Conditional) and the T10 date. Check them at grandparisexpress.fr/gpe-avance before quoting.
- Open for the next round:
  - pin exact library versions
  - give the hair site a template (today `site/index.html` is itself the source, patched in place by `locmodel/studies/hair.py`)
  - stable sort for the `lab.json` rows
