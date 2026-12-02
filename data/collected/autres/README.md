# Autres jeux de données data.gouv.fr (coiffure / barbier)

Périmètre : hors SIRENE, INSEE BPE, URSSAF, population/revenus (traités par d'autres agents).
Date de consultation : 2026-12-02.

## Fichiers produits

| Fichier | Source (dataset / resource) | Lignes | Contenu |
|---|---|---|---|
| fonds_commerce_coiffure.csv | Prix de vente des fonds de commerce (Étude Locale) / resource 2967b068 | 91 | Activité "Salon de coiffure" : ventes et prix médian/quartiles par périmètre (France, région, département), 2021-11 à 2026-11 |
| artisans_communes_coiffure_A501_sample200.csv | Artisans, commerces et professions libérales de santé par commune (2025) / resource dce0547e | 200 (sur 16 119) | Coiffure (A501) par commune : nombre 2025, pour 1 000 habitants. Échantillon des 200 premières lignes seulement |
| linkuma_paris75_presence_web_par_metier.csv | Présence web des commerces et artisans à Paris (Linkuma) / resource b337f1d1 | 10 | Par métier à Paris, part des fiches Google Maps avec lien vers site web (Coiffeurs : 1 671 fiches, 48,7 % avec site) |
| linkuma_idf_coiffeurs_par_departement.csv | Données structurées locales des commerces et artisans, IDF (Linkuma) / resource 66177e75 | 8 | Coiffeurs par département d'IDF : fiches Maps, taux de balisage local, taux TRIO |
| linkuma_idf_region_par_metier.csv | Idem, IDF / resource 635cfdd1 | 11 | Dix métiers en IDF, dont coiffeurs (9 124 fiches, balisage local 24,7 %) |

Remarques : les lignes de Paris et des départements IDF ont été recopiées à partir des sorties de l'API Tabulaire (colonnes retenues uniquement). Les colonnes "fiches_lien_reseau_plateforme" (Coiffeurs Paris : 308) et "taux_trio" ne sont pas toutes reprises dans les CSV Paris; voir la ressource source pour le détail.

## Catalogue des jeux pertinents

| Titre | ID dataset | Éditeur | URL | Pertinence | Statut |
|---|---|---|---|---|---|
| Prix de vente des fonds de commerce par activité et par département | 6b0a218dbeada020cc012e98 | Étude Locale (BODACC) | https://www.data.gouv.fr/datasets/prix-de-vente-des-fonds-de-commerce-par-activite-et-par-departement | Prix de cession des salons de coiffure (médiane France 45 000 EUR, 6 308 ventes) | Pulled : fonds_commerce_coiffure.csv |
| Artisans, commerces et professions libérales de santé par commune (2025) | 6afde6c011e8e91c20eeb563 | (concurrence par métier) | https://www.data.gouv.fr/datasets/artisans-commerces-et-professions-liberales-de-sante-par-commune-nombre-et-densite-pour-1-000-habitants-2025 | Nombre de coiffeurs par commune (Coiffure A501 : 94 998 en France, 1,395 pour 1 000 hab.) | Partiel : sample 200 lignes. Fichier commune de 442 847 lignes (35,5 Mo) hors budget API; à télécharger en direct (static.data.gouv.fr) |
| Présence web des commerces et artisans à Paris (75) | 6ae21ce00b4f9992d9bdec6b | Linkuma | https://www.data.gouv.fr/datasets/presence-web-des-commerces-et-artisans-a-paris-75 | Présence web des coiffeurs parisiens | Pulled : linkuma_paris75_presence_web_par_metier.csv |
| Données structurées locales des commerces et artisans, Île-de-France | 6ae35ff6311e4cfa901ace65 | Linkuma | https://www.data.gouv.fr/datasets/donnees-structurees-locales-des-commerces-et-artisans-ile-de-france | Coiffeurs par département et région (balisage local, TRIO) | Pulled : 2 CSV. Autres régions Linkuma (14 datasets, même structure) non pullées |
| Coordonnées des enseignes de Coiffure comportant des jeux de mots cocasses | 62877291b9b1939cc5edce0e | (non renseigné) | https://www.data.gouv.fr/datasets/coordonnees-des-enseignes-de-coiffure-comportant-des-jeux-de-mots-cocasses-dans-leur-appellation | Liste géolocalisée de salons (coiffeurs.json, 3,3 Mo) | Non tabulaire (JSON, pas dans l'API Tabulaire); non téléchargé (shell sans accès internet) |
| Les commerces pour la beauté et le bien-être à Issy-les-Moulineaux | 54e4a4efc751df4b9f46738a | Ville d'Issy-les-Moulineaux | https://www.data.gouv.fr/datasets/les-commerces-pour-la-beaute-et-le-bien-etre-a-issy-les-moulineaux | Liste de coiffeurs et instituts à Issy | Non pullé : ressource non présente dans l'API Tabulaire (export data.issy.com) |
| Consommer local (agrégat de 3 sources) | 6262a30be300e9f3373c675a | Ville d'Évry-Courcouronnes | https://www.data.gouv.fr/datasets/consommer-local-agregat-de-3-sources | Commerces locaux (OSM) | Interrogé : aucune ligne "coiffure" trouvée (filtre catégorie) sur 39 lignes. Non retenu |
| Commerces de proximité dans les 100 plus grandes villes | 6b00ca8e4dcc75c94af21c8c | Étude Locale (SIRENE) | https://www.data.gouv.fr/datasets/commerces-de-proximite-dans-les-100-plus-grandes-villes-nombre-detablissements-densite-et-rang-pour-dix-activites | Dix activités de service dont probablement coiffure | Catalogué, non pullé (dérivé SIRENE) |
| Démographie des entreprises | 53699260a3a729239d203ee9 | INSEE | https://www.data.gouv.fr/datasets/demographie-des-entreprises | Créations/cessations d'entreprises (pas de découpage coiffure identifié) | Catalogué, non pullé (dérivé SIRENE) |
| Créations d'entreprises et d'établissements par secteur A21 / A10 | 683f8e739bf2fdce342f1774 ; 6a73d0613000b965ffaa3470 | INSEE | https://www.data.gouv.fr/datasets/creations-dentreprises-et-detablissements-au-niveau-communal-et-supra-communal-par-secteur-dactivite-a10-et-forme-legale | Créations par secteur (coiffure au sein des services aux particuliers, niveau A10) | Catalogué, non pullé (dérivé SIRENE) |

## Recherches sans résultat pertinent
"CAP coiffure", "brevet professionnel coiffure", "apprentissage contrats coiffure", "indice des prix services coiffure", "barbier", "barber", "hairdresser" (un seul résultat, Evry), "défaillances entreprises" (erreur réseau; "défaillances" seul : aucun jeu sectoriel). Aucun jeu CAP/BP coiffure ni IPC coiffure trouvé sur data.gouv.fr avec ces requêtes.

## Non traité
- Répertoire des métiers / registre des artisans : pas trouvé de jeu national tabulaire.
- Fichier commune Coiffure complet (16 119 lignes filtrées, 442 847 au total) : 81 pages à 200 lignes, hors budget. Télécharger le CSV statique depuis static.data.gouv.fr.
