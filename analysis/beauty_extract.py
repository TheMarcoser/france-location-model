"""Beauty institutes (NAF 96.02B) extract from the local SIRENE stock, with 96.02A for comparison.

Inputs (read-only):
  data/raw/sirene/etablissements/naf_96.parquet   SIRENE establishments, stock 1 May 2026
  data/raw/sirene/unites_legales/unites_part*.parquet   legal units (siren, legal form, sex)
Outputs (data/derived/beauty/):
  beauty_counts_commune.csv, beauty_points.parquet, beauty_segments.json,
  beauty_chains_top40.csv, flows.json, survival.json

Conventions:
  - closure date = dateDebut when etatAdministratifEtablissement == 'F'
  - censor date = 2026-05-01 (stock date)
  - overseas communes (INSEE 97x / 98x) are excluded everywhere (mainland France)
  - Paris, Lyon, Marseille are kept at arrondissement level only (no city total rows)
  - no personal names are written anywhere; sign names appear only in the chain list
    after manual review (brand-type names only)
Run from the repo root: python3 analysis/beauty_extract.py
"""
import json
import os
import re
import unicodedata

import numpy as np
import pandas as pd
import pyarrow.compute as pc
import pyarrow.dataset as ds

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_ETAB = os.path.join(ROOT, "data/raw/sirene/etablissements/naf_96.parquet")
RAW_UL = os.path.join(ROOT, "data/raw/sirene/unites_legales")
OUT = os.path.join(ROOT, "data/derived/beauty")
os.makedirs(OUT, exist_ok=True)

CENSOR = pd.Timestamp("2026-05-01")
LAST12_START = pd.Timestamp("2025-05-01")
COHORTS = range(2012, 2022)
YEARS = range(2010, 2026)

COLS = [
    "siret", "dateCreationEtablissement", "caractereEmployeurEtablissement",
    "activitePrincipaleRegistreMetiersEtablissement", "codeCommuneEtablissement",
    "coordonneeLambertAbscisseEtablissement", "coordonneeLambertOrdonneeEtablissement",
    "dateDebut", "etatAdministratifEtablissement", "enseigne1Etablissement",
    "enseigne2Etablissement", "enseigne3Etablissement", "denominationUsuelleEtablissement",
    "activitePrincipaleEtablissement", "activitePrincipaleNAF25Etablissement",
]


def strip_accents(s):
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")


def norm(s):
    s = strip_accents(str(s)).lower()
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


# ---------- segment regexes (applied to normalised sign text) ----------
SEGMENTS = [  # order = priority for the single 'segment' label
    ("nails", r"ongl|nail|manucure"),
    ("lashes_brows", r"\bcils?\b|\bcil|lash|sourcil|brow"),
    ("spa_massage", r"\bspa\b|massage|bien ?etre|\bzen\b|hammam"),
    ("hair_removal_laser", r"epil|laser|\bwax|\bcire\b"),
    ("tanning", r"bronz|\buv\b|solarium|\btan\b|tanning"),
    ("makeup", r"maquill|make ?up"),
    ("aesthetic_medical", r"esthetique medicale|medical|injection|cryo|minceur|amincissement"),
    ("barber_leakage", r"barb|coiff"),
]
SEG_RE = [(name, re.compile(rx)) for name, rx in SEGMENTS]


def segment_of(text):
    flags = {name: bool(rx.search(text)) for name, rx in SEG_RE}
    seg = next((n for n, _ in SEG_RE if flags[n]), None)
    return seg, flags


