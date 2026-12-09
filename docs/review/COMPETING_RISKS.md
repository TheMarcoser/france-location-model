# Competing-Risks Exit Decomposition & BODACC Validation (Mission 2)

**Date:** 2026-12-09  
**Branch:** `review/round2`  
**Reusable module:** [`tools/competing_risks.py`](file:///home/antigravity/TheMarcoser/france-location-model/tools/competing_risks.py)  
**BODACC validator:** [`tools/validate_bodacc_all.py`](file:///home/antigravity/TheMarcoser/france-location-model/tools/validate_bodacc_all.py)  
**Automated tests:** [`tests/test_competing_risks.py`](file:///home/antigravity/TheMarcoser/france-location-model/tests/test_competing_risks.py) (`python3 -m pytest -q tests`)

---

## 1. Method Ported From Hair (`96.02A`) to Beauty (`96.02B`) & Driving (`85.53Z`)

SIRENE closes an establishment ID (SIRET) whenever a business moves street or sells its premises to a buyer. Treating every closed SIRET as a business failure dramatically overstates failure rates. Using the exact same competing-risks rules validated in Hair (`survival/build_cohort.py`), [`tools/competing_risks.py`](file:///home/antigravity/TheMarcoser/france-location-model/tools/competing_risks.py) classifies every mainland establishment against the full historical same-NAF universe (censored at `2025-11-01`, 6 months before the `2026-05-01` SIRENE snapshot; 0-day non-starts excluded):

- **`exit_type = 0` (Active / censored):** still open at `2025-11-01`.
- **`exit_type = 2` (Relocation / move):** same SIREN opens another establishment in the same NAF within `[−90, +90]` days of closure.
- **`exit_type = 3` (Same-address handover):** different SIREN opens in the same NAF at the exact normalized street address (`codeCommune | num | voie`) OR within `25 m` in the same commune within `[−60, +180]` days of closure. Shared domiciliation hubs (`>= 15` distinct SIRENs at the same address, e.g., Paris 8e virtual offices) are excluded from handover matching so unrelated domiciliated micro-entrepreneurs are not falsely matched (sensitivity check: changes Beauty 3y economic survival by `< 0.05 pp`, `73.00%` vs `73.05%`, and Driving by `< 0.02 pp`).
- **`exit_type = 1` (Clean economic closure):** real business exit (neither move nor handover).

---

## 2. Official BODACC Court Validation (Falsification Check — PASSED)

Before changing any client-facing survival rate, we tested our classification against live official French commercial court publications (`bodacc-datadila.opendatasoft.com`, privacy-safe non-personal fields only) on stratified random samples of RCS-registered companies (`is_company == 1`, `n = 200` per exit category):

| Study & Exit Category | `n` | Court Collective Proc. | Court Liquidation | Business Sale (`vente`) | Company Radiation | `n` Sale Prices | Median Exit Sale Price |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Hair (`96.02A`, baseline `n=992`)** | | | | | | | |
| `0_censored_alive` | 250 | 17.6% | 16.0% | 7.6% | 10.8% | 19 | €45,000 |
| `1_clean_closure` | 250 | **27.6%** | **26.8%** | 12.8% | **47.6%** | 30 | €39,000 |
| `2_move` | 250 | 5.2% | **4.0%** | 14.8% | **5.2%** | 36 | €52,750 |
| `3_same_address_handover` | 250 | 10.0% | 10.0% | **46.4%** | 52.8% | 105 | €40,000 |
| **Beauty (`96.02B`, `n=794` — NEW)** | | | | | | | |
| `0_censored_alive` | 200 | 22.0% | 22.0% | 7.5% | 14.5% | 15 | €35,000 |
| `1_clean_closure` | 200 | **19.0%** | **19.0%** | 11.5% | **62.0%** | 22 | €30,500 |
| `2_move` | 200 | 4.5% | **4.0%** | 12.5% | **5.0%** | 23 | €68,000 |
| `3_same_address_handover` | 200 | 6.0% | 6.0% | **56.5%** | 62.5% | 112 | **€20,000** |
| **Driving (`85.53Z`, `n=783` — NEW)** | | | | | | | |
| `0_censored_alive` | 200 | 13.5% | 13.5% | 15.0% | 7.0% | 28 | €32,500 |
| `1_clean_closure` | 200 | **32.0%** | **31.0%** | 8.5% | **43.5%** | 16 | €32,000 |
| `2_move` | 200 | 6.0% | **4.5%** | 12.5% | **5.0%** | 24 | €46,250 |
| `3_same_address_handover` | 200 | 9.0% | 8.5% | **55.5%** | 45.5% | 104 | **€27,500** |

**Falsification verdict:**
- **Beauty (`96.02B`):** Handovers have **4.9×** the official BODACC sale rate of clean closures (`56.5%` vs `11.5%`) and **3.2× fewer** liquidations (`6.0%` vs `19.0%`). Moves have **4.8× fewer** liquidations (`4.0%` vs `19.0%`) and **12.4× fewer** company radiations (`5.0%` vs `62.0%`).
- **Driving (`85.53Z`):** Handovers have **6.5×** the official BODACC sale rate of clean closures (`55.5%` vs `8.5%`) and **3.6× fewer** liquidations (`8.5%` vs `31.0%`). Moves have **6.9× fewer** liquidations (`4.5%` vs `31.0%`) and **8.7× fewer** radiations (`5.0%` vs `43.5%`).

---

## 3. Share of SIRENE Closures That Are Non-Failures (Moves + Handovers)

| Study & Segment | Cohort Window | `n` Openings | % Closures = Moves | % Closures = Handovers | **Total Non-Failure Share** |
|---|---|---:|---:|---:|---:|
| **Beauty (`96.02B`) — All** | 2012–2021 | 112,042 | 28.9% | 4.1% | **33.0%** |
| Beauty — Brick-and-mortar shop (`9602BA`) | 2012–2021 | 28,514 | 30.7% | 11.3% | **42.0%** |
| Beauty — Home / mobile (`9602BB`) | 2012–2021 | 48,542 | 33.3% | 1.1% | **34.4%** |
| Beauty — Company | 2012–2021 | 18,626 | 23.2% | 16.9% | **40.1%** |
| Beauty — Sole trader | 2012–2021 | 93,416 | 29.7% | 2.3% | **32.0%** |
| **Driving (`85.53Z`) — All** | 2013–2022 | 18,631 | 24.3% | 7.6% | **31.9%** |
| Driving — Company (schools with premises) | 2013–2022 | 9,968 | 24.2% | 9.8% | **34.0%** |
| Driving — Sole trader (independent instructors) | 2013–2022 | 8,663 | 24.5% | 5.8% | **30.3%** |

---

## 4. Before / After Tables for Every Affected Client-Facing Number

### 4.1 Beauty Salons (`site_beauty/`)

| Client-Facing Metric | Page Key / Section | Before (M1 Strict SIRET) | After (M2 Economic Survival) | Delta | Impact on Client Advice |
|---|---|---:|---:|---:|---|
| **Beauty 3y / 5y survival — All** | `site_beauty/data.json` → `surv[0]` (`#market`) | `58.5%` / `43.1%` *(headline: "Fewer than 6 in 10")* | **`73.0%` / `62.6%`** *(headline: "About 3 in 4 — over 8 in 10 with a shop")* | **+14.5 pp / +19.5 pp** | **Major narrative correction:** raw SIRET counted home beauticians moving house (29% of closures) as failures. |
| **Beauty 3y / 5y — With a shop** | `surv[1]` | `70.3%` / `56.5%` | **`83.5%` / `75.6%`** | **+13.2 pp / +19.1 pp** | Brick-and-mortar beauty salons are far more durable than raw SIRET suggested. |
| **Beauty 3y / 5y — Home / mobile** | `surv[2]` | `58.0%` / `40.5%` | **`73.8%` / `62.5%`** | **+15.8 pp / +22.0 pp** | Largest jump because 33.3% of home closures are residential moves. |
| **Beauty 3y / 5y — Company** | `surv[3]` | `76.7%` / `63.8%` | **`87.6%` / `79.7%`** | **+10.9 pp / +15.9 pp** | 16.9% of company closures are same-address handovers (56.5% BODACC-verified sales). |
| **Beauty 3y / 5y — Sole trader** | `surv[4]` | `54.9%` / `39.0%` | **`70.1%` / `59.1%`** | **+15.2 pp / +20.1 pp** | Format gap (company vs sole trader) remains huge (+17.5 pp at 3y, +20.6 pp at 5y). |
| **Hair comparison (`96.02A`) 3y / 5y** | `surv[0..4]` (`a3`, `a5`) | All `72.7%`/`60.5%`; Shop `85.5%`/`75.3%`; Home `64.3%`/`49.2%`; Co `85.4%`/`75.9%`; Sole `65.4%`/`51.7%` | **All `84.0%`/`76.5%`; Shop `92.9%`/`87.5%`; Home `78.5%`/`68.9%`; Co `93.1%`/`87.8%`; Sole `78.8%`/`70.1%`** | **+7.5 to +19.7 pp** | Now 100% apples-to-apples economic survival vs Beauty across 2012–2021. |
| **Micro-survival AUC (geocoded, 2019–21 test)** | `micro.auc`, `micro.auc_gb` (`#survival`) | Type `0.571`/`0.576`; +Town `0.584`/`0.585`; +Micro `0.584`/`0.586`; Micro only `0.521`/`0.521` | **Type `0.600`/`0.597`; +Town `0.601`/`0.597`; +Micro `0.601`/`0.597`; Micro only `0.544`/`0.535`** | **Type +0.029; Town lift collapsed `+0.013 → +0.001`** | **Key scientific insight:** removing residential moves sharpens business-format signal (`0.571 → 0.600`) and reveals that the apparent town lift (`+0.013`) was residential mobility, not business failure! |
| **300 m competitor dose-response (0 → 11+)** | `micro.dose` (`#survival`) | `65.4% → 76.0%` (+10.6 pp) | **`78.7% → 89.0%`** (+10.3 pp) | **+13.0 to +13.3 pp level shift** | Clustering advantage unchanged and equally strong under economic survival. |
| **Town-level 3y survival deciles by model room** | `micro.town_deciles` (`#survival`) | `68%, 64%, ..., 64%` (`ρ = −0.032`) | **`82%, 78%, ..., 76%`** (`ρ = −0.031`) | **+13 pp level shift** | Still flat across model room; town survival persistence `2016–18 → 2019–21` fell `0.378 → 0.265` once moves were removed. |
| **Growth forecast R² (2019→23) & Shortlist tiers** | `base`, `short` (`#test`, `#shortlist`) | R² `0.313`; 6 Recommended places unchanged | **R² `0.313` (invariant); 6 Recommended places identical** (each place's display `surv` raised +3 to +16 pp) | **0 ranking/tier changes** | Net stock growth is naturally invariant to moves & handovers (`−1 + 1 = 0`). |

### 4.2 Driving Schools (`site_driving/`)

| Client-Facing Metric | Page Key / Section | Before (M1 Geocoded Strict) | After (M2 Economic Survival) | Delta | Impact on Client Advice |
|---|---|---:|---:|---:|---|
| **3-year survival: Companies vs Sole traders** | `facts.surv_c`, `facts.surv_s`, `surv.form` (KPI & `#survival`) | `87.8%` vs `65.5%` *(geocoded only, `n=13,575`, biased upward by BAN refresh)* | **`91.7%` vs `75.6%`** *(all unfiltered mainland openings `n=18,631`, economic; raw SIRET unfiltered: `84.7%` vs `64.9%`; geocoded econ: `94.6%` vs `77.5%`)* | **+3.9 pp / +10.1 pp** *(+7.0 / +10.7 pp vs unfiltered strict)* | Fixes BOTH BAN geocoding selection bias on the headline KPI AND the 32% move/handover conflation. Companies still lead sole traders by **+16.1 pp**. |
| **Business-level 3y survival AUC (geocoded, 2019–22 test)** | `surv.auc` (`#survival`) | Type `0.634`/`0.634`; +Town `0.643`/`0.628`; +1 km `0.642`/`0.629` | **Type `0.655`/`0.655`; +Town `0.666`/`0.645`; +1 km `0.665`/`0.646`** | **+0.021 to +0.023 AUC** | Removing noisy moves & handovers sharpens the true economic survival signal; nearby competitors still add zero (`0.666 → 0.665`). |
| **1 km competitor dose-response (0 → 11+)** | `surv.dose` (`#survival`) | `74.5% → 80.0%` (peak `79.5%` at 1–2) | **`84.5% → 88.0%`** (peak `88.5%` at 1–2) | **+8.0 to +10.0 pp** | Same conclusion: isolated openings survive least often; clusters are not a threat. |
| **Register density R² (`0.345`), Growth backtest (`ρ = 0.67`), Top 30 & Shortlist** | `tour`, `val`, `units`, `short` | Unchanged | **Unchanged** | **0** | Net stock growth and official register counts do not depend on SIRENE closure flags. |

---

## Mission 2 Gate Verdict

**PASSED (2026-12-09).** Competing-risks classification (`tools/competing_risks.py`) is ported to Beauty (`96.02B`) and Driving (`85.53Z`), validated live against official BODACC commercial court records (`n = 794` Beauty, `n = 783` Driving), propagated through panels, survival models, and site export scripts, and verified by `tests/test_competing_risks.py`.
