# Baseline & Before/After Headline Numbers Ledger

Verified on **2026-12-09** against branch `review/round2` created from `origin/claude/dreamy-hamilton-a7fm50` (`e4db7c7`, ancestor `9583090` confirmed).

Every baseline number below was re-run and checked against its committed derived file and its client-facing site (`site/`, `site_beauty/`, `site_driving/`). The **Round 2 (After)** column starts identical to **Baseline** and will be updated whenever Missions 1–3 change a number.

---

## 1. Hairdressers & Barbershops (NAF 96.02A — `site/`)

| Metric | Baseline (Verified 2026-12-09) | Round 2 (After) | Script | Input Files | Client Visibility (Section & Key) | Repro Status |
|---|---:|---:|---|---|---|---|
| Density model OOS R² (LODO 96-fold, BPE 2025, 2,198 towns 5k+) | **0.504** | *pending* | `pipeline/model_v2.py` | `data/derived/model/model_data.pkl` | `site/index.html` `#review` (`site/data.json` → `v2.spatial_v2.bpe_lodo_ols`) | Exact match (`0.5041`) |
| Density model + Universal Kriging OOS R² (LODO 96-fold) | **0.538** | *pending* | `pipeline/model_v2.py` | `data/derived/model/model_data.pkl` | `site/index.html` `#review` (`site/data.json` → `v2.spatial_v2.bpe_lodo_krig`) | Exact match (`0.5383`; WF5 `0.552`) |
| Ranking backtest (pre-2019 current method, Top 25 vs Bottom 25 3y econ survival) | **+6.0 pts** (`93.8%` vs `87.8%`; ρ = **0.23**, p = 0.012) | *pending* | `analysis/rank_v2.py` | `data/derived/model/towns_v2.parquet`, `model_data.pkl`, `data/derived/survival/universe_9602A.parquet`, `cohort.parquet`, `cities_99.csv`, `growth_fixed.json` | `site/index.html` `#survival` (`#svBt`; `site/data.json` → `v2.backtest.legacy_v1_pre2019`) | Exact match (`+6.04 pp`, `ρ = 0.226`) |
| Salon survival AUC — location only (`9602AA`, 2019–21 test, n = 9,658) | **0.594** (linear) / **0.599** (LGBM) | *pending* | `survival/train_models.py` | `data/derived/survival/cohort.parquet` | `site/index.html` `#survival` (`#svAbl`; `site/data.json` → `v2.survival_ablation[3].rm_auc`) | Exact match (`0.5939` / `0.5989`) |
| Salon survival AUC — business only (`9602AA`, 2019–21 test) | **0.666** | *pending* | `survival/train_models.py` | `data/derived/survival/cohort.parquet` | `site/index.html` `#survival` (`#svAbl`; `site/data.json` → `v2.survival_ablation[4].rm_auc`) | Exact match (`0.6662`) |
| Salon survival AUC — full (`9602AA`, 2019–21 test) | **0.681** (linear) / **0.695** (LGBM) | *pending* | `survival/train_models.py` | `data/derived/survival/cohort.parquet` | `site/index.html` `#survival` (`#svAbl`; `site/data.json` → `v2.survival_ablation[5..6].rm_auc`) | Exact match (`0.6813` / `0.6949`) |
| National shop salon stock (May 2021 → May 2026, consistent definition) | **67,205 → 68,386** (`24,507` opened, `23,326` closed) | *pending* | `analysis/edit_v2_plain.py` | `data/derived/survival/universe_9602A.parquet` | `site/index.html` `#flows` (`#f5`; `site/data.json` → `sirene.shops2021`, `sirene.shops_consistent`, `shops_open5`, `shops_close5`) | Exact match |
| 3-year economic survival by type (2019–21 openings, moves & handovers excluded) | Companies **92.7%**, Salon shops **92.0%**, Men's **91.3%**, All **86.5%**, Sole traders **82.4%**, Home **80.5%** | *pending* | `analysis/edit_v2_plain.py` | `data/derived/survival/cohort.parquet` | `site/index.html` `#flows` (`svv`; `site/data.json` → `sirene.surv`) | Exact match |
| Top 10 ranked places (141 markets, consistent shop definition) | Paris 15e, Rennes, Clamart, Villejuif, Paris 12e, Cergy, Villeneuve-d'Ascq, Strasbourg, Versailles, Paris 13e | *pending* | `analysis/rank_arr_fix.py` → `analysis/edit_v2_plain.py` | `data/derived/analysis/rank_arr_naf25.json`, `universe_9602A.parquet`, `cohort.parquet` | `site/index.html` `#top10`, `#ranking` (`site/data.json` → `rank`, `cities`) | Exact match |

---

## 2. Beauty Salons (NAF 96.02B — `site_beauty/`)

