# Claims Register — Methodology, Definitions, Intervals & Source Vintages (`docs/review/CLAIMS.md`)

**Date:** 2026-12-14 (Round 3, Missions 1 & 2)  
**Scope:** Every sentence across `site/index.html` (Hair), `site_beauty/index.html` (Beauty), `site_driving/index.html` (Driving), and `social/posts/legendes.md` that states **how** a number was computed, what an interval measures, which survival definition is used, or which source vintage was used.

**Automated enforcement:** [`tests/test_claims.py`](../../tests/test_claims.py) (runs in CI via `.github/workflows/checks.yml`).  
**Source vintage registry:** [`data/raw/SOURCES.md`](../../data/raw/SOURCES.md).  
**Vintage-matched backtest audit:** [`docs/review/VINTAGE_BACKTESTS_M2.md`](VINTAGE_BACKTESTS_M2.md).

---

## Summary of Audit Verdicts (Before → After Mission 2)

| Study | Total Audited Claims | True (Unchanged) | Partly True → Fixed | False → Fixed | Open After Mission 2 |
|---|---:|---:|---:|---:|---:|
| **Hair (`site/index.html`)** | 23 | 15 | 5 | 3 | **0** *(Mission 2 upgraded 2019 backtest to strictly `<=2019` RP 2019, Logement 2017, Filosofi 2018)* |
| **Beauty (`site_beauty/index.html`)** | 15 | 11 | 4 | 0 | **0** *(Mission 2 upgraded all backtests, survival_micro & `#lab` to strictly `<=origin` vintages)* |
| **Driving (`site_driving/index.html`)** | 14 | 10 | 4 | 0 | **0** *(Mission 2 upgraded all backtests, survival & `#lab` to strictly `<=origin` vintages)* |
| **Social (`social/posts/legendes.md`)** | 6 | 6 | 0 | 0 | **0** |
| **Total** | **58** | **42** | **13** | **3** | **0** |

---

## 1. Hairdressers & Barbershops (`site/index.html`)

