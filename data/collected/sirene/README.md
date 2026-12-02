# Barbershops / coiffure - data.gouv.fr pull (SIRENE)

Pulled: 2026-12-02 via mcp__datagouv__* tools only.

## Result summary
- The INSEE SIRENE stock (establishments with NAF 96.02A) could NOT be queried. Its resources are not in the Tabular API ("not found" on the CSV zip resource ID, "Not available via Tabular API" on the parquet resource). No rows were pulled from it, and no NAF or barber-name filter was applied to it.
- One usable aggregated dataset was found and saved (salons de coiffure per city, 100 largest French cities).
- No barber-specific dataset was found (search "barber" returned only unrelated results).

## Datasets

### 1. Base Sirene des entreprises et de leurs établissements (SIREN, SIRET) - INSEE
- Dataset ID: 5b7ffc618b4c4169d30727e0
- URL: https://www.data.gouv.fr/datasets/base-sirene-des-entreprises-et-de-leurs-etablissements-siren-siret
- Stock dated 01 Dec 2026. Relevant resources (not pulled):
  - StockEtablissement CSV zip, 2.7 GB, resource 0651fb76-bcf3-4f6a-a38d-bc04fa708576
    https://static.data.gouv.fr/resources/base-sirene-des-entreprises-et-de-leurs-etablissements-siren-siret/20261201-074733/stock-stocketablissement-csv.zip
  - StockEtablissement parquet, 2.1 GB, resource a29c1297-1f92-4e2a-8f6b-8c902ce96c5f
    https://static.data.gouv.fr/resources/base-sirene-des-entreprises-et-de-leurs-etablissements-siren-siret/20261201-075748/stock-stocketablissement-parquet.parquet
  - StockUniteLegale CSV zip, 944 MB, resource 825f4199-cadd-486c-ac46-a65a8ea1a047 (legal form, employer band at unit level)
    https://static.data.gouv.fr/resources/base-sirene-des-entreprises-et-de-leurs-etablissements-siren-siret/20261201-074150/stock-stockunitelegale-csv.zip
  - StockUniteLegale parquet, 688 MB, resource 350182c9-148a-46e0-8389-76c2ec1374a3
  - StockEtablissementHistorique (closures and state history), CSV 1.2 GB resource 88fbb6b4-0320-443e-b739-b4376a012c32; parquet 844 MB resource 2b3a0c79-f97b-46b8-ac02-8be6c1f01a8c
    https://static.data.gouv.fr/resources/base-sirene-des-entreprises-et-de-leurs-etablissements-siren-siret/20261201-075940/stock-stocketablissementhistorique-parquet.parquet
- Field documentation (pdf): resource 48e55481-82cf-4d90-9db0-49612e15c36c (unite legale), 65946639-3150-4492-a988-944e2633531e (etablissement).

### 2. Commerces de proximité dans les 100 plus grandes villes (Étude Locale)
- Dataset ID: 6b00ca8e4dcc75c94af21c8c
- URL: https://www.data.gouv.fr/datasets/commerces-de-proximite-dans-les-100-plus-grandes-villes-nombre-detablissements-densite-et-rang-pour-dix-activites
- Resource ID: 199ed8cc-89a7-4ae2-bb01-fa9a4aed01e1 (CSV, source https://etudelocale.fr/data/barometre-commerces.csv)
- Built from SIRENE; date_des_donnees = 2026-11-01. Contains 10 activities, 1000 rows total.

## Files

| File | Contents | Rows | Filter used |
|---|---|---|---|
| commerces_proximite_salons_de_coiffure_100_villes.csv | Activity "Salon de coiffure" (the coiffure activity in this dataset) per city, establishments, employers, per 10k inhabitants, openings/closures over 12 months, city rank | 100 (+ header) | query_resource_data, filter_column=activite, filter_operator=contains, filter_value="oiffure", single page (page_size 200) |

Notes on that file: evolution_pct and evolution_depuis are empty in the source for this activity. Values are as returned by the Tabular API. The file was written from the API output in the agent session.

## Filters not run / gaps
- NAF 96.02A (activitePrincipaleEtablissement contains "96.02") on StockEtablissement: NOT run. Tabular API does not expose that resource.
- Barber name match (denominationUsuelleEtablissement / enseigne1Etablissement contains "barber", "barbier", "barbershop"): NOT run, same reason.
- Creation series by NAF: no pre-aggregated series for NAF 96.02A found in this session. Not searched further.
- Coverage: only the 100 largest cities. No commune-level, département-level, or national count of NAF 96.02A.
- Not checked: "Prix de vente des fonds de commerce par activité et par département" (dataset 6b0a218dbeada020cc012e98, BODACC-based). Might include a coiffure activity, not verified.

## Next step for a later run (download outside this tool)
Download the StockEtablissement parquet (2.1 GB) or CSV zip (2.7 GB) from the URLs above, then filter in Python:
- activitePrincipaleEtablissement in {"96.02A", "9602A"}
- denominationUsuelleEtablissement or enseigne1Etablissement matching barber/barbier/barbershop (case-insensitive)
- Fields to keep: siret, dateCreationEtablissement, etatAdministratifEtablissement, codeCommuneEtablissement, activitePrincipaleEtablissement, enseigne1Etablissement, denominationUsuelleEtablissement, categorieJuridique (from unite legale), trancheEffectifsEtablissement.
Join unite legale on siren for legal form and employee band if needed.
