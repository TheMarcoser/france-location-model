# Pre-Registered Model Tests (Round 3 — Mission 5)

**Date pre-registered:** 2026-12-14 (written BEFORE downloading IRIS centroids or executing any experiment code)  
**Date executed:** 2026-12-14 via `python3 -u tools/run_model_tests_m5.py` → [`data/derived/model_tests_m5.json`](../../data/derived/model_tests_m5.json)  
**Branch:** `review/round3`  
**Evaluation standard (Rule 8):** A challenger replaces an incumbent **only** when evaluated on the exact same units, folds, time window, and vintage cut-off, AND its paired département-clustered bootstrap (`B = 500`, seed `42`) 95% confidence interval on `ΔMetric (challenger − incumbent)` strictly excludes zero in the favourable direction (and does not degrade secondary client-facing ranking correlation or LODO generalization). Every result — including losers — is recorded below.

---

## Executive Summary of Decisions

| ID | Candidate | Primary Result (`Challenger vs Incumbent`) | Paired Dep-Bootstrap 95% CI | Decision (Rule 8) |
|---|---|---|---|---|
| **M5.1a** | IRIS gravity (`τ = 2, 5 km`) on 45 PLM arrondissements | Hair PLM `R²` `0.811 → 0.814` (full `ΔR² = −0.0007`); Beauty PLM `0.503 → 0.517` (full `ΔR² = +0.0030`); Driving PLM `−0.451 → −0.476` (**worse**) | Hair full `[−0.0041, +0.0023]`; Beauty full `[−0.0025, +0.0087]`; Driving full `[−0.0025, +0.0111]` | **REJECTED** (noise; worsens Driving PLM) |
| **M5.1b** | IRIS gravity (`τ = 5, 10 km` total + youth 11–24) for Driving | Reg density blend `ΔR² = +0.0024`; Growth `2019→26` `ΔR² = +0.0118` (`10+` `Δρ = +0.0224`), `2022→26` `ΔR² = +0.0086`, `2019→23` `+0.0012`, `2016→19` `−0.0019` | Reg blend `[−0.0055, +0.0094]`; `2019→26` `R²` `[+0.0001, +0.0233]` (`ρ` `[−0.0040, +0.0547]`); other 3 periods all include 0 | **REJECTED** (fails density, fails 3/4 growth windows, fails `ρ` CI in all 4 windows) |
| **M5.2** | Département random effects (REML MixedLM `(1 \| dep)`) | Strong within-dep 5-fold lift on Beauty density (`+0.1051`, `ICC = 0.296`), Beauty growth (`+0.0471`, `ICC = 0.127`), Driving growth (`+0.0291`, `ICC = 0.067`) — **BUT degrades LODO on all 4 targets** (`−0.0555*` on Beauty density, `−0.0236` on Beauty growth) | LODO: Beauty density `[−0.0977, −0.0106]` (**sig. worse**), Beauty growth `[−0.0581, +0.0018]`, Driving growth `[−0.0317, +0.0110]`, Driving reg `[−0.0064, +0.0030]` | **REJECTED** (fails pre-registered non-degradation on LODO; absorbing dep intercepts also masks regional undersupply) |
| **M5.3** | Count GLMs (`Poisson` & `NB2`, `offset = log(pop/1000)`) on towns `< 20,000` (`n = 1,704`) | Driving `reg`: tiny count MAE gain (`0.826 → 0.812`, `ΔMAE = −0.0142*`) **at the cost of `−0.0371*` log-density `R²`** (`0.255 → 0.218`). Driving `a_2026`: `ΔMAE = −0.0207*` vs `ΔR² = −0.0500*`. Beauty `b_2026`: neither improves (`ΔR² = −0.0127`, `ΔMAE = −0.0062`). | Driving `reg`: `ΔR² [−0.0584, −0.0143]`, `ΔMAE [−0.0251, −0.0053]`; Beauty: `ΔR² [−0.0382, +0.0081]`, `ΔMAE [−0.0320, +0.0234]` | **REJECTED** (fails joint `ΔR² > 0 & ΔMAE < 0` criterion; scale trade-off only) |
| **M5.4** | Pooled multi-window growth (`2016→19` + `2019→22` + period FE) | Driving strict OOT `2022→26`: `ΔR² = +0.0004`, `10+` **`Δρ = −0.0200`** (`0.516 → 0.496`); Beauty OOT `2022→25`: `ΔR² = +0.0063`; Beauty LODO `2019→23`: `ΔR² = −0.0028`, 99-city **`Δρ = −0.0399`** (`0.568 → 0.528`) | Driving OOT `R² [−0.0086, +0.0094]`, `ρ [−0.0607, +0.0284]`; Beauty OOT `[−0.0067, +0.0253]`; Beauty LODO `R² [−0.0145, +0.0113]`, `ρ [−0.1083, +0.0049]` | **REJECTED** (pre-2019 vs post-2019 regime shift hurts ranked-market `ρ`) |

