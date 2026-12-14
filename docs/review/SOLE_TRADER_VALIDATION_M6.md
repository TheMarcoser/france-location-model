# Sole-Trader Move & Handover Validation (Round 3 — Mission 6)

**Date:** 2026-12-14  
**Script:** `python3 tools/validate_sole_traders_m6.py` → [`data/derived/sole_trader_validation_m6.json`](../../data/derived/sole_trader_validation_m6.json)  
**Raw open dataset added:** [`data/raw/sirene/liens_succession_3naf.parquet`](../../data/raw/sirene/liens_succession_3naf.parquet) (`4.13 MB`, 200,247 official INSEE predecessor–successor links filtered to `96.02A` / `96.02B` / `85.53Z` from `StockEtablissementLiensSuccession` 01 Dec 2026, Licence Ouverte 2.0, registered in [`data/raw/SOURCES.md`](../../data/raw/SOURCES.md)).

---

## 1. Access Audit of Open Registries for Sole Traders (`categorieJuridique == 1000`)

| Source | Open / Unauthenticated Access? | What It Provides (or Lacks) for Sole Traders |
|---|---|---|
| **INPI RNE API** (`registre-national-entreprises.inpi.fr/api/companies/{siren}`) | **No — `HTTP 401 Unauthorized`** (`data.inpi.fr` returns `HTTP 403 Forbidden`) | Requires a registered INPI portal account and OAuth Bearer token; no unauthenticated bulk RNE dataset is published on `data.gouv.fr`. |
| **API Recherche d'Entreprises** (`recherche-entreprises.api.gouv.fr`) | Yes (7 req/s) | Official documentation explicitly excludes *"les prédécesseurs et successeurs d'un établissement"* and *"les entreprises non-diffusibles"*. |
| **DILA BODACC open API** (`bodacc-datadila.opendatasoft.com`) | Yes (open) | Covers RCS-registered sole-trader *fonds de commerce* sales (`22.5%–45.0%` of our sole-trader handovers), but only `5%–25%` of sole-trader closures appear at all (most micro-entrepreneurs are not RCS-registered). |
| **INSEE `StockEtablissementLiensSuccession`** (01 Dec 2026, `data.gouv.fr`) | **Yes (100% open Parquet, Licence Ouverte 2.0)** | **Covers ALL legal forms including sole traders (`EI` / micro-entrepreneurs):** 9.89M establishment predecessor→successor links nationally (`200,247` touching `96.02A`/`96.02B`/`85.53Z`), with explicit `transfertSiege` and `continuiteEconomique` flags. |

---

## 2. Independent Validation Across 160,410 Sole Traders (106,072 Closures)

Using INSEE's official `StockEtablissementLiensSuccession` as an independent external register, we evaluated our SIRENE competing-risks rules (`tools/competing_risks.py` & `survival/build_cohort.py`) on every sole trader across all three studies:

### 2.1 Official INSEE Succession-Link Rates by Our Exit Category (Sole Traders Only)

| Study (Sole Traders) | Category | `n` | Any Official INSEE Link | Same-SIREN Link (Official Move) | Diff-SIREN `continuiteEconomique` (Official Handover) | Enrichment vs Clean Closure |
|---|---|---:|---:|---:|---:|---|
| **Hair (`96.02A`)** | `0_censored_alive` | 22,797 | `3.4%` | `2.9%` | `0.5%` | — |
| | `1_clean_closure` | 22,277 | `6.4%` | `4.3%` | `2.0%` | `1.0×` (baseline) |
| | **`2_move`** | **11,298** | **`94.5%`** | **`94.2%`** | `0.7%` | **`21.9×`** same-SIREN |
| | **`3_same_address_handover`** | **1,953** | **`47.5%`** | `2.9%` | **`45.5%`** | **`22.8×`** diff-SIREN continuity |
| **Beauty (`96.02B`)** | `0_censored_alive` | 28,050 | `5.0%` | `4.8%` | `0.2%` | — |
| | `1_clean_closure` | 44,565 | `6.4%` | `5.8%` | `0.5%` | `1.0×` (baseline) |
| | **`2_move`** | **19,324** | **`95.4%`** | **`95.2%`** | `0.3%` | **`16.4×`** same-SIREN |
| | **`3_same_address_handover`** | **1,480** | **`32.8%`** | `5.3%` | **`27.7%`** | **`55.4×`** diff-SIREN continuity |
| **Driving (`85.53Z`)** | `0_censored_alive` | 3,491 | `5.2%` | `4.0%` | `0.6%` | — |
| | `1_clean_closure` | 3,617 | `8.5%` | `5.8%` | `2.5%` | `1.0×` (baseline) |
| | **`2_move`** | **1,257** | **`91.2%`** | **`90.9%`** | `0.2%` | **`15.7×`** same-SIREN |
| | **`3_same_address_handover`** | **301** | **`53.5%`** | `5.3%` | **`47.5%`** | **`19.0×`** diff-SIREN continuity |

