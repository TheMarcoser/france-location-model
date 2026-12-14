# Raw Data Sources & Vintages (`data/raw/`)

Every raw file committed under `data/raw/` (and external open-data reference files in `data/collected/` cited on the three sites) is registered below with its URL, publisher, data vintage, download date, and licence.

All files stay under 100 MB (per project rules). Personal names of sole traders are never stored or published.

---

## 1. Business Register & Court Notices

| Path | Publisher | Vintage | Download Date | URL | Licence |
|---|---|---|---|---|---|
| `data/raw/sirene/etablissements/naf_*.parquet` | INSEE (mirrored by Data-Gouv-ML on Hugging Face) | Stock 1 May 2026 (all 43.3M establishments, open & closed, slimmed columns) | 2026-12-01 | https://huggingface.co/datasets/Data-Gouv-ML/base-sirene-des-entreprises-et-de-leurs-etablissements-siren-siret | Licence Ouverte / Open Licence 2.0 (Etalab) |
| `data/raw/sirene/unites_legales/unites_part*.parquet` | INSEE (mirrored by Data-Gouv-ML on Hugging Face) | Stock 1 May 2026 (legal units, personal first/last names dropped) | 2026-12-01 | https://huggingface.co/datasets/Data-Gouv-ML/base-sirene-des-entreprises-et-de-leurs-etablissements-siren-siret | Licence Ouverte 2.0 (Etalab) |
| `data/raw/sirene/liens_succession_3naf.parquet` | INSEE (SIRENE `StockEtablissementLiensSuccession` via data.gouv.fr) | **01 Dec 2026** (200,247 predecessor→successor links filtered to `96.02A`/`96.02B`/`85.53Z`, `4.13 MB`; `transfertSiege` & `continuiteEconomique` across all legal forms incl. sole traders) | 2026-12-14 | https://static.data.gouv.fr/resources/base-sirene-des-entreprises-et-de-leurs-etablissements-siren-siret/20261201-080115/stock-stocketablissementlienssuccession-parquet.parquet | Licence Ouverte 2.0 (Etalab) |
| Live API (`tools/validate_bodacc_all.py`, `survival/validate_bodacc.py`) | DILA (BODACC open data API) | Live notices (date-aligned to SIRENE exits 2012–2026) | 2026-12-08 / 2026-12-09 | https://bodacc-datadila.opendatasoft.com/api/explore/v2.1/catalog/datasets/annonces-commerciales/records | Licence Ouverte 2.0 (Etalab) |

---

## 2. INSEE Census, Income & Equipment (Current Vintages)

