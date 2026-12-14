# Raw Data Sources & Vintages (`data/raw/`)

Every raw file committed under `data/raw/` (and external open-data reference files in `data/collected/` cited on the three sites) is registered below with its URL, publisher, data vintage, download date, and licence.

All files stay under 100 MB (per project rules). Personal names of sole traders are never stored or published.

---

## 1. Business Register & Court Notices

| Path | Publisher | Vintage | Download Date | URL | Licence |
|---|---|---|---|---|---|
| `data/raw/sirene/etablissements/naf_*.parquet` | INSEE (mirrored by Data-Gouv-ML on Hugging Face) | Stock 1 May 2026 (all 43.3M establishments, open & closed, slimmed columns) | 2026-12-01 | https://huggingface.co/datasets/Data-Gouv-ML/base-sirene-des-entreprises-et-de-leurs-etablissements-siren-siret | Licence Ouverte / Open Licence 2.0 (Etalab) |
| `data/raw/sirene/unites_legales/unites_part*.parquet` | INSEE (mirrored by Data-Gouv-ML on Hugging Face) | Stock 1 May 2026 (legal units, personal first/last names dropped) | 2026-12-01 | https://huggingface.co/datasets/Data-Gouv-ML/base-sirene-des-entreprises-et-de-leurs-etablissements-siren-siret | Licence Ouverte 2.0 (Etalab) |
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

*(Historical pre-2019 census, Filosofi, and BPE vintages downloaded in Round 3 Mission 2 will be appended below in Section 5.)*
