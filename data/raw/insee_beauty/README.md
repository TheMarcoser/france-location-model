# Beauty-salon candidate variables (NAF 96.02B): acquisition status

Status: NOTHING NEW DOWNLOADED. No feature file was built. Every candidate source below was
blocked or incomplete in the session that tried it (2026-12-03). This folder is a record of what
was tried and the exact URLs to fetch from a network that can reach them.

## Already in the repo (no new download needed)
- `data/raw/insee_beauty/filosofi_2023_distribution_communes.csv` (committed in 359200a, WIP): 34,810
  commune rows, same structure as the source. filo_median_eur is filled for 30,836 rows and
  filo_poverty60_pct for 5,284. All other columns (deciles, Gini, income-source shares) are empty, so
  it adds nothing beyond the source file below.
- `data/raw/insee/filosofi_2023_communes.csv` (Filosofi 2023, INSEE): the commune rows only hold
  MED_SL (median living standard) and PR_MD60 (poverty rate at 60% of median), in the local copy.
  The deciles (D1, D9), D9/D1, Gini, and income-source shares (S_EI_DI_SAL, S_RET_PEN_DI) are
  present as measure codes but with EMPTY values for every commune (status F/O). The full
  INSEE file (`DS_FILOSOFI_CC_2023_data.csv`, referenced in `pipeline/addinsee.py`) is not in the repo.
- `data/raw/insee/rp2023_struct_pop_communes_arm.parquet` (census 2023 age, sex, socio-professional
  class, mobility) and `data/raw/insee/rp2023_logement.parquet` (housing 2023) already cover
  part of the requested census variables only at the level of age, sex and class. Activity by sex,
  part-time work, household types and diplomas are not in these files.

## Candidate sources and what happened
| Variable group | Vintage | Source | Result |
|---|---|---|---|
| Activity of residents by sex (women 15-64 activity, employment, part-time, cadres) | census 2023 | INSEE Melodi `DS_RP_EMPLOI_LR_COMP_2023_CSV_FR` (data.gouv dataset 685d96230b33ade4e2634257) | Blocked: api.insee.fr and api-diffusion-catalogue-donnees-externe.insee.fr refused by proxy (403). Commune-level coverage not checked. |
| Households (single person, couples with children, single parents, size) | census 2023 | INSEE Melodi `DS_RP_MENAGES_COMP_2023_CSV_FR` (dataset 685d96260b33ade4e263425d); `DS_RP_TD_MENAGES_NOC_COMP_2023_CSV_FR` (MEN4, dataset 6a430a79994f73a50d54d383) | Blocked (same hosts). |
| Diplomas (women 25+ higher education) | census 2022 and 2023 | INSEE Melodi `DS_RP_DIPLOMES_PRINC_2023_CSV_FR` (dataset 685d96220b33ade4e2634255) | Blocked (api.insee.fr 403). |
| Activity by status and economic activity, by sex | census 2023 | `DS_RP_TD_ACTIVITE_ACTIVITYEMPFORM_COMP_2023_CSV_FR` (dataset 6a430a70994f73a50d54d36f) | Blocked. |
| Commuting flows, commune (MOBPRO-derived) | 2022 (only year seen in the Tabular API preview) | data.gouv "Nombre de flux domicile-travail", commune resource 3617c052-f362-4d0a-a9b6-894bdab0b15f (104,625 rows, long format: date_mesure, geocode_commune, sens_flux in {sortant, entrant, interne}, valeur); "Part des flux domicile-travail", commune resource 2d8a153e-f6c2-40bc-a88d-4c4911a99e45 | Not downloaded. static.data.gouv.fr reset the connection; Tabular API (tabular-api.data.gouv.fr) returned a 403 on a preview once, then dropped every subsequent connection. Hugging Face mirror (Data-Gouv-ML/nombre-de-flux-domicile-travail, data/*-commune.parquet) holds only Git LFS pointers; the CDN (us.aws.cdn.hf.co) is refused. |
| Filosofi deciles and income-source shares | 2023 | INSEE `DS_FILOSOFI_CC_2023` full file | Not in repo; the INSEE API is blocked. |
| Precarity indicators (revenue, poverty, RSA, youth unemployment, women-men pay gap) | 2026 release (data 2023-based) | data.gouv dataset 69aab9424237faa65d30dae0 (CSV resource fd7b43e6-648c-4290-a4e7-2d8b0ac9a2ee) | Blocked (static.data.gouv.fr reset); not in Tabular API. Content not checked. |
| Census commune files `base-cc-*-2023` (zip/csv on insee.fr) | census 2023 | www.insee.fr/fr/statistiques/fichier/... | www.insee.fr is reachable, but the file IDs were not found. Only the 2021 census pages (8268806, 8268838) and the 2023 population-reference pages (8643952, 8681011) resolved, and none of them link to the download files. |

## Notes on vintage
- The census 2023 commune detail files are on the INSEE Melodi API (above). Use 2023 where available, otherwise 2022 and say so.
- Filosofi 2023 is the latest vintage. The commune rows are populated only for MED_SL (30,794 non-empty) and PR_MD60 (5,242 non-empty, confidentiality C elsewhere).

## Next steps (from an unblocked network)
1. Download the four Melodi CSVs above (`DS_RP_EMPLOI_LR_COMP`, `DS_RP_MENAGES_COMP`, `DS_RP_DIPLOMES_PRINC`, `DS_RP_TD_ACTIVITE_ACTIVITYEMPFORM`) for 2023, keep the commune (GEO_OBJECT=COM) and arrondissement (ARM) rows, drop the parent codes 75056, 69123, 13055.
2. Download the full Filosofi 2023 commune file (`DS_FILOSOFI_CC_2023`) to fill the deciles, Gini and wage/pension shares.
3. Stream the 2022 commune commuting flows (or the 2023 version if released) and aggregate to sortant, entrant and interne per commune. Save aggregates only.
4. Build `beauty_new_features.csv` from those files, with the rates computed per commune or arrondissement, and extend this README with the variable list, row counts and missing values.
