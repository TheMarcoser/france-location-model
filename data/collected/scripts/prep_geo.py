import json, csv
from shapely.geometry import shape, mapping
from shapely.ops import transform
from pyproj import Transformer
T = Transformer.from_crs("EPSG:4326", "EPSG:2154", always_xy=True).transform
G = '/home/claude/geo/'
def load(fn, tol):
    out = {}
    for f in json.load(open(G+fn))['features']:
        code = f['properties']['code']
        if not f.get('geometry'): continue
        if code.startswith('97'): continue
        g = transform(T, shape(f['geometry'])).simplify(tol, preserve_topology=True)
        if g.is_empty: continue
        polys = [g] if g.geom_type == 'Polygon' else list(g.geoms)
        rings = []
        for p in polys:
            for r in [p.exterior] + list(p.interiors):
                pts = [(round(x/100), round(y/100)) for x, y in r.coords]
                if len(pts) < 4: continue
                flat = [pts[0][0], pts[0][1]]
                for (a, b), (c, d) in zip(pts, pts[1:]):
                    flat += [c-a, d-b]
                rings.append(flat)
        if rings: out[code] = {'n': f['properties']['nom'], 'r': rings, 'c': [round(g.centroid.x/100), round(g.centroid.y/100)]}
    return out
com = load('communes-version-simplifiee.geojson', 250)
dep = load('departements-version-simplifiee.geojson', 400)
json.dump(com, open('/home/claude/work/com_geo.json', 'w'), separators=(',', ':'))
json.dump(dep, open('/home/claude/work/dep_geo.json', 'w'), separators=(',', ':'))
sal = {r['code_insee']: r for r in csv.DictReader(open('/home/claude/barbershops/bpe_equipements/coiffure_communes_2025_full.csv'))}
pop = {r['code_commune']: r for r in csv.DictReader(open('/home/claude/barbershops/demographie/communes_population_2025.csv'))}
metro_sal = {k for k in sal if not k.startswith('97')}
print('communes geo', len(com), 'dep', len(dep))
print('salon communes metro', len(metro_sal), 'missing in geo', len(metro_sal - set(com)), sorted(metro_sal - set(com))[:15])
print('pop communes metro', sum(1 for k in pop if not k.startswith('97')), 'pop missing in geo', len({k for k in pop if not k.startswith('97')} - set(com)))
