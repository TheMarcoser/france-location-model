# Mission 4 — Hair Study Audit & Hardening (NAF 96.02A)

Completed on **2026-12-09** on branch `review/round2`.

---

## 1. Strictly Pre-2019 Backtest of "Room" (`analysis/backtest_hair_pre2019.py`)

**Problem audited:** The earlier `rank_v2.py` backtest evaluated 2019 market "room" using expected salon counts from a density model fitted on **May 2026** stock (`towns_v2.parquet`), leaking 2019–2026 growth into the 2019 benchmark.

**Data vintage note:** Raw INSEE 2016/2018 commune census files are not present in `data/raw/insee/` (only RP 2023 and Filosofi 2023 are stored locally; see `docs/review/UNVERIFIED.md`). To prevent any 2023-census look-ahead from hiding in the backtest, we refit the 96-fold LODO log-density model strictly on **1 Jan 2019 SIRENE physical-shop stock** (`universe_9602A.parquet`) + **1 Jan 2019 high-street retail & food counts** (`beauty/panel.parquet`) across all 2,198 towns of 5,000+ under two specifications:
- **Spec A (`room_pit2019_slow_demo`):** 2019 SIRENE shop stock + 2019 high street + physical geography + slow-moving demographic/housing shares (LODO R² = `0.5651`).
- **Spec B (`room_pit2019_no_census23`):** 2019 SIRENE shop stock + 2019 high street + physical geography + 2019 population ONLY — **zero** 2023 census/income variables (LODO R² = `0.4793`).

### Held-out results on all 141 ranked markets (2019→2024 net shop growth & 2019–21 economic 3-year survival)

| Pre-2019 Strategy | Top 25 vs Bot 25 Net Growth (19→24) | Growth Spread | Growth Spearman ρ (dep boot 95% CI) | Top 25 vs Bot 25 3y Econ Survival | Survival Spread | Survival Spearman ρ |
|---|---:|---:|---|---:|---:|---:|
| **`room_leaky_2026fit_baseline`** *(fitted on 2026 stock)* | `21.8%` vs `12.6%` | `+9.3 pp` | `+0.287` `[+0.141, +0.409]` | `95.0%` vs `89.1%` | `+5.9 pp` | `+0.112` |
| **`room_pit2019_slow_demo`** *(strictly 2019 stock + slow demo)* | `20.2%` vs `14.4%` | `+5.8 pp` | `+0.097` `[-0.043, +0.274]` | `92.4%` vs `89.9%` | `+2.5 pp` | `+0.101` |
| **`room_pit2019_no_census23`** *(strictly 2019 stock, zero 2023 census)* | `19.9%` vs `12.9%` | `+7.0 pp` | `+0.133` `[-0.084, +0.356]` | `91.2%` vs `90.6%` | `+0.6 pp` | `-0.008` |
| `naive_neg_density_2019` *(simply low 2019 salons/10k)* | `20.7%` vs `16.0%` | `+4.7 pp` | `+0.107` `[-0.180, +0.371]` | `88.1%` vs `91.4%` | `-3.3 pp` | `-0.127` |
| `past_surv_pre2019_only` *(pre-2019 economic survival only)* | `13.9%` vs `16.3%` | `-2.4 pp` | `-0.135` `[-0.280, +0.015]` | **`95.3%` vs `86.3%`** | **`+8.9 pp`** | **`+0.252`** (`[+0.058, +0.408]`) |
| **`composite_strict_pre2019`** *(strict 2019 room + pre-2019 survival + pre-2019 momentum)* | `17.2%` vs `10.2%` | **`+7.0 pp`** | **`+0.187`** `[+0.040, +0.358]` | **`92.7%` vs `87.5%`** | **`+5.2 pp`** | `+0.095` |

### Key Takeaways
1. **Fitting the density model on May 2026 stock inflated "room"'s apparent growth signal by ~2–3×** (`ρ = +0.287` leaky vs `ρ = +0.097` to `+0.133` strictly pre-2019, both 95% CIs crossing zero) and inflated its survival spread from `+0.6 to +2.5 pp` up to `+5.9 pp`.
2. **Strictly pre-2019 "room" alone does NOT reliably predict either future growth or future survival** — confirming `HISTORY.md` ("room does not predict later openings or survival").
3. **Past economic survival (`+8.9 pp`, `ρ = +0.252`, 95% CI `[+0.058, +0.408]`) carries the survival edge**, while combining strictly pre-2019 room + past survival + pre-2019 momentum (`composite_strict_pre2019`) achieves both positive out-of-time net growth (`+7.0 pp`, `ρ = +0.187`, 95% CI `[+0.040, +0.358]`) and positive out-of-time survival (`+5.2 pp`) without any future leakage.

Artifact: `data/derived/analysis/backtest_hair_pre2019.json`.

---

## 2. Reconciling the Two Entry-Threshold Estimates (`pipeline/br.py` vs `pipeline/br_v2.py`)

**Why the two scripts gave different numbers (plain English):**
1. **How neighbouring villages are counted:** The old model (`pipeline/br.py`) counts **every resident living within 5 km** as if they were just as likely to visit as someone living in the town itself (`λ₁ = 1.0`). That roughly doubles the measured "market size" for a small town surrounded by villages, producing ~902 people within 5 km for a first salon and ~1,263 (+40%) per salon by the sixth.
2. **Controlling for the high street (`lret`):** The old model also controls for the number of retail shops in the town. Because retail shops and hair salons grow together, controlling for retail absorbs part of market demand and distorts the entry bar.
3. **What `pipeline/br_v2.py` does instead:** It drops the endogenous high-street count and lets the data estimate how much neighbouring villages within 0–5 km actually matter. The data say a resident 0–5 km outside the town counts for only **15%** (`λ₁ = 0.146`, `λ₂ = 0.0`) of a resident living in the town itself. Measured in those **effective residents**, an isolated town needs about **452 effective residents** for its first salon, **866 per salon** for two, and **846–919 per salon** from three to six — a sharp step from monopoly to duopoly, then nearly flat thereafter.

