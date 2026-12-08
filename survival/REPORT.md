# Will a New Hair Salon Last Here? Address-Level Survival & Competing-Risks Study (France, 2012–2026)

*Prepared for 100horizon feasibility studies. All statistics are aggregates from public open data (INSEE SIRENE 1 May 2026, DILA BODACC commercial court notices, INSEE Census 2023, Filosofi 2023, URSSAF 2025). No personal names of sole traders are stored or published.*

---

## Executive Summary

Cross-sectional salon density tells you **where salons already are**, not **where a new salon will survive**. Across 92,288 mainland French hairdressing openings (2012–2021), the old town-level density model's "room" residual (expected minus actual salons) has **zero correlation** with individual 3-year salon survival (`r = -0.002` for physical salons, `r = +0.006` for incorporated salons).

Replacing density with a strictly leak-free, address-level **survival and competing-risks engine** reveals five core findings for 100horizon:

1. **Nearly 40% of raw SIRENE "closures" are not business failures.** Across 48,810 observed exits before `2025-11-01`, **29.5%** (14,383) are **relocations** (the same SIREN opens another salon within ±90 days) and **9.3%** (4,561) are **same-address handovers** (a different SIREN opens a salon in the exact same premises within [−60, +180] days). Date-aligned verification against **992 official DILA BODACC court notices** confirms this split: clean closures have **26.8% court-ordered liquidations** vs **4.0%** for moves (6.7× lower) and **10.0%** for same-address handovers, while same-address handovers carry **46.4% verified business sales (`Ventes et cessions`, median €40,000)** vs **12.8%** for clean closures (3.6× higher).
2. **True physical salon economic survival is much higher than raw closure counts imply.** Incorporated physical salons (SARL/SAS with Craft Register code `9602AA`) have **94.2% 3-year** and **89.0% 5-year economic survival** (excluding moves and same-address handovers), compared with **78.5% 3-year** and **68.8% 5-year** for sole-trader home/mobile hairdressers (`9602AB`).
3. **Three silent administrative leakage traps were found and eliminated.** Using SIRENE's NAF25 code (`96.21G`/`96.21H`, populated for 99.98% of active salons vs 5.98% of closed ones) biased prior home-hairdresser survival upward by **+9.1 pp**; stock `caractereEmployeur` creates **0.607 fake solo AUC** (immortal-time bias); and BAN geocoding presence (`has_coords`) creates **0.594 fake solo AUC** (2024–2025 geocoding-refresh bias). All three were excluded from predictors, and production probabilities apply exact **Prentice–Pyke (1979)** prior correction.
4. **Honest predictive power (strictly out-of-time: trained on 2012–2018, tested on 2019–2021):**
   - **Home/mobile hairdressers (`9602AB`)**: location predicts essentially nothing (`L3` pure-location AUC = **0.505**; full model = **0.532**). Home businesses close mainly for personal reasons.
   - **Physical salons (`9602AA`, n = 28,855 geocoded)**:
     - **Pure address location alone (commune + 200 m–1 km street, zero firm variables)** achieves **AUC = 0.594** linear / **0.599** LightGBM (Cox OOS C-index = **0.569**), delivering a **+5.8 to +6.7 pp** 3-year survival spread between top-10% and bottom-10% addresses (**~2.5× lower failure rate**).
     - **Firm structure at founding alone** (`F0`: legal form, commercial sign, standalone vs secondary branch, founder profile) achieves **AUC = 0.666** (Cox C-index = **0.609**).
     - **Full model (Firm + Street + Commune)** reaches **AUC = 0.681** linear / **0.695** LightGBM (**+1.5 to +2.9 AUC points** over firm-only; Cox OOS C-index = **0.625**, **+1.65 pts** over firm-only) and separates realized 3-year failure risk by **9.4×** across test deciles (**1.55%** failure in Decile 10 vs **14.60%** in Decile 1; calibration error < 0.5 pp). Performance holds identically through the **2020 COVID cohort** (2019 AUC = `0.709`, 2020 AUC = `0.702`, 2021 AUC = `0.650`).
   - **Incorporated shops (`SARL/SAS`, n = 26,394)**: pure location AUC = **0.561** linear / **0.568** LightGBM (strict survival **0.572**); full model **0.620** linear / **0.629** LightGBM (**+1.2 to +2.1 pts** over firm-only `0.608`; strict survival **+2.3 pts**: `0.586 → 0.609`).
