# Round 3 Audit — Claims, Vintages, Live Catalysts, Shared Engine, Model Tests & Sole-Trader Validation

**Date:** 2026-12-14  
**Branch:** `review/round3` → merged into `staging` (branched from `origin/claude/dreamy-hamilton-a7fm50` `2d8082b`, containing `d1ab501` and `2d8082b`)  
**Scope:** **All 7 missions (Missions 0–6)** completed in strict gated order across all three studies — Hairdressers & Barbershops (`96.02A`), Beauty Salons (`96.02B`), and Driving Schools (`85.53Z`).  
**Automated Gate:** `python3 -m pytest -q tests` (**39/39 passing**), `python3 -m locmodel verify all` (**29/29 ledger targets reproduced at `diff = 0.0000`**), `python3 tools/check_page_numbers.py` (**1,330/1,330 checks passing**), zero files `> 100 MB`, zero AI-provider names in client files.

Supporting ledgers in `docs/review/`:
- [`CLAIMS.md`](CLAIMS.md) — 58-claim sentence-by-sentence audit across all 3 sites + social posts (Mission 1)
- [`VINTAGE_BACKTESTS_M2.md`](VINTAGE_BACKTESTS_M2.md) — strictly `<= cut-off` historical INSEE/SIRENE vintage backtest comparisons with paired département-bootstrap CIs (Mission 2)
- [`CATALYSTS.md`](CATALYSTS.md) — live 60-item external source, timetable & city-profile audit on 2026-12-14 (Mission 3)
- [`MODEL_TESTS.md`](MODEL_TESTS.md) — 4 pre-registered Rule 8 challenger-vs-incumbent model comparisons (Mission 5)
- [`SOLE_TRADER_VALIDATION_M6.md`](SOLE_TRADER_VALIDATION_M6.md) — independent validation of 160,410 sole traders against INSEE `StockEtablissementLiensSuccession` & DILA BODACC + INPI RNE access audit (Mission 6)
- [`NUMBERS.md`](NUMBERS.md) — headline metric ledger across Rounds 2 and 3
- [`CLIENT_CHANGES.md`](CLIENT_CHANGES.md) — complete log of every client-visible number, tier, URL, and prose change
- [`UNVERIFIED.md`](UNVERIFIED.md) — rewritten post-Round-3 register of remaining open items
- [`data/raw/SOURCES.md`](../../data/raw/SOURCES.md) — full raw dataset registry (URL, publisher, vintage, download date, licence)

---

## Top 10 Findings Ranked by Impact on Client Decisions

### 1. Live Société des Grands Projets (Nov 2026) calendar moved two Beauty shortlist cities between tiers
- **Client impact:** **Aulnay-sous-Bois** dropped out of Beauty's `Recommended` tier (`Recommended #4 → Conditional #11`) because Grand Paris Express Line 16 Phase 2 (`Aulnay–Val Francilia`) slipped from `2027–28` to **`2029`** (outside the `2026–2028` catalyst window) and ZAC Savigny was only created in Dec 2026. Conversely, **Le Blanc-Mesnil** rose from `Downgraded #15 → Conditional #8` because Line 16 Phase 1 terminates at `Parc du Blanc-Mesnil` in **`2028`** alongside ZAC Centre-Ville through 2028 (stays Conditional on income `< €20,000`). **Lyon 7e** stays `Recommended #2`, with SYTRAL updating T10 tram opening from late 2026 to **Summer 2027**. Beauty now recommends **5 cities**: Champigny-sur-Marne, Lyon 7e, Saint-Nazaire, Clichy, Créteil.
- **Evidence:**
  - Command: `python3 -m locmodel build beauty && python3 -m locmodel verify beauty`
  - Files: `docs/review/CATALYSTS.md` (§2), `configs/beauty.yaml` (`ranking.shortlist_catalysts`), `data/derived/beauty/shortlist.json`, `site_beauty/data.json` (`short`)
  - Sources: `https://www.grandparisexpress.fr/gpe-avance` (Nov 2026 calendar), `https://www.sytral-mobilites.fr/`