| Metric | Baseline (Verified 2026-12-09) | Round 2 (After) | Script | Input Files | Client Visibility (Section & Key) | Repro Status |
|---|---:|---:|---|---|---|---|
| Density model OOS R² (LODO 96-fold, SIRENE May 2026, 2,198 towns 5k+) | **0.426** (2019 stock: `0.347`) | *pending* | `beauty/backtest.py` | `data/derived/model/model_data.pkl`, `data/derived/beauty/panel.parquet`, `data/raw/beauty/bpe2025_selected_commune.csv`, `data/raw/insee_beauty/beauty_new_features.csv` | `site_beauty/index.html` `#lab` (`site_beauty/lab.json`) & `#drivers` (`site_beauty/data.json` → `r2`: 5-fold GKF SIRENE `+7 new` = `0.385`, `+hair` = `0.429`; BPE `0.364`/`0.403`) | Exact match (`0.426`) |
| Growth 2019→23 forecast OOS R² (LODO 96-fold, all town covariates) | **0.313** (naive low density: `0.212`, +mom: `0.234`, +gap: `0.261`) | *pending* | `beauty/backtest.py` | same as above | `site_beauty/index.html` `#test` (`site_beauty/data.json` → `base[3].v`) | Exact match (`0.313`) |
| Business-level 3-year survival AUC (geocoded, train 2016–18 → test 2019–21, n = 29,729) | **0.571** (type only & full logit) / **0.521** (micro-location only) | **0.600** (type only) / **0.601** (+town & full logit; GB **0.597**) / **0.544** (micro only) *(M1 PIT stocks + M2 economic survival; strict comparison: `0.569 / 0.584 / 0.584`)* | `beauty/survival_micro.py` | `data/raw/sirene/etablissements/naf_96.parquet`, `unites_legales/*.parquet`, `beauty/panel.parquet` | `site_beauty/index.html` `#survival` (`site_beauty/data.json` → `micro.auc`, `micro.auc_gb`) | M1 fixed `ld_b2019` look-ahead; M2 removed moves/handovers (sharpens format signal, town lift collapses `+0.013 → +0.001`) |
| Headline 3y / 5y survival by type (`site_beauty/data.json` → `surv`) | Beauty strict: All `58.5%`/`43.1%`, Shop `70.3%`/`56.5%`, Home `58.0%`/`40.5%`, Company `76.7%`/`63.8%`, Sole `54.9%`/`39.0%`, Employer `79.5%`/`67.3%`; Hair cmp: Shop `85.2%`/`74.7%`, Home `72.8%`/`61.2%` | **Economic survival (moves & handovers excluded, BODACC verified; Employer removed):** Beauty All **`73.0%`/`62.6%`**, Shop **`83.5%`/`75.6%`**, Home **`73.8%`/`62.5%`**, Company **`87.6%`/`79.7%`**, Sole **`70.1%`/`59.1%`**; Hair cmp: All **`84.0%`/`76.5%`**, Shop **`92.9%`/`87.5%`**, Home **`78.5%`/`68.9%`** | `tools/competing_risks.py` → `beauty/export_page.py` | `data/derived/beauty/competing_risks.json`, `data/derived/survival/cohort.parquet` | `site_beauty/index.html` `#market` (`site_beauty/data.json` → `surv`) | M1 removed employer & NAF25 leaks; M2 applied competing-risks split (`33.0%` of beauty closures are moves/handovers) |

---

## 3. Driving Schools (NAF 85.53Z — `site_driving/`)

| Metric | Baseline (Verified 2026-12-09) | Round 2 (After) | Script | Input Files | Client Visibility (Section & Key) | Repro Status |
|---|---:|---:|---|---|---|---|
| Register density model OOS R² (LODO 96-fold, F3 Blend OLS+GB, 2,198 towns 5k+) | **0.345** (OLS `0.314`, GB `0.325`) | **0.345** *(unchanged)* | `driving/models.py` | `data/derived/model/model_data.pkl`, `data/derived/driving/panel.parquet`, `register_communes.parquet` | `site_driving/index.html` `#models` (`site_driving/data.json` → `tour`) | Exact match (`0.345`) |
| Growth 2019→May 2026 rank correlation (Ridge LODO, markets with 10+ schools, n = 127) | **0.67** (R² all towns `0.189`; all 141 markets `ρ = 0.594`; quintiles `+2.8%` to `+67.1%`) | **0.67** *(unchanged)* | `driving/export_page.py` & `driving/backtest.py` | same as above | `site_driving/index.html` `#test` (`site_driving/data.json` → `val[1]`) | Exact match (`0.67`) |
| Business-level 3-year survival AUC (geocoded, train 2013–18 → test 2019–22, n = 13,393) | **0.634** (type only & +town) / **0.635** (+1 km competitors) / **0.636** (+candidates/school) | **0.655** (type only) / **0.666** (+town; GB **0.645**) / **0.665** (+1 km; GB **0.646**); **2026 register `cps` removed** *(M1 PIT `a_pit` + M2 economic survival; strict: `0.632 / 0.641 / 0.640`)* | `driving/survival.py` | `data/derived/driving/sirene_units.parquet`, `panel.parquet` | `site_driving/index.html` `#survival` (`site_driving/data.json` → `surv.auc`) | M1 fixed `a_2019` & `cps` look-ahead; M2 removed moves/handovers (`31.9%` of closures) |
| 3-year survival: companies vs sole traders (openings 2013–22) | Companies **87.8% (88%)** (n = 7,487) vs Sole traders **65.5% (66%)** (n = 6,088) *(geocoded strict)* | Companies **`91.7%` (92%)** (n = 9,968) vs Sole traders **`75.6%` (76%)** (n = 8,663) *(all unfiltered mainland openings, economic survival; unfiltered strict: `84.7%` vs `64.9%`)* | `driving/panel.py` → `driving/survival.py` | `data/derived/driving/sirene_units.parquet` | `site_driving/index.html` `#survival` & KPI (`site_driving/data.json` → `facts.surv_c`, `facts.surv_s`, `surv.form`) | M2 fixed BAN geocoding bias on headline KPI + separated moves/handovers (BODACC verified) |

---

## Mission 0 Gate Verdict

**PASSED (2026-12-09).** Every headline number across Hair, Beauty, and Driving reproduced cleanly to the reported decimal place. The only minor variance observed was ±0.002 on Beauty's `HistGradientBoostingClassifier` AUC (`beauty/survival_micro.py:54`) due to an unset `random_state` seed; all headline logit AUCs matched identically.