**Outcome:** **0 of 4 challengers passed Rule 8.** All incumbents in `locmodel/` and all three client sites remain unchanged.

---

## Pre-Registration Table (Locked Before Execution)

| ID | Candidate | Hypothesis | Incumbent | Challenger | Units & Folds | Window & Cut-off | Primary Metric(s) | Keep Criterion (Rule 8) |
|---|---|---|---|---|---|---|---|---|
| **M5.1a** | **IRIS gravity accessibility — PLM arrondissements** | Cross-border foot/metro catchment across arrondissement boundaries is missed by own-arrondissement `lpop`; continuous exponential-decay IRIS population gravity (`τ = 2 km, 5 km`) should reduce density errors inside Paris/Lyon/Marseille. | OLS on incumbent cross-sectional covariates (Hair BPE `2025`, Beauty SIRENE `2026`, Driving register `2026`) | Incumbent + `log1p(grav_2km)` + `log1p(grav_5km)` built from 48,512 IGN/INSEE IRIS centroids × RP 2022 IRIS population | `n = 2,198` towns (96-fold LODO), evaluated specifically on the **45 PLM arrondissements** (plus full `n = 2,198`) | Live cross-section (`2025`/`2026`) | Held-out LODO `R²` and MAE on the 45 PLM arrondissements (and full `n = 2,198`) | Paired dep bootstrap 95% CI on `ΔR² > 0` (and `ΔMAE < 0`) on PLM arrondissements without hurting full `n = 2,198` |
| **M5.1b** | **IRIS gravity accessibility — Driving schools** | Driving learners travel along continuous catchments rather than a hard 15 km step function (`nb_pop`); continuous IRIS total & youth (aged 11–24) gravity (`τ = 5 km, 10 km`) should improve register density and growth forecasts. | (i) Driving register density OLS (`0.314`) & OLS+HGB (`0.342`–`0.345`); (ii) Vintage-matched growth Ridge LODO (`2019→2026` `R² = 0.196`, `10+` `ρ = 0.67`, plus all 3 other periods) | Incumbent + IRIS gravity (`grav_5km`, `grav_10km`, `grav_youth_5km`; for historical backtests, commune-scaled strictly to `v{yr}_pop` so zero post-cut-off population level enters) | `n = 2,198` towns 5k+ (96-fold LODO) & `n = 127` markets 10+ | (i) `2026` live register; (ii) `2016→19`, `2019→23`, `2019→26`, `2022→26` strictly `<= origin` | (i) LODO `R²`; (ii) LODO `R²` (`n = 2,198`) & Spearman `ρ` (`n = 127`) | Paired dep-bootstrap (`B = 500`) 95% CI on `ΔR² > 0` consistently (and `Δρ >= 0` on ranked markets) |
| **M5.2** | **Département random effects (REML MixedLM)** | Unobserved département shocks cluster residuals by département; REML random intercepts should improve within-département predictions (while under unseen-département LODO random intercepts shrink to 0 and only GLS slope re-weighting acts). | OLS incumbent on (i) Beauty `2019→2023` vintage-matched growth (`0.300`), (ii) Driving `2019→2026` vintage-matched growth (`0.195`), (iii) Beauty `2026` density (`0.426`), (iv) Driving `2026` register density (`0.314`) | Standardised REML `MixedLM` with département random intercept `(1 \| dep_code)` and analytical EB BLUP, evaluated under **both** (A) 96-fold LODO and (B) 5-fold stratified within-département CV | `n = 2,198` towns 5k+ across 96 départements | Strictly `<= origin` vintage covariates for growth (`2019`), live `2026` for density | Held-out `R²` (LODO primary; within-dep 5-fold CV secondary) | Keep for LODO only if LODO 95% CI `ΔR² > 0`; consider for live within-France scoring only if 5-fold within-dep CV 95% CI `ΔR² > 0` **AND** LODO does not degrade |
| **M5.3** | **Count models with population exposure offset (towns `< 20,000`)** | Towns of `5,000–20,000` (`n = 1,704`) have small integer counts where OLS on `log((count+0.5)/pop*1000)` introduces `+0.5` small-count distortion and smearing bias; Poisson & NB2 GLM with `offset = log(pop/1000)` should improve held-out fit. | OLS on `log((y + 0.5) / pop * 1000)` (with train-only Duan smearing for count back-transform) | Poisson GLM and Negative Binomial (NB2, train-fold dispersion `alpha`) GLM with `offset = log(pop / 1000)` and identical covariates | `n = 1,704` towns (`5,000 <= pop < 20,000`) under identical 96-fold LODO | Beauty `b_2026`, Driving `reg` (`2026`), Driving `a_2026` | Held-out on `n = 1,704`: matched log-density `R²` (`log((pred_cnt+0.5)/pop*1000)` vs actual), count MAE, count RMSE | Paired dep-bootstrap (`B = 500`) 95% CI strictly favourable on **BOTH** `ΔR²_logdens > 0` AND `ΔMAE < 0` on `n = 1,704` |
| **M5.4** | **Pooled multi-window growth forecasting (period fixed effects)** | Stacking multiple 3–4 year growth windows with period intercepts reduces slope variance compared with single-window training. | Single-window Ridge (Driving) / OLS (Beauty) trained on the most recent prior window (`2019→2022` for strict OOT; `2019→2023` for Beauty LODO) | Pooled model stacking `2016→2019` + `2019→2022` (annualised log growth + period dummy) using strictly `<= origin` vintage covariates | `n = 2,198` towns 5k+ (96-fold LODO) + ranked markets (`n = 127` Driving, `n = 99` Beauty) | **Strict out-of-time:** Driving `2022→2026` (train `<= 2022`), Beauty `2022→2025` (train `<= 2022`); plus Beauty `2019→2023` LODO | Held-out `R²` (`n = 2,198`) and Spearman `ρ` (ranked markets) | Paired dep-bootstrap (`B = 500`) 95% CI on `ΔR² > 0` AND non-negative `Δρ` on ranked markets |

