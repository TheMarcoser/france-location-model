# Immigration et revenus par âge: recherche data.gouv.fr (Tabular API uniquement)

Date de la recherche: 2026-12-02. Aucune donnée exploitable via la Tabular API n'a été trouvée, donc aucun CSV de résultats n'a été produit (immigration_dep.csv, immigration_cities.csv, income_by_age_dep.csv absents).

## (A) Part d'immigrés / étrangers par département et par commune

| Dataset (id) | Source | Année | Contenu | Accès | Statut |
|---|---|---|---|---|---|
| Population immigrée par sexe, âge et pays de naissance regroupé (ex IMG1B) (6a45abc64f8fc56396398ea4) | Insee | 2023 | Immigrés par sexe, âge, pays de naissance | CSV Melodi (res. 04af45cd-...) | Pas de Tabular API. Niveau national/régional probable, pas de commune. |
| Population immigrée par sexe, âge et pays de naissance détaillé (6a45abc64f8fc56396398ea3) | Insee | 2023 | idem, détail | non interrogé | idem |
| Population détaillée par sexe, âge et nationalité (NAT1) (6a430a7b994f73a50d54d38a) | Insee | 2023 | Population par nationalité | CSV Melodi (res. a25481e8-...) | Pas de Tabular API |
| Population ... nationalité actuelle (13 regroupements) (6ae28d2cf6ca4aa822266536) | Insee | 2023 | idem, regroupé | CSV Melodi (res. 9b7e6c88-...) | Pas de Tabular API |
| Population - Principaux indicateurs - Iris (6ad16a7506eea90157a47a35) | Insee | 2023 | Population IRIS (sans détail nationalité) | CSV Melodi (res. fafe7709-...) | Pas de Tabular API (testé: id absent) |
| Niveau IRIS France, 1964 variables (6a0db7a7fa455e938f5024dc) | MyDataBall | 2022 | 1959 variables par IRIS, dont immigration probable (non vérifié) | CSV 459,8 Mo (res. c59eb7f8-...) | Pas de Tabular API. Dictionnaire non inspecté. Le fichier ne peut pas être téléchargé ici. |
| Profil sociodémographique des bureaux de vote (6a2985e159e24abf5e9f164d) | Estimation par interpolation INSEE RP 2022 + Filosofi 2021 | 2022 | Origine, âge, revenus par bureau de vote | Parquet 36,7 Mo (res. 70a048dc-...) | Format parquet, pas de Tabular API. Pas de commune directe. |

Recherches sans résultat exploitable: "immigrés", "population immigrée", "nationalité commune", "recensement immigrés commune", "part étrangers département". Résultats hors sujet ou non Tabular: Ministère de l'intérieur 2013 (population immigrée, par département, non Tabular, 2013 donc pas le plus récent), SIG-GR (Luxembourg, hors France), Rennes Métropole 2014 et Soissons 2014 (une seule commune, 2014).

## (B) Revenus par tranche d'âge, par département

| Dataset (id) | Source | Année | Contenu | Accès | Statut |
|---|---|---|---|---|---|
| Niveau de vie médian et taux de pauvreté par tranche d'âge, sexe et statut d'occupation du logement en 2023 (69fa8692be78f3c3482c49b3) | Insee (Filosofi) | 2023 | Niveau de vie médian et taux de pauvreté par tranche d'âge, par département et région, France métropolitaine + La Réunion | CSV Melodi (res. b3dccf5b-..., 1de899b2-...) | Le plus pertinent, mais pas de Tabular API (ids testés: "non trouvé"). Mise à jour 2026-10-09. |
| Revenus, pauvreté et niveau de vie - Données carroyées (5d8e16106f44410332a79994) | Insee | 2019 et antérieur | Carroyage 200 m / 1 km | Liens vers insee.fr | Pas de revenu par âge du référent. |

Le filtre "âge du référent fiscal" n'apparaît dans aucun titre trouvé. Le dataset 69fa8692... est la meilleure correspondance (tranche d'âge, par département), mais il indique "tranche d'âge" de la personne et non du référent fiscal: à vérifier dans le fichier.

## Gaps
- Aucune ressource d'immigrés/étrangers par commune ou par département n'est interrogeable via query_resource_data. Les fichiers Insee sont des CSV Melodi (api.insee.fr), non tabulaires dans le catalogue.
- Le dataset MyDataBall IRIS (2022, 459,8 Mo) n'a pas de Tabular API. Il n'a pas été possible de vérifier les variables immigration ni le code commune.
- Le fichier bureaux de vote est en parquet, non interrogeable ici.
- Données pour télécharger: Melodi CSV (DS_RP_TD_IMMI_AGESEX_PAYSNAISS_R_PRINC_2023, DS_FILOSOFI_SAGE_LOG_TP_NIVVIE_2023, DS_RP_TD_NAT_AGESEX_PRINC_2023), IRIS 2022 MyDataBall, parquet bureaux de vote. Téléchargement non possible depuis ce shell.
- Erreurs "Bad Gateway" répétées sur search_datasets, list_dataset_resources et query_resource_data (retries effectués).