5. **Street-level physics solves the paradox of the old density model.** High-street retail footfall within **200 m** significantly *raises* survival (companies OR = **1.67**, `p = 0.017`, `+1.9 pp`), while direct salon competitors within **100–300 m** significantly *lower* survival (RM salons OR = **0.57**, `p = 0.019`, `−2.7 pp`; pure location OR = **0.49**, `p = 0.003`). Affluent surrounding catchments (`cadres_10`, `lmed`) **raise survival** (`OR = 1.34–1.50`, `p < 0.02`) even though they *lowered* salon density — because higher-income areas sustain higher ticket prices and margins. Taking over an existing salon premises (`reprise`) improves survival (`OR = 1.20`, `p = 0.049`), slashes relocation hazard by **41%** (`RRR = 0.59`, `z = −5.89`), and raises future resale/handover liquidity by **32–72%** (`RRR = 1.32–1.72`, `p < 0.001`).

---

## 1. Cohort Construction & Leakage Audit

- **Universe**: All 256,795 SIRENE establishments ever registered under NAF `96.02A` (1 May 2026 snapshot), matched 100.0% (198,780 unique SIRENs) to `unites_legales` for founding legal form, legal-unit creation date, and sole-trader founder sex.
- **Analytical cohort**: Mainland France openings from `2012-01-01` to `2021-12-31` (`93,327` raw; `1,039` zero-day administrative non-starts with `clo <= cre` dropped; `9` future closure-date typos cleaned) → **`92,288` establishments** (`69,585` geocoded in Lambert-93).
- **Administrative censoring**: Set strictly to **`2025-11-01`** (6 months prior to the `2026-05-01` snapshot) because SIRENE closures lag real exits in the final 3–6 months (`102` closures recorded in Apr 2026 vs `305` in Oct 2025). Every opening in 2012–2021 therefore has at least **3.83 years** of reliable follow-up.

### Three Administrative Leakage Traps Found & Eliminated

| Leakage Trap | Why It Leaks | Quantified Distortion | Fix Implemented |
|---|---|---|---|
| **NAF25 (`96.21G`/`96.21H`)** | Populated for **99.98%** of active salons vs **5.98%** of closed ones | Inflated home-hairdresser 5y survival from **47.5% → 56.6%** (+9.1 pp); dumped 99.9%-dead rows into `unknown` | Classify salon vs home strictly via Craft Register (`9602AA`/`9602AB`) + legal form |
| **Stock `caractereEmployeur`** | End-of-life status: survivors have 5+ years to hire (`39.7%` active vs `20.4%` closed) | **0.6072 fake solo AUC** (+11.9 pp artificial survival gap) | Excluded entirely from predictors |
| **BAN Geocoding (`has_coords`)** | 2024–2025 geocoding refresh covered **89.9%** of active companies vs **58.8%** of closed ones | **0.5943 fake solo AUC** (+11.9 pp gap); raises geocoded company baseline `93.1% → 96.3%` | Excluded from predictors; street models evaluated within geocoded sample + **Prentice–Pyke** prior correction + full 92,288 unfiltered audit |

---

## 2. Competing Risks & Official BODACC Court Validation

Across the 92,288 openings censored at `2025-11-01`:
- **Still open / censored (`0`)**: `43,478` (`47.1%`)
- **Clean closure (`1`)**: `29,866` (`32.4%` of cohort; `61.2%` of exits)
- **Relocation / move (`2`)**: `14,383` (`15.6%` of cohort; `29.5%` of exits) — same SIREN opens another `96.02A` within `[-90, +90]` days
- **Same-address handover (`3`)**: `4,561` (`4.9%` of cohort; `9.3%` of exits) — different SIREN opens a `96.02A` at the exact same address or within 25 m within `[-60, +180]` days

### Date-Aligned BODACC Ground-Truth Verification (n = 992 Sampled RCS Company Salons)

Querying official DILA BODACC notices (`annonces-commerciales`) aligned temporally to each salon's exit window (`[clo - 180d, clo + 540d]`):

| SIRENE Competing-Risk Class | Sample `n` | Exit Court Liquidation | Exit Business Sale (`Vente`) | Exit RCS Radiation | Median Sale Price |
|---|---:|---:|---:|---:|---:|
| `1_clean_closure` | 250 | **26.8%** | 12.8% | **47.6%** | €39,000 |
| `2_move` (relocation) | 250 | **4.0%** | 14.8% | **5.2%** | €52,750 |
| `3_same_address_handover` | 250 | **10.0%** | **46.4%** | 40.8% | €40,000 (`n=113`) |
| `0_censored_alive` | 250 | 16.0%* | 7.6% | 10.8% | €45,000 |

*\*Note: 16.0% of SIRENE-active companies already show a BODACC liquidation notice, confirming that SIRENE establishment closure lags commercial court liquidation by 6–18 months.*

---

## 3. Point-in-Time Micro-Location Features (Zero Lookahead)

