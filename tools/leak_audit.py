"""Automatic SIRENE snapshot leakage detector across all three studies (96.02A, 96.02B, 85.53Z).

For every field from SIRENE etablissements, unites_legales, BAN coordinates, and derived
business-name indicators, evaluates within identical opening cohorts (2016-2021 openings,
mainland France, 3-year survival & open-vs-closed at 2025-11-01):
  1. Fill rate among open vs closed establishments (and within-year adjusted fill gap).
  2. Value distribution shift (e.g., unknown 'U' in sexeUniteLegale, salon vs home in RM).
  3. Solo "fake AUC": out-of-sample / within-cohort AUC when predicting 3-year survival
     (and open-at-cutoff) from that field alone (handling both missingness and categorical values).

Flags any field where:
  - |fill_rate_open - fill_rate_closed| > 5.0 percentage points (within same opening cohort), OR
  - solo_auc > 0.55 (predicting survival from that snapshot field alone).

Note: a high solo AUC on a genuinely predetermined founding characteristic (like legal form
categorieJuridiqueUniteLegale = company vs sole trader) is flagged for human inspection so we
explicitly verify whether it reflects true founding structure vs post-opening snapshot mutation.

Usage:
  python3 tools/leak_audit.py
"""

from __future__ import annotations

import glob
import json
import os
import re

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_JSON = os.path.join(REPO, "data", "derived", "leak_audit.json")

CENSOR_DATE = pd.Timestamp("2025-11-01")
SNAPSHOT_DATE = pd.Timestamp("2026-05-01")

STUDIES = {
    "96.02A": {"name": "Hairdressers & barbershops", "etab_file": "data/raw/sirene/etablissements/naf_96.parquet"},
    "96.02B": {"name": "Beauty salons", "etab_file": "data/raw/sirene/etablissements/naf_96.parquet"},
    "85.53Z": {"name": "Driving schools", "etab_file": "data/raw/sirene/etablissements/naf_85.parquet"},
}

MEN_RE = r"\b(?:BARBER\w*|BARBIER\w*|BARBERIA|BARBERO|BARBE|HOMMES?|MEN|MENS|MAN|GENTLEMAN|GENTLEMEN|GENTS?|MONSIEUR|MESSIEURS|MASCULIN|BOYS?|MR)\b"
AFRO_RE = r"\b(?:AFRO|TRESSES?|BRAIDS?|LOCKS?|LOCS|NATTES?|DEFRISAGE)\b"
NAILS_RE = r"ongle|nail|manucure"


def is_filled(s: pd.Series) -> pd.Series:
    if pd.api.types.is_numeric_dtype(s):
        return s.notna() & np.isfinite(s)
    st = s.fillna("").astype(str).str.strip()
    return (~st.isin(["", "None", "nan", "NaN", "NN", "[ND]"]))


def solo_auc_categorical(vals: pd.Series, y: np.ndarray) -> float:
    """5-fold out-of-fold target-encoded AUC for a single categorical/discrete field
    (captures both missingness and top-30 category distribution differences without overfitting)."""
    s = vals.fillna("__NULL__").astype(str)
    vc = s.value_counts()
    top_cats = vc[vc >= 20].head(30).index
    codes = pd.Categorical(s.where(s.isin(top_cats), "__OTHER__")).codes
    n_cats = int(codes.max()) + 1
    if n_cats < 2 or len(np.unique(y)) < 2:
        return 0.5000
    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    oof = np.zeros(len(y), dtype=float)
    for tr, te in skf.split(codes, y):
        c_tr = codes[tr]
        y_tr = y[tr]
        p0 = float(y_tr.mean())
        cnt = np.bincount(c_tr, minlength=n_cats).astype(float)
        sm_y = np.bincount(c_tr, weights=y_tr, minlength=n_cats)
        enc = (sm_y + 10.0 * p0) / (cnt + 10.0)
        oof[te] = enc[codes[te]]
    auc = float(roc_auc_score(y, oof))
    return max(auc, 1.0 - auc)