def load_etab():
    d = pd.read_parquet(RAW_ETAB, columns=COLS)
    d = d[d.activitePrincipaleEtablissement.isin(["96.02A", "96.02B"])].copy()
    d["naf"] = d.activitePrincipaleEtablissement
    d["commune"] = d.codeCommuneEtablissement.astype("string")
    d["overseas"] = d.commune.fillna("").str[:2].isin(["97", "98"])
    d["siren"] = d.siret.str[:9]
    d["created"] = pd.to_datetime(d.dateCreationEtablissement, errors="coerce")
    d["closed"] = d.etatAdministratifEtablissement.eq("F")
    d["closed_on"] = pd.to_datetime(d.dateDebut, errors="coerce").where(d.closed)
    d["active"] = ~d.closed
    d["employer"] = d.caractereEmployeurEtablissement.eq("O")
    d["x"] = pd.to_numeric(d.coordonneeLambertAbscisseEtablissement, errors="coerce")
    d["y"] = pd.to_numeric(d.coordonneeLambertOrdonneeEtablissement, errors="coerce")
    d.loc[(d.x <= 0) | (d.y <= 0), ["x", "y"]] = np.nan
    reg = d.activitePrincipaleRegistreMetiersEtablissement.fillna("")
    # Register subcodes: 9602A* = hair, 9602B* = beauty. Letter A/B after 9602 is
    # assumed to be salon (xA? first letter 'A') vs home/mobile (second letter 'B').
    # 9602AA/9602AB are documented in HISTORY.md; 9602BA/9602BB are assumed to follow the same pattern.
    d["reg_code"] = reg.where(reg.str.startswith("9602"), "")
    # place: strictly Craft Register codes (fixed at registration) for BOTH beauty (9602BA/BB)
    # and hair (9602AA/AB). Never use NAF25 (96.21G/H) for survival/flows: it is filled for 100%
    # of open but only ~5.7% of closed establishments (massive survivorship leak).
    n25 = d.activitePrincipaleNAF25Etablissement.fillna("")
    hair_place = np.select(
        [reg.eq("9602AA"), reg.eq("9602AB")], ["shop", "home"], "unknown")
    beauty_place = np.select(
        [reg.eq("9602BA"), reg.eq("9602BB")], ["shop", "home"], "unknown")
    d["place"] = np.where(d.naf == "96.02A", hair_place, beauty_place)
    d["naf25"] = n25
    # sign text
    parts = d[["enseigne1Etablissement", "enseigne2Etablissement", "enseigne3Etablissement",
               "denominationUsuelleEtablissement"]].fillna("").astype(str)
    d["sign_all"] = parts.agg(" ".join, axis=1).map(norm)
    d["sign_main"] = parts.apply(lambda r: next((norm(v) for v in r if norm(v) not in ("", "nd")), ""), axis=1)
    segs = d.sign_all.map(segment_of)
    d["segment"] = [s[0] or ("other_named" if t else "other_unnamed") for s, t in zip(segs, d.sign_main)]
    flagdf = pd.DataFrame([s[1] for s in segs], index=d.index)
    d = pd.concat([d, flagdf.add_prefix("seg_")], axis=1)
    d["named"] = d.sign_main.ne("")
    return d


def add_legal(d):
    import pyarrow as pa
    vs = pa.array(pd.Index(d.siren.dropna().unique()).values)
    parts = []
    for f in sorted(os.listdir(RAW_UL)):
        if not f.endswith(".parquet"):
            continue
        t = pq_read_filtered(os.path.join(RAW_UL, f), vs)
        parts.append(t)
    ul = pd.concat(parts).drop_duplicates("siren")
    d = d.merge(ul, on="siren", how="left")
    cj = pd.to_numeric(d.categorieJuridiqueUniteLegale, errors="coerce")  # stored as int64
    d["sole_trader"] = cj.eq(1000)
    d["legal_form"] = np.select([d.sole_trader, cj.notna()],
                                ["sole_trader", "company"], "unknown")
    d["founder_sex"] = d.sexeUniteLegale.where(d.sole_trader)
    return d


def pq_read_filtered(path, vs):
    dset = ds.dataset(path)
    t = dset.to_table(columns=["siren", "categorieJuridiqueUniteLegale", "sexeUniteLegale"],
                      filter=pc.field("siren").isin(vs))
    return t.to_pandas()