- **Status:** **Fixed** and rebuilt onto `site_beauty/` (`19ec434`).

### 2. Driving test-wait box contained a false national budget claim (`150` union demand vs `80` actual 2026 exam posts)
- **Client impact:** Driving's context callout (`#test-wait`) told founders *"The 2026 budget plans 150 more inspectors."* Official parliamentary records confirm **`150+`** was the SNICA-FO union / rejected amendment demand; the government actually opened **80** inspector exam posts in 2026 (after 108 in 2025), meaning prefecture exam-slot bottlenecks remain tighter than the page implied.
- **Evidence:**
  - Command: `python3 -m locmodel build driving --fast && python3 -m pytest -q tests/test_claims.py`
  - Files: `docs/review/CATALYSTS.md` (§3), `site_driving/template.html`, `site_driving/index.html`, `tests/test_claims.py:184-203`
  - Sources: National Assembly `17-15785QE` (June 2026), `17-13908QE` (Mar 2026), Senate `qSEQ260207507` (May 2026)
- **Status:** **Fixed** and regression-tested in `tests/test_claims.py` (`19ec434`).

### 3. Replacing 2023–2025 covariates with strictly `<= cut-off` historical INSEE vintages collapses Hair "room"-only lift to zero and trims Beauty growth `R²` by `1.3 pts` — while confirming core rankings hold
- **Client impact:** Removes all remaining post-cut-off covariate look-ahead from every historical backtest and interactive `#lab` across all three studies (using COG-2025 harmonised INSEE `RP 2016/2019`, `Logement 2012/2017`, `Filosofi 2016/2018/2019`, and point-in-time SIRENE `< cut-off`, 45/45 PLM arrondissements).
  - **Hair:** `"Room"`-only 2019→21 survival spread drops from `+2.5 pts` → **`+0.3 pts` (`90.8% vs 90.6%`, n.s.)** and 2019→24 growth `ρ` drops from `+0.097` → **`+0.044` (n.s.)** — proving cross-sectional density gaps alone have zero predictive power once 2023 population look-ahead is removed. **Our ranking** holds at **`94.0% vs 88.2%` (`+5.8 pts`, `ρ = 0.247`, `p = 0.0056`)**.
  - **Beauty:** 2019→2023 growth LODO `R²` moves modestly from `0.313` → **`0.300`** (`−0.0132*`, 95% CI `[−0.023, −0.003]`), 99-city `ρ` edges up `0.570 → 0.579`, and business-level survival `+town` lift is literally **`+0.000`** (`0.600 → 0.600`).
  - **Driving:** 2019→May 2026 ranked-market `ρ` holds at **`0.67`** (all-towns Ridge `R²` `0.189 → 0.196`, n.s.); business survival `+town` logit AUC `0.666 → 0.663` (GB improves `0.645 → 0.656`).
- **Evidence:**
  - Command: `python3 tools/build_historical_insee.py && python3 tools/compare_vintage_backtests.py`
  - Files: `tools/build_historical_insee.py`, `data/derived/insee_hist_features.parquet`, `data/derived/insee_hist_meta.json`, `docs/review/VINTAGE_BACKTESTS_M2.md`, `docs/review/NUMBERS.md`
- **Status:** **Fixed** and rebuilt onto all 3 sites + both `lab.json` (`758ff3c`).