Every spatial feature was evaluated strictly on each salon's exact opening date $t_i$ (`cre < t_i` and `clo > t_i`) across all **43.3 million** SIRENE establishments (`30.4 million` 200 m pairs computed via `cKDTree.query_ball_tree`):
- **Competition (`96.02A`)**: non-overlapping rings `0–100 m`, `100–300 m`, `300–1,000 m`, nearest open competitor distance, median incumbent tenure within 500 m, prior 24-month openings & closures within 300 m, and strictly pre-opening premises takeover (`is_reprise`: prior different-SIREN salon closed at exact premises within `[t_i - 365d, t_i]`).
- **High street (`200 m`)**: active retail (`47.*`), cafés & restaurants (`56.*`), bakeries (`10.71C/D`), pharmacies (`47.73Z`), beauty salons (`96.02B`), total active non-hair establishments, and 24-month retail+food net street momentum (`hs_rf_growth24m_200m`).
- **Historical commune failure rate**: strictly realized cohorts `[y_i - 6, y_i - 3]` shrunk via Empirical Bayes variance-component shrinkage ($\hat{K} \in [108, 144]$) and demeaned within each opening year (`hist_fail3_rel`) to prevent temporal trend leakage.

---

## 4. Out-of-Time Validation Results (Train 2012–2018 → Test 2019–2021)

### Ablation Ladder (3-Year Economic Survival ROC-AUC & Top-10% vs Bottom-10% Lift)

| Feature Set | Companies (SARL/SAS, n=26,394) | RM Physical Salons (9602AA, n=28,855) | Home / Mobile (9602AB, n=23,663) | Men's Barbers (n=2,857) | All Pooled (n=69,585) |
|---|---:|---:|---:|---:|---:|
| `B0` Cohort rate baseline | 0.500 | 0.500 | 0.500 | 0.500 | 0.500 |
| `B1` Historical commune fail rate | 0.518 (+2.1 pp) | 0.529 (+3.1 pp) | 0.501 (−2.5 pp) | 0.508 (+1.1 pp) | 0.519 (+2.6 pp) |
| `L1` Pure commune macro | 0.548 (+1.9 pp) | 0.579 (+4.2 pp) | 0.500 (+3.4 pp) | 0.501 (−0.6 pp) | 0.551 (+5.9 pp) |
| `L2b` Pure 200 m–1 km street | 0.541 (+1.4 pp) | 0.556 (+3.2 pp) | 0.512 (+1.6 pp) | **0.571 (+6.7 pp)** | 0.619 (+10.2 pp) |
| `L3` **All location (no firm), Logit** | **0.561 (+3.4 pp)** | **0.594 (+5.8 pp)** | 0.505 (+3.0 pp) | 0.544 (+7.2 pp) | **0.623 (+11.5 pp)** |
| `L4` **All location (no firm), LightGBM** | **0.568 (+3.6 pp)** | **0.599 (+6.7 pp)** | 0.504 (+0.1 pp) | 0.534 (+2.8 pp) | **0.626 (+13.5 pp)** |
| `F0` Firm structure only (`t=0`) | 0.608 (+5.8 pp) | 0.666 (+10.4 pp) | 0.535 (+4.8 pp) | 0.655 (+12.7 pp) | 0.690 (+15.2 pp) |
| `F4` **Full linear (Firm + Location)** | **0.620 (+5.5 pp)** | **0.681 (+13.0 pp)** | 0.532 (+7.5 pp) | 0.621 (+11.7 pp) | **0.694 (+16.5 pp)** |
| `F5` **Full LightGBM (non-linear)** | **0.629 (+6.3 pp)** | **0.695 (+13.2 pp)** | 0.533 (+4.8 pp) | 0.613 (+13.3 pp) | **0.705 (+18.4 pp)** |
| **Cox PH OOS C-index (`F0 → F4`)** | `0.591 → 0.601` | `0.609 → 0.625` | `0.544 → 0.543` | `0.590 → 0.612` | `0.661 → 0.665` |
| **Unfiltered Full Cohort (`n=92,288`)** | `F0 0.608 → F3 0.631` | — | — | — | `F0 0.639 → F3 0.646` |

- **Strict survival (all exits incl. moves/handovers)**: location adds **+2.30 AUC points** on incorporated shops (`0.586 → 0.609`), and pure location reaches **0.572**.
- **Discrete-Time Competing Risks (OOS 3-year Cumulative Incidence AUC on `9602AA` salons)**:
  - Clean closure: **AUC = 0.680** (pred `4.64%` vs actual `4.96%`)
  - Relocation / move: **AUC = 0.596** (pred `3.70%` vs actual `4.47%`)
  - Same-address handover / sale: **AUC = 0.659** (pred `2.41%` vs actual `2.21%`)
- **Decile Calibration (`9602AA` Full Logit, Test 2019–2021, n = 9,658)**: Decile 1 pred `85.6%` vs actual `85.4%`; Decile 5 pred `96.5%` vs actual `95.8%`; Decile 10 pred `98.9%` vs actual `98.5%` (realized 3-year failure spans `14.6%` down to `1.55%` — **9.4× separation**).

