# Salons de coiffure par territoire (France) - données data.gouv.fr

Dossier: /home/claude/barbershops/bpe_equipements/

## Fichiers produits

| Fichier | Contenu | Lignes | Filtre |
|---|---|---|---|
| coiffure_communes_2025_partial.csv | Nombre de coiffeurs (type A501 "Coiffure") par commune, 2025 | 2000 (départements 01 à 15, partiel) | type_activite contains "oiffure", niveau = commune |
| bpe_idf_services_particuliers_communes.csv | Table "services aux particuliers" par commune d'Ile-de-France, colonne `coiffure` | 1300 (toutes les communes IDF) | aucun (toutes lignes) |

Scripts de parsing: /home/claude/barbershops/bpe_parse.py et /home/claude/barbershops/parse_coiffure.py (les sorties Tabular API brutes sont dans /tmp/claude-tool-results/373897bf-8abf-534a-a227-432f2f9cd234/).

## Datasets consultés

1. **Artisans, commerces et professions libérales de santé par commune : nombre et densité pour 1 000 habitants (2025)**
   - ID dataset: 6afde6c011e8e91c20eeb563
   - URL: https://www.data.gouv.fr/datasets/artisans-commerces-et-professions-liberales-de-sante-par-commune-nombre-et-densite-pour-1-000-habitants-2025
   - Ressource principale: "Nombre et densité par commune et par activité (2025)", resource ID dce0547e-d511-4b88-8407-b42ac1c08a08 (CSV, 35.5 MB, 442 847 lignes, Tabular API OK)
   - URL brute: https://static.data.gouv.fr/resources/artisans-commerces-et-professions-liberales-de-sante-par-commune-nombre-et-densite-pour-1-000-habitants-2025/20261118-175702/concurrence-par-metier-et-par-commune-2025.csv
   - Ressource liste des activités: 783e5c41-ae49-4bd6-8f28-cd6a3098edd9 (non interrogée par l'API; code A501 identifié directement dans la ressource principale)
   - Année: 2025 (population 2023). Pas de série historique dans ce jeu.
   - **Code Coiffure = A501** (vérifié: `code_type` A501, `type_activite` "Coiffure").
   - Colonnes utiles: code_insee, commune, code_departement, niveau, population_municipale_2023, nombre_2025, nombre_pour_1000_habitants, departement_pour_1000_habitants, france_pour_1000_habitants.
   - Total A501 dans l'API: 16 119 lignes (communes). Extrait: 2000 lignes (pages 1 à 10 de 200, tri par __id).

2. **Les services aux particuliers par commune ou arrondissement (base permanente des équipements)** (Région Île-de-France)
   - ID dataset: 5369987da3a729239d204f92
   - URL: https://www.data.gouv.fr/datasets/les-services-aux-particuliers-par-commune-ou-arrondissement-base-permanente-des-equipements-idf
   - Ressource CSV: e33f6a55-d8a6-4cb3-908b-655f5bceb0ca (Tabular API, 1300 lignes)
   - URL brute: http://data.iledefrance.fr/explore/dataset/les-services-aux-particuliers-par-commune-ou-arrondissement-base-permanente-des-/download?format=csv
   - Année: non indiquée dans les métadonnées consultées (la colonne population_2010 suggère un millésime BPE antérieur à 2020). Non vérifié.
   - Colonne `coiffure` = nombre de coiffeurs par commune. Total IDF parsé: 11 080.

3. **BPE - Base Permanente des Equipements (Geoptis), 2026**
   - ID dataset: 6b001a8b321d72e740f94d9a
   - Ressources: f7babc17-55e1-4eea-81bd-cfaaea9b37bd (CSV, 497 MB) et 2187c5a4-4c09-4c4d-b7ac-4157bb5020f1 (ZIP, 141.7 MB)
   - URLs: https://static.data.gouv.fr/resources/bpe-base-permanente-des-equipements/20261120-100744/base-permanente-des-equipements-geoptis.csv (CSV, non interrogeable: "not available via Tabular API")
   - Non récupéré: trop volumineux et hors Tabular API. C'est la source la plus complète (BPE 2026, TYPEQU coiffure) à traiter en local avec un téléchargement direct.

4. **Base Permanente des Équipements** (Huwise, ID 53698f5aa3a729239d203715): ressource 2018 (bpe-ensemble.csv, 155.6 MB, resource 63a7a69c-0155-4a8e-a73b-2009ee92eda2) non interrogeable via Tabular API. Ressource 2011-2012 (opendatasoft) sans taille.

5. **Données sur la localisation et l'accès de la population aux équipements** (INSEE, ID 67fe0fe2423db9c4a05d8ced): 33 ressources, fichiers parquet par région (2024 et 2025). Non utilisés: format parquet hors Tabular API, et ce sont des données de distance d'accès, pas des comptages.

## Filtres et pagination

- Tabular API, page_size 200 pour l'A501; page_size 100 pour l'IDF (filtre `coiffure greater -1` pour tout récupérer).
- Une page sur deux à trois a renvoyé une erreur "Bad Gateway" et a été relancée.

## Lacunes

- **Extraction A501 incomplète**: 2000 lignes sur 16 119 (pages 1 à 10 sur 81). Le fichier couvre les codes INSEE 01 à 15 (dernier département présent: 15, possiblement tronqué). Il n'est donc pas représentatif de la France. Pour le reste, relancer query_resource_data sur la ressource dce0547e avec page 11 à 81, ou filtrer par code_departement.
- **Pas de série temporelle**: le jeu 2025 ne contient qu'une année. Aucune comparaison 2024 ou 2023 n'a été tirée.
- **Pas d'agrégat département/région**: la ressource contient bien des lignes à niveau "commune" seulement pour ce filtre (le filtre niveau = departement n'a renvoyé aucune ligne). Les taux départementaux existent dans la colonne departement_pour_1000_habitants, mais pas de comptage départemental direct.
- **IDF**: année non vérifiée; la colonne coiffure n'est pas nommée "A501".
- **Autres jeux trouvés, non exploités**: "Commerces de proximité dans les 100 plus grandes villes" (6b00ca8e4dcc75c94af21c8c, source Sirene, 1000 lignes) et "Prix de vente des fonds de commerce" (6b0a218dbeada020cc012e98). Ils ne donnent pas de comptage de salons par territoire au niveau voulu.
- Trois appels de recherche/metadonnées ont échoué (Bad Gateway) et n'ont pas été relancés faute de budget.