---

## Detailed Results & Interpretation

### M5.1 — IRIS Gravity Accessibility (`data/raw/geo/iris_centroids.parquet`, 48,512 mainland IRIS incl. 1,570 PLM IRIS)

#### M5.1a — Cross-Sectional Density (PLM 45 Arrondissements & Full 2,198 Towns, 96-fold LODO)

| Study & Target | Full `n = 2,198` Incumbent `R²` | Full Challenger `R²` | `ΔR²` (95% Dep-Boot CI) | PLM 45 Incumbent `R²` / MAE | PLM 45 Challenger `R²` / MAE | Verdict |
|---|---:|---:|---|---|---|---|
| Hair BPE (`2025`) | `0.5041` | `0.5034` | `−0.0007` (`[−0.0041, +0.0023]`) | `0.8110` / `0.1810` | `0.8141` / `0.1796` | **FAIL** |
| Beauty SIRENE (`2026`) | `0.4265` | `0.4295` | `+0.0030` (`[−0.0025, +0.0087]`) | `0.5029` / `0.2931` | `0.5170` / `0.2875` | **FAIL** |
| Driving Register (`2026`, OLS) | `0.3136` | `0.3181` | `+0.0046` (`[−0.0025, +0.0111]`) | `−0.4506` / `0.4607` | `−0.4761` / `0.4644` | **FAIL (worse on PLM)** |

#### M5.1b — Driving Schools Density & All 4 Vintage-Matched Growth Windows (`τ = 5 km, 10 km`, total + youth 11–24)