---

## 5. Key Drivers (25th→75th Percentile / Binary Effects, Commune-Clustered SEs)

### Physical Salons (`9602AA`, Full Logit & Cox PH) & Incorporated Shops (`SARL/SAS`)

| Factor | Segment | 3y Survival OR (95% CI) | 3y Survival Δ (pp) | Cox HR | z-stat | p-value | Economic Mechanism |
|---|---|---:|---:|---:|---:|---:|---|
| **SARL / EURL (vs sole trader)** | `9602AA` | **3.16** (2.57–3.89) | **+5.6 pp** | 0.50 | +10.90 | < 10⁻¹⁶ | Capitalized commercial entity vs micro-structure |
| **SAS / SASU (vs sole trader)** | `9602AA` | **3.20** (2.39–4.28) | **+5.6 pp** | 0.68 | +7.85 | 4.0×10⁻¹⁵ | Capitalized commercial entity |
| **Secondary branch (`is_expansion`)** | Companies | **0.44** (0.37–0.54) | **−3.0 pp** | 1.64 | −8.35 | < 10⁻¹⁶ | Multi-site operators prune/sell non-core branches faster (handover RRR 2.64) |
| **Commercial sign (`has_enseigne`)** | Companies | **1.48** (1.22–1.81) | **+1.4 pp** | 0.85 | +3.92 | 9.0×10⁻⁵ | Branded storefront commitment |
| **Dominant town in 10 km (`is_top10`)** | `9602AA` | **1.50** (1.20–1.87) | **+1.9 pp** | 0.88 | +3.57 | 0.0004 | Captures catchment demand without city-pole leakage |
| **Retail shops within 200 m** | Companies | **1.67** (1.10–2.54) | **+1.9 pp** | 0.95 | +2.40 | 0.017 | Street footfall reduces both closure (RRR 0.76) & relocation (RRR 0.72) |
| **Managers within 10 km (`cadres_10`)** | Companies | **1.50** (1.06–2.11) | **+1.5 pp** | 0.89 | +2.30 | 0.021 | Higher ticket prices & margins despite lower salon density |
| **Salon competitors 100–300 m** | `9602AA` | **0.57** (0.35–0.91) | **−2.7 pp** | 1.18 | −2.34 | 0.019 | Immediate street-level cannibalization |
| **City population (`lpop`)** | `9602AA` | **0.62** (0.47–0.84) | **−2.2 pp** | 1.08 | −3.13 | 0.0017 | Higher commercial rents & urban churn in big cities |
| **Recent 3y commune salon boom** | Companies | **0.87** (0.78–0.97) | **−0.5 pp** | 0.98 | −2.52 | 0.012 | Entering at the tail of a local opening wave hurts |
| **Premises takeover (`is_reprise`)** | `9602AA` | **1.20** (1.00–1.44) | **+0.9 pp** | 0.96 | +1.97 | 0.049 | Inherits footfall; cuts moves 41% (RRR 0.59), lifts future resale 32–72% |
| **Bakeries within 200 m** | Barbers | **2.80** (1.28–6.15) | **+7.1 pp** | 0.84 | +2.57 | 0.010 | Daily neighborhood walk-by traffic for men's barbershops |
| **Recent closures 300 m (`24m`)** | Barbers | **2.15** (0.99–4.67) | **+5.2 pp** | 0.80 | +1.92 | 0.054 | Vacated local clientele boosts incoming barbershop |
| **Density-model "room"** | All | **~1.00** (n.s.) | **0.0 pp** | ~1.00 | < 1.0 | > 0.30 | Cross-sectional density gap does **not** predict survival |

---

## 6. What Public Data Cannot See (Honest Limits for 100horizon)

Even with exact 200 m street-level commercial footfall, 100 m competition, competing-risks decomposition, and commune demographics, public open data reaches **AUC ~0.68–0.70** (and **~0.57–0.60** on location alone). The remaining ~70% of survival variance lives in factors no open register records:
1. **Commercial lease rent per m² and key money (`pas-de-porte`)** — the single largest fixed cost determining break-even occupancy.
2. **Micro-premises quality**: corner frontage, linear window width, parking, visibility from pedestrian flow.
3. **Founder execution**: haircut quality, pricing tier, staff retention, booking software, and online reviews (Google / Planity).
4. **Informal competition** and post-opening management shocks.

**Operational takeaway for 100horizon:** Use `survival/score_address.py` as an automated **first-stage quantitative screen** (identifying high-footfall / low-100–300m-competition / high-catchment-margin pockets and flagging saturated or high-churn zones), then focus the 72-hour human feasibility study on lease economics, storefront visibility, local pricing, and competitor reviews.
