# Driving schools (NAF 85.53Z): raw inputs

| File | Source | Vintage | Notes |
|---|---|---|---|
| `auto-ecoles.csv` | Sécurité routière, official map of approved driving schools (`autoecoles.securite-routiere.gouv.fr/.../auto-ecoles.csv`, listed on data.gouv.fr dataset 619e3ea5f653cb96ca6a4d4c) | downloaded 2026-12-08 (file updated monthly) | 11,371 approved schools: flags (quality label, association, online, accompanied driving), first-attempt candidates and pass rates per licence. Field names: nomenclature PDF on the dataset page. Contains school trade names: publish aggregates only. |
| `bpe2025_driving_commune.csv` | INSEE BPE 2025 (`BPE25.parquet`, https://www.insee.fr/fr/statistiques/fichier/8217525/BPE25.parquet) | 2025 | Counts by commune/arrondissement of A304 école de conduite and related facilities (schools, higher education, stations, job centres, apprentice centres, car services). Built by `driving/build_feats.py`. |
| `bpe2025_a304_points.parquet` | same | 2025 | A304 points with Lambert-93 coordinates. |
| `census2023_driving_feats.csv` | INSEE census 2023 (Melodi `DS_RP_TD_NAT_AGESEXEMPSTA_PRINC`, and `data/raw/insee/rp2023_struct_pop_communes_arm.parquet`) | 2023 | Unemployment rate and student share of residents 15+, share aged 15–19. |

Geography: 2025 communes. Pierrefitte-sur-Seine (93059) merged into Saint-Denis (93066) on 1 January 2025; register and SIRENE rows are mapped to 93066.
Pipeline (run from the repo root): `driving/panel.py`, `driving/register.py`, `driving/build_feats.py` (needs the BPE and Melodi files), `driving/models.py`,
`driving/backtest.py`, `driving/noise.py`, `driving/survival.py`, `driving/rank.py`, `driving/shortlist.py`, `driving/export_lab.py`, `driving/export_page.py`.
