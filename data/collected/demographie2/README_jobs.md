# Emplois au lieu de travail: départements et 99 villes (2023)

## Source retenue
- Jeu: "Indice de concentration de l'emploi", organisation Tableau de bord des mobilités durables, dataset id 69b9896d1c7cf501adf140fa (mis à jour 2026-11-04).
- Ressource commune: b4f1bb42-ab1b-4493-8639-0b2ab7a9fb3b (104 625 lignes, années 2012, 2017, 2023).
- Ressource département: 92591db7-adb3-4099-a018-9d6055085c8a (303 lignes = 101 territoires x 3 années).
- Année retenue: 2023, la plus récente du jeu.
- Champs: `numerateur` = emplois disponibles dans le territoire (colonne `jobs`); `denominateur` = actifs ayant un emploi résidant dans le territoire; `valeur` = indice (emplois pour 100 actifs résidents).
- Limite de fiabilité: `numerateur` est donné avec décimales (ex. 36149.41), ce qui suggère une valeur estimée ou arrondie, pas un comptage brut.

## Sources étudiées mais non utilisées pour les effectifs
- INSEE "Emploi au lieu de travail - Principaux indicateurs" (dataset 685d96240b33ade4e2634258, ressources CSV DS_RP_EMPLOI_LT_COMP 2022 et 2023, api.insee.fr): fichiers complets, non interrogeables via la Tabular API (Tabular API indisponible, pas de ressource commune filtrable). Piste pour recouper ou remplacer la source ci-dessus, à télécharger hors de ce cadre.

## Étudiants (bloqué, non collecté)
- Jeu retenu: "Effectifs d'étudiants inscrits... " (dataset 53699373a3a729239d2041c5), ressource CSV 40477c50-4b7b-4f28-ae5b-c9302fabb9ef. Seule ressource interrogeable par la Tabular API parmi les jeux ministère (les jeux 64c32f4c..., 66fa986c..., 586dae72... ont leurs CSV non interrogeables).
- Année la plus récente: 2025-26 (rentrée 2025, champ annee_universitaire).
- Colonnes utiles: niveau_geographique (valeur "Commune"), geo_nom, geo_id (code INSEE commune), regroupement (TOTAL pour le total), sexe (1 et 2 à sommer), effectif.
- Bloquant: une ligne par commune x regroupement x sexe x année (249 294 lignes commune, 140 573 lignes regroupement=TOTAL). Le filtre ne accepte qu'une colonne, donc aucune agrégation par commune n'est possible en peu d'appels. Pour les 99 villes il faudrait environ 99 requêtes, chacune renvoyant plusieurs centaines de lignes à sommer à la main, ce qui dépasse le budget.
- Solution proposée: télécharger le CSV complet (URL: data.enseignementsup-recherche.gouv.fr/explore/dataset/fr-esr-atlas_regional-effectifs-d-etudiants-inscrits/download?format=csv) hors de cet outil, filtrer niveau_geographique=Commune, annee_universitaire=2025-26, regroupement=TOTAL, puis sommer effectif par geo_id.
- Aucun fichier students_cities.csv n'a été écrit (pas de données partielles).

## Fichiers
- jobs_dep.csv: 101 lignes (métropole, Corse 2A/2B, DOM 971-974, Mayotte 976 vide: non publié).
- jobs_cities.csv: 99 lignes, codes INSEE de cities_99.csv, aucun manquant ni doublon.

## Vérifications
- Lyon (69123): 343011.81 (concordant avec la requête filtrée).
- Bouches-du-Rhône (13): 880169.43 (concordant).
- Nice (06088): 158810.94 (concordant).

## Lacunes
- Étudiants par commune: non collectés.
- Mayotte: aucune valeur.
- Les années 2012 et 2017 existent dans le jeu mais n'ont pas été conservées.
- Le jeu ne distingue pas les emplois salariés et non salariés.

## Étudiants par commune 2025-26 (mise à jour, remplace la section bloquée ci-dessus)
- Jeu: dataset 53699373a3a729239d2041c5, ressource 40477c50-4b7b-4f28-ae5b-c9302fabb9ef (Tabular API).
- Requête par commune: filtre `geo_id` exact = code INSEE, tri `annee_universitaire` desc, page_size 200, page 1. Page 2 non nécessaire: les lignes 2025-26 sont contiguës en tête de page 1 (contrôle `other_years_on_page`).
- Total = somme de `effectif` sur `annee_universitaire` = 2025-26 et `regroupement` = TOTAL (sur secteur PU/PR et sexe 1/2). Chaque commune a 4 lignes TOTAL pour 2025-26.
- Résultat: `/home/claude/barbershops/demographie2/students_cities.csv` (code, name, year, students), 98 communes sur 99.
- Vérification: Cergy 24404 (inclut la ligne PR masculin 6649), Créteil 33103, Rennes 74079 recalculés indépendamment: concordant.
- Lacunes:
  - Antibes (06004): 3 erreurs "Bad Gateway" consécutives après relances, non collectée, absente du CSV.
  - Résultats à 0 mais suspects (la ressource ne contient aucune ligne 2025-26 pour ces communes, dernière année présente indiquée): Paris (75056, 2020-21 seulement), Marseille (13055, 2020-21 seulement), Lyon (69123, 2023-24 au plus récent), Le Blanc-Mesnil (93007, 2023-24 au plus récent). Probablement une attribution géographique des établissements (université rattachée à d'autres communes), pas un effectif nul. A ne pas utiliser tel quel.
