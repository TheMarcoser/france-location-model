# BPE 2025 - équipements de beauté et équipements liés (commune / arrondissement)

## Source

- Producer: INSEE, Base permanente des équipements (BPE), millésime **2025** (published 2026).
- Landing page: https://www.insee.fr/fr/statistiques/8217525
- File used: https://www.insee.fr/fr/statistiques/fichier/8217525/BPE25.parquet (171.9 MB, 2,921,770 rows, 95 columns, one row per equipment point). Downloaded 2026-12-03 to a scratch directory; **not** copied into the repo because it exceeds the 100 MB limit.
- Nomenclature: https://www.insee.fr/fr/metadonnees/source/fichier/BPE25_liste_hierarchisee_TYPEQU.html and `BPE25_anonymisee_varmod.csv` (TYPEQU labels, 235 codes).
- Population (for the optional column): census RP2023, `data/raw/insee/rp2023_struct_pop_communes_arm.parquet` ("Population (princ)", INSEE RP 2023, millésime 2023). Already in the repo.
- Geographic codes: DEPCOM (INSEE code, 5 characters) as in the BPE; 2025 communal perimeter.

## Files

| File | Content | Rows |
|---|---|---|
| `bpe2025_selected_commune.csv` | One row per commune or Paris/Lyon/Marseille arrondissement (`depcom`), counts of the 15 selected TYPEQU codes, `population_rp2023` | 34,917 |
| `bpe2025_totals.csv` | National totals for all 235 TYPEQU codes, with `selected` flag | 235 |
| `BPE_README.md` | This file | - |

Columns of `bpe2025_selected_commune.csv`: `depcom`, `DEP`, `LIBCOM`, one count column per selected code (named `<TYPEQU>_<slug>`), `population_rp2023`.

## Selected TYPEQU codes (BPE 2025 labels)

| Column | TYPEQU | BPE 2025 label | National rows |
|---|---|---|---|
| `A507_beauty_institut_beaute_onglerie` | A507 | INSTITUT DE BEAUTÉ-ONGLERIE | 85,613 |
| `A501_coiffure` | A501 | COIFFURE | 95,049 |
| `B310_parfumerie_cosmetique` | B310 | PARFUMERIE-COSMÉTIQUE | 9,626 |
| `F120_salles_remise_en_forme` | F120 | SALLES DE REMISE EN FORME | 8,549 |
| `B104_hypermarche_grand_magasin` | B104 | HYPERMARCHÉ ET GRAND MAGASIN | 2,256 |
| `B105_supermarche_multi_commerce` | B105 | SUPERMARCHÉ ET MAGASIN MULTI-COMMERCE | 12,929 |
| `D307_pharmacie` | D307 | PHARMACIE | 20,334 |
| `D265_medecin_generaliste` | D265 | MÉDECIN GÉNÉRALISTE | 61,263 |
| `D267_dermatologie_venereologie` | D267 | SPÉCIALISTE EN DERMATOLOGIE VÉNÉRÉOLOGIE | 2,629 |
| `D279_masseur_kinesitherapeute` | D279 | MASSEUR KINÉSITHÉRAPEUTE | 92,940 |
| `B302_magasin_vetements` | B302 | MAGASIN DE VÊTEMENTS | 50,793 |
| `B311_horlogerie_bijouterie` | B311 | HORLOGERIE-BIJOUTERIE | 7,194 |
| `G102_hotel` | G102 | HÔTEL | 17,280 |
| `G103_camping` | G103 | CAMPING | 7,996 |
| `G105_autres_hebergements_touristiques_collectifs` | G105 | AUTRES HÉBERGEMENTS COLLECTIFS TOURISTIQUES | 3,682 |

Beauty code: **A507 "Institut de beauté-onglerie"** is the BPE category for beauty salons (it includes nail care). The BPE has no "Soins de beauté" label; this is the closest match to NAF 96.02B but is not an exact one-to-one mapping with NAF.

Requested but absent from the BPE 2025 nomenclature: centre commercial (no TYPEQU), spa / thalasso / balnéo (no TYPEQU; closest are F120 and G102/G105). Not included.

## Sanity checks

- Coiffure (A501) national count: **95,049**, matching the expected value.
- Beauty (A507) national count: **85,613**.
- Sum of the commune table equals the national totals (A501 = 95,049; A507 = 85,613).
- Counts are equipment rows (one row = one equipment point). They include all `STATUT_DIFFUSION` values (O, P, _Z); the P (non-diffusable) rows are counted but no names or identifiers are kept in the output.
- Note: the earlier data.gouv "Artisans, commerces ... (2025)" dataset (`data/collected/bpe_equipements/`) gives 100,559 A501 rows. It is a different dataset/derivation from the BPE microdata and should not be mixed with these counts without reconciling.

## Arrondissement handling (Paris, Lyon, Marseille)

- The BPE 2025 contains only arrondissement-level rows for these cities: Paris 75101-75120 (20 rows), Lyon 69381-69389 (9 rows), Marseille 13201-13216 (16 rows). Total 45 rows in the output.
- City totals 75056 (Paris), 69123 (Lyon), 13055 (Marseille) do not appear in BPE 2025 (0 rows), so nothing needed dropping. The build script also removes them defensively from the population join. The population file contains these city totals; they are excluded so nothing is double counted.
- 13200 is not a valid code and does not appear.
- Population for Paris/Lyon/Marseille is available at arrondissement level in the RP2023 file (the 75056, 69123, 13055 rows were excluded from the output).

## Other handling

- The output universe is the 34,915 DEPCOMs with at least one BPE 2025 equipment (any TYPEQU), plus 2 RP2023 population codes that are absent from the BPE 2025: 15031 (Celles) and 50587 (Taillepied). These are zero-count rows, probably communes that changed status after the 2023 perimeter; they were kept so the population column is complete. 34,898 BPE codes join to RP2023 population; the other 17 are Mayotte (see below). Communes with no equipment at all are not in the BPE and are absent from this file.
- Mayotte (976, 97601-97617, 17 communes): present in the BPE but **no `population_rp2023`** value (not covered by the RP2023 file); counts are valid.
- Zero counts mean no equipment of that TYPEQU in the BPE 2025; they are not proof of absence in reality (BPE covers the public-facing set of equipment).

## Reproduction

The build is a one-off Python/pandas script (scratch, not committed): read `BPE25.parquet` (columns DEPCOM, DEP, LIBCOM, TYPEQU, STATUT_DIFFUSION), group counts per DEPCOM x TYPEQU for the selected codes, left/outer join with RP2023 population on the 5-digit code, drop 75056/69123/13055.
