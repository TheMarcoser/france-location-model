import csv
# code|name|pop_total(denominateur 2023)|<15|15-24|25-39|40-54|55-64|65+   (source: datagouv resource c3fd94a5..., year 2023)
DATA = """06029|Cannes|74350|13.28|9.92|14.59|18.63|13.07|30.51
83126|La Seyne-sur-Mer|63732|15.88|9.88|17.2|18.13|13.11|25.79
29019|Brest|142346|13.93|20.06|21.83|16.48|10.07|17.63
14118|Caen|109400|11.74|23.85|21.32|14.97|9.21|18.9
66136|Perpignan|121616|17.08|13.38|17.26|17.89|11.44|22.95
42218|Saint-Étienne|173136|17.02|17.25|18.49|16.45|10.26|20.53
95585|Sarcelles|59173|23.67|15.57|18.56|18.43|10.56|13.21
06004|Antibes|77637|13.84|8.46|19.06|18.35|12.61|27.69
77284|Meaux|56905|21.84|13.95|21.99|19.12|9.53|13.57
73065|Chambéry|59964|16.78|15.93|20.32|17.47|10.01|19.49
30189|Nîmes|151839|16.71|15.35|17.4|17.51|11.7|21.34
82121|Montauban|62945|16.73|12.54|16.3|19.76|12.16|22.5
38185|Grenoble|156140|14.43|21.1|24.65|15.95|8.62|15.26
68066|Colmar|66970|15.92|12.76|18.82|18.62|12.26|21.61
06088|Nice|357737|15.37|12.7|18.19|18.51|11.85|23.38
11262|Narbonne|57587|14.98|11.58|15.9|18.32|12.66|26.56
13055|Marseille|886040|17.39|12.95|19.88|18.65|11.59|19.54
79191|Niort|59854|14.62|12.66|17.87|19.67|12.36|22.82
44184|Saint-Nazaire|74568|15.93|11.7|16.77|18.87|12.1|24.64
56121|Lorient|58329|13.78|14.43|19.94|17.22|11.82|22.82
92040|Issy-les-Moulineaux|67669|17.13|11.61|24.5|21.85|10.47|14.44
86194|Poitiers|89916|13.91|27.48|19.76|14.52|8.55|15.78
33063|Bordeaux|267991|13.42|19.7|25.47|17.53|8.92|14.97
92024|Clichy|64410|17.6|12.39|28.28|19.62|10.13|11.98
92026|Courbevoie|82902|16.27|12.23|24.96|20.39|11.0|15.15"""
rows = [l.split("|") for l in DATA.strip().splitlines()]
codes_done = {r[0] for r in rows}
cities = list(csv.DictReader(open("/home/claude/barbershops/demographie2/cities_99.csv", encoding="utf-8")))
missing = [c["code_commune"] for c in cities if c["code_commune"] not in codes_done]
out = "/home/claude/barbershops/demographie2/age_cities.csv"
with open(out, "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f)
    w.writerow(["code","name","year","pop_total","share_0_14","share_15_24","share_25_39","share_40_54","share_55_64","share_65plus"])
    for r in rows:
        w.writerow([r[0], r[1], 2023, r[2]] + r[3:9])
print("written", len(rows), "rows")
print("missing", len(missing), " ".join(missing))