def move_flag(d):
    """Closed establishment whose SIREN opens another establishment of the same NAF within 90 days."""
    d["moved"] = False
    sub = d[d.created.notna()][["siret", "siren", "naf", "created"]]
    closed = d[d.closed & d.closed_on.notna()][["siret", "siren", "naf", "closed_on"]]
    m = closed.merge(sub, on=["siren", "naf"], suffixes=("", "_o"))
    m = m[(m.siret != m.siret_o) & (m.created >= m.closed_on - pd.Timedelta(days=90))
          & (m.created <= m.closed_on + pd.Timedelta(days=90))]
    d.loc[d.siret.isin(m.siret), "moved"] = True
    return d


def r(x, nd=1):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x), nd)


def main():
    d = load_etab()
    print("96.02A/B rows", len(d), "overseas", int(d.overseas.sum()))
    d = d[~d.overseas].copy()
    d = add_legal(d)
    d = move_flag(d)

    B = d[d.naf == "96.02B"]
    A = d[d.naf == "96.02A"]
    Bact = B[B.active]
    Aact = A[A.active]

    # ---------- 1. commune table ----------
    tot_b = Bact.groupby("commune").size().rename("b_active_total")
    shop = Bact[Bact.place == "shop"].groupby("commune").size().rename("b_active_shop")
    home = Bact[Bact.place == "home"].groupby("commune").size().rename("b_active_home")
    unk = Bact[Bact.place == "unknown"].groupby("commune").size().rename("b_active_place_unknown")
    emp = Bact[Bact.employer].groupby("commune").size().rename("b_active_employer")
    tot_a = Aact.groupby("commune").size().rename("a_active_total")
    ct = pd.concat([tot_b, shop, home, unk, emp, tot_a], axis=1).fillna(0).astype(int)
    ct.index.name = "commune_code"
    ct = ct.reset_index()
    ct.to_csv(os.path.join(OUT, "beauty_counts_commune.csv"), index=False)
    print("communes with 96.02B active", int((ct.b_active_total > 0).sum()))

    # ---------- 2. points ----------
    pts = Bact[["siret", "commune", "x", "y", "created", "employer", "place", "segment", "siren"]].copy()
    pts["shop_home"] = pts.place
    pts = pts.drop(columns=["place"])
    chain_sites = Bact.groupby("sign_main").size()
    chain_names = set(chain_sites[(chain_sites >= 5) & (chain_sites.index != "")].index)
    pts["chain_sign"] = Bact.sign_main.values
    pts["chain"] = pts.chain_sign.isin(chain_names) & pts.chain_sign.ne("")
    pts["created_after_stock"] = pts.created > CENSOR  # 171 openings dated after the stock date: data anomaly, kept and flagged
    pts["created"] = pts.created.dt.date.astype("string")
    pts = pts.drop(columns=["chain_sign", "siren"])
    pts.to_parquet(os.path.join(OUT, "beauty_points.parquet"), index=False)

    # ---------- segments (active + openings by year) ----------
    seg_summary = {}
    for seg in ["nails", "lashes_brows", "spa_massage", "hair_removal_laser", "tanning", "makeup",
                "aesthetic_medical", "barber_leakage", "other_named", "other_unnamed"]:
        a = Bact[Bact.segment == seg]
        op = B[B.segment == seg].created.dt.year.value_counts().to_dict()
        seg_summary[seg] = {
            "active": int(len(a)),
            "active_shop": int((a.place == "shop").sum()),
            "active_home": int((a.place == "home").sum()),
            "openings_by_year": {int(k): int(v) for k, v in sorted(op.items()) if pd.notna(k) and 2015 <= k <= 2025},
        }
    flag_counts = {c.replace("seg_", ""): int(Bact[c].sum()) for c in Bact.columns if c.startswith("seg_")}
    seg_summary["_any_flag_active_counts"] = flag_counts
    seg_summary["_named_active"] = int(Bact.named.sum())
    seg_summary["_unnamed_active"] = int((~Bact.named).sum())
    json.dump(seg_summary, open(os.path.join(OUT, "beauty_segments.json"), "w"), indent=1)

    # ---------- 4. chains (top 40, sign names only; manual review done separately) ----------
    chains = (Bact[Bact.sign_main.ne("")].groupby("sign_main")
              .agg(active_sites=("siret", "size"), distinct_siren=("siren", "nunique"),
                   shop=("place", lambda s: int((s == "shop").sum())),
                   home=("place", lambda s: int((s == "home").sum())))
              .reset_index())
    chains = chains[chains.active_sites >= 5].sort_values(["active_sites", "sign_main"], ascending=[False, True])
    chains.insert(0, "rank", range(1, len(chains) + 1))
    # sign strings that are generic descriptors or non-beauty entities (reviewed by hand on the top 40)
    GENERIC = {"institut de beaute", "esthetic center", "l institut", "l onglerie", "l instant beaute",
               "instant beaute", "grain de beaute", "espace beaute", "institut", "bains douches municipaux",
               "escale beaute", "atelier beaute", "l atelier beaute", "carlance", "moi je"}
    chains["note"] = np.where(chains.sign_main.isin(GENERIC), "generic, non-brand or possibly a first name: check before use", "")
    chains.rename(columns={"sign_main": "sign_normalised"}).head(40).to_csv(
        os.path.join(OUT, "beauty_chains_top40.csv"), index=False)
    print("signs with >=5 active sites", len(chains))

    # ---------- 5. flows and reconstructed stock ----------
    def flow_row(df, y):
        o = df[df.created.dt.year == y]
        c = df[df.closed_on.dt.year == y]
        return {"open_total": int(len(o)), "open_shop": int((o.place == "shop").sum()),
                "open_home": int((o.place == "home").sum()), "open_place_unknown": int((o.place == "unknown").sum()),
                "open_employer": int(o.employer.sum()),
                "close_total": int(len(c)), "close_shop": int((c.place == "shop").sum()),
                "close_home": int((c.place == "home").sum()), "close_place_unknown": int((c.place == "unknown").sum()),
                "close_employer": int(c.employer.sum())}

    flows = {"naf": "96.02B", "vintage": "SIRENE stock 1 May 2026", "by_year": {}, "last_12_months": {}}
    for y in YEARS:
        row = flow_row(B, y)
        ye = pd.Timestamp(f"{y}-12-31")
        yb = pd.Timestamp(f"{y}-01-01")
        act_end = int(((B.created <= ye) & (B.closed_on.isna() | (B.closed_on > ye))).sum())
        row["net"] = row["open_total"] - row["close_total"]
        row["active_end_reconstructed"] = act_end
        flows["by_year"][str(y)] = row
    # last 12 months: openings with creation in (1 May 2025, 1 May 2026], closures with dateDebut in same window
    o12 = B[B.created.gt(LAST12_START) & B.created.le(CENSOR)]
    c12 = B[B.closed_on.gt(LAST12_START) & B.closed_on.le(CENSOR)]
    flows["last_12_months"] = {
        "window": "2025-05-02 to 2026-05-01",
        "open_total": int(len(o12)), "open_shop": int((o12.place == "shop").sum()),
        "open_home": int((o12.place == "home").sum()), "open_place_unknown": int((o12.place == "unknown").sum()),
        "open_employer": int(o12.employer.sum()),
        "close_total": int(len(c12)), "close_shop": int((c12.place == "shop").sum()),
        "close_home": int((c12.place == "home").sum()), "close_place_unknown": int((c12.place == "unknown").sum()),
        "close_employer": int(c12.employer.sum()),
        "net": int(len(o12) - len(c12)),
        "active_on_censor_date": int(len(Bact)),
    }
    # openings/closures in 2026 only (so far) for transparency
    flows["note"] = ("Closures are registered late; the most recent year is incomplete. "
                     "'employer' is the current employer flag (not at opening). "
                     "active_end_reconstructed uses creation and closure dates only.")
    json.dump(flows, open(os.path.join(OUT, "flows.json"), "w"), indent=1)

    # 96.02A flows for comparison of the same kind (totals only)
    fa = {str(y): {"open_total": int((A.created.dt.year == y).sum()),
                   "close_total": int((A.closed_on.dt.year == y).sum())} for y in YEARS}
    flows["comparison_96_02A_totals"] = fa
    json.dump(flows, open(os.path.join(OUT, "flows.json"), "w"), indent=1)

    # ---------- 6. survival ----------
    def surv(df, horizon_years, label):
        """Share still open N years after creation, for eligible establishments only."""
        cohort = df[df.created.dt.year.isin(list(COHORTS))].copy()
        cohort["horizon"] = cohort.created + pd.DateOffset(years=horizon_years)
        el = cohort[cohort.horizon <= CENSOR].copy()
        closed_by = el.closed_on.notna() & (el.closed_on <= el.horizon)
        el["survived"] = ~closed_by
        el["survived_incl_moves"] = el.survived | (closed_by & el.moved)
        return el

    def summarise(el, mask, name):
        g = el[mask]
        n = int(len(g))
        if n == 0:
            return {"n": 0}
        return {"n": n, "share_active": r(100 * g.survived.mean()),
                "share_active_incl_moves": r(100 * g.survived_incl_moves.mean()),
                "share_closed": r(100 * (1 - g.survived.mean()))}

    def groups(el):
        return {
            "all": pd.Series(True, index=el.index),
            "shop": el.place.eq("shop"),
            "home": el.place.eq("home"),
            "place_unknown": el.place.eq("unknown"),
            "employer": el.employer,
            "non_employer": ~el.employer,
            "sole_trader": el.legal_form.eq("sole_trader"),
            "company": el.legal_form.eq("company"),
            "founder_male_sole_trader": el.legal_form.eq("sole_trader") & el.founder_sex.eq("M"),
            "founder_female_sole_trader": el.legal_form.eq("sole_trader") & el.founder_sex.eq("F"),
        }

    out = {"naf_codes": {"96.02B": "beauty institutes (instituts de beauté)", "96.02A": "hairdressing (comparison)"},
           "cohorts": "creation year 2012-2021, mainland France",
           "censor_date": "2026-05-01",
           "rule": ("survived at N years = not closed on or before creation + N years; "
                    "only establishments whose N-year date is on or before the censor date are included; "
                    "closure date = dateDebut when etat F; 'incl_moves' counts a closure followed by a same-NAF "
                    "opening by the same SIREN within 90 days as survival"),
           "vintage": "SIRENE stock 1 May 2026; legal units same stock",
           "results": {}}
    for naf_label, df in [("96.02B", d[d.naf == "96.02B"]), ("96.02A", d[d.naf == "96.02A"])]:
        res = {}
        for N in (3, 5):
            el = surv(df, N, naf_label)
            # segments only for beauty (and for hair with the same regex, for comparability)
            gmask = groups(el)
            block = {g: summarise(el, m, g) for g, m in gmask.items()}
            block["segment"] = {s: summarise(el, el.segment.eq(s), s) for s in el.segment.unique()}
            block["by_cohort_all"] = {str(c): summarise(el, el.created.dt.year.eq(c), str(c)) for c in COHORTS
                                      if (el.created.dt.year == c).any()}
            block["by_cohort_shop"] = {str(c): summarise(el, el.created.dt.year.eq(c) & el.place.eq("shop"), str(c))
                                       for c in COHORTS}
            block["by_cohort_home"] = {str(c): summarise(el, el.created.dt.year.eq(c) & el.place.eq("home"), str(c))
                                       for c in COHORTS}
            res[f"{N}y"] = block
            res[f"{N}y"]["_eligible_n"] = int(len(el))
        out["results"][naf_label] = res
    json.dump(out, open(os.path.join(OUT, "survival.json"), "w"), indent=1, default=str)

    # ---------- sanity prints ----------
    print("active 96.02B", len(Bact), "shop", int((Bact.place == "shop").sum()),
          "home", int((Bact.place == "home").sum()), "employer", int(Bact.employer.sum()))
    print("active 96.02A", len(Aact))
    print("sign-level chain sites>=5:", len(chains), "chain sites in points:", int(pts.chain.sum()))
    print("moves flagged (closed B):", int(B.moved.sum()), "of closed", int(B.closed.sum()))


if __name__ == "__main__":
    main()
