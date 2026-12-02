# Emploi coiffure / barbiers (France) - données data.gouv.fr

Collecte faite via les outils mcp__datagouv__* (Tabular API uniquement). Date de collecte: 2026-12-02.

## Fichiers sauvegardés

| Fichier | Contenu | Lignes | Période |
|---|---|---|---|
| urssaf_na17_RU_autres_services_dep_1998_2025.csv | Établissements, effectifs salariés moyens et masse salariale brute, secteur privé, par département x secteur NA17i "RU autres activités de services" | 2 800 (100 départements x 28 années) | 1998-2025 |
| urssaf_na88_96_autres_services_personnels_france_1998_2025.csv | Idem, France entière, NA88 division 96 "autres services personnels" | 28 | 1998-2025 |
| scripts/parse_na17_ru.py (dans /home/claude/barbershops/) | Script qui reconstruit le CSV NA17 à partir des sorties Tabular API sauvegardées | - | - |

## Datasets sources

1. Nombre d'établissements employeurs, effectifs salariés et masse salariale du secteur privé, par département x secteur NA17i et par an (depuis 1998)
   - Dataset ID: 61e2107e00267e39ed36072d (Urssaf / Acoss)
   - Resource ID (CSV, Tabular API): f00d02e8-fff1-42cf-9206-4fc6c28f5d1a
   - Resource JSON (non tabulaire): e7cddffe-76b7-4365-ac8d-39a98b40908a
   - URL dataset: https://www.data.gouv.fr/datasets/nombre-detablissements-employeurs-effectifs-salaries-et-masse-salariale-du-secteur-prive-par-departement-x-secteur-na17i-et-par-an-depuis-1998
   - Fichier brut: https://open.urssaf.fr/api/explore/v2.1/catalog/datasets/nombre-etab-effectifs-salaries-et-masse-salariale-secteur-prive-dep-x-na17i/exports/csv?use_labels=true
   - Filtre: Secteur NA17i = "RU autres activités de services" (exact), tri Année asc, 14 pages de 200, dédoublonnage par __id (2 800 lignes uniques, aucune troncature).
   - Gap: NA17 n'isole pas le 96.02 (coiffure). RU regroupe aussi soins de beauté (96.02B) et d'autres services personnels. Aucune ventilation 96.02 n'est disponible à ce niveau.

2. Nombre d'établissements employeurs, effectifs salariés et masse salariale du secteur privé, France entière x NA88i et par an (depuis 1998)
   - Dataset ID: 61d784a161825aaf438b8e9e (Urssaf / Acoss)
   - Resource ID (CSV, Tabular API): 30bf414f-62c4-4549-b676-50e0a0a060bb
   - URL dataset: https://www.data.gouv.fr/datasets/nombre-etab-effectifs-salaries-et-masse-salariale-du-secteur-prive-france-entiere-x-na88-et-par-an-depuis-1998
   - Filtre: Secteur NA88i contient "Autres services personnels" (28 lignes, 1 page). Données saisies à partir de la sortie de l'outil.
   - Gap: division 96 entière, pas de 96.02 seul.

## Datasets repérés mais non extraits

- Nombre d'établissements employeurs et effectifs salariés du secteur privé, par commune x APE (au 31/12 depuis 2006)
  - Dataset ID: 5efd242c72595ba1a48628f2. Resource CSV 2757f3fd-cbd3-479c-9824-893639d3c456 et JSON 0e3a7c18-bdbb-4b3e-b532-b4c175566882. Ce sont les seules ressources qui ventilent par code APE (96.02A) et par commune. Aucune des deux n'est disponible via Tabular API (erreur "not found"). Fichier brut: https://open.urssaf.fr/api/explore/v2.1/catalog/datasets/etablissements-et-effectifs-salaries-au-niveau-commune-x-ape-last/exports/csv?use_labels=true . Non téléchargé (le shell n'accède pas à ces sites, et la consigne impose les outils datagouv).
- Enquête Besoins en Main d'Oeuvre (BMO), France Travail, dataset 561fa564c751df4f2acdbb48, 12 ressources xlsx (2015-2026). Aucune n'est dans la Tabular API. Fichiers bruts (non téléchargés):
  - 2026: https://www.francetravail.org/files/live/sites/peorg/files/documents/Statistiques-et-analyses/Open-data/BMO/Base-open-data-BMO-2026.xlsx
  - 2025: https://www.francetravail.org/files/live/sites/peorg/files/documents/Statistiques-et-analyses/Open-data/BMO/Base_open_data_BMO_2025.xlsx
  - 2024 à 2015: archives .zip sur francetravail.org et pole-emploi.org (voir list_dataset_resources).
  - Pas de filtre métier coiffure extrait: il faut ouvrir les xlsx.
- API Marché du travail (France Travail), dataservice 672cf65f739fcf87e0f02be2: API, pas un fichier. Les outils disponibles ne permettent pas d'appeler une API tierce. Non utilisée.
- Données de travailleurs indépendants / micro-entrepreneurs en coiffure: aucun jeu trouvé dans le catalogue avec ces outils.

## Limites

- Aucune donnée spécifique coiffure (96.02A) en effectifs ou masse salariale n'a été obtenue au niveau département. Le niveau NA17 utilisé est un proxy large.
- Pour la série 96.02A par commune, il faut le CSV commune x APE (lien ci-dessus).
- Les BMO sont en xlsx, non lisibles via les outils datagouv.
- Quelques appels Tabular ont renvoyé "Bad Gateway". Ils ont été relancés et les pages reconstituées sans trou (2 800 lignes uniques).
- Les sorties Tabular de plus de 90 Ko ont été écrites dans /tmp/claude-tool-results/373897bf-8abf-534a-a227-432f2f9cd234/ et parsées par le script.
