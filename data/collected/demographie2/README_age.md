# Age structure data (France), 2023

## Sources (data.gouv.fr, Tabular API only)
- Dataset: "Répartition de la population par classe d'âge", id 69b9894ffa179da17eaee463
- Departements resource: ffa2ca0d-a631-42a5-a1e3-d4255569fe78 (606 rows, 101 units)
- Communes resource: c3fd94a5-ff94-4c33-ae5b-b9811bd72a1f (one query per commune, filter geocode_commune)
- Description resource: 30db6f04-5f50-4b38-9432-db7bc56f1ac0

## Year
2023 (latest available; 2012 and 2017 also exist in the dataset, not used).

## Method
- Shares come from the `valeur` column (percent). `pop_total` comes from `denominateur`.
- Classes: "Moins de 15 ans" -> share_0_14; "15-24 ans"; "25-39 ans"; "40-54 ans"; "55-64 ans"; "65 ans ou plus" -> share_65plus.
- Values were copied from tool outputs into /home/claude/work/communes_2023_raw.psv (pipe-delimited), then written to CSV by /home/claude/work/build_cities_final.py. Nothing was typed from memory.
- Spot-check: 3 fresh queries (Rueil-Malmaison 92063, Aix-en-Provence 13001, Béziers 34032) match the written rows. Earlier spot-check (Marseille, Bordeaux, Brest) also matched.

## Files
- age_dep.csv: 101 departements. Mayotte (976) left blank (no row values retrieved).
- age_cities.csv: all 99 communes from cities_99.csv, 2023 rows.

## Gaps
- Sex-by-age data: not collected (search did not complete).
- Mayotte blank in age_dep.csv.
- Proxy returned intermittent "Bad Gateway" errors; each failed query was retried until it succeeded.
- Commune values were lost once in a context reset before being saved to disk; they were re-queried and saved to the raw file before the CSV was built.
