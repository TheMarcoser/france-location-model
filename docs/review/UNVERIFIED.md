# Unverified Items & Open Work (Round 2)

**Date:** 2026-12-09  
**Branch:** `review/round2` → `staging`

Everything below was either impossible to verify from the data committed in this repository or deliberately deferred so Missions 0–5 could be finished completely and verified end-to-end. For every item, we list the exact data, external access, or engineering work needed to settle it.

---

## 1. Historical INSEE Census & Income Vintages (2016–2019) in Backtests
- **What is unverified:** `data/raw/insee/` contains only **RP 2023** (`base_cc_evol_struct_pop_2023`), **Filosofi 2023**, and **IRIS 2022**. Consequently, the 2016→2019 and 2019→2023 historical backtests in Beauty (`beauty/backtest.py`), Driving (`driving/backtest.py`), and Hair Spec A (`analysis/backtest_hair_pre2019.py`) pair point-in-time historical SIRENE stocks with 2023 commune demographics/income (slow-moving structural covariates, not outcome variables).
- **Mitigation already tested:** In Hair Mission 4, we added Spec B (`room_pit2019_no_census23`) with **zero 2023 census/income features** (2019 SIRENE stock + 2019 high-street counts + physical geography + 2019 population only), confirming the exact same conclusion (`ρ = +0.133`, 95% CI `[-0.084, +0.356]`).
- **What settles it:** Download historical INSEE commune census files (`base_cc_evol_struct_pop_2016`, `base_cc_evol_struct_pop_2018`, `FILOSOFI_CC_2016`/`2018`) from `insee.fr`, harmonize commune mergers (`COG 2025`), and re-run `beauty/backtest.py`, `driving/backtest.py`, and `analysis/backtest_hair_pre2019.py` with strictly vintage-matched demographics.

## 2. Field-Checked 2026–2028 Local Catalysts & City Profile Sources
- **What is unverified:** Hand-written catalyst claims and external news/municipality URLs in Beauty's 20 field notes (`beauty/shortlist.py`), Hair's 10 top city profiles (`analysis/edit_v2_plain.py` → `site/data.json`), and Driving's national test-wait box (`site_driving/template.html`) were checked for numerical consistency against derived files, **not** re-fetched live from municipal websites to verify whether 2026–2028 construction/transit timelines slipped.
- **What settles it:** Live web verification of each external URL in `site/data.json → cities`, `beauty/shortlist.py`, and `site_driving/template.html`, updating any delayed project dates before client publication.

## 3. Prefecture Driving-Exam Slot Allocations & Commercial Street Rents
- **What is unverified:**
  - **Driving schools:** Prefecture-level exam-slot allocation rules for newly approved driving schools (`RDVPermis` quotas) are not published in open structured datasets. A city with high candidate demand per existing school can still constrain a new entrant's year-one throughput if the local prefecture allocates minimal initial exam slots.
  - **All three studies:** Actual micro-street commercial rents (€/m²/yr), key money (`droit au bail`), and pedestrian footfall are not available in open datasets (only residential rent averages at commune level exist in `data/raw/other/`).
- **What settles it:** Local commercial brokerage listings / lease comps (SeLoger Bureaux & Commerces, LeBonCoin Pro) and direct inquiry to each département's *Bureau Éducation Routière* (BER) before signing a lease.

## 4. BODACC Coverage of Sole Traders (`EI` / Micro-Entrepreneurs)
- **What is unverified:** Official BODACC `vente` (business sale) and judicial liquidation validations (`survival/validate_bodacc.py`, `tools/validate_bodacc_all.py`) cover **RCS-registered companies** (`SARL`, `SAS`, `EURL`, `SASU`) because French micro-entrepreneurs rarely file *fonds de commerce* sales in BODACC. Move/handover accuracy for sole traders is inferred from the same SIRENE exact-SIREN / ≤25 m address-matching rules rather than direct court filings.
- **What settles it:** Cross-matching sole-trader handovers against *Registre National des Entreprises* (RNE / INPI) full establishment history events or municipal commercial-lease transfer records.

## 5. Mission 6 — Unified `locmodel/` Shared Library & YAML Configs
- **What is deferred:** Refactoring `pipeline/`, `analysis/`, `beauty/`, and `driving/` into a single shared `locmodel/` package (`panel`, `geo`, `features`, `validate`, `models`, `rank`, `export`) driven by `configs/*.yaml` was deliberately deferred until after Missions 0–5 passed and are reviewed on `staging`. Note that key reusable building blocks are already factored into `tools/leak_audit.py`, `tools/competing_risks.py`, `tools/validate_bodacc_all.py`, `tools/rank_bootstrap.py`, and `tools/check_page_numbers.py`, and all Mission 6 pytest invariants (stock identities, PLM non-double-counting, LODO fold separation, leak detector, `lab.json` columns) are already live in `tests/`.
- **What settles it:** Dedicated engineering PR building `locmodel/` + `configs/{hair,beauty,driving}.yaml` and proving numerical reproduction of `docs/review/NUMBERS.md` to ±0.005 before migrating the three study directories.

## 6. Mission 7 — Pre-Registered Candidate Model Upgrades (Rule 8)
- **What is deferred:** The four candidate model ideas in `docs/ANTIGRAVITY_ROUND2.md` §3 Mission 7 were not run in Round 2:
  1. Catchment/gravity accessibility from IRIS residents for PLM arrondissements and driving schools.
  2. Département random-effects models for Beauty & Driving (already tested for Hair in `pipeline/model_v2.py`).
  3. Count models with population exposure offset for small towns (`pop < 20k`).
  4. Pooled multi-window growth forecasting (stacking 2016→19, 2019→23, 2022→26 with period fixed effects).
- **What settles it:** Pre-register each experiment in `docs/review/MODEL_TESTS.md` (same units, same LODO folds, same window/cutoff, département-clustered bootstrap CI on metric difference excluding zero per Rule 8) and keep a challenger only if it strictly beats the incumbent.

## 7. Hair Site Live Vercel Deployment Check
- **What is unverified:** `gh api` statuses on `staging` show automated Vercel preview deployments for `beauty-salons-france` and `driving-schools-france`; no Vercel project status check is attached to `site/` (Hair) on this repository's GitHub commit statuses.
- **What settles it:** Confirm whether `site/` deploys via a separate Vercel project or manual deployment, and visually inspect `site/index.html` locally (`python3 -m http.server` from `site/`) before merging `staging` → `main`.
