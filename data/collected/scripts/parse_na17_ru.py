import json, glob, re, csv, os
SRC = "/tmp/claude-tool-results/373897bf-8abf-534a-a227-432f2f9cd234"
OUT = "/home/claude/barbershops/emploi/urssaf_na17_RU_autres_services_dep_1998_2025.csv"
rows = {}
files = []
for f in glob.glob(os.path.join(SRC, "*.json")):
    try:
        d = json.load(open(f, encoding="utf-8"))
    except Exception:
        continue
    text = d[0]["text"] if isinstance(d, list) and d and isinstance(d[0], dict) and "text" in d[0] else ""
    if "Filter: Secteur NA17i exact RU autres activit" not in text:
        continue
    files.append(os.path.basename(f))
    for block in re.split(r"\n\s+Row \d+:\n", "\n" + text.split("Data (")[-1].split("\n", 1)[-1]):
        rec = {}
        for line in block.splitlines():
            m = re.match(r"^\s+([^:]+): ?(.*)$", line)
            if m:
                rec[m.group(1).strip()] = m.group(2).strip()
        if "__id" in rec:
            rows[rec["__id"]] = rec
cols = ["__id","Région","Ancienne région","Département","Code département","Grand secteur d'activité","Secteur NA17i","Année","Nombre d'établissements","Effectifs salariés moyens","Masse salariale (brute)"]
alias = {"Code département":"Code département"}
with open(OUT, "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh)
    w.writerow(["__id","region","ancienne_region","departement","code_departement","grand_secteur","secteur_na17i","annee","nb_etablissements","effectifs_salaries_moyens","masse_salariale_brute_eur"])
    for k in sorted(rows, key=lambda x: int(x)):
        r = rows[k]
        cd = r.get("﻿﻿Code département") or r.get("Code département") or ""
        w.writerow([r.get("__id"), r.get("Région"), r.get("Ancienne région"), r.get("Département"), r.get("Code département", ""), r.get("Grand secteur d'activité"), r.get("Secteur NA17i"), r.get("Année"), r.get("Nombre d'établissements"), r.get("Effectifs salariés moyens"), r.get("Masse salariale (brute)")])
print("files used:", len(files), "unique rows:", len(rows))