| Test | Incumbent | Challenger | `Δ` (95% Dep-Boot CI) | Ranked `10+` `Δρ` (95% CI) | Verdict |
|---|---:|---:|---|---|---|
| Register density (OLS, `n = 2,198`) | `0.3136` | `0.3189` | `+0.0053` (`[−0.0069, +0.0158]`) | — | **FAIL** |
| Register density (Blend OLS+HGB) | `0.3420` | `0.3444` | `+0.0024` (`[−0.0055, +0.0094]`) | — | **FAIL** |
| Growth `2016 → 2019` (Ridge, `<= 2016`) | `0.1296` | `0.1277` | `−0.0019` (`[−0.0040, +0.0003]`) | `+0.0075` (`[−0.0093, +0.0207]`) | **FAIL** |
| Growth `2019 → 2023` (Ridge, `<= 2019`) | `0.1164` | `0.1175` | `+0.0012` (`[−0.0019, +0.0043]`) | `+0.0046` (`[−0.0141, +0.0181]`) | **FAIL** |
| Growth `2019 → 2026` (Ridge, `<= 2019`) | `0.1957` | `0.2075` | `+0.0118` (`[+0.0001, +0.0233]`) | `+0.0224` (`[−0.0040, +0.0547]`) | Borderline `R²` only (`ρ` CI includes 0) |
| Growth `2022 → 2026` (Ridge, `<= 2022`) | `0.1443` | `0.1529` | `+0.0086` (`[−0.0019, +0.0190]`) | `+0.0128` (`[−0.0320, +0.0535]`) | **FAIL** |