### 4. Sole-trader move & handover rules independently validated across 160,410 sole traders via official INSEE `StockEtablissementLiensSuccession`
- **Client impact:** Round 2 BODACC validation covered RCS companies only, leaving sole-trader competing-risks survival (`78.8%` Hair, `70.1%` Beauty, `75.8%` Driving) unverified against an external register. Cross-matching all 160,410 sole traders (`106,072` closures) against INSEE's official 01 Dec 2026 `StockEtablissementLiensSuccession` confirms our move rule in **`91.2%–95.4%`** of sole-trader moves (`16×–22×` clean closures) and shows **`19×–55×`** enrichment of official `continuiteEconomique` links on same-address handovers (`27.7%–47.5%` vs `0.5%–2.5%`), plus `6×–9×` BODACC `vente` enrichment (`22.5%–45.0%`). Swapping entirely to official `LiensSuccession` changes sole-trader 3y survival by only **`−1.0` to `+0.6 pp`** across all three studies.
- **Evidence:**
  - Command: `python3 tools/validate_sole_traders_m6.py`
  - Files: `data/raw/sirene/liens_succession_3naf.parquet` (`4.13 MB`), `data/derived/sole_trader_validation_m6.json`, `docs/review/SOLE_TRADER_VALIDATION_M6.md`
- **Status:** **Validated** (no site numbers needed change; remaining INPI RNE `HTTP 401` gap logged in `UNVERIFIED.md`).