def solo_auc_binary(flag: pd.Series, y: np.ndarray) -> float:
    x = flag.astype(float).values
    if np.std(x) < 1e-12 or len(np.unique(y)) < 2:
        return 0.5000
    auc = float(roc_auc_score(y, x))
    return max(auc, 1.0 - auc)


def load_all_ul_for_sirens(sirens: set[str]) -> pd.DataFrame:
    cols = [
        "siren",
        "dateCreationUniteLegale",
        "sexeUniteLegale",
        "trancheEffectifsUniteLegale",
        "categorieEntreprise",
        "dateDebut",
        "etatAdministratifUniteLegale",
        "denominationUniteLegale",
        "denominationUsuelle1UniteLegale",
        "categorieJuridiqueUniteLegale",
        "economieSocialeSolidaireUniteLegale",
        "caractereEmployeurUniteLegale",
        "activitePrincipaleNAF25UniteLegale",
    ]
    parts = []
    for fp in sorted(glob.glob(os.path.join(REPO, "data/raw/sirene/unites_legales/unites_part*.parquet"))):
        u = pd.read_parquet(fp, columns=cols)
        u = u[u["siren"].isin(sirens)]
        parts.append(u)
    return pd.concat(parts, ignore_index=True).drop_duplicates("siren")


def audit_study(naf: str, info: dict, ul_all: pd.DataFrame) -> dict:
    raw = pd.read_parquet(os.path.join(REPO, info["etab_file"]))
    df = raw[raw["activitePrincipaleEtablissement"] == naf].copy()
    df["siren"] = df["siret"].str[:9]
    df["cre"] = pd.to_datetime(df["dateCreationEtablissement"], errors="coerce")
    df["closed_raw"] = df["etatAdministratifEtablissement"] == "F"
    clo = pd.to_datetime(df["dateDebut"], errors="coerce").where(df["closed_raw"])
    df["clo"] = clo.where(clo <= SNAPSHOT_DATE, pd.NaT)
    df["closed_clean"] = df["closed_raw"] & df["clo"].notna()
    com = df["codeCommuneEtablissement"].fillna("").astype(str)
    df["mainland"] = (~com.str.startswith(("97", "98"))) & (com != "") & (com != "[ND]")

    # Cohort: 2016-2021 mainland openings (same 6-year window across all 3 studies so comparisons are apples-to-apples,
    # and every establishment has >= 3.83 years of follow-up before 2025-11-01)
    coh = df[df["mainland"] & (df["cre"] >= "2016-01-01") & (df["cre"] <= "2021-12-31")].copy()
    # Drop 0-day non-starts
    coh = coh[~(coh["closed_clean"] & (coh["clo"] <= coh["cre"]))].copy()
    coh = coh.merge(ul_all, on="siren", how="left", suffixes=("", "_ul"))

    coh["open_year"] = coh["cre"].dt.year.astype(int)
    # Outcome 1: still open at CENSOR_DATE (2025-11-01)
    coh["is_open"] = (~(coh["closed_clean"] & (coh["clo"] <= CENSOR_DATE))).astype(int)
    # Outcome 2: 3-year survival (still open at cre + 3 years)
    dur_y = np.where(coh["closed_clean"] & (coh["clo"] <= CENSOR_DATE), (coh["clo"] - coh["cre"]).dt.days / 365.25, 99.0)
    coh["surv3"] = (dur_y > 3.0).astype(int)

    # Derived fields explicitly requested in Mission 1
    x = pd.to_numeric(coh["coordonneeLambertAbscisseEtablissement"], errors="coerce")
    y_coord = pd.to_numeric(coh["coordonneeLambertOrdonneeEtablissement"], errors="coerce")
    coh["has_coords"] = ((x > 100000) & (y_coord > 6000000)).astype(int)
    coh["is_nd_masked"] = (coh["codePostalEtablissement"].fillna("").astype(str) == "[ND]").astype(int)
    coh["has_enseigne"] = is_filled(coh["enseigne1Etablissement"]).astype(int)
    coh["has_enseigne_raw_incl_nd"] = coh["enseigne1Etablissement"].fillna("").astype(str).str.strip().ne("").astype(int)

    e1_clean = coh["enseigne1Etablissement"].fillna("").astype(str).replace("[ND]", "")
    d1_clean = coh["denominationUsuelleEtablissement"].fillna("").astype(str).replace("[ND]", "")
    nm_raw = (e1_clean + " " + d1_clean)
    coh["named"] = (nm_raw.str.strip() != "").astype(int)
    coh["nails"] = nm_raw.str.lower().str.contains(NAILS_RE, regex=True).astype(int)

    biz_cols = [
        "enseigne1Etablissement",
        "enseigne2Etablissement",
        "enseigne3Etablissement",
        "denominationUsuelleEtablissement",
        "denominationUniteLegale",
        "denominationUsuelle1UniteLegale",
    ]
    biz = coh[biz_cols[0]].fillna("").astype(str)
    for bc in biz_cols[1:]:
        biz = biz + " " + coh[bc].fillna("").astype(str)
    biz = (
        biz.str.upper()
        .str.normalize("NFKD")
        .str.encode("ascii", "ignore")
        .str.decode("ascii")
    )
    coh["clientele_men"] = biz.str.contains(MEN_RE, regex=True).astype(int)
    coh["afro"] = biz.str.contains(AFRO_RE, regex=True).astype(int)

    cj = pd.to_numeric(coh["categorieJuridiqueUniteLegale"], errors="coerce").fillna(-1).astype(int)
    coh["is_sole_trader"] = (cj == 1000).astype(int)
    coh["is_company"] = (cj != 1000).astype(int)

    # Sole-trader subset for sexeUniteLegale audit (companies have no founder sex!)
    sole_mask = coh["is_sole_trader"].values == 1

    # Fields to audit (raw snapshot columns + derived fields)
    audit_fields = [
        # (field_name, kind, subset_mask_or_None)
        ("activitePrincipaleNAF25Etablissement", "cat", None),
        ("activitePrincipaleNAF25UniteLegale", "cat", None),
        ("activitePrincipaleRegistreMetiersEtablissement", "cat", None),
        ("caractereEmployeurEtablissement", "cat", None),
        ("caractereEmployeurUniteLegale", "cat", None),
        ("trancheEffectifsEtablissement", "cat", None),
        ("anneeEffectifsEtablissement", "cat", None),
        ("trancheEffectifsUniteLegale", "cat", None),
        ("categorieEntreprise", "cat", None),
        ("economieSocialeSolidaireUniteLegale", "cat", None),
        ("etablissementSiege", "cat", None),
        ("has_coords", "bin", None),
        ("is_nd_masked", "bin", None),
        ("enseigne1Etablissement", "cat", None),
        ("has_enseigne", "bin", None),
        ("has_enseigne_raw_incl_nd", "bin", None),
        ("denominationUsuelleEtablissement", "cat", None),
        ("denominationUniteLegale", "cat", None),
        ("named", "bin", None),
        ("nails", "bin", None),
        ("clientele_men", "bin", None),
        ("afro", "bin", None),
        ("categorieJuridiqueUniteLegale", "cat", None),
        ("is_sole_trader", "bin", None),
        ("sexeUniteLegale", "cat", sole_mask),
        ("numeroVoieEtablissement", "cat", None),
        ("libelleVoieEtablissement", "cat", None),
        ("codePostalEtablissement", "cat", None),
    ]

    results = []
    for fname, kind, smask in audit_fields:
        sub = coh if smask is None else coh.loc[smask]
        s = sub[fname]
        y_open = sub["is_open"].values
        y_s3 = sub["surv3"].values

        # Fill rate: for binary fields, report positive-rate (1 vs 0); for raw snapshot fields, report non-null/non-[ND] fill rate
        if kind == "bin":
            filled = s.astype(float)
            fill_open = float(filled[y_open == 1].mean() * 100.0)
            fill_closed = float(filled[y_open == 0].mean() * 100.0)
            # Within-opening-year average fill gap (eliminates cohort-age confounding!)
            yr_gaps = []
            for yr, g in sub.groupby("open_year"):
                if (g["is_open"] == 1).sum() >= 20 and (g["is_open"] == 0).sum() >= 20:
                    yr_gaps.append(float(g.loc[g["is_open"] == 1, fname].mean() - g.loc[g["is_open"] == 0, fname].mean()) * 100.0)
            fill_gap_within_yr = float(np.mean(yr_gaps)) if yr_gaps else (fill_open - fill_closed)
            auc_open = solo_auc_binary(s, y_open)
            auc_s3 = solo_auc_binary(s, y_s3)
            auc_fill_only = auc_s3
        else:
            filled = is_filled(s)
            fill_open = float(filled[y_open == 1].mean() * 100.0)
            fill_closed = float(filled[y_open == 0].mean() * 100.0)
            yr_gaps = []
            for yr, g in sub.groupby("open_year"):
                if (g["is_open"] == 1).sum() >= 20 and (g["is_open"] == 0).sum() >= 20:
                    fg = is_filled(g[fname])
                    yr_gaps.append(float(fg[g["is_open"] == 1].mean() - fg[g["is_open"] == 0].mean()) * 100.0)
            fill_gap_within_yr = float(np.mean(yr_gaps)) if yr_gaps else (fill_open - fill_closed)
            auc_open = solo_auc_categorical(s, y_open)
            auc_s3 = solo_auc_categorical(s, y_s3)
            auc_fill_only = solo_auc_binary(filled, y_s3)

        # Within-year 3y survival AUC average (strictly apples-to-apples within same opening cohort!)
        yr_aucs = []
        for yr, g in sub.groupby("open_year"):
            if (g["surv3"] == 1).sum() >= 30 and (g["surv3"] == 0).sum() >= 30:
                if kind == "bin":
                    yr_aucs.append(solo_auc_binary(g[fname], g["surv3"].values))
                else:
                    yr_aucs.append(solo_auc_categorical(g[fname], g["surv3"].values))
        auc_s3_within_yr = float(np.mean(yr_aucs)) if yr_aucs else auc_s3

        # Flag thresholds from Mission 1: |fill gap| > 5.0 pp OR solo AUC > 0.55
        flagged = (abs(fill_gap_within_yr) > 5.0) or (auc_s3_within_yr > 0.55) or (auc_open > 0.55)

        # Extra distribution diagnostics for key fields
        extra = {}
        if fname == "sexeUniteLegale":
            st = s.fillna("NULL").astype(str)
            extra["pct_M_open"] = round(float((st[y_open == 1] == "M").mean() * 100), 1)
            extra["pct_M_closed"] = round(float((st[y_open == 0] == "M").mean() * 100), 1)
            extra["pct_F_open"] = round(float((st[y_open == 1] == "F").mean() * 100), 1)
            extra["pct_F_closed"] = round(float((st[y_open == 0] == "F").mean() * 100), 1)
            extra["pct_U_or_ND_open"] = round(float((~st[y_open == 1].isin(["M", "F"])).mean() * 100), 1)
            extra["pct_U_or_ND_closed"] = round(float((~st[y_open == 0].isin(["M", "F"])).mean() * 100), 1)
        elif fname == "activitePrincipaleRegistreMetiersEtablissement":
            st = s.fillna("NULL").astype(str)
            top_vals = st.value_counts().head(4).index.tolist()
            extra["open_dist"] = {v: round(float((st[y_open == 1] == v).mean() * 100), 1) for v in top_vals}
            extra["closed_dist"] = {v: round(float((st[y_open == 0] == v).mean() * 100), 1) for v in top_vals}
            # Also check fill gap strictly among 2019-2021 vs 2016-2018
            g16 = sub[sub["open_year"] <= 2018]
            g19 = sub[sub["open_year"] >= 2019]
            extra["fill_gap_16_18"] = round(float(is_filled(g16.loc[g16["is_open"]==1, fname]).mean() - is_filled(g16.loc[g16["is_open"]==0, fname]).mean()) * 100, 1)
            extra["fill_gap_19_21"] = round(float(is_filled(g19.loc[g19["is_open"]==1, fname]).mean() - is_filled(g19.loc[g19["is_open"]==0, fname]).mean()) * 100, 1)
        elif fname == "has_coords":
            # Also check separately for companies vs sole traders
            for lbl, mm in [("company", sub["is_company"] == 1), ("sole", sub["is_sole_trader"] == 1)]:
                if mm.sum() > 50:
                    extra[f"{lbl}_open"] = round(float(sub.loc[mm & (sub["is_open"] == 1), fname].mean() * 100), 1)
                    extra[f"{lbl}_closed"] = round(float(sub.loc[mm & (sub["is_open"] == 0), fname].mean() * 100), 1)

        results.append({
            "field": fname,
            "kind": kind,
            "subset": "sole_traders" if smask is not None else "all",
            "n": int(len(sub)),
            "fill_open_pct": round(fill_open, 1),
            "fill_closed_pct": round(fill_closed, 1),
            "fill_gap_within_yr_pp": round(fill_gap_within_yr, 1),
            "auc_fill_s3": round(auc_fill_only, 4),
            "auc_s3_within_yr": round(auc_s3_within_yr, 4),
            "auc_open": round(auc_open, 4),
            "flagged": bool(flagged),
            "extra": extra,
        })

    # Also check: for categorieJuridiqueUniteLegale, can a sole trader (1000) change into a company?
    # In French law (Code de commerce), changing from EI (1000) to SARL/SAS creates a NEW SIREN,
    # whereas SARL <-> SAS keeps the same SIREN (rare). Verify whether UL dateDebut > cre correlates with CJ!
    ul_upd = pd.to_datetime(coh["dateDebut_ul"], errors="coerce")
    cj_info = {
        "pct_ul_modified_after_cre_open": round(float((ul_upd[coh["is_open"] == 1] > coh.loc[coh["is_open"] == 1, "cre"]).mean() * 100), 1),
        "pct_ul_modified_after_cre_closed": round(float((ul_upd[coh["is_open"] == 0] > coh.loc[coh["is_open"] == 0, "cre"]).mean() * 100), 1),
        "note": "In French commercial law, converting a sole trader (EI, 1000) to a company (SARL/SAS) issues a new SIREN; SARL<->SAS conversions keep the same SIREN.",
    }

    return {
        "naf": naf,
        "name": info["name"],
        "cohort_window": "2016-2021 mainland",
        "n_cohort": int(len(coh)),
        "open_rate_pct": round(float(coh["is_open"].mean() * 100), 1),
        "surv3_rate_pct": round(float(coh["surv3"].mean() * 100), 1),
        "cj_mutation_check": cj_info,
        "fields": results,
    }


