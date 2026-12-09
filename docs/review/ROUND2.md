# Round 2 Econometric, Data-Integrity & Follow-Through Audit

**Date:** 2026-12-09  
**Branch:** `review/round2` → merged into `staging` (branched from `origin/claude/dreamy-hamilton-a7fm50` `e4db7c7`, ancestor `9583090` verified)  
**Scope:** Missions 0–5 completed in strict gated order across all three studies — Hairdressers & Barbershops (`96.02A`), Beauty Salons (`96.02B`), and Driving Schools (`85.53Z`).  
**Automated Gate:** `python3 -m pytest -q tests` (**25/25 passing**) and `python3 tools/check_page_numbers.py` (**1,330/1,330 page-number, source-of-truth, bootstrap-interval, lab-column, and hygiene checks passing**).

Supporting ledgers in `docs/review/`:
- [`NUMBERS.md`](NUMBERS.md) — before/after ledger for every headline metric
- [`LEAKS.md`](LEAKS.md) — complete `field × study × use → verdict` table (28 SIRENE snapshot & derived fields)
- [`COMPETING_RISKS.md`](COMPETING_RISKS.md) — Beauty & Driving competing-risks decomposition + live BODACC court validation
- [`CLIENT_CHANGES.md`](CLIENT_CHANGES.md) — every client-visible change by study, page section, and place
- [`HAIR_AUDIT_M4.md`](HAIR_AUDIT_M4.md) — strictly pre-2019 Hair backtest, held-out LODO Bresnahan–Reiss comparison, pickle removal, and legacy archive
- [`UNCERTAINTY_M5.md`](UNCERTAINTY_M5.md) — département-clustered bootstrap 80% rank intervals across all three studies + Driving shortlist
- [`UNVERIFIED.md`](UNVERIFIED.md) — items not verified (missing older census vintage, field-checked catalysts, prefecture exam quotas, Missions 6–7)

---

## Top 10 Findings Ranked by Impact on Client Decisions

### 1. One-third of Beauty & Driving "closures" are moves or business sales — reversing the Beauty survival headline
- **Client impact:** Beauty previously told founders *"fewer than 6 in 10 last 3 years"* (`58.5%` / `43.1%` at 5y) and Driving reported `88% vs 66%` (`84.7% vs 64.9%` unfiltered). Both counted relocations and same-address handovers as business failures.
- **Evidence:**
  - Command: `python3 tools/competing_risks.py && python3 tools/validate_bodacc_all.py`
  - Files: `tools/competing_risks.py`, `tools/validate_bodacc_all.py`, `data/derived/beauty/competing_risks.json`, `data/derived/driving/competing_risks.json`, `data/derived/beauty/bodacc_validation.json`, `data/derived/driving/bodacc_validation.json`
  - Numbers: **Beauty (`96.02B`)** — `33.0%` of closures are moves (`28.9%`) or handovers (`4.1%`; `40.1%` for companies, `42.0%` for shops). Live BODACC validation (`n = 794` RCS companies): `56.5%` of handovers have official court-published business sales (`vente`) vs `11.5%` on clean closures (`4.9×`, median sale price €20,000); moves show `4.0%` liquidations vs `19.0%`. Headline economic 3y/5y survival rises to **All `73.0%`/`62.6%`**, **Shop `83.5%`/`75.6%`**, **Home `73.8%`/`62.5%`**, **Company `87.6%`/`79.7%`**, **Sole `70.1%`/`59.1%`**. **Driving (`85.53Z`)** — `31.9%` of closures are moves (`24.3%`) or handovers (`7.6%`). Live BODACC (`n = 783` RCS companies): `55.5%` `vente` on handovers vs `8.5%` on clean closures (`6.5×`, median €27,500); moves show `4.5%` liquidations vs `31.0%`.
- **Status:** **Fixed** and propagated to `site_beauty/` and `site_driving/` via export scripts (`1e0c5a1`).