| ID | Section | Claim on Page (Before Mission 1) | Backing Script & Line | Verdict (Before) | Fix Applied (Through Script) |
|---|---|---|---|---|---|
| H-01 | `#top10` | "141 places: France's 96 largest cities outside Paris, Lyon and Marseille, plus the 45 arrondissements of those three" | `analysis/rank_arr_fix.py:22-23`, `tools/check_page_numbers.py:67-70` | **True** | — |
| H-02 | `#top10` | "Each prediction is made by a version of the model that never saw that city's département, so it can't cheat" | `pipeline/towns.py:16`, `pipeline/model_v2.py` | **True** | — |
| H-03 | `#top10` | "...and why the next step is a survival model." | `survival/train_models.py`, `site/index.html` `#survival` | **False (stale)** | Fixed via `analysis/export_bootstrap_hair.py`: "...and why Section 13 models survival directly." |
| H-04 | `#ranking` | "Rates from a town with only 30 salons are noisy, so each one is pulled toward the national or predicted value" | `analysis/rank_arr_fix.py:59-63` | **Partly true** | Fixed via `analysis/export_bootstrap_hair.py`: "...pulled toward the national or 141-market average" (shrunk toward `NS` and 141-market mean, not a regression prediction). |
| H-05 | `#ranking`, `#top10` | `"Weight range"` + `"Data range (80%)"` ("to test sampling uncertainty") | `analysis/rank_arr_fix.py:74-79`, `tools/rank_bootstrap.py:164-224` | **Partly true (overstates)** | Renamed & unified via `analysis/export_bootstrap_hair.py`: **`Weight range (80%)`** (*depends on weights*) and **`Model range (80%)`** (*depends on which départements trained the model — uncertainty in the estimated model, not each town's own counts*). |
| H-06 | `#flows` | "SIRENE, snapshot of 1 May 2026 ... 67,205 → 68,386" | `survival/build_cohort.py`, `analysis/edit_v2_plain.py:22-30` | **True** | — |
| H-07 | `#flows` | "Share of businesses opened in 2019–2021 still running three years later. A move to new premises or a change of owner is not counted as a closure." | `analysis/edit_v2_plain.py:31-37` | **True** | Explicit economic-survival definition stated right above chart. |
| H-08 | `#flows` | "No official field records a salon's clientele... so we read the business names... 6,591 have a men's name (5,032 of them shops)" | `survival/build_cohort.py:140-156` | **True** | — |
| H-09 | `#south` | "Across 96 mainland départements, 2023 median income and salon density are weakly negatively linked" | `data/derived/analysis/` (`site/data.json` → `deps`) | **True** | — |
| H-10 | `#model` | "We always score it on towns it has not seen (each département is hidden in turn...) → 51%" | `pipeline/towns.py:10,16` (5-fold GKF = `0.508` → `51%`), `pipeline/model_v2.py` (96-fold LODO = `0.504` → `50%`) | **Partly true** | Clarified via `analysis/export_bootstrap_hair.py`: "each département or group of départements is hidden in turn ... (51% in 5-fold département splits, 50% leaving one département out at a time)". |
| H-11 | `#model` | "All 34,770 communes and arrondissements; scored on the 2,198 towns of 5,000+" | `pipeline/model_v2.py` (`n_all=34770`, `n_towns=2198`) | **True** | — |
| H-12 | `#model` | "Linear regression (ordinary least squares) on the 2,198 towns of 5,000+ ... heteroskedasticity-robust standard errors" | `pipeline/towns.py:15` (`cov_type='HC1'`), `pipeline/diag.py` | **True** | — |
| H-13 | `#model` | "Sources: INSEE BPE 2025, census 2023 and 2022 (Iris), Filosofi 2023, URSSAF 2025, SIRENE May 2026, rents 2023" | `data/raw/SOURCES.md` §1–3 | **True** | All vintages match `SOURCES.md`. |
| H-14 | `#review` | "Moran's I = 0.094 ... A clean version, using neighbouring towns' people, jobs and high streets instead, reaches 54% (below)." | `pipeline/model_v2.py` (`bpe_lodo_krig = 0.5383` = Universal Kriging of training-dep residuals, never using hidden towns' salons) | **Partly true** | Clarified via `analysis/export_bootstrap_hair.py`: "A clean spatial check (Universal Kriging of training-département residuals only, never looking at hidden towns' salons) reaches 54% (below)." |
| H-15 | `#review` | "Bresnahan–Reiss on 877 isolated markets ... Neighbours 0–5 km away count for only about 15% ... first salon ~450, further ~850–920; suburbs ~1,100–1,300" | `pipeline/br_v2.py`, `tools/compare_br.py` (`lam1=0.146`, `s1=452`, `s2..6=846..919`) | **True** | Verified in Round 2 Mission 4 (`+49.94 LODO LL`). |
| H-16 | `#survival` | "92,288 hairdressing businesses opened in mainland France in 2012–2021 ... learned from 2012–2018 and tested on 2019–2021" | `survival/build_cohort.py`, `survival/train_models.py` | **True** | — |
| H-17 | `#survival` | "Of 48,810 closures ... 30% moves and 9% handovers ... 992 salon companies ... 4% vs 27% ... 3.6× ... €40,000 ... Everywhere in this section, a move or a handover is not counted as a failure." | `survival/build_cohort.py`, `survival/validate_bodacc.py`, `data/derived/survival/bodacc_validation.json` | **True** | Explicit economic-survival definition stated for entire section. |
| H-18 | `#survival` | "We rebuilt each ranking with only what was known on 1 January 2019 — 2019 salon and high-street counts, 2019 census demographics, 2017 housing shares and 2018 Filosofi income — including a 'room' model refitted strictly on 2019 data ... 94% against 88%" | `analysis/backtest_hair_pre2019.py` (`room_pit2019_vintage`) → `analysis/rank_v2.py` (`94.00%` vs `88.17%`, `+5.83 pp`, `p = 0.0056`) | **True (upgraded in M2)** | Zero 2023–26 covariates; enforced in `tests/test_claims.py`. |
| H-19 | `#survival` | "In Toulouse, split by postcode ... Survival is smoothed towards the city average where there are few salons." | `analysis/rank_v2.py` (`subcity_sectors_31`) | **True** | — |
| H-20 | `#limits` | "Origin and nationality... INSEE publishes it for 2023, but only as file downloads we could not reach here." | `pipeline/addinsee.py`, `pipeline/towns.py:7` (`sh_imm` from `iris_struct_pop_2022.csv` IS in the 15-var model!) | **False** | Fixed via `analysis/export_bootstrap_hair.py`: "We include the 2022 IRIS immigrant share in the commune model, but finer country-of-origin or street-level breakdowns are not available in the public commune files." |
| H-21 | `#sources` | "Population growth: legal populations 2016 and 2022 from successive commune references." | `data/derived/analysis/growth_fixed.json`, `HISTORY.md:12` (`2019→2022` on current boundaries) | **Partly true (stale)** | Fixed via `analysis/export_bootstrap_hair.py`: "legal populations 2019 and 2022 on current commune boundaries." |
| H-22 | `#sources` | "closure rates shrunk toward a model prediction with weight salons/(salons+60) ... Density model R² 0.66 across 95 cities" | `analysis/rank_arr_fix.py:59-63` (`K=30` national surv, `K=150` 141-market mean; 15-var model `50%/51%` towns, `83%` 141 markets) | **False** | Fixed via `analysis/export_bootstrap_hair.py` to match exact `rank_arr_fix.py` formulas and 15-variable density model. |
| H-23 | `#sources` | "Paris, Lyon and Marseille ... arrondissements were removed to avoid counting 5,510 salons twice." | `data/raw/beauty/BPE_README.md:52,57`, `HISTORY.md:10` (`100,559 - 95,049 = 5,510`) | **True** | — |

---

## 2. Beauty Salons (`site_beauty/index.html` ← `site_beauty/template.html` + `beauty/export_page.py`)

| ID | Section | Claim on Page | Backing Script & Line | Verdict (Before) | Fix Applied (M1 & M2 Through Script) |
|---|---|---|---|---|---|
| B-01 | Header | "141 markets, the largest cities plus every arrondissement of Paris, Lyon and Marseille ... Stable (top 40 under all 5 variants), Spending power (≥€20,000, Filosofi 2023), Catalyst (2026–2028)" | `beauty/final_rank.py:1-18`, `beauty/shortlist.py` | **True** | — |
| B-02 | `#lab` | "Everything here is refitted live in your browser on 2,198 towns of 5,000+ and arrondissements. Out of sample means each département is predicted by a model fitted without it" | `site_beauty/lab.js`, `beauty/export_lab.py` | **True** | — |
| B-03 | `#lab` | "The forecast uses only data dated on or before the start of the period (2016/2019 census, 2012/2017 housing, and point-in-time SIRENE business, high-street and equipment counts)." | `beauty/export_lab.py`, `site_beauty/lab.js:59-62` (`v2016_*` / `v2019_*`) | **Partly true → True (M2)** | Mission 2 wired strictly vintage-matched `v2016_*` & `v2019_*` columns into `site_beauty/lab.json` & `lab.js`; enforced in `tests/test_claims.py`. |
| B-04 | `#test` | "Places were split into fifths by what the model predicted using only data dated on or before the start of each period (2016/2019 census, 2012/2017 housing, and point-in-time SIRENE business, high-street and equipment counts)." | `beauty/backtest.py`, `beauty/robust.py`, `beauty/rank_cities.py` (`vintage_frame`) | **Partly true → True (M2)** | Mission 2 replaced all 2023–25 controls in backtests with strictly `<=origin` vintages; zero post-cut-off covariates remain. |
| B-05 | `#test` | "Each département was predicted by a model that had not seen it ... 20% to 30%" | `beauty/backtest.py` (96-fold LODO vintage-matched: `0.203 → 0.300`) | **True (updated in M2)** | Updated `"21% to 31%"` → `"20% to 30%"` in `site_beauty/template.html` → `beauty/export_page.py`. |
| B-06 | `#test` | "The same forecast, five ways: three regressions, boosted trees, and a version trained on 2016–2019." | `beauty/rank_cities.py:17-23` (3 OLS on 2019+, 1 HGB on 2019+, 1 OLS on 2016–19) | **True** | — |
| B-07 | `#survival` | "3-year economic survival (excluding moves and same-address handovers). Trained on 18,854 openings from 2016–2018 and tested on 29,729 from 2019–2021." | `beauty/survival_micro.py` (`vintage_train='<=2016'`, `vintage_test='<=2019'`), `survival_micro.json` | **True (upgraded in M2)** | Mission 2 upgraded town features to `v2016` (train) / `v2019` (test); AUC `0.600 → 0.600` (zero location lift). |
| B-08 | `#survival` | "Town-level 3-year economic survival by model room ... 3-year economic survival (moves and same-address handovers excluded) of openings 2016–2021" | `beauty/backtest.py`, `beauty/survival_micro.py` | **Partly true (M1) → True** | Explicit economic-survival definition on both captions. |
| B-09 | `#ranking` | **`Model variants`** + **`Model range (80%)`** | `beauty/final_rank.py`, `tools/rank_bootstrap.py`, `beauty/export_page.py` | **Partly true (M1) → True** | Unified plain-English interval labels across all 3 sites. |
| B-10 | `#market` | "SIRENE stock, 1 May 2026. Closures are registered late, and the 31 December peaks are mostly automatic deregistrations" | `analysis/beauty_extract.py`, `data/raw/SOURCES.md` | **True** | — |
| B-11 | `#market` | "Economic survival: moves (29% of beauty closures) and same-address handovers (17% of company closures; 56.5% backed by official court-published business sales) ... Raw address-ID survival without separating moves is 60% at 3 years." | `tools/competing_risks.py` (`28.9%`, `16.9%`, raw 3y `59.5%` → `60%`), `tools/validate_bodacc_all.py` (`56.5%`) | **True** | — |
| B-12 | `#market` | "Active businesses and raw 3-year survival. 53% have no sign. Largest chains: Body Minute (277)..." | `analysis/beauty_extract.py` (`beauty_segments.json`) | **True** | Explicitly labelled "raw 3-year survival". |
| B-13 | `#drivers` | "Change from a typical low to a typical high town (25th to 75th percentile)... towns of 5,000+... Age shares are relative to adults aged 25–64." | `beauty/model_v1.py`, `beauty/export_page.py:21-28` | **True** | — |
| B-14 | `#sources` | "SIRENE 1 May 2026 ... BPE 2025 ... census 2023 ... Filosofi 2023 ... URSSAF 2025 ... Rents 2023 ... Historical backtests use INSEE census 2016/2019, housing 2012/2017, Filosofi 2016/2018 and point-in-time SIRENE equipment counts" | `data/raw/SOURCES.md` §1–5, `tools/check_page_numbers.py` | **True** | All current & historical vintages match `SOURCES.md`. |
| B-15 | `#limits` | "Backtests use strictly pre-cut-off historical vintages (2016/2019 census, 2012/2017 housing, and point-in-time SIRENE equipment counts...); live 2026 rankings are trained on consistent 2023–2025 BPE and census scales." | `beauty/backtest.py`, `beauty/rank_cities.py` | **True (updated in M2)** | Transparently distinguishes strictly vintage-matched backtests from BPE-consistent live 2026 rankings. |

---

## 3. Driving Schools (`site_driving/index.html` ← `site_driving/template.html` + `driving/export_page.py`)

| ID | Section | Claim on Page | Backing Script & Line | Verdict (Before) | Fix Applied (M1 & M2 Through Script) |
|---|---|---|---|---|---|
| D-01 | Header | "132 markets ... Stable (top 40 under all 5 variants), Demand (median approved school candidates > median), Beatable (first-attempt pass rate < median)" | `driving/rank.py`, `driving/shortlist.py` | **True** | — |
| D-02 | Header | **`Shortlist range (80%)`** | `tools/rank_bootstrap.py`, `driving/export_page.py` | **Partly true (M1) → True** | Unified plain-English interval explanation. |
| D-03 | `#lab` | "The forecast uses only data dated on or before the start of the period (2016/2019 census, 2012/2017 housing, 2016/2018/2019 Filosofi income, and point-in-time SIRENE business, high-street and equipment counts)." | `driving/export_lab.py`, `site_driving/lab.js:67-71` (`v2016_*` / `v2019_*` / `v2022_*`) | **Partly true → True (M2)** | Mission 2 wired strictly vintage-matched columns into `site_driving/lab.json` & `lab.js`; enforced in `tests/test_claims.py`. |
| D-04 | `#models` | "Model tournament: 9 model types, 5 variable sets, 5 ways to count schools ... predicts for départements it never saw" | `driving/models.py` (96-fold LODO across 2,198 towns) | **True** | — |
| D-05 | `#models` | "Accuracy rises with town size ... Blend of linear regression and gradient boosting, variable set F3, out of sample." | `driving/export_page.py:65-77` (96-fold LODO blend) | **True** | — |
| D-06 | `#test` | "Markets with at least 10 establishments, split into fifths by what the model predicted using only data dated on or before the start of each period..." | `driving/export_page.py:21-38`, `driving/backtest.py` (`vintage_frame`) | **Partly true → True (M2)** | Mission 2 replaced all 2023–25 controls in backtests with strictly `<=origin` vintages; zero post-cut-off covariates remain. |
| D-07 | `#test` | "Each département was predicted by a model that had not seen it ... markets with fewer than 10 establishments are not ranked" | `driving/export_page.py:26-37`, `driving/rank.py:22` | **True** | — |
| D-08 | `#survival` | "3-year economic survival (excluding moves and same-address handovers): trained on openings from 2013–2018, tested on 13,393 from 2019–2022 ... Only geocoded openings are used for this model" | `driving/survival.py` (v2016 train / v2019 test) | **True (upgraded in M2)** | Mission 2 replaced 2023–25 town covariates with historical INSEE/SIRENE vintages. |
| D-09 | `#survival` | "All mainland openings (moves and same-address handovers not counted as failures: 24% moves, 8% handovers, 55.5% court-published business sales). Raw address-ID survival is 85% for companies and 65% for sole traders." | `driving/survival.py`, `tools/competing_risks.py` (`24.3%`, `7.6%`, `84.7%`/`64.9%`), `tools/validate_bodacc_all.py` (`55.5%`) | **True** | — |
| D-10 | `#survival` | "3-year economic survival (moves and same-address handovers excluded) by driving-school establishments open within 1 km at the opening date" | `driving/survival.py` | **True** | Consistent explicit survival definition. |
| D-11 | `#ranking` | **`Model variants`** + **`Model range (80%)`** | `driving/rank.py`, `tools/rank_bootstrap.py`, `driving/export_page.py` | **Partly true (M1) → True** | Unified plain-English interval labels across all 3 sites. |
| D-12 | `#drivers` | "Ridge growth model, 2019 → May 2026: change in 4-year growth from a typical low to a typical high town ... Significant factors only (|t| ≥ 2)." | `driving/export_page.py:55-63` (`sm.OLS` standardized HC1 `|t| >= 2`) | **True** | — |
| D-13 | `#sources` | "SIRENE 1 May 2026 ... Sécurité routière 8 Dec 2026 ... BPE 2025 ... census 2023 ... Filosofi 2023 ... Historical backtests use INSEE census 2016/2019, housing 2012/2017, Filosofi 2016/2018/2019 and point-in-time SIRENE equipment counts ... Saint-Denis includes Pierrefitte-sur-Seine" | `data/raw/SOURCES.md` §1–5, `driving/panel.py` | **True** | All current & historical vintages match `SOURCES.md`. |
| D-14 | `#limits` | "Backtests use strictly pre-cut-off historical vintages (2016/2019 census, 2012/2017 housing, 2016/2018/2019 Filosofi income, and point-in-time SIRENE equipment counts...); live 2026 rankings use consistent 2023–2025 BPE and census scales." | `driving/backtest.py`, `driving/rank.py` | **True (updated in M2)** | Transparently distinguishes strictly vintage-matched backtests from BPE-consistent live 2026 rankings. |

---

## 4. Social Posts (`social/posts/legendes.md`)

| ID | Post | Claim | Backing Script / Source | Verdict |
|---|---|---|---|---|
| S-01 | Carrousel | "95 049 salons de coiffure ... 1 salon pour 719 habitants en moyenne ... Var, Alpes-Maritimes et Vaucluse dépassent 19 salons pour 10 000" | `site/data.json` (`tot.s = 95049`, `tot.rps = 719`, `deps`), `tools/check_page_numbers.py` | **True** |
| S-02 | Carrousel | "Dans les 100 plus grandes villes : 1 965 ouvertures, 1 449 fermetures en 12 mois" | `site/data.json` (`villes` sum `o = 1965`, `f = 1449`, Étude Locale 1 Nov 2026) | **True** |
| S-03 | Carrousel | "45 000 € en prix médian ... À Paris, 1 coiffeur sur 3 n'a aucun lien sur sa fiche Google Maps" | `site/data.json` (`fonds`), Linkuma Oct 2026 (`32.9%`) | **True** |
| S-04 | Carrousel | "Sources : INSEE (BPE 2025, populations légales), Étude Locale (SIRENE, BODACC), baromètre Linkuma, via data.gouv.fr." | `data/raw/SOURCES.md` §4 | **True** |
| S-05 | Où ouvrir | "À Grigny, on compte 1 salon pour 2 684 habitants, contre 719 en moyenne en France." | `site/data.json` (`com['91286']`), `tools/check_page_numbers.py` | **True** |
| S-06 | Racheter ou créer | "45 000 € en prix médian ... 30 000 € (Sarthe, Oise) à 62 000 € (Val-de-Marne) ... au moins 40 ventes, nov 2021 – nov 2026" | `site/data.json` (`fonds`), `tools/check_page_numbers.py` | **True** |