### 2.2 Recall of Official INSEE Links & 3-Year Survival Sensitivity (Sole Traders)

| Study (Sole Traders) | Recall of Official Same-SIREN Moves | Recall of Official Diff-SIREN `continuiteEconomique` | Strict SIRET 3y Surv | **Current Economic Rules (Published)** | Official `LiensSuccession` Only | Union (`Rules OR Liens`) |
|---|---:|---:|---:|---:|---:|---:|
| **Hair (`96.02A`)** | `91.4%` (`n = 11,643`) | `62.2%` (`n = 1,427`) | `66.3%` | **`78.8%`** | `78.7%` (`−0.1 pp`) | `79.9%` (`+1.2 pp`) |
| **Beauty (`96.02B`)** | `87.3%` (`n = 21,073`) | `58.7%` (`n = 699`) | `55.9%` | **`70.1%`** | `70.7%` (`+0.6 pp`) | `71.8%` (`+1.7 pp`) |
| **Driving (`85.53Z`)** | `83.6%` (`n = 1,368`) | `60.1%` (`n = 238`) | `64.8%` | **`75.8%`** | `74.8%` (`−1.0 pp`) | `76.2%` (`+0.4 pp`) |

### 2.3 Live DILA BODACC Coverage Check on Sole Traders (`n = 120` per study, `40` per exit type, non-personal fields only)

| Study | `1_clean_closure` (Any / `vente`) | `2_move` (Any / `vente`) | `3_same_address_handover` (Any / `vente`) |
|---|---|---|---|
| **Hair (`96.02A`)** | `20.0%` / `7.5%` | `27.5%` / `5.0%` | **`65.0%` / `45.0%`** (`6.0×` clean) |
| **Beauty (`96.02B`)** | `25.0%` / `0.0%` | `35.0%` / `5.0%` | **`60.0%` / `32.5%`** (vs `0.0%` clean) |
| **Driving (`85.53Z`)** | `5.0%` / `2.5%` | `10.0%` / `0.0%` | **`30.0%` / `22.5%`** (`9.0×` clean) |

---

## 3. Verdict & Exact Remaining Gap

- **Verdict: CONFIRMED.** Our SIRENE move rule is confirmed by official INSEE `StockEtablissementLiensSuccession` in **`91.2%–95.4%`** of sole-trader moves across all three studies, and our same-address handover rule is **`19×–55×`** enriched in official INSEE `continuiteEconomique` links (`27.7%–47.5%` vs `0.5%–2.5%` on clean closures) and **`6×–9×`** enriched in BODACC business sales (`22.5%–45.0%`). Replacing our heuristics completely with official `StockEtablissementLiensSuccession` moves published sole-trader 3-year survival by only **`−1.0` to `+0.6 pp`** — zero material impact on any client headline or ranking.
- **Exact remaining gap (documented in `docs/review/UNVERIFIED.md`):** Unauthenticated INPI RNE access is blocked (`HTTP 401`), so we cannot distinguish *voluntary retirement / career switch* from *insolvency* among the `75%–95%` of sole-trader clean closures that never file a BODACC court liquidation, nor verify whether the remaining `~52%–72%` of same-address sole-trader handovers without a formal INSEE `continuiteEconomique` link were informal lease re-lets vs undeclared goodwill transfers.