### 2. Driving headline survival KPI (`88% vs 66%`) suffered from BAN geocoding selection bias on top of move/handover inflation
- **Client impact:** `driving/survival.py` filtered `k[k.x.notna()]` *before* computing headline company vs sole-trader survival, omitting un-geocoded historical closures (`87.8%` geocoded vs `84.7%` unfiltered strict company survival) while treating moves/handovers as failures.
- **Evidence:**
  - Command: `python3 driving/survival.py && python3 driving/export_page.py`
  - Files: `driving/survival.py`, `data/derived/driving/survival.json`, `site_driving/data.json` (`facts.surv_c`, `facts.surv_s`, `surv.form`)
  - Numbers: Computing `form` on all `n = 18,631` unfiltered mainland openings (`9,968` companies, `8,663` sole traders) with economic survival gives **`91.7%` (92%) vs `75.6%` (76%)** (unfiltered raw SIRET `84.7% vs 64.9%`).
- **Status:** **Fixed** and rebuilt onto `site_driving/` (`1e0c5a1`, `40e8f30`).

### 3. Driving shortlist binary cutoffs make `#4 Argenteuil` and Conditional `#8–10` borderline under département resampling
- **Client impact:** While all **10/10** raw forecast leaders stay in the top 20 across ≥80% of département resamples, only **6/10** shortlist leaders stay in the shortlist top 20. Clients choosing among the 4 "Recommended" cities should know that `#1 Marseille 3e` (`#1–2`, `91.0%` Recommended), `#2 Ivry-sur-Seine` (`#2–4`, `94.5%`), and `#3 Sarcelles` (`#2–14`, `84.0%`) are solid, whereas **`#4 Argenteuil`** (`#3–30+` shortlist, `#13–45` forecast, `67.5%` Recommended) sits on a binary cutoff cliff.
- **Evidence:**
  - Command: `python3 tools/rank_bootstrap.py`
  - Files: `tools/rank_bootstrap.py`, `data/derived/rank_bootstrap.json`, `driving/export_page.py`, `site_driving/template.html`, `docs/review/UNCERTAINTY_M5.md`
  - Numbers: `B = 200` département resamples refitting all 5 variants + bootstrapped median cutoffs. Hair (`10/10`), Beauty (`10/10`), and Driving raw forecast (`10/10`) are all stable; Driving shortlist is `6/10`.
- **Status:** **Fixed (surfaced directly on all three sites)** with separate 80% département-bootstrap intervals (`3768450`).

### 4. Reverse-causality look-ahead in Beauty & Driving survival models (`ld_b2019` and `a_2019` on pre-2019 training openings)
- **Client impact:** Using 2019 town stocks as predictors for 2013–18 / 2016–18 openings poisoned logistic regression because 2019 stock counts include the survivors of the training cohort itself — distorting coefficients and lowering out-of-sample AUC.
- **Evidence:**
  - Command: `python3 beauty/survival_micro.py && python3 driving/survival.py`
  - Files: `beauty/survival_micro.py`, `driving/survival.py`, `docs/review/LEAKS.md`
  - Numbers: In **Beauty**, replacing `ld_b2019` with point-in-time `2016`/`2019` stock collapsed the spurious reverse-causal coefficient from **`+0.478 → +0.035`** and lifted strict OOS AUC from `0.573 → 0.584` (logit) / `0.572 → 0.586` (GB); on economic survival, AUC rose to `0.600` (type only) / `0.601` (+town, proving the earlier `+0.013` town lift was residential mobility!). In **Driving**, replacing `a_2019` with exact day-level `a_pit` and removing the 2026 survivor-register `cps` row raised OOS AUC from `0.634 → 0.643` (strict) and `0.655 → 0.666` (economic).
- **Status:** **Fixed** (`1ceff13`, `1e0c5a1`).