def main() -> None:
    # Gather all SIRENs across the 3 NAF codes so we scan unites_legales ONCE
    sirens = set()
    for naf, info in STUDIES.items():
        d = pd.read_parquet(os.path.join(REPO, info["etab_file"]), columns=["siret", "activitePrincipaleEtablissement"])
        sirens.update(d.loc[d["activitePrincipaleEtablissement"] == naf, "siret"].str[:9].unique())
    print(f"Loading unites_legales for {len(sirens):,} unique SIRENs across 96.02A, 96.02B, 85.53Z...")
    ul_all = load_all_ul_for_sirens(sirens)
    print(f"Loaded {len(ul_all):,} legal units.")

    out = {"censor_date": str(CENSOR_DATE.date()), "cohort_window": "2016-2021 mainland", "studies": {}}
    for naf, info in STUDIES.items():
        res = audit_study(naf, info, ul_all)
        out["studies"][naf] = res
        print(f"\n================ {naf} ({info['name']}, n={res['n_cohort']:,}, open={res['open_rate_pct']}%, surv3={res['surv3_rate_pct']}%) ================")
        df_r = pd.DataFrame(res["fields"])
        cols_show = ["field", "subset", "fill_open_pct", "fill_closed_pct", "fill_gap_within_yr_pp", "auc_s3_within_yr", "auc_open", "flagged"]
        print(df_r[cols_show].to_string(index=False))
        for r in res["fields"]:
            if r["extra"]:
                print(f"  extra[{r['field']}]: {r['extra']}")

    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    with open(OUT_JSON, "w") as f:
        json.dump(out, f, indent=2)
    print(f"\nSaved {OUT_JSON}")


if __name__ == "__main__":
    main()
