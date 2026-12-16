# Unverified Items & Open Work (Post–Round 3)

**Date:** 2026-12-14  
**Branch:** `review/round3` → `staging`

This file records what **was resolved during Round 3** and what **genuinely remains unverified or outside open public data** after Round 3.

---

## Closed in Round 3 (Previously Open in Round 2)

1. **Historical INSEE Census & Income Vintages (`2016`–`2019`) in Backtests — CLOSED (Mission 2):** Downloaded official INSEE `RP 2016`, `RP 2019`, `RP Logement 2012/2017`, `Filosofi 2016/2018/2019`, and COG 2025 commune merger crosswalk (`data/raw/insee_hist/`, 17 MB), rebuilt all backtests, survival splits, and browser `#lab` datasets strictly `<= cut-off` (`docs/review/VINTAGE_BACKTESTS_M2.md`), and enforced `VintageLeakError` in `locmodel/features.py` + `tests/test_locmodel.py`.
2. **Field-Checked 2026–2028 Catalysts, City Profiles & Source URLs — CLOSED (Mission 3):** Audited all 60 external claims live on 2026-12-14 (`docs/review/CATALYSTS.md`), updated Beauty shortlist tiers (`Aulnay-sous-Bois` Recommended→Conditional after SGP Nov 2026 Line 16 slip to 2029; `Le Blanc-Mesnil` Downgraded→Conditional on Line 16 2028 terminus), replaced dead/AI/broker Hair URLs with live official public links, and corrected Driving's 2026 inspector count (`80` exam posts opened vs `150` union demand).
3. **Sole-Trader Move & Handover Rules — VALIDATED VIA OFFICIAL INSEE `StockEtablissementLiensSuccession` (Mission 6):** Cross-validated 160,410 sole traders (`106,072` closures) against INSEE's official 01 Dec 2026 predecessor–successor register (`data/raw/sirene/liens_succession_3naf.parquet`) + live BODACC sole-trader sample (`docs/review/SOLE_TRADER_VALIDATION_M6.md`): `91.2%–95.4%` of sole-trader moves and `19×–55×` enrichment of same-address handovers confirmed; sole-trader 3y survival agrees within `−1.0` to `+0.6 pp` of official `LiensSuccession` alone.
4. **Unified `locmodel/` Shared Engine & YAML Configs — CLOSED (Mission 4):** All three studies rebuild via `python3 -m locmodel build <driving|beauty|hair|all>` from `configs/{driving,beauty,hair}.yaml`, matching all 29 `NUMBERS.md` ledger targets at `diff = 0.0000`, with superseded scripts archived in `legacy/`.
5. **Pre-Registered Model Upgrades (Rule 8) — CLOSED (Mission 5):** Tested all 4 candidates (`IRIS gravity`, `département REML random effects`, `Poisson/NB2 exposure count GLMs for towns < 20k`, `pooled multi-window growth`) in `docs/review/MODEL_TESTS.md`; 0/4 beat incumbents under Rule 8 and all results (including losers) are documented.

---

## Still Open / Unverified After Round 3

### 1. Prefecture Driving-Exam Slot Allocations (`RDVPermis`)
- **What is missing:** Prefecture-level exam-slot allocation rules for newly approved driving schools (`RDVPermis` quotas and local *Bureau Éducation Routière* backlog wait times by département) are not published in open structured datasets. High candidate demand per existing school does not guarantee year-one exam-slot throughput for a new entrant.
- **How to settle before a client decision:** Direct inquiry to the local prefecture's *Bureau Éducation Routière* (BER) and local trade syndicate (`Mobilians` / `UNIDEC`) in the target département before signing a lease.

### 2. Street-Level Commercial Lease Rents, Key Money & Pedestrian Footfall
- **What is missing:** Public open datasets cover only indicative *residential* apartment rents (`Carte des loyers 2023`, commune level) and SIRENE/BPE point counts. Actual micro-street commercial rents (€/m²/yr), *droit au bail* / *pas-de-porte*, storefront visibility, haircut/lesson pricing, and pedestrian counts are not publicly available nationwide.
- **Impact:** Confirmed by our survival models across all three trades — public data caps business-level 3-year survival AUC at `~0.60–0.70` (`location alone ~0.54–0.60`). The remainder is site- and operator-specific.
- **How to settle:** On-site feasibility audit (commercial lease comparables, footfall counts, pricing mystery-shopping, local Google Maps review audit).

### 3. INPI RNE Authenticated Sole-Trader Closure Motives (Voluntary Exit vs Financial Distress)
- **What is missing:** Live check on 2026-12-14 confirmed `registre-national-entreprises.inpi.fr/api/companies/{siren}` returns **`HTTP 401 Unauthorized`** (requires an INPI account & OAuth token), `data.inpi.fr` returns `HTTP 403`, `recherche-entreprises.api.gouv.fr` explicitly omits predecessor–successor links and non-diffusible sole traders, and no open bulk RNE dump exists on `data.gouv.fr`.
- **Exact remaining gap:** While INSEE `StockEtablissementLiensSuccession` validates `91%–95%` of sole-trader moves and confirms `19×–55×` handover enrichment (Mission 6), it cannot separate *voluntary retirement / career switch* from *financial distress* among the `75%–95%` of sole-trader clean closures that never appear in BODACC, nor confirm whether the remaining `~52%–72%` of same-address sole-trader handovers without a formal INSEE `continuiteEconomique` flag were informal lease re-lets vs undeclared goodwill sales.
- **How to settle:** Register an INPI RNE API account (free under French public-data licence, requires OAuth login) and pull formal `radiation` / `cessation` event codes on a sample of sole-trader closures.

### 4. Historical BPE Vintages (Pre-2025 Equipment Counts) & Non-Vintage Static Geo Proxies
- **What is missing:** INSEE's historical `BPE` archives (`2016`/`2019`) were not downloaded in raw form; in Mission 2, pre-cut-off equipment densities (`physio`, `derm`, `clothes`, `hyper`, `lycees`, `higher`, `stations`, `apprent`, `ftravail`, `ltour`) were reconstructed strictly point-in-time from the 43.3M-row SIRENE establishment stock (`dateCreation < cut-off` and not closed before cut-off). Correlation against BPE 2025 is high (`0.72–0.92` for retail/physio/higher-ed), lower for public schools/stations (`0.42–0.58`) where SIRENE head-office vs campus coding differs from BPE.
- **How to settle:** Download INSEE archived `BPE 2016` and `BPE 2019` ZIPs from `insee.fr` if exact BPE-series backtesting is ever needed (low expected impact given Driving's `2019→2026` growth `ρ = 0.67` was unchanged under vintage SIRENE proxies).

### 5. Hair Site (`site/`) Automated Vercel Preview Integration
- **What is unverified:** GitHub commit statuses on `staging` show live automated Vercel preview deployments for `beauty-salons-france` (`site_beauty/`) and `driving-schools-france` (`site_driving/`), but no Vercel GitHub integration is attached to `site/` (Hair).
- **How to settle:** Confirm how `site/` is hosted/deployed (separate Vercel project or manual push) and visually inspect `site/index.html` locally (`python3 -m http.server` inside `site/`) before merging `staging` → `main`.

### 6. Time-Decay of Live Catalyst Timetables (Post–December 2026)
- **What is unverified:** All 60 external catalyst/profile URLs were verified live on **2026-12-14** (`docs/review/CATALYSTS.md`), including Société des Grands Projets' November 2026 Grand Paris Express schedule and SYTRAL's Summer 2027 T10 schedule. Infrastructure timelines in France slip frequently; these notes should be re-checked before any client capital commitment in 2027+.