### 5. Immortal-time and NAF25 leaks still lived on the Beauty site (`Employer` survival row & Hair comparison bars)
- **Client impact:** `site_beauty/` still showed `Employer` (`79.5%`) vs `No staff` (`56.0%`) from end-of-life `caractereEmployeurEtablissement` (immortal-time bias) and used NAF25 (`96.21G`/`96.21H`, populated on 100% open vs 5.7% closed) for the Hair comparison bars, inflating Hair home raw 5y survival by `+12.0 pp` (`61.2%` vs clean RM `49.2%`).
- **Evidence:**
  - Command: `python3 tools/leak_audit.py && python3 analysis/beauty_extract.py && python3 beauty/export_page.py`
  - Files: `tools/leak_audit.py`, `analysis/beauty_extract.py`, `beauty/export_page.py`, `docs/review/LEAKS.md`
  - Numbers: Leak detector audited 28 fields across `96.02A` (`n = 54,155`), `96.02B` (`n = 70,860`), `85.53Z` (`n = 11,262`). Employer rows removed; Hair comparison bars switched to clean RM-only economic survival (`84.0%`/`76.5%` all, `92.9%`/`87.5%` shop, `78.5%`/`68.9%` home).
- **Status:** **Fixed** (`1ceff13`, `1e0c5a1`).

### 6. Strictly pre-2019 Hair backtest proves May 2026-fitted "room" inflated growth correlation by 2–3×
- **Client impact:** Evaluating 2019 market "room" with a density model fitted on May 2026 counts leaked 2019–2026 growth into the benchmark (`ρ = +0.287`, CI `[+0.141, +0.409]`). Refitting strictly on 1 Jan 2019 SIRENE stock + 2019 high-street counts proves "room" alone does **not** reliably predict future net growth or survival.
- **Evidence:**
  - Command: `python3 analysis/backtest_hair_pre2019.py`
  - Files: `analysis/backtest_hair_pre2019.py`, `data/derived/analysis/backtest_hair_pre2019.json`, `docs/review/HAIR_AUDIT_M4.md`
  - Numbers (141 markets, 2019→24 net growth & 2019–21 3y econ survival): `room_pit2019_slow_demo` growth `ρ = +0.097` (dep boot 95% CI `[-0.043, +0.274]`), surv `+2.5 pp`; `room_pit2019_no_census23` (zero 2023 census vars) growth `ρ = +0.133` (`[-0.084, +0.356]`), surv `+0.6 pp`; `past_surv_pre2019_only` surv **`+8.9 pp`** (`ρ = +0.252`, CI `[+0.058, +0.408]`); `composite_strict_pre2019` growth **`+7.0 pp`** (`ρ = +0.187`, CI `[+0.040, +0.358]`) and surv **`+5.2 pp`**.
- **Status:** **Fixed (audited & documented; confirms Hair site warning that room alone does not predict survival/openings)** (`c9dfacc`).

### 7. Held-out LODO comparison resolves the two Hair entry-threshold models (`br_v2.py` decisively beats unweighted 5 km)
- **Client impact:** Clients saw two seemingly contradictory numbers (`~900` people within 5 km in `br.py` vs `~450` effective residents, then `850–920`/salon in `br_v2.py`). They differ because `br.py` weights every villager 0–5 km away at 100% (`λ₁ = 1`) and includes endogenous high-street retail (`lret`), whereas `br_v2.py` drops `lret` and estimates `λ₁ = 0.146` (`λ₂ = 0`).
- **Evidence:**
  - Command: `python3 tools/compare_br.py`
  - Files: `tools/compare_br.py`, `data/derived/model/br_comparison.json`, `docs/review/HAIR_AUDIT_M4.md`
  - Numbers (877 isolated markets, exact 86-département LODO): `br_v2_exact_nonlinear` (`LL = -1120.66`, `RMSE = 1.1408`) beats unweighted 5 km (`LL = -1170.61`, `RMSE = 1.2333`) by **`+49.94 LL`** (dep boot 95% CI `[+14.12, +81.61]`, significant under Rule 8) and beats endogenous `legacy_br_with_lret` (`LL = -1136.53`, `RMSE = 1.1719`) by `+15.86 LL` without invalid retail controls.
- **Status:** **Fixed (reconciled in plain English; `br_v2.py` confirmed as authoritative on `site/index.html`)** (`c9dfacc`).