### 5. Claims audit fixed 3 false and 13 partly-true methodology sentences and unified interval labels across all 3 sites
- **Client impact:** Clients previously saw contradictory/overstating interval labels (`Data range` on Hair vs `80% range` on Beauty/Driving) and false legacy Hair `#sources`/`#limits` claims (wrong shrinkage weight `salons/(salons+60)` instead of `K=30/K=150`, false claim that 2022 IRIS immigrant share could not be downloaded, stale `"next step is a survival model"`, wrong `2016 and 2022` growth years). All 3 sites now use unified, plain-English **`Model range (80%)`** (*depends on which départements trained the model — not uncertainty in each town's own counts*), **`Weight range (80%)`** (Hair), and **`Model variants`** (Beauty/Driving).
- **Evidence:**
  - Command: `python3 -m pytest -q tests/test_claims.py`
  - Files: `docs/review/CLAIMS.md`, `tests/test_claims.py`, `site/index.html`, `site_beauty/index.html`, `site_driving/index.html`
- **Status:** **Fixed** and enforced automatically on every PR (`78771e9`).

### 6. Hair top-10 city profiles cleaned of dead 404 PDFs, AI press aggregators, and commercial broker links
- **Client impact:** Clients clicking evidence links in Hair's top-10 city profiles previously hit a dead Villejuif HTTP 404 PDF, an unreachable `lejournaldesentreprises.com` paywall, an AI-generated aggregator (`info.fr`), two commercial real-estate brokers (`rennesimmo9.com`), and HTTP 403/outdated transit links. All 12 broken/low-authority links were replaced with live, verified HTTP 200 official public URLs (`villejuif.fr`, `territoires-rennes.fr`, `ici.rennes.fr`, `13commeune.fr`, `grandparisexpress.fr/gpe-avance`, `versailles.fr`, `mairie13.paris.fr`, `nhood.fr`).
- **Evidence:**
  - Command: `python3 -m locmodel build hair && python3 -m pytest -q tests/test_claims.py`
  - Files: `docs/review/CATALYSTS.md` (§1), `configs/hair.yaml` (`top10_profiles`), `site/data.json` (`cities`)
- **Status:** **Fixed** and regression-tested (`19ec434`).

### 7. Consolidated all three studies into a single shared, vintage-guarded `locmodel/` engine + YAML configs
- **Client impact:** Eliminates duplicated copy-pasted study pipelines and guarantees that no future study or backtest can introduce post-cut-off covariate look-ahead (`FeatureStore` raises `VintageLeakError` on any `max_year` or vintage bucket `> cutoff_year`) or PLM parent/arrondissement double-counting (`assert_no_plm_double_count`). All 3 studies now rebuild with one command (`python3 -m locmodel build all`) and reproduce all **29/29** `NUMBERS.md` ledger targets at **`diff = 0.0000`**.
- **Evidence:**
  - Command: `python3 -m locmodel verify all && python3 -m pytest -q tests/test_locmodel.py`
  - Files: `locmodel/{config,geo,features,panel,validate,models,rank,export}.py`, `locmodel/studies/{driving,beauty,hair}.py`, `configs/{driving,beauty,hair}.yaml`, `tests/test_locmodel.py`, `legacy/README.md`, `README.md`
- **Status:** **Fixed** (`38d1722`).

### 8. Pre-registered M5.2 reveals high regional ICC in Beauty (`0.296` density, `0.127` growth) — but REML random effects degrade unseen-département LODO
- **Client impact:** Département REML random intercepts lift within-département 5-fold `R²` by `+0.105` (Beauty density) and `+0.047` (Beauty growth), **but** GLS slope re-weighting degrades strict LODO generalization across all 4 targets (`−0.0555*`, 95% CI `[−0.0977, −0.0106]` on Beauty density), and absorbing département intercepts into density expectations would mask undersupplied départements. Confirms why département-clustered bootstrapping and LODO CV are mandatory.
- **Evidence:**
  - Command: `python3 -u tools/run_model_tests_m5.py`
  - Files: `docs/review/MODEL_TESTS.md` (M5.2), `data/derived/model_tests_m5.json`
- **Status:** **Rejected after testing** (incumbent OLS/Ridge kept; `c326099`).

### 9. Pre-registered M5.1 & M5.4 show IRIS gravity and pooled growth windows fail to beat incumbents under Rule 8
- **Client impact:** Adding continuous exponential-decay IRIS population gravity (48,512 IGN/INSEE 2025 IRIS centroids incl. 1,570 PLM IRIS) fails PLM density (`−0.0007` Hair full `R²`, worsens Driving PLM `−0.451 → −0.476`), fails Driving register density (`+0.0024`, CI `[−0.0055, +0.0094]`), fails 3/4 Driving growth windows, and fails ranked-market `ρ` CI in all 4 windows. Pooling `2016→19` + `2019→22` with period fixed effects **degrades** ranked-market Spearman `ρ` (`−0.020` Driving, `−0.040` Beauty) due to the pre- vs post-2019 regime shift — empirically validating the 5-variant ensemble spread shown to clients.
- **Evidence:**
  - Command: `python3 -u tools/run_model_tests_m5.py`
  - Files: `docs/review/MODEL_TESTS.md` (M5.1 & M5.4), `data/raw/geo/iris_centroids.parquet` (`2.4 MB`), `data/derived/model_tests_m5.json`
- **Status:** **Rejected after testing** (`c326099`).

### 10. Pre-registered M5.3 shows Poisson/NB2 count GLMs on small towns (`n = 1,704 < 20k`) trade log-density `R²` for tiny count-MAE gains
- **Client impact:** On towns of 5,000–20,000, NB2/Poisson GLMs with `offset = log(pop/1000)` shave `0.014–0.021` schools off Driving count MAE (`0.826 → 0.812` reg; `1.421 → 1.400` SIRENE) but significantly lose `−0.037` to `−0.050` on matched log-density `R²`; on Beauty (`b_2026`), NB2 improves neither (`ΔR² = −0.0127`, `ΔMAE = −0.0062`). Incumbent log-density OLS/OLS+HGB stands.
- **Evidence:**
  - Command: `python3 -u tools/run_model_tests_m5.py`
  - Files: `docs/review/MODEL_TESTS.md` (M5.3), `data/derived/model_tests_m5.json`
- **Status:** **Rejected after testing** (`c326099`).

---

## Round 3 Commit Log (One Line Each + Metric Effects)

| Commit (`review/round3`) | Summary & Metric Effect |
|---|---|
| `9268fbf` | **Mission 0:** Verified baseline on `main` (`d1ab501`) — `25/25 pytest`, `1,330/1,330` page checks, all metrics reproduced to `±0.001`. |
| `78771e9` | **Mission 1:** Built `docs/review/CLAIMS.md` (58 claims), `data/raw/SOURCES.md`, fixed 3 false + 13 partly-true sentences, unified `Model range (80%)` labels across all 3 sites, added `tests/test_claims.py` (`31/31 pytest`; zero metric changes). |
| `758ff3c` | **Mission 2:** Built COG-2025 harmonised historical INSEE (`RP 2016/2019`, `Logement 2012/2017`, `Filosofi 2016/2018/2019`) + point-in-time SIRENE covariates (`data/raw/insee_hist/`, 17 MB) and rebuilt all 3 studies strictly `<= cut-off`: Hair room-only surv spread `+2.5 → +0.3 pp` (our ranking holds `94.0% vs 88.2%`, `+5.8 pp`), Beauty 2019→23 `R²` `0.313 → 0.300` (99-city `ρ` `0.570 → 0.579`), Driving 2019→26 `ρ` unchanged `0.67` (`R²` `0.189 → 0.196`). |
| `19ec434` | **Mission 3:** Audited all 60 external claims live (`docs/review/CATALYSTS.md`): Beauty `Aulnay-sous-Bois` Recommended→Conditional (Line 16 slipped to `2029`), `Le Blanc-Mesnil` Downgraded→Conditional (Line 16 `2028` terminus), `Lyon 7e` T10 updated to Summer 2027 (Beauty now 5 Recommended); replaced 12 broken/AI/broker Hair URLs; fixed Driving inspector budget claim (`80` posts opened vs `150` union demand); `32/32 pytest`. |
| `38d1722` | **Mission 4:** Consolidated Driving, Beauty, and Hair into shared `locmodel/` engine + `configs/{driving,beauty,hair}.yaml` (`python3 -m locmodel build/verify`), archived superseded scripts in `legacy/{driving,beauty,hair}/`, added `tests/test_locmodel.py` (`VintageLeakError` + PLM guard); all `29/29` ledger targets reproduced at `diff = 0.0000`, `39/39 pytest`. |
| `c326099` | **Mission 5:** Downloaded IGN/INSEE 2025 IRIS centroids (`2.4 MB`) and ran all 4 pre-registered Rule 8 model tests (`docs/review/MODEL_TESTS.md`, `tools/run_model_tests_m5.py`): `0/4` challengers beat incumbents (`M5.1–M5.4` all rejected; zero metric changes). |
| *(this commit)* | **Mission 6 & Final Deliverables:** Validated 160,410 sole traders against official INSEE `StockEtablissementLiensSuccession` (`91.2%–95.4%` move confirmation, `19×–55×` handover enrichment, 3y surv within `−1.0` to `+0.6 pp`) + live BODACC sample + INPI RNE `HTTP 401` audit (`docs/review/SOLE_TRADER_VALIDATION_M6.md`), rewrote `docs/review/UNVERIFIED.md`, and wrote `docs/review/ROUND3.md`. |

---

## Clean-Clone Rebuild Commands (All Three Studies)

```bash
git clone https://github.com/TheMarcoser/france-location-model.git
cd france-location-model
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt pytest

# Rebuild and verify each study via the shared locmodel engine:
python3 -m locmodel build driving && python3 -m locmodel verify driving
python3 -m locmodel build beauty  && python3 -m locmodel verify beauty
python3 -m locmodel build hair    && python3 -m locmodel verify hair

# Or rebuild & verify all three in one pass:
python3 -m locmodel build all && python3 -m locmodel verify all

# Full automated test suite & page-number verifier:
pytest -q tests
python3 tools/check_page_numbers.py

# Optional upstream re-runs (all deterministic from committed data/raw/):
python3 tools/build_historical_insee.py
python3 tools/run_model_tests_m5.py
python3 tools/validate_sole_traders_m6.py
```
