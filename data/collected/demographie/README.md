# Demographie et revenus France - extraction data.gouv.fr (Tabular API)

Date d'extraction : 2026-12-02. Outils : mcp__datagouv__ uniquement (pas de curl/wget).

## Fichiers

| Fichier | Lignes | Contenu | Cle de jointure |
|---|---|---|---|
| departements_reference.csv | 101 | Code DEP, code region REG, nom, chef-lieu (COG 2026) | DEP |
| filosofi2021_dep_med_pauvrete.csv | 101 | Par DEP : mediane du niveau de vie disponible (MED_SL, EUR/an) et taux de pauvreté à 60 % (PR_MD60, %), Filosofi 2021 | DEP |

## Sources

1. **COG 2026, departements** - dataset 58c984b088ee386cdb1261f3, resource e5f32177-5841-4a46-9c17-f8ff94bd38fc (v_departement_2026.csv). 101 lignes retrouvees, toutes ecrites.
2. **Filosofi 2021 (principaux indicateurs pauvrete, niveau de vie)** - dataset 69dfa98bda55a687d20bae47, resource d4fd659a-d107-4b15-b134-2452035dadb9 (DS_FILOSOFI_CC_2021_data.csv), filtre GEO_OBJECT=DEP. 1 960 lignes au total. Pages 1 à 10 de 200 lignes lues. Mesures utilisees : MED_SL (EUR/an) et PR_MD60 (%). Les autres mesures (D1_SL, D9_SL, NUM_PER, NUM_HH, etc.) sont dans la source mais non pivotees.
3. **COG 2026, communes** - dataset 58c984b088ee386cdb1261f3, resource c5800591-813b-4ce2-9a3f-739a9c5d9558 (v_commune_2026.csv), 37 496 lignes. **Non extrait** (environ 188 pages de 200 lignes, hors budget).
4. **Population legale / population par age et sexe (INSEE)** - dataset 6a430a7e994f73a50d54d390 (resource 26191b47-3592-444a-b7da-f6ee43b8f0bd, DS_RP_TD_POPULATION_AGESEX_PRINC 2023) et dataset 67e34386efc54deb6b388bac (resource ae305c99-d5a1-4854-b3bb-80b5cbe1f8e4, DS_POPULATIONS_REFERENCE 2023). **Non extrait** : la Tabular API repond « This resource ID was not found in the Tabular API ». Fichiers melodi disponibles hors API : https://api.insee.fr/melodi/file/DS_RP_TD_POPULATION_AGESEX_PRINC/DS_RP_TD_POPULATION_AGESEX_PRINC_2023_CSV_FR et https://api.insee.fr/melodi/file/DS_POPULATIONS_REFERENCE/DS_POPULATIONS_REFERENCE_2023_CSV_FR (non lus, car hors Tabular API et hors outils autorises).

## Lacunes

- **Population legale par commune et par departement** : absente (voir source 4).
- **Population par age et sexe, part des hommes de 15 à 44 ans** : absente (voir source 4).
- **Referentiel commune (code INSEE, nom, DEP, REG, classe urbain/rural)** : non extrait (source 3). La grille de densite / unite urbaine n'a pas ete recherchee.
- **Filosofi, pages 2 et 5** : deux appels ont echoue en « Bad Gateway » (issue inconnue), puis ont ete relances ; page 2 a fini par repondre au 3e essai, page 5 au 2e. Les 10 pages sont donc bien couvertes.
- **Filosofi, valeurs manquantes dans le pivot** : 78 (PR_MD60 non present dans les pages lues). 971, 973 et 976 (DOM) : aucune ligne MED_SL/PR_MD60 lue dans les pages ; 972 et 974 apparaissent sous leur code GEO.
- **Codes DOM dans Filosofi** : GEO utilise 972 (Martinique) et 974 (La Reunion), pas 971/973/976 ; ces codes sont a verifier en jointure.
- Les valeurs du pivot ont ete transcrites depuis les pages lues dans la session ; aucun controle croise automatique n'a ete fait.

## Jointure

- DEP : code departement sur 2 caracteres (01 … 95, 2A, 2B) puis 971 à 976 en 3 caracteres. Attention aux zeros en tete si le CSV est relu comme nombre.
- COM : non disponible dans cette extraction (5 caracteres, source 3 non telechargee).

## Added by main session
- communes_population_2025.csv: all current communes (commune-actuelle) with population, département, region, zone. Source: data.gouv dataset "Découpage administratif" (683424208089f77caf78f448), npm package @etalab/decoupage-administratif@5.3.0 (INSEE COG 2025 + populations légales). Département totals can be derived by summing.
- arrondissements_municipaux_population_2025.csv: Paris/Lyon/Marseille arrondissements with population.

## 2023 income and poverty (added 2 Dec 2026, replaces Filosofi 2021 in the analysis)
- revenus_pauvrete_dep_2023.csv: median standard of living (niveau de vie médian, €) and poverty rate (%), 2023, by département. Source: data.gouv "Niveau de vie médian" (69b9895e1bf5eccb0bd6c7af, resource d1c1f90b-59b2-4d3d-b75a-d01a84d6fcd1) and "Taux de pauvreté" (69b98967c2b58654a828f944, resource 3f9aac26-f07b-4201-aa9c-45720115afee), published 4 Nov 2026 (Tableau de bord des mobilités durables, from INSEE). Guadeloupe, Martinique, Guyane, Mayotte blank in source. Commune and EPCI files also exist in those datasets.