- **Takeaway:** Existing spatial controls (`lpop`, `cadres_10`, `ld_pole50k`, `is_top10`, and Driving's 15 km `nb_pop`) already capture nearly all macro catchment variation. Adding 3 continuous IRIS gravity variables helps marginally only on Driving's post-2023 expansion (`+0.0118` `R²`, barely clearing `0.0001`), fails on 3 of 4 growth periods, fails on ranked-market `ρ` in every period, fails on register density, and degrades Driving PLM arrondissements. **Decision: REJECTED.**

---

### M5.2 — Département Random Effects (`REML MixedLM`, `(1 | dep_code)`)

| Target (`n = 2,198`) | Full-Sample ICC | LODO Incumbent → REML `R²` | LODO `ΔR²` (95% CI) | Within-Dep 5-Fold Inc → REML `R²` | Within-Dep `ΔR²` (95% CI) | Verdict |
|---|---:|---|---|---|---|---|
| Beauty growth `2019→2023` (`<= 2019`) | `0.1267` | `0.3002 → 0.2766` | `−0.0236` (`[−0.0581, +0.0018]`) | `0.3033 → 0.3504` | **`+0.0471*`** (`[+0.0195, +0.0778]`) | **REJECTED** (hurts LODO) |
| Beauty density `2026` | `0.2964` | `0.4265 → 0.3710` | **`−0.0555*`** (`[−0.0977, −0.0106]`) | `0.4455 → 0.5507` | **`+0.1051*`** (`[+0.0765, +0.1332]`) | **REJECTED** (sig. worse LODO) |
| Driving growth `2019→2026` (`<= 2019`) | `0.0667` | `0.1949 → 0.1852` | `−0.0097` (`[−0.0317, +0.0110]`) | `0.2035 → 0.2326` | **`+0.0291*`** (`[+0.0085, +0.0503]`) | **REJECTED** (hurts LODO) |
| Driving register density `2026` | `0.0324` | `0.3136 → 0.3118` | `−0.0018` (`[−0.0064, +0.0030]`) | `0.3261 → 0.3332` | `+0.0072` (`[−0.0033, +0.0173]`) | **REJECTED** |

- **Takeaway (important econometric finding):** Residuals exhibit substantial département clustering in Beauty (`ICC = 0.296` for density, `0.127` for growth) and moderate clustering in Driving growth (`ICC = 0.067`). Within-département 5-fold CV gains `+4.7` to `+10.5` R² points by using département intercepts — **but** REML GLS re-weights slopes toward *within-département* variation, causing strict LODO performance on unseen départements to drop (`−5.6` R² points on Beauty density, significant). Moreover, for cross-France site selection, absorbing département intercepts into expected density would mask genuinely undersupplied départements (the exact same reason Hair excludes spatial lags from its "room" score). **Decision: REJECTED** under the pre-registered non-degradation rule; high ICC confirms why département-clustered bootstrapping and LODO validation are essential.

---

### M5.3 — Count Models with Population Exposure Offset (`n = 1,704` Towns `< 20,000`, 96-fold LODO)

| Target (`n = 1,704`) | OLS Log-Dens `R²` | NB2 Log-Dens `R²` | NB2 `ΔR²` (95% CI) | OLS Count MAE | NB2 Count MAE | NB2 `ΔMAE` (95% CI) | Count RMSE (OLS / Pois / NB2) | Verdict |
|---|---:|---:|---|---:|---:|---|---|---|
| Beauty `b_2026` | `0.3769` | `0.3643` | `−0.0127` (`[−0.0382, +0.0081]`) | `4.4092` | `4.4030` | `−0.0062` (`[−0.0320, +0.0234]`) | `6.289 / 6.385 / 6.268` | **REJECTED** |
| Driving `reg` (`2026`) | `0.2547` | `0.2177` | **`−0.0371*`** (`[−0.0584, −0.0143]`) | `0.8262` | `0.8120` | **`−0.0142*`** (`[−0.0251, −0.0053]`) | `1.104 / 1.088 / 1.088` | **REJECTED** (scale trade-off) |
| Driving `a_2026` | `0.1362` | `0.0861` | **`−0.0500*`** (`[−0.0831, −0.0188]`) | `1.4211` | `1.4003` | **`−0.0207*`** (`[−0.0380, −0.0025]`) | `1.883 / 1.853 / 1.853` | **REJECTED** (scale trade-off) |

*(Poisson GLM tracks NB2 closely on Driving and performs worse on overdispersed Beauty: Beauty Poisson `ΔR² = −0.0268*`, `ΔMAE = +0.0628`.)*

- **Takeaway:** On small towns (`5,000–20,000`), count GLMs shave `0.014–0.021` schools off raw count MAE in Driving (`RMSE 1.104 → 1.088`), but lose `3.7–5.0` R² points on the log-density scale (`log((count+0.5)/pop*1000)`) because deviance weights larger towns over 0–1 school towns. On Beauty (`b_2026`), NB2 improves neither metric. Under our pre-registered joint criterion (`ΔR² > 0` AND `ΔMAE < 0`), **Decision: REJECTED.**

---

### M5.4 — Pooled Multi-Window Growth Forecasting (`2016→19` + `2019→22` + Period Fixed Effects, Strictly `<= Origin`)

| Test | Window & Cut-off | All-Towns `R²` (Inc → Pool) | `ΔR²` (95% CI) | Ranked Markets `ρ` (Inc → Pool) | `Δρ` (95% CI) | Verdict |
|---|---|---|---:|---|---:|---|
| Driving strict OOT & LODO | `2022 → May 2026` (trained `<= 2022`) | `0.1279 → 0.1283` | `+0.0004` (`[−0.0086, +0.0094]`) | `0.5163 → 0.4963` (`n = 127`) | `−0.0200` (`[−0.0607, +0.0284]`) | **REJECTED** |
| Beauty strict OOT & LODO | `2022 → 2025` (trained `<= 2022`) | `0.1909 → 0.1972` | `+0.0063` (`[−0.0067, +0.0253]`) | — | — | **REJECTED** |
| Beauty LODO | `2019 → 2023` (pool `16→19` + `19→23`) | `0.2847 → 0.2819` | `−0.0028` (`[−0.0145, +0.0113]`) | `0.5680 → 0.5281` (`n = 99`) | `−0.0399` (`[−0.1083, +0.0049]`) | **REJECTED** |

- **Takeaway:** Pooling the pre-COVID `2016→2019` window with post-2019 growth adds structural-regime bias that outweighs variance reduction, lowering ranked-market Spearman `ρ` by `−0.020` in Driving and `−0.040` in Beauty. Keeping separate period variants in the 5-variant ensemble (and surfacing the best–worst **Model variants** spread directly to clients) is empirically better than pooling across regimes. **Decision: REJECTED.**
