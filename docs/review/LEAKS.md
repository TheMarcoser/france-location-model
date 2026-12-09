# Snapshot & Look-Ahead Leakage Audit (Mission 1)

**Date:** 2026-12-09  
**Branch:** `review/round2`  
**Detector:** [`tools/leak_audit.py`](file:///home/antigravity/TheMarcoser/france-location-model/tools/leak_audit.py)  
**Machine-readable output:** [`data/derived/leak_audit.json`](file:///home/antigravity/TheMarcoser/france-location-model/data/derived/leak_audit.json)  
**Automated CI guard:** [`tests/test_leak_audit.py`](file:///home/antigravity/TheMarcoser/france-location-model/tests/test_leak_audit.py) (`python3 -m pytest -q tests`)

---

## 1. Methodology & Thresholds

For every snapshot column in SIRENE `etablissements`, `unites_legales`, BAN geocoding coordinates, and every derived name/sign indicator, [`tools/leak_audit.py`](file:///home/antigravity/TheMarcoser/france-location-model/tools/leak_audit.py) evaluates **within identical opening cohorts** (mainland France openings 2016–2021, 0-day non-starts excluded, administrative censor date `2025-11-01`, snapshot `2026-05-01`):

- **Hairdressers & barbershops (`96.02A`)**: `n = 54,155` (`54.7%` open at cutoff, `76.5%` 3-year survival)
- **Beauty salons (`96.02B`)**: `n = 70,860` (`40.1%` open at cutoff, `64.4%` 3-year survival)
- **Driving schools (`85.53Z`)**: `n = 11,262` (`50.8%` open at cutoff, `75.4%` 3-year survival)

For each field we compute:
1. **Within-year fill-rate gap** (`Δfill`, percentage points): average over opening years `2016..2021` of `(fill_rate_open − fill_rate_closed)`. Non-diffusible tokens (`[ND]`) and SIRENE null codes (`NN`) count as unfilled.
2. **Solo "fake AUC"** (`AUC 3y` within opening year; `AUC open` across cohort): 5-fold out-of-fold target-encoded AUC when predicting 3-year survival (or open-at-cutoff) from that single field alone.
3. **Flag rule (Mission 1):** flagged whenever `|Δfill| > 5.0 pp` OR `AUC > 0.55`.

> **Important distinction:** A high solo AUC on a **genuinely predetermined founding characteristic** (such as `categorieJuridiqueUniteLegale` = company vs sole trader, or `activitePrincipaleRegistreMetiersEtablissement` = shop vs home salon) is flagged for inspection and verified separately against fill-rate symmetry and legal immutability.

---

## 2. Automated Detector Results: All 28 Snapshot & Derived Fields × 3 Studies

Columns: `Δfill` = within-opening-year fill gap (open − closed, pp); `AUC3` = within-year solo 3-year survival AUC; `AUCo` = open-at-cutoff solo AUC.

| Field | Scope | Hair `96.02A` (`Δfill` / `AUC3`) | Beauty `96.02B` (`Δfill` / `AUC3`) | Driving `85.53Z` (`Δfill` / `AUC3`) | Mechanism & Classification |
|---|---|---:|---:|---:|---|
| `activitePrincipaleNAF25Etablissement` | all | **+94.0 pp** / **0.868** | **+93.3 pp** / **0.825** | **+94.0 pp** / **0.846** | **SEVERE LEAK.** Backfilled in 2025 for 100% of open units vs ~5.7–7.4% of closed units. |
| `activitePrincipaleNAF25UniteLegale` | all | **+57.3 pp** / **0.736** | **+52.8 pp** / **0.710** | **+55.8 pp** / **0.712** | **SEVERE LEAK.** Same 2025 NAF25 backfill bias at legal-unit level. |
| `trancheEffectifsEtablissement` | all | **+32.7 pp** / **0.662** | **+15.5 pp** / **0.562** | **+35.9 pp** / **0.651** | **SEVERE LEAK.** Updated annually from DSN payroll; blank/`NN` for closed units & updated post-opening. |
| `anneeEffectifsEtablissement` | all | **+32.4 pp** / **0.668** | **+15.8 pp** / **0.566** | **+36.0 pp** / **0.657** | **SEVERE LEAK.** Directly encodes latest active payroll year (2023–2024 for survivors). |
| `trancheEffectifsUniteLegale` | all | **+26.9 pp** / **0.625** | **+12.9 pp** / **0.549** | **+34.9 pp** / **0.642** | **SEVERE LEAK.** Same DSN payroll survival bias at legal-unit level. |
| `categorieEntreprise` | all | **+31.4 pp** / **0.697** | **+32.5 pp** / **0.679** | **+29.6 pp** / **0.673** | **SEVERE LEAK.** INSEE enterprise-size class assigned post-opening (99.5–99.8% open vs 67.5–69.7% closed). |
| `economieSocialeSolidaireUniteLegale` | all | **+12.7 pp** / **0.583** | **+8.0 pp** / **0.541** | **+17.8 pp** / **0.589** | **LEAK.** Filled disproportionately on surviving units. |
| `caractereEmployeurEtablissement` | all | 0.0 pp / **0.587** | 0.0 pp / 0.539 | 0.0 pp / **0.580** | **SEVERE LEAK (immortal-time bias).** End-of-life status: businesses that survive longer have time to hire (`+23.5 pp` fake 3y survival gap in Beauty even though low employer prevalence keeps overall AUC at 0.539). |
| `caractereEmployeurUniteLegale` | all | 0.0 pp / 0.500 | 0.0 pp / 0.500 | 0.0 pp / 0.500 | Empty in extract (0% filled). |
| `etablissementSiege` | all | 0.0 pp / **0.693** | 0.0 pp / **0.687** | 0.0 pp / **0.628** | **SEVERE LEAK.** Current headquarters flag: when a single-site firm moves, `etablissementSiege` transfers to the new SIRET (`false` on old closed unit, `true` on new active unit). |
| `has_coords` | all | **+15.0 pp** / **0.564** | **+14.0 pp** / 0.547 | **+21.3 pp** / **0.584** | **SEVERE LEAK.** 2024–25 BAN geocoding refresh prioritized active units (companies: `89–91%` open vs `58–64%` closed; sole traders: `72–74%` vs `64%`). Never use as a predictor; evaluate street models within geocoded sample. |
| `is_nd_masked` (`[ND]`) | all | **−8.3 pp** / 0.541 | **−9.8 pp** / 0.534 | **−10.6 pp** / **0.551** | **LEAK / MASKING BIAS.** Non-diffusible sole traders (`[ND]`) are ~2× more common among closed units (`14–23%` closed vs `6–15%` open). Completely absent (`0.00%`) inside geocoded cohorts (`has_coords == 1`), because `[ND]` also blanks coordinates. |
| `numeroVoieEtablissement` | all | **+7.1 pp** / 0.535 | **+9.0 pp** / 0.531 | **+9.8 pp** / 0.550 | Driven by `is_nd_masked` (`[ND]` blanks address fields). Clean inside geocoded cohorts. |
| `libelleVoieEtablissement` | all | **+8.3 pp** / 0.543 | **+9.8 pp** / 0.531 | **+10.6 pp** / 0.546 | Driven by `is_nd_masked`. Clean inside geocoded cohorts. |
| `codePostalEtablissement` | all | **+8.3 pp** / 0.536 | **+9.8 pp** / 0.533 | **+10.6 pp** / 0.541 | Driven by `is_nd_masked`. Clean inside geocoded cohorts. |
| `sexeUniteLegale` | sole traders | **+5.3 pp** / 0.521 | **+5.3 pp** / 0.512 | **+8.1 pp** / 0.530 | **Driven by `[ND]` masking.** Unknown/`[ND]` is `16.7–23.0%` closed vs `12.6–18.3%` open across all units, **but `0.03%` open vs `0.03%` closed inside geocoded cohorts** (`has_coords == 1`). Safe inside geocoded cohorts; never let `U/[ND]` act as an un-geocoded survival signal. |
| `activitePrincipaleRegistreMetiersEtablissement` | all | **+0.6 pp** / 0.624 | **+1.0 pp** / 0.551 | +0.3 pp / 0.506 | **CLEAN (fixed at registration).** Fill gap is `+0.6 pp` (Hair) and `+1.0 pp` (Beauty), consistent in both 2016–18 (`+0.3`/`+0.8 pp`) and 2019–21 (`+1.1`/`+1.3 pp`). Solo AUC (`0.624` Hair, `0.551` Beauty) reflects genuine economic difference between brick-and-mortar salons (`9602AA`/`9602BA`) and home/mobile hairdressers (`9602AB`/`9602BB`). |
| `categorieJuridiqueUniteLegale` | all | 0.0 pp / 0.608 | 0.0 pp / 0.551 | 0.0 pp / 0.607 | **CLEAN (predetermined at founding).** 100% filled. Under French commercial law, converting a sole trader (`1000`, EI) into a company (`SARL`/`SAS`) issues a **new SIREN**, so `is_sole_trader` cannot mutate after creation on the same SIREN (rare `SARL↔SAS` conversions stay within `company`). |
| `is_sole_trader` (`CJ == 1000`) | all | −18.5 pp / 0.611 | −11.4 pp / 0.554 | −20.6 pp / 0.618 | **CLEAN (founding legal form).** High solo AUC is genuine economic survival difference (companies invest capital/leases and survive far more often than micro-entrepreneurs). |
| `denominationUniteLegale` | all | +18.5 pp / 0.614 | +11.4 pp / 0.561 | +20.6 pp / 0.614 | **Proxy for `is_company`** (filled for 100% of companies, 0% of sole traders). Exact mirror of `is_sole_trader` (`+18.5`/`+11.4`/`+20.6 pp`). |
| `enseigne1Etablissement` / `has_enseigne` | all | +9.1 pp / 0.550 | +6.1 pp / 0.527 | +8.1 pp / 0.554 | **MIXED — inspect carefully.** Two sources of gap: (1) `[ND]` masking (`+2–3 pp`, vanishes inside geocoded sample), and (2) brick-and-mortar companies vs home sole traders. Inside geocoded `is_company × place_rm == salon` subgroups, Hair gap drops to `+2.3–3.0 pp`; Beauty geocoded `has_enseigne` gap is `+3.7 pp`. Must always strip `"[ND]"` before testing non-empty (`has_enseigne_raw_incl_nd` accidentally coded `[ND]` as having a sign!). |
| `denominationUsuelleEtablissement` | all | +0.5 pp / 0.558 | +3.8 pp / 0.539 | +7.6 pp / 0.570 | Mild gap in Driving (companies vs sole traders); clean in Hair/Beauty once `[ND]` stripped. |
| `named` (`enseigne1` or `denomUsuelle`, `[ND]` stripped) | all | +4.3 pp / 0.518 | +6.0 pp / 0.520 | +10.7 pp / 0.569 | **CLEAN inside geocoded Hair/Beauty.** Once restricted to geocoded cohorts (`has_coords == 1`, `[ND]` stripped), Beauty `named` gap reverses to `−2.5 pp` (`AUC 0.515`) and Hair to `−3.8 pp` (`AUC 0.521`). Unused in Driving. |
| `nails` (Beauty segment regex) | all | −0.1 pp / 0.501 | **−0.4 pp / 0.506** | 0.0 pp / 0.500 | **CLEAN.** No fill or solo-AUC bias. |
| `clientele_men` (Hair barber regex) | all | **+1.1 pp / 0.508** | 0.0 pp / 0.500 | +0.1 pp / 0.500 | **CLEAN.** No fill or solo-AUC bias. |
| `afro` (Hair segment regex) | all | **0.0 pp / 0.501** | 0.0 pp / 0.500 | 0.0 pp / 0.500 | **CLEAN.** No fill or solo-AUC bias. |

---

## 3. Codebase Trace: Every Field × Study × Script Use → Verdict

Every occurrence of every flagged field was traced via `rg` across `pipeline/`, `analysis/`, `survival/`, `beauty/`, and `driving/`.

| Field | Study | Script & Line | Use in Script | Verdict | Action Taken in Mission 1 |
|---|---|---|---|---|---|
| `activitePrincipaleNAF25Etablissement` | **Beauty (Hair comparison)** | [`analysis/beauty_extract.py:103-106`](file:///home/antigravity/TheMarcoser/france-location-model/analysis/beauty_extract.py#L100-L108) | Classified `96.02A` (`place` = shop/home) using NAF25 (`96.21G`/`96.21H`) **first**, then RM (`9602AA`/`9602AB`), feeding the Hair comparison bars on `site_beauty/index.html`! | **REAL LEAK (client-facing)** | **FIXED.** Removed NAF25 fallback; `96.02A` now uses Craft Register (`9602AA`/`9602AB`) strictly, matching `96.02B` (`9602BA`/`9602BB`). Hair home 3y survival fell `72.8% → 64.3%` (−8.5 pp), 5y fell `61.2% → 49.2%` (−12.0 pp); `place_unknown` 5y jumped `23.3% → 53.1%`. |
| `activitePrincipaleNAF25Etablissement` | **Hair** | [`survival/build_cohort.py:164`](file:///home/antigravity/TheMarcoser/france-location-model/survival/build_cohort.py#L164) | Saved ONLY as `place_naf25_audit` for leakage documentation; never fed into models. | **Harmless (audit only)** | Verified absent from `survival/train_models.py` (guarded in `tests/test_leak_audit.py`). |
| `activitePrincipaleNAF25Etablissement` | **Hair (legacy)** | `pipeline/gender.py:16`, `analysis/gender.py:16`, `analysis/rank_arr.py` | Old scripts superseded by `survival/build_cohort.py` and `analysis/rank_arr_fix.py`. | **Legacy / superseded** | Flagged for archiving to `legacy/` in Mission 4. |
| `caractereEmployeurEtablissement` | **Beauty** | [`beauty/export_page.py:9`](file:///home/antigravity/TheMarcoser/france-location-model/beauty/export_page.py#L9-L11) & [`analysis/beauty_extract.py:91`](file:///home/antigravity/TheMarcoser/france-location-model/analysis/beauty_extract.py#L91) | Published `Employer` (`79.5%` 3y / `67.3%` 5y) vs `No staff` (`56.0%` / `40.2%`) survival rows on `site_beauty/index.html` (`surv` table). | **REAL LEAK (client-facing)** | **FIXED.** Removed `employer` and `non_employer` survival rows from `beauty/export_page.py` and rebuilt `site_beauty/data.json` + `site_beauty/index.html`. |
| `caractereEmployeurEtablissement` | **Beauty** | [`beauty/panel.py:8`](file:///home/antigravity/TheMarcoser/france-location-model/beauty/panel.py#L8) | Read into DataFrame, never used in any calculation. | **Harmless (unused)** | No leak. |
| `caractereEmployeurEtablissement` | **Beauty** | [`beauty/city_quality.py:19`](file:///home/antigravity/TheMarcoser/france-location-model/beauty/city_quality.py#L19) | `employer_share_active` computed strictly on `etat == 'A'` (today's active stock). | **Harmless (active stock only)** | No open-vs-closed comparison. |
| `caractereEmployeurEtablissement` | **Driving** | [`driving/panel.py:20,31`](file:///home/antigravity/TheMarcoser/france-location-model/driving/panel.py#L20-L31) | `a_emp_2026` computed strictly on `cl.isna()` (May 2026 active stock); `emp` saved to `sirene_units.parquet` but NOT used in `driving/survival.py`. | **Harmless (active stock only)** | Verified unused in `driving/survival.py`. |
| `caractereEmployeurEtablissement` | **Hair** | [`pipeline/sirene_cov.py:16`](file:///home/antigravity/TheMarcoser/france-location-model/pipeline/sirene_cov.py#L16), [`survival/build_cohort.py:182`](file:///home/antigravity/TheMarcoser/france-location-model/survival/build_cohort.py#L182) | `sirene_cov.py` counts May 2026 active employers; `build_cohort.py` saves `is_emp_stock_audit` strictly for audit. | **Harmless (stock / audit)** | Verified absent from `survival/train_models.py`. |
| `caractereEmployeurEtablissement` | **Hair (legacy)** | `pipeline/gender.py:31`, `analysis/gender.py:31`, `analysis/sirene_flows.py:19` | Legacy scripts not used by live pipeline. | **Legacy / superseded** | Flagged for `legacy/` in Mission 4. |
| `trancheEffectifsEtablissement` | **Driving** | [`driving/panel.py:42`](file:///home/antigravity/TheMarcoser/france-location-model/driving/panel.py#L42) | Stored in `sirene_units.parquet`, never used in any model or chart. | **Harmless (unused)** | Verified unused in `driving/survival.py`. |
| `has_coords` / `hasxy` / `noxy` | **Hair** | [`survival/build_cohort.py:129`](file:///home/antigravity/TheMarcoser/france-location-model/survival/build_cohort.py#L129), [`survival/train_models.py:674`](file:///home/antigravity/TheMarcoser/france-location-model/survival/train_models.py#L674), [`survival/score_address.py:74-83`](file:///home/antigravity/TheMarcoser/france-location-model/survival/score_address.py#L74-L83) | Excluded as predictor; street models evaluated strictly within `has_coords == 1` with Prentice–Pyke prior correction. | **Clean (already mitigated)** | Verified; guarded in `tests/test_leak_audit.py`. |
| `has_coords` / `hasxy` / `noxy` | **Beauty** | [`beauty/survival_micro.py:45,51`](file:///home/antigravity/TheMarcoser/france-location-model/beauty/survival_micro.py#L51) | Previously defined dead variable `noxy` (unused in `base`), restricted to `coh[coh.hasxy]`. | **Clean (minor hygiene)** | Removed unused `noxy` variable; guarded in `tests/test_leak_audit.py`. |
| `has_coords` | **Driving** | [`driving/survival.py:18`](file:///home/antigravity/TheMarcoser/france-location-model/driving/survival.py#L18) | Evaluated strictly on geocoded openings `k[k.x.notna()]`. | **Clean** | Verified; removed dead `comp1k_c` median fill. |
| `is_nd_masked` (`[ND]`) | **Beauty** | [`beauty/survival_micro.py:24-26`](file:///home/antigravity/TheMarcoser/france-location-model/beauty/survival_micro.py#L24-L26) | `enseigne1Etablissement` and `denominationUsuelleEtablissement` did not strip `"[ND]"` before building `named`. | **Minor bug / hygiene** | **FIXED.** Explicitly strip `"[ND]"` before building `named`/`nails`. |
| `is_nd_masked` (`[ND]`) | **Hair** | [`survival/build_cohort.py:150-152`](file:///home/antigravity/TheMarcoser/france-location-model/survival/build_cohort.py#L150-L152) | `has_enseigne` did not strip `"[ND]"` (zero impact inside geocoded sample since geocoded rows have `0.00%` `[ND]`, but biased un-geocoded diagnostics). | **Minor bug / hygiene** | **FIXED.** Explicitly strip `"[ND]"` in `survival/build_cohort.py`. |
| `sexeUniteLegale` | **Hair** | [`survival/build_cohort.py:175-177`](file:///home/antigravity/TheMarcoser/france-location-model/survival/build_cohort.py#L175-L177) | Mapped `[ND]` → `U`, used inside geocoded cohorts where `U` is `0.03%` open vs `0.03%` closed. | **Clean inside geocoded sample** | Verified zero `[ND]` leakage inside geocoded sample. |
| `activitePrincipaleRegistreMetiersEtablissement` | **Hair & Beauty** | `survival/build_cohort.py:162`, `analysis/beauty_extract.py:95-106`, `beauty/survival_micro.py:22`, `beauty/city_quality.py:12` | Splits brick-and-mortar shops (`9602AA`/`9602BA`) from home/mobile (`9602AB`/`9602BB`). | **CLEAN (fixed at registration)** | Fill gap is only `+0.6 pp` (Hair) and `+1.0 pp` (Beauty). |
| `categorieJuridiqueUniteLegale` | **All 3 studies** | `survival/build_cohort.py:168`, `analysis/beauty_extract.py:134`, `beauty/survival_micro.py:28`, `driving/panel.py:13` | Splits sole traders (`1000`) from companies. | **CLEAN (immutable at founding)** | Converting EI → SARL/SAS issues a new SIREN under French commercial law. |
| **Temporal look-ahead** (non-SIRENE) | **Beauty** | [`beauty/survival_micro.py:38-49`](file:///home/antigravity/TheMarcoser/france-location-model/beauty/survival_micro.py#L38-L55) | Used 2019 town stocks (`ld_b2019`, `ret2019`, `food2019`, `gap19`) on **2016–2018 training openings**, imputed medians across train+test, and omitted `random_state` on HGB. | **REAL LOOK-AHEAD LEAK** | **FIXED.** Replaced with point-in-time `2016` stocks for 2016–18 train and `2019` stocks for 2019–21 test, removed `town_gap` (`gap19`) look-ahead, fit median imputation strictly on train, set `random_state=0`. |
| **Temporal look-ahead** (non-SIRENE) | **Driving** | [`driving/survival.py:18-35`](file:///home/antigravity/TheMarcoser/france-location-model/driving/survival.py#L18-L39) | Used 2019 town stock (`a_2019`) on **2013–2018 training openings**, used **Dec 2026 official register `cps`** (`cand/reg` of 2026 survivors!) as a survival predictor, and imputed medians across train+test. | **REAL LOOK-AHEAD LEAK** | **FIXED.** Replaced `a_2019` with exact day-level point-in-time town stock (`a_pit`), removed the 2026 register `cps` row, and fit median imputation strictly on train. |

---

## 4. Before / After Impact Summary (Mission 1 Fixes)

| Study & Metric | File / Page Key | Before (Leaked) | After (Clean) | Delta & Explanation |
|---|---|---:|---:|---|
| **Beauty site — Employer / No staff survival** | `site_beauty/data.json` → `surv` | `79.5%` / `56.0%` (3y); `67.3%` / `40.2%` (5y) | **Removed** | Immortal-time leak (`caractereEmployeur` is end-of-life status). |
| **Beauty site — Hair comparison (`96.02A`) Home 3y / 5y survival** | `site_beauty/data.json` → `surv[2]` (`a3`, `a5`) | `72.8%` / `61.2%` | **`64.3%` / `49.2%`** | **−8.5 pp (3y), −12.0 pp (5y).** Removing NAF25-first (`96.21G`/`96.21H`) stopped pulling active unknown-RM survivors out of `place_unknown` (whose 5y survival rose `23.3% → 53.1%`). |
| **Beauty site — Hair comparison (`96.02A`) Shop 3y / 5y survival** | `site_beauty/data.json` → `surv[1]` (`a3`, `a5`) | `85.2%` / `74.7%` | **`85.5%` / `75.3%`** | `+0.3 pp` / `+0.6 pp` once classified strictly by Craft Register `9602AA` matching `9602BA`. |
| **Beauty micro-survival AUC (`+ town` / `+ micro`)** | `site_beauty/data.json` → `micro.auc`, `micro.auc_gb` | Logit `0.573` / `0.571`; GB `0.572` / `0.572` (unseeded) | **Logit `0.584` / `0.584`; GB `0.585` / `0.586`** (`random_state=0`) | Removing 2019 stock look-ahead on 2016–18 train eliminated the spurious reverse-causal `ld_b2019` coefficient (`+0.478 → +0.035`), improving true OOS generalization (`+0.011` logit, `+0.013` GB). Type-only (`0.571`) and micro-only (`0.521`) unchanged. |
| **Driving survival AUC (`+ town` / `+ 1 km` / `+ register cps`)** | `site_driving/data.json` → `surv.auc` | Logit `0.634` / `0.635` / `0.636`; GB `0.622` / `0.623` / `0.626` | **Logit `0.643` / `0.642`** (`cps` removed); **GB `0.628` / `0.629`** | Exact same reverse-causality mechanism: replacing `a_2019` on 2013–18 train with exact day-level `a_pit` improved OOS logit AUC (`0.634 → 0.643`). Removed 2026 survivor-register `cps` row. Type-only (`0.634`) unchanged. |

## Mission 1 Gate Verdict

**PASSED (2026-12-09).** Every snapshot field across all three studies has been audited via [`tools/leak_audit.py`](file:///home/antigravity/TheMarcoser/france-location-model/tools/leak_audit.py), traced to every script, and every real leak fixed and rebuilt through its export script. Automated regression tests in [`tests/test_leak_audit.py`](file:///home/antigravity/TheMarcoser/france-location-model/tests/test_leak_audit.py) pass (`python3 -m pytest -q tests`).