### 8. Hair's weight-choice range is ~3× wider than its regional-sampling range (now explicitly separated on `site/`)
- **Client impact:** Hair's `rank_p10–rank_p90` varied factor weights on fixed data (`width ~25` ranks across top 30), which clients could mistake for statistical noise. Separating it from the département-bootstrap 80% interval (`width 8.0` ranks, `10/10` top-10 staying top-20; `Paris 15e #1–2`, `Rennes #1–2`) shows that investor priorities — not sampling noise — drive most of the rank spread.
- **Evidence:**
  - Command: `python3 tools/rank_bootstrap.py && python3 analysis/export_bootstrap_hair.py`
  - Files: `tools/rank_bootstrap.py`, `analysis/export_bootstrap_hair.py`, `site/index.html`, `site/data.json`, `docs/review/UNCERTAINTY_M5.md`
- **Status:** **Fixed** (`3768450`).

### 9. Clean-clone reproducibility bug in `beauty/final_rank.py` + automated 1,330-check page drift guard
- **Client impact:** `beauty/final_rank.py` omitted `b_2023`, `b_2026`, `g2326`, causing `beauty/shortlist.py` to crash on a clean rebuild. Fixing it and adding an automated CI checker (`tools/check_page_numbers.py`) guarantees that numbers on `site/`, `site_beauty/`, `site_driving/`, `lab.json`, and `social/posts/legendes.md` can never silently drift from derived files again.
- **Evidence:**
  - Command: `python3 tools/check_page_numbers.py && python3 -m pytest -q tests`
  - Files: `beauty/rank_cities.py`, `beauty/final_rank.py`, `tools/check_page_numbers.py`, `tests/test_page_checker.py`
  - Numbers: Re-running the deterministic Beauty 5-variant ensemble kept top-10 membership 100% identical (minor within-top-10 swaps: Pantin `#4→#3`, Lyon 7e `#3→#4`; Roubaix `#9→#8`, Marseille 3e `#10→#9`, Lyon 5e `#8→#10`; zero shortlist changes). Automated CI guard now passes **1,330/1,330** checks.
- **Status:** **Fixed** (`1e0c5a1`, `40e8f30`, `3768450`).

### 10. Removed insecure/opaque scorer pickle (`scorer_artifacts.pkl`) and archived 29 dead scripts to `legacy/`
- **Client impact:** Engineering reliability and auditability: `survival/score_address.py` no longer depends on a binary Python pickle (now loads transparent `scorer_params.json` + `scorer_hs_points.parquet` with exact parity on Toulouse 31000: `96.3% / 90.4% / 93.6% / 62.7`), and 29 dead/leaked scripts were moved to `legacy/` after verifying byte-for-byte Hair live-site reproduction from `b7721f8`.
- **Evidence:**
  - Command: `python3 survival/score_address.py --demo && python3 -m pytest -q tests/test_hair_m4.py`
  - Files: `survival/score_address.py`, `data/derived/survival/scorer_params.json` (`445 KB`), `data/derived/survival/scorer_hs_points.parquet` (`10.9 MB`), `legacy/README.md`, `tests/test_hair_m4.py`
- **Status:** **Fixed** (`c9dfacc`).

---

## Commit Ledger (`review/round2`)

