import csv, json, re, os
OUT = "/home/claude/barbershops/autres"
SRC = "/tmp/claude-tool-results/373897bf-8abf-534a-a227-432f2f9cd234/"

def parse_tool_json(path):
    data = json.load(open(path, encoding="utf-8"))
    text = "".join(b.get("text", "") for b in data if b.get("type") == "text")
    rows, cur = [], None
    for line in text.split("\n"):
        if re.match(r"^\s{2}Row \d+:", line):
            cur = {}
            rows.append(cur)
        elif cur is not None:
            m = re.match(r"^\s{4}([^:]+?): ?(.*)$", line)
            if m:
                cur[m.group(1).strip()] = m.group(2).strip()
    return rows

def write(name, rows, cols):
    with open(os.path.join(OUT, name), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)
    print(name, len(rows))

# 1. Fonds de commerce, activity containing "oiffure" (91 rows)
fonds = parse_tool_json(SRC + "toolu_01Lm8RwaBPoYxq9gH7yN2MK2-3d3276fb.json")
fonds_cols = ["activite","activites_couvertes","perimetre","code","nom","ventes","prix_median_eur",
              "prix_premier_quartile_eur","prix_troisieme_quartile_eur","ventes_moins_de_50000_eur",
              "ventes_de_50000_a_150000_eur","ventes_de_150000_a_300000_eur","ventes_plus_de_300000_eur",
              "periode_debut","periode_fin","page"]
write("fonds_commerce_coiffure.csv", fonds, fonds_cols)

# 2. Commune-level "Coiffure" (A501) - first 200 rows of 16,119 only
a501 = parse_tool_json(SRC + "toolu_01GnV1hg7vE7NFGawfdoqKSr-b35c9556.json")
a501_cols = ["code_insee","commune","code_departement","population_municipale_2023","code_type",
             "type_activite","nombre_2025","nombre_pour_1000_habitants","departement_pour_1000_habitants","france_pour_1000_habitants"]
write("artisans_communes_coiffure_A501_sample200.csv", a501, a501_cols)

# 3. Linkuma Paris (75) - statistics by trade (all 10 trades, small)
paris = [
 dict(departement="Paris", metier="Plombiers", fiches_etudiees=470, fiches_lien_site_web=394, part_lien_site_web_pct=83.8, fiches_sans_lien=69, part_sans_lien_pct=14.7),
 dict(departement="Paris", metier="Électriciens", fiches_etudiees=440, fiches_lien_site_web=331, part_lien_site_web_pct=75.2, fiches_sans_lien=102, part_sans_lien_pct=23.2),
 dict(departement="Paris", metier="Couvreurs", fiches_etudiees=219, fiches_lien_site_web=146, part_lien_site_web_pct=66.7, fiches_sans_lien=72, part_sans_lien_pct=32.9),
 dict(departement="Paris", metier="Menuisiers", fiches_etudiees=246, fiches_lien_site_web=198, part_lien_site_web_pct=80.5, fiches_sans_lien=43, part_sans_lien_pct=17.5),
 dict(departement="Paris", metier="Peintres en bâtiment", fiches_etudiees=288, fiches_lien_site_web=241, part_lien_site_web_pct=83.7, fiches_sans_lien=47, part_sans_lien_pct=16.3),
 dict(departement="Paris", metier="Garages automobiles", fiches_etudiees=237, fiches_lien_site_web=178, part_lien_site_web_pct=75.1, fiches_sans_lien=55, part_sans_lien_pct=23.2),
 dict(departement="Paris", metier="Coiffeurs", fiches_etudiees=1671, fiches_lien_site_web=813, part_lien_site_web_pct=48.7, fiches_sans_lien=549, part_sans_lien_pct=32.9),
 dict(departement="Paris", metier="Boulangeries", fiches_etudiees=1050, fiches_lien_site_web=424, part_lien_site_web_pct=40.4, fiches_sans_lien=546, part_sans_lien_pct=52.0),
 dict(departement="Paris", metier="Fleuristes", fiches_etudiees=414, fiches_lien_site_web=250, part_lien_site_web_pct=60.4, fiches_sans_lien=135, part_sans_lien_pct=32.6),
 dict(departement="Paris", metier="Restaurants", fiches_etudiees=2842, fiches_lien_site_web=2274, part_lien_site_web_pct=80.0, fiches_sans_lien=438, part_sans_lien_pct=15.4),
]
write("linkuma_paris75_presence_web_par_metier.csv", paris,
      ["departement","metier","fiches_etudiees","fiches_lien_site_web","part_lien_site_web_pct","fiches_sans_lien","part_sans_lien_pct"])

# 4. Linkuma IDF - coiffeurs by department (8 rows)
idf_dept = [
 ("Paris",75,1671,573,435,109,63,25.1,13.8),
 ("Seine-et-Marne",77,1259,214,126,30,15,23.8,11.1),
 ("Yvelines",78,1125,229,141,33,22,23.4,14.2),
 ("Essonne",91,1115,228,137,30,17,21.9,11.7),
 ("Hauts-de-Seine",92,1029,215,129,28,18,21.7,13.2),
 ("Seine-Saint-Denis",93,825,142,90,22,11,24.4,12.2),
 ("Val-de-Marne",94,1118,227,149,37,18,24.8,11.4),
 ("Val-d'Oise",95,982,174,121,38,22,31.4,17.4),
]
rows = [dict(zip(["departement_nom","departement_code","nb_fiches_maps","nb_domaines_distincts","nb_domaines_analysables",
                  "nb_domaines_balisage_local","nb_domaines_horaires","taux_balisage_local_pct","taux_trio_pct"], r)) for r in idf_dept]
write("linkuma_idf_coiffeurs_par_departement.csv", rows,
      ["departement_nom","departement_code","nb_fiches_maps","nb_domaines_distincts","nb_domaines_analysables",
       "nb_domaines_balisage_local","nb_domaines_horaires","taux_balisage_local_pct","taux_trio_pct"])

# 5. Linkuma IDF - regional by trade (11 rows)
idf_reg = [
 ("Ensemble des dix métiers",62040,21625,31.1,15.2),
 ("Plombiers",3036,1820,42.3,24.8),
 ("Électriciens",4034,1983,34.8,15.2),
 ("Couvreurs",6245,3762,33.7,16.0),
 ("Menuisiers",2462,1393,30.6,13.9),
 ("Peintres en bâtiment",3392,1903,33.7,13.7),
 ("Garages automobiles",7479,2021,36.7,16.7),
 ("Coiffeurs",9124,1694,24.7,12.6),
 ("Boulangeries",6489,605,22.5,11.7),
 ("Fleuristes",2046,598,27.1,11.9),
 ("Restaurants",21498,7959,27.7,14.4),
]
rows = [dict(zip(["metier","nb_fiches_maps","nb_domaines_distincts","taux_balisage_local_pct","taux_trio_pct"], r)) for r in idf_reg]
write("linkuma_idf_region_par_metier.csv", rows,
      ["metier","nb_fiches_maps","nb_domaines_distincts","taux_balisage_local_pct","taux_trio_pct"])