## Mise à jour: extraction A501 complète (partielle)

- Fichier complet: coiffure_communes_2025_full.csv (8 200 lignes, communes). Le fichier partiel (2 000 lignes) est conservé.
- Filtre: type_activite contains "oiffure" (code A501), resource dce0547e-d511-4b88-8407-b42ac1c08a08, page_size 200, pages 1 à 40 et 42.
- Pages manquantes: 41 et 43 à 81 (lignes 8 201 à 16 119 non récupérées). Les pages 41, 43 et 44 ont été refusées par le contrôle d'autorisation; les autres ont été relancées une fois après une erreur Bad Gateway.
- Contrôles sur le fichier complet: 0 code INSEE en double; 54 départements distincts (01 à 53 hors 20, plus 2A et 2B); total des salons (somme nombre_2025) = 44 487.
- Couverture: départements 01 à 48 (dont 2A, 2B) complets d'après l'ordre des pages. Le département 49 est partiel, 50 absent, 51 à 53 partiels, 54 et plus absents. Ne pas sommer ces totaux comme national.
- Pour finir l'extraction: pages 41 et 43 à 81 de la même ressource, puis dédoublonner sur code_insee.

## Completed by main session (2 Dec 2026)
coiffure_communes_2025_full.csv is now COMPLETE: 16,119 communes (all with >=1 salon), 101 départements incl. DOM, 0 duplicates, 100,559 salons total (A501 Coiffure, 2025).
Pages 41-80 pulled with filter code_type exact A501; the last page (81) was covered via a query sorted by __id desc. Rows keyed by __id.
Mayotte (976) rows have no population/density values in the source.