| Path | Publisher | Vintage | Download Date | URL | Licence |
|---|---|---|---|---|---|
| `data/raw/insee/rp2023_struct_pop_communes_arm.parquet` | INSEE (Recensement de la population) | **2023** (communes + PLM arrondissements, COG 2025) | 2026-12-01 | https://www.insee.fr/fr/statistiques/8643952 (Melodi `DS_RP_POPULATION_PRINC` / `base_cc_evol_struct_pop_2023`) | Licence Ouverte 2.0 (Etalab) |
| `data/raw/insee/rp2023_logement.parquet` | INSEE (Recensement — Logement) | **2023** (`DS_RP_LOGEMENT_PRINC_2023`) | 2026-12-01 | https://www.insee.fr/fr/statistiques/8643952 | Licence Ouverte 2.0 (Etalab) |
| `data/raw/insee/filosofi_2023_communes.csv` + `DS_FILOSOFI_CC_2023_metadata.csv` | INSEE (Filosofi) | **2023** (median disposable income `MED_SL` & poverty rate `PR_MD60` by commune) | 2026-12-01 | https://www.insee.fr/fr/statistiques/ (Melodi `DS_FILOSOFI_CC_2023`) | Licence Ouverte 2.0 (Etalab) |
| `data/raw/insee/iris_struct_pop_2022.csv` + `_meta.csv` | INSEE (Recensement IRIS) | **2022** (foreign & immigrant share by IRIS, aggregated to commune/ARM) | 2026-12-01 | https://www.insee.fr/fr/statistiques/8268806 (`base-ic-evol-struct-pop-2022`) | Licence Ouverte 2.0 (Etalab) |
| `data/raw/insee_beauty/census2023_beauty_feats.csv` + `beauty_new_features.csv` | INSEE (Recensement 2023 Melodi extracts) | **2023** (women's activity, commuting, part-time, etc.) | 2026-12-03 | https://www.insee.fr/fr/statistiques/ (Melodi RP 2023; see `data/raw/insee_beauty/README.md`) | Licence Ouverte 2.0 (Etalab) |
| `data/raw/insee_beauty/filosofi_2023_distribution_communes.csv` | INSEE (Filosofi) | **2023** | 2026-12-03 | https://www.insee.fr/fr/statistiques/ (`DS_FILOSOFI_CC_2023`) | Licence Ouverte 2.0 (Etalab) |
| `data/raw/beauty/bpe2025_selected_commune.csv` + `bpe2025_totals.csv` | INSEE (Base permanente des équipements — BPE) | **2025** (`BPE25.parquet` aggregated by DEPCOM × 15 TYPEQU codes incl. `A501` Coiffure, `A507` Institut de beauté-onglerie) | 2026-12-03 | https://www.insee.fr/fr/statistiques/fichier/8217525/BPE25.parquet | Licence Ouverte 2.0 (Etalab) |
| `data/raw/driving/bpe2025_driving_commune.csv` + `bpe2025_a304_points.parquet` | INSEE (BPE) | **2025** (`A304` Écoles de conduite + lycées, higher ed, stations, job centres, apprentice centres) | 2026-12-08 | https://www.insee.fr/fr/statistiques/fichier/8217525/BPE25.parquet | Licence Ouverte 2.0 (Etalab) |
| `data/raw/driving/census2023_driving_feats.csv` | INSEE (Recensement) | **2023** (aged 15–19, unemployment, students 15+) | 2026-12-08 | https://www.insee.fr/fr/statistiques/ (Melodi `DS_RP_TD_NAT_AGESEXEMPSTA_PRINC` & RP 2023) | Licence Ouverte 2.0 (Etalab) |

---

## 3. Sector Registers, Jobs, Rents & Geography

| Path | Publisher | Vintage | Download Date | URL | Licence |
|---|---|---|---|---|---|
| `data/raw/driving/auto-ecoles.csv` | Sécurité routière (Ministère de l'Intérieur) | **2026** (downloaded 2026-12-08; monthly approved driving schools register, 11,371 schools, first-attempt candidates & pass rates) | 2026-12-08 | https://www.data.gouv.fr/fr/datasets/619e3ea5f653cb96ca6a4d4c/ (`autoecoles.securite-routiere.gouv.fr/.../auto-ecoles.csv`) | Licence Ouverte 2.0 (Etalab) |
| `data/raw/other/urssaf_com_ape.parquet` | URSSAF / Acoss | **2025** (salaried jobs & establishments by commune × APE) | 2026-12-01 | https://open.urssaf.fr/ (mirrored via data.gouv.fr / HF) | Licence Ouverte 2.0 (Etalab) |
| `data/raw/other/loyers_appt.parquet` | Ministère de la Transition écologique (Carte des loyers) | **2023** (indicative residential apartment rents by commune) | 2026-12-01 | https://www.data.gouv.fr/fr/datasets/carte-des-loyers-indicateurs-de-loyers-dannonce-par-commune-en-2023/ | Licence Ouverte 2.0 (Etalab) |
| `data/raw/other/communes2025.parquet` | INSEE / data.gouv.fr | **2025** (commune list, centroids, density grid, legal populations) | 2026-12-01 | https://www.data.gouv.fr/fr/datasets/communes-et-villes-de-france-en-csv-excel-json-parquet-et-feather/ | Licence Ouverte 2.0 (Etalab) |
| `data/raw/other/refgeo.parquet` | INSEE (COG / Aires d'attraction des villes) | **2025** (geographic hierarchy, AAV codes) | 2026-12-01 | https://www.insee.fr/fr/information/4803954 | Licence Ouverte 2.0 (Etalab) |
| `data/raw/other/hebergements.parquet` | Atout France / data.gouv.fr | **2025** (classified tourist accommodation capacity) | 2026-12-01 | https://www.data.gouv.fr/fr/datasets/hebergements-touristiques-classes-en-france/ | Licence Ouverte 2.0 (Etalab) |
| `data/raw/geo/communes-version-simplifiee.geojson` + `departements-version-simplifiee.geojson` | Grégoire David (`france-geojson`, from IGN Admin Express) | Simplified commune & département polygons | 2026-12-01 | https://github.com/gregoiredavid/france-geojson | Licence Ouverte 2.0 (Etalab) |
| `data/raw/geo/iris_centroids.parquet` | IGN / INSEE (mirrored via Opendatasoft `georef-france-iris-millesime`) | **2025** (48,512 mainland IRIS centroids incl. 1,570 PLM arrondissement IRIS, Lambert-93 km) | 2026-12-14 | https://public.opendatasoft.com/explore/dataset/georef-france-iris-millesime/ | Licence Ouverte 2.0 (Etalab) |

---

## 4. Collected Reference Datasets (`data/collected/`, Hair Study Supporting Context)

| Dataset | Publisher | Vintage | Access Date | URL | Licence |
|---|---|---|---|---|---|
| BPE 2025 Coiffure (`A501`) by commune | INSEE (via data.gouv.fr) | **2025** (95,049 salons after excluding PLM double-count) | 2026-12-02 | https://www.data.gouv.fr/fr/datasets/ | Licence Ouverte 2.0 (Etalab) |
| Étude Locale openings/closures (100 largest cities) & BODACC business resale prices | Étude Locale (from SIRENE & BODACC, via data.gouv.fr) | **Nov 2021 – Nov 2026** (data at 1 Nov 2026) | 2026-12-02 | https://www.data.gouv.fr/ | Licence Ouverte 2.0 (Etalab) |
| Higher-education student enrolments by commune | Ministère de l'Enseignement supérieur (MESR) | **2025–26** (missing for Paris, Lyon, Marseille, Antibes) | 2026-12-02 | https://data.enseignementsup-recherche.gouv.fr/ | Licence Ouverte 2.0 (Etalab) |
| Legal populations 2019 & 2022 (boundary-harmonised) | INSEE (Populations légales) | **2019 & 2022** | 2026-12-02 | https://www.insee.fr/fr/statistiques/ | Licence Ouverte 2.0 (Etalab) |
| URSSAF national long series (NA88 96) | URSSAF / Acoss | **1998 – 2025** | 2026-12-02 | https://open.urssaf.fr/ | Licence Ouverte 2.0 (Etalab) |
| Paris Google Maps website presence barometer | Linkuma | **28 Oct 2026** (1,671 Paris hairdressers) | 2026-12-02 | Published barometer (public summary) | Public reference |
---

## 5. Historical INSEE Vintages for Vintage-Matched Backtests (`data/raw/insee_hist/`, Round 3 Mission 2)

All pre-2025 commune codes are harmonised forward to COG 2025 via `cog_mvt_commune_2025.csv` (summing counts, population-weighting medians, preserving all 45 Paris/Lyon/Marseille arrondissements, zero parent/arrondissement double counting). Built reproducibly by [`tools/build_historical_insee.py`](../../tools/build_historical_insee.py) into `data/derived/insee_hist_features.parquet` and `data/derived/insee_hist_meta.json`.

| Path | Publisher | Vintage | Download Date | URL | Licence |
|---|---|---|---|---|---|
| `data/raw/insee_hist/cog_mvt_commune_2025.csv` | INSEE (Code officiel géographique — COG) | **2025** (`v_mvt_commune_2025.csv`, official commune merger/boundary history 1943–2025, incl. Pierrefitte-sur-Seine `93059 -> 93066`) | 2026-12-14 | https://www.insee.fr/fr/statistiques/fichier/8377162/cog_ensemble_2025_csv.zip | Licence Ouverte 2.0 (Etalab) |
| `data/raw/insee_hist/rp2016_commune_arm_extract.parquet` | INSEE (Recensement de la population) | **2016** (1 Jan 2016 reference; compact commune + 45 PLM ARM extract from `base-ic-evol-struct-pop-2016.xls`, `base-cc-emploi-pop-active-2016.CSV`, `base-cc-carac-emploi-2016.CSV`) | 2026-12-14 | https://www.insee.fr/fr/statistiques/fichier/4228434/base-ic-evol-struct-pop-2016.zip ; https://www.insee.fr/fr/statistiques/fichier/4171446/base-cc-emploi-pop-act-2016-csv.zip ; https://www.insee.fr/fr/statistiques/fichier/4171449/base-cc-carac-emploi-2016-csv.zip | Licence Ouverte 2.0 (Etalab) |
| `data/raw/insee_hist/rp2019_commune_arm_extract.parquet` | INSEE (Recensement de la population) | **2019** (1 Jan 2019 reference; compact commune + 45 PLM ARM extract from `base-ic-evol-struct-pop-2019.CSV`, `base-cc-emploi-pop-active-2019.CSV`, `base-cc-caract_emp-2019.CSV`) | 2026-12-14 | https://www.insee.fr/fr/statistiques/fichier/6543200/base-ic-evol-struct-pop-2019_csv.zip ; https://www.insee.fr/fr/statistiques/fichier/6454652/base-ccc-emploi-pop-active-2019.zip ; https://www.insee.fr/fr/statistiques/fichier/6454681/base-ccc-caract_emp-2019.zip | Licence Ouverte 2.0 (Etalab) |
| `data/raw/insee_hist/filosofi_2016_2018_2019_commune_arm.parquet` | INSEE (Filosofi) | **2016, 2018, 2019** (median disposable income & household/person weights for communes + all 45 PLM ARMs; Filosofi 2018 used for 2019-01-01 cut-offs so income is strictly pre-2019) | 2026-12-14 | https://www.insee.fr/fr/statistiques/fichier/4190006/indic-struct-distrib-revenu-2016-COMMUNES.zip ; https://www.insee.fr/fr/statistiques/fichier/5009236/base-cc-filosofi-2018_CSV_geo2021.zip ; https://www.insee.fr/fr/statistiques/fichier/6036907/indic-struct-distrib-revenu-2019-COMMUNES_csv.zip | Licence Ouverte 2.0 (Etalab) |
| `data/raw/insee/rp2023_logement.parquet` (historical slices) | INSEE (Recensement — Logement) | **2012 & 2017** (`TIME_PERIOD` `2012-01-01` for 2016 cut-off, `2017-01-01` for 2019/2022 cut-offs; `sh_nocar` & `sh_sec`, COG 2025, 45 PLM ARMs) | 2026-12-01 | https://www.insee.fr/fr/statistiques/8643952 (`DS_RP_LOGEMENT_PRINC_2023`) | Licence Ouverte 2.0 (Etalab) |
| `data/raw/sirene/etablissements/naf_*.parquet` (historical equipment counts) | INSEE (SIRENE stock 1 May 2026) | **Point-in-time `< 2016-01-01`, `< 2019-01-01`, `< 2022-01-01`** (INSEE retired historical commune-level BPE 2018/2019 downloads; equipment counts reconstructed strictly point-in-time from SIRENE creation/closure dates) | 2026-12-01 | https://huggingface.co/datasets/Data-Gouv-ML/base-sirene-des-entreprises-et-de-leurs-etablissements-siren-siret | Licence Ouverte 2.0 (Etalab) |

> **Methodology note on INSEE rolling census vintages:** INSEE's annual census vintage `RP N` is officially dated 1 January `N` (derived from 5 annual rolling survey waves calibrated to `1 Jan N`, the closest public commune/ARM vintage available for cut-off `N`). Housing (`sh_nocar`, `sh_sec`) uses `2012` for 2016 cut-offs and `2017` for 2019/2022 cut-offs; income (`med`) uses Filosofi `2016` for 2016, Filosofi `2018` for 2019, and Filosofi `2019` for 2022; all business, high-street, and equipment counts are strictly point-in-time `< cut-off` from SIRENE.