### Fair Held-Out LODO Comparison on All 877 Isolated Markets (`tools/compare_br.py`)

All four models were fitted and evaluated on the exact same 877 isolated markets across all 86 départements (strict leave-one-département-out, with catchment decay `λ₁, λ₂` estimated inside each training fold only):

| Specification | LODO Log-Likelihood | LODO McFadden R² | LODO Count RMSE | LODO Count MAE | Endogenous `lret`? |
|---|---:|---:|---:|---:|---|
| `exog_logS_fixed5km` *(unweighted 5 km, no `lret`)* | `-1170.61` | `0.2741` | `1.2333` | `0.9491` | No |
| `legacy_br_with_lret` *(`pipeline/br.py`: unweighted 5 km + `lret`)* | `-1136.53` | `0.2952` | `1.1719` | `0.9060` | **Yes (invalid for causal bar)** |
| **`br_v2_exact_nonlinear`** *(`pipeline/br_v2.py`: structural profit MLE, est. `λ`)* | **`-1120.66`** | **`0.3051`** | **`1.1408`** | **`0.8421`** | **No** |
| **`exog_logS_est_lambda`** *(reduced-form ordered probit, est. `λ`)* | **`-1118.48`** | **`0.3064`** | `1.1443` | `0.8690` | **No** |

### Département-Clustered Bootstrap Tests on LODO Log-Likelihood Differences (Rule 8)

- `exog_logS_est_lambda − exog_logS_fixed5km`: **`+52.13 LL`** (`95% CI = [+32.00, +71.29]`, **significant**)
- `br_v2_exact_nonlinear − exog_logS_fixed5km`: **`+49.94 LL`** (`95% CI = [+14.12, +81.61]`, **significant**)
- `br_v2_exact_nonlinear − exog_logS_est_lambda`: `-2.19 LL` (`95% CI = [-32.64, +25.29]`, statistically tied; `br_v2` has lower RMSE `1.1408` vs `1.1443` and MAE `0.8421` vs `0.8690`)
- `br_v2_exact_nonlinear − legacy_br_with_lret`: `+15.86 LL` (`95% CI = [-27.64, +57.71]`, better point estimate AND avoids endogenous `lret`)

### Decision for the Hair Site
**Keep `pipeline/br_v2.py` as the authoritative entry-threshold model** (which `site/index.html` already presents via `analysis/edit_v2_plain.py`: ~450 effective residents for a first salon, ~850–920 per salon thereafter, and ~1,100–1,300 in suburbs). Letting neighbouring villages decay with distance (`λ₁ ≈ 0.15`) produces a statistically significant **+49.9 LODO LL** gain over raw 5 km population and achieves the best out-of-sample count RMSE (`1.1408`) and MAE (`0.8421`) without relying on endogenous high-street retail.

Artifact: `data/derived/model/br_comparison.json`.

---

## 3. Pickle Replacement (`survival/score_address.py`)

- Removed `import pickle` and all `pickle.load`/`pickle.dump` calls from `survival/score_address.py`.
- Deleted `data/derived/survival/scorer_artifacts.pkl` via `git rm`.
- `survival/score_address.py` now persists transparent JSON + Parquet artifacts:
  - `data/derived/survival/scorer_params.json` (`445 KB`: model coefficients, intercept, scaler mean/std, training medians, Prentice–Pyke prior offsets, commune lookup table, and BR v2 suburban benchmark).
  - `data/derived/survival/scorer_hs_points.parquet` (`10.9 MB`: high-street coordinates and category flags, rebuilt deterministically from SIRENE when absent).
  - Active/recent 96.02A salon KDTree points are loaded directly from `data/derived/survival/universe_9602A.parquet`.
- **Exact parity verification (`python3 survival/score_address.py --demo`):** Toulouse 31000 greenfield SARL reproduces identically: `pred_3y_econ_survival_pct = 96.3`, `pred_3y_strict_survival_pct = 90.4`, `location_only_3y_econ_pct = 93.6`, `location_percentile_france = 62.7`.

---

## 4. Clean-Clone Site Verification & Legacy Archival (`legacy/`)

- Verified before moving any script that the live Hair site (`site/index.html` and `site/data.json`) reproduces **byte-for-byte** from pre-patch commit `b7721f8` via the documented pipeline order in `HISTORY.md`:
  ```bash
  python3 analysis/rank_arr_fix.py
  python3 analysis/rank_v2.py
  python3 analysis/update_site_v2.py
  python3 analysis/edit_v2_plain.py
  ```
- Archived 29 superseded scripts (`analysis/edit_page*.py`, `rank_final2/3/4/5.py`, `rank_arr.py`, `analysis_v2.py`, `gender.py`, `sirene_flows.py`, `surv_pool.py`, `pipeline/build_v1.py`, `shot*.py`, etc.) into `legacy/analysis/` and `legacy/pipeline/` with a complete replacement map in `legacy/README.md`.
- Verified `data/derived/analysis/rank_final4.json` remains intact because `beauty/` and `driving/` read it for the 99-city definition.