| Commit | Summary & Metric Effect |
|---|---|
| `432b51a` | **Mission 0:** Reproduced and logged all 14 baseline headline metrics across Hair, Beauty, and Driving (`docs/review/NUMBERS.md`). |
| `1ceff13` | **Mission 1:** Built `tools/leak_audit.py` (28 fields × 3 studies) & `docs/review/LEAKS.md`; removed Beauty employer & Hair-NAF25 leaks (`61.2% → 49.2%` raw Hair home 5y), fixed Beauty `ld_b2019` (`coef +0.478 → +0.035`, OOS AUC `0.573 → 0.584`) and Driving `a_2019`/`cps` (`OOS AUC 0.634 → 0.643`), stripped `[ND]` in Hair `build_cohort.py`. |
| `1e0c5a1` | **Mission 2:** Built reusable `tools/competing_risks.py` + live BODACC validator (`tools/validate_bodacc_all.py`: Beauty `56.5%` & Driving `55.5%` `vente` on handovers); Beauty 3y/5y survival `58.5%/43.1% → 73.0%/62.6%` (`AUC 0.571 → 0.600`, town lift collapses `+0.013 → +0.001`), Driving unfiltered economic survival `88%/66% → 92%/76%` (`AUC 0.634 → 0.655/0.666`); fixed `beauty/final_rank.py` `g2326` bug. |
| `40e8f30` | **Mission 3:** Built `tools/check_page_numbers.py` (1,055 checks in CI), rebuilt `site_beauty/lab.json` & `site_driving/lab.json`, audited all 10 Hair city profiles, 20 Beauty field notes, and `social/posts/legendes.md`, refined Driving `#survival` prose, wrote `docs/review/CLIENT_CHANGES.md`. |
| `c9dfacc` | **Mission 4:** Refit strictly pre-2019 Hair room backtest (`growth ρ +0.287 leaky → +0.097/+0.133 strict`), ran 86-dep LODO BR comparison (`br_v2` beats raw 5 km by `+49.94 LL`, CI `[+14.1, +81.6]`), replaced `scorer_artifacts.pkl` with JSON+Parquet (exact parity `96.3%`), verified byte-for-byte Hair reproduction from `b7721f8`, archived 29 dead scripts to `legacy/`. |
| `3768450` | **Mission 5:** Built `tools/rank_bootstrap.py` (`B=200` département resamples across all 3 studies + Driving shortlist: Hair `10/10`, Beauty `10/10`, Driving rank `10/10`, Driving shortlist `6/10`), wired 80% intervals into all 3 sites via export scripts, extended `check_page_numbers.py` to 1,330 checks and `pytest` to 25 tests. |

---

## Clean-Clone Reproduction Commands

Install dependencies (Python 3.12):
```bash
pip install -r requirements.txt
```

### 1. Shared Audits, Competing Risks & Rank Bootstrap
```bash
python3 tools/leak_audit.py
python3 tools/competing_risks.py
python3 tools/validate_bodacc_all.py   # requires network access to bodacc-datadila.opendatasoft.com
python3 tools/compare_br.py
python3 tools/rank_bootstrap.py
```

### 2. Hairdressers & Barbershops (NAF 96.02A — `site/`)
```bash
python3 survival/build_cohort.py
python3 survival/build_features.py
python3 survival/train_models.py
python3 survival/score_address.py --demo
python3 pipeline/model_v2.py
python3 pipeline/br_v2.py
python3 analysis/rank_arr_fix.py
python3 analysis/backtest_hair_pre2019.py   # writes room_pit2019.parquet, read by rank_v2.py
python3 analysis/rank_v2.py
python3 analysis/update_site_v2.py
# Note: analysis/edit_v2_plain.py patches pre-patch site/index.html (commit b7721f8) once:
#   git show b7721f8:site/index.html > site/index.html && python3 analysis/edit_v2_plain.py
python3 analysis/export_bootstrap_hair.py
```

### 3. Beauty Salons (NAF 96.02B — `site_beauty/`)
```bash
python3 analysis/beauty_extract.py
python3 beauty/panel.py
python3 beauty/backtest.py
python3 beauty/robust.py
python3 beauty/survival_micro.py
python3 beauty/rank_cities.py
python3 beauty/final_rank.py
python3 beauty/shortlist.py
python3 beauty/export_lab.py
python3 beauty/export_page.py
```

### 4. Driving Schools (NAF 85.53Z — `site_driving/`)
```bash
python3 driving/panel.py
python3 driving/build_feats.py
python3 driving/models.py
python3 driving/backtest.py
python3 driving/survival.py
python3 driving/rank.py
python3 driving/shortlist.py
python3 driving/export_lab.py
python3 driving/export_page.py
```

### 5. Automated Verification Gate (identical to `.github/workflows/checks.yml`)
```bash
python3 -m pytest -q tests
python3 tools/check_page_numbers.py
find . -path ./.git -prune -o -type f -size +100M -print
grep -rniE "gemini|openai|chatgpt|anthropic|claude|antigravity|gpt-[0-9]" site/index.html site_beauty/index.html site_driving/index.html social/posts/legendes.md
```
