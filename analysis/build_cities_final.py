import csv
rows = [l.rstrip("\n").split("|") for l in open("/home/claude/work/communes_2023_raw.psv", encoding="utf-8") if l.strip()]
cities = list(csv.DictReader(open("/home/claude/barbershops/demographie2/cities_99.csv", encoding="utf-8")))
codes = [r[0] for r in rows]
assert len(codes) == len(set(codes)), "duplicate codes"
want = [c["code_commune"] for c in cities]
missing = [c for c in want if c not in set(codes)]
extra = [c for c in codes if c not in set(want)]
print("raw rows", len(rows), "missing", missing, "extra", extra)
name_by_code = {c["code_commune"]: c["ville"] for c in cities}
order = {c: i for i, c in enumerate(want)}
rows.sort(key=lambda r: order.get(r[0], 999))
with open("/home/claude/barbershops/demographie2/age_cities.csv", "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f)
    w.writerow(["code","name","year","pop_total","share_0_14","share_15_24","share_25_39","share_40_54","share_55_64","share_65plus"])
    for r in rows:
        w.writerow([r[0], r[1], 2023, r[2]] + r[3:9])
print("written", len(rows))
