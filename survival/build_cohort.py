"""Build leak-free address-level salon survival cohort (2012-2021 openings, mainland France).

Key econometric safeguards implemented here:
1. Effective administrative censoring at 2025-11-01 (6 months before the 2026-05-01 SIRENE
   snapshot) to avoid late-closure registration bias.
2. Zero NAF25 survivorship leakage: NAF25 (96.21G/96.21H) is populated for 99.98% of active
   establishments vs 5.98% of closed ones; we therefore classify salon vs home strictly from
   time-of-registration Craft Register codes (9602AA/9602AB) and legal form (company vs sole trader).
3. Zero post-treatment leakage: stock caractereEmployeurEtablissement is NOT used as an
   at-opening predictor (saved only for leakage audit).
4. Competing risks decomposition:
   - 0 = censored / still active at 2025-11-01
   - 1 = clean closure (exit)
   - 2 = relocation / move (same SIREN opens another 96.02A within [-90, +90] days)
   - 3 = same-address handover / likely business sale (different SIREN opens a 96.02A at
         the exact same normalized address or within 25 m within [-60, +180] days)
5. Strictly pre-opening reprise indicator: different SIREN closed a 96.02A at the exact same
   premises within [-365, 0] days strictly before opening.
"""

from __future__ import annotations

import glob
import json
import os
import re
from collections import defaultdict

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(REPO, "data", "derived", "survival")
os.makedirs(OUT_DIR, exist_ok=True)

CENSOR_DATE = pd.Timestamp("2025-11-01")
SNAPSHOT_DATE = pd.Timestamp("2026-05-01")

MEN_RE = r"\b(BARBER\w*|BARBIER\w*|BARBERIA|BARBERO|BARBE|HOMMES?|MEN|MENS|MAN|GENTLEMAN|GENTLEMEN|GENTS?|MONSIEUR|MESSIEURS|MASCULIN|BOYS?|MR)\b"
WOM_RE = r"\b(FEMMES?|WOMEN|WOMAN|LADY|LADIES|MADAME|MESDAMES|DAMES?|FEMININ\w*|GIRLS?|MISS)\b"
MIX_RE = r"\b(MIXTE|UNISEXE?|HOMMES? ET FEMMES?|FEMMES? ET HOMMES?|H ?/ ?F|F ?/ ?H)\b"
AFRO_RE = r"\b(AFRO|TRESSES?|BRAIDS?|LOCKS?|LOCS|NATTES?|DEFRISAGE)\b"

GENERIC_BRANDS = {
    "COIFFURE", "SALON DE COIFFURE", "COIFFEUR", "COIFFEUSE", "BARBER", "BARBER SHOP",
    "BARBERSHOP", "HAIR", "HAIR STUDIO", "STUDIO", "ATELIER", "L ATELIER", "LE SALON",
    "SALON", "COIFFURE MIXTE", "COIFFURE A DOMICILE", "DOMICILE", "BEAUTE", "STYLE",
    "TENDANCE", "CREATION", "IMAGINE", "HARMONIE", "PASSION", "PRESTIGE", "ELEGANCE",
    "LOOK", "NEW LOOK", "COIFF", "HAIR STYLE", "COIFFURE HOMME", "COIFFURE FEMME",
}


def norm_text(s: pd.Series) -> pd.Series:
    out = (
        s.fillna("")
        .astype(str)
        .str.upper()
        .str.normalize("NFKD")
        .str.encode("ascii", "ignore")
        .str.decode("ascii")
    )
    out = out.str.replace(r"[^A-Z0-9 ]+", " ", regex=True).str.replace(r"\s+", " ", regex=True).str.strip()
    return out


def load_ul_matched(sirens: set[str]) -> pd.DataFrame:
    cache_path = os.path.join(OUT_DIR, "ul_9602A.parquet")
    if os.path.exists(cache_path):
        return pd.read_parquet(cache_path)
    parts = []
    cols = [
        "siren",
        "dateCreationUniteLegale",
        "sexeUniteLegale",
        "categorieJuridiqueUniteLegale",
        "denominationUniteLegale",
        "denominationUsuelle1UniteLegale",
    ]
    for fp in sorted(glob.glob(os.path.join(REPO, "data/raw/sirene/unites_legales/unites_part*.parquet"))):
        u = pd.read_parquet(fp, columns=cols)
        u = u[u["siren"].isin(sirens)]
        parts.append(u)
    ul = pd.concat(parts, ignore_index=True).drop_duplicates("siren")
    ul.to_parquet(cache_path, index=False)
    return ul


def build_address_key(df: pd.DataFrame) -> pd.Series:
    com = df["codeCommuneEtablissement"].fillna("").astype(str).str.strip()
    num = norm_text(df["numeroVoieEtablissement"])
    voie = norm_text(df["libelleVoieEtablissement"])
    invalid = (
        com.eq("")
        | com.str.contains("ND", na=False)
        | voie.eq("")
        | voie.eq("ND")
        | num.eq("ND")
    )
    key = com + "|" + num + "|" + voie
    return key.where(~invalid, None)


def main() -> None:
    print("Loading naf_96.parquet...")
    raw = pd.read_parquet(os.path.join(REPO, "data/raw/sirene/etablissements/naf_96.parquet"))
    co = raw[raw["activitePrincipaleEtablissement"] == "96.02A"].copy()
    co["siren"] = co["siret"].str[:9]
    print(f"Total 96.02A establishments: {len(co):,}")

    ul = load_ul_matched(set(co["siren"]))
    co = co.merge(ul, on="siren", how="left")
    print(f"Matched legal units: {co['categorieJuridiqueUniteLegale'].notna().mean()*100:.2f}%")

    # Dates & cleaning
    co["cre"] = pd.to_datetime(co["dateCreationEtablissement"], errors="coerce")
    co["ul_cre"] = pd.to_datetime(co["dateCreationUniteLegale"], errors="coerce")
    co["closed_raw"] = co["etatAdministratifEtablissement"] == "F"
    clo_raw = pd.to_datetime(co["dateDebut"], errors="coerce").where(co["closed_raw"])
    # Clean typo future dates > snapshot
    bad_future = co["closed_raw"] & (clo_raw > SNAPSHOT_DATE)
    print(f"Future closure date typos (> {SNAPSHOT_DATE.date()}): {int(bad_future.sum())}")
    co["clo"] = clo_raw.where(~bad_future, pd.NaT)
    co["closed_clean"] = co["closed_raw"] & (~bad_future) & co["clo"].notna()

    # Coordinates (Lambert-93, meters)
    co["x_m"] = pd.to_numeric(co["coordonneeLambertAbscisseEtablissement"], errors="coerce")
    co["y_m"] = pd.to_numeric(co["coordonneeLambertOrdonneeEtablissement"], errors="coerce")
    co["has_coords"] = co["x_m"].gt(0) & co["y_m"].gt(0)
    co.loc[~co["has_coords"], ["x_m", "y_m"]] = np.nan

    # Business name classification (NO personal names used)
    biz = norm_text(
        co[[
            "enseigne1Etablissement",
            "enseigne2Etablissement",
            "enseigne3Etablissement",
            "denominationUsuelleEtablissement",
            "denominationUniteLegale",
            "denominationUsuelle1UniteLegale",
        ]]
        .fillna("")
        .agg(" ".join, axis=1)
    )
    mm = biz.str.contains(MEN_RE, regex=True)
    ww = biz.str.contains(WOM_RE, regex=True)
    mx = biz.str.contains(MIX_RE, regex=True)
    co["clientele"] = np.select([mx | (mm & ww), mm, ww], ["mixed", "men", "women"], "unknown")
    co["afro"] = biz.str.contains(AFRO_RE, regex=True).astype(np.int8)
    co["has_enseigne"] = (
        co["enseigne1Etablissement"].fillna("").astype(str).str.strip().replace("[ND]", "").ne("").astype(np.int8)
    )

    # Primary brand string for point-in-time chain detection
    ens_clean = norm_text(co["enseigne1Etablissement"])
    den_clean = norm_text(co["denominationUsuelleEtablissement"])
    brand = ens_clean.where(ens_clean.ne(""), den_clean)
    brand = brand.where((brand.str.len() >= 4) & (~brand.isin(GENERIC_BRANDS)), None)
    co["brand"] = brand

    # Place classification: strictly time-of-registration RM code (NO NAF25 leakage!)
    rm = co["activitePrincipaleRegistreMetiersEtablissement"].fillna("")
    co["place_rm"] = np.where(rm == "9602AA", "salon", np.where(rm == "9602AB", "home", "unknown"))
    naf25 = co["activitePrincipaleNAF25Etablissement"].fillna("")
    co["place_naf25_audit"] = np.where(naf25 == "96.21G", "salon", np.where(naf25 == "96.21H", "home", "unknown"))

    # Legal form (determined at founding)
    cj = pd.to_numeric(co["categorieJuridiqueUniteLegale"], errors="coerce").fillna(-1).astype(int)
    co["legal_group"] = np.select(
        [cj == 1000, (cj >= 5400) & (cj < 5500), (cj >= 5700) & (cj < 5800)],
        ["sole_trader", "sarl", "sas"],
        "other",
    )
    co["is_company"] = (co["legal_group"] != "sole_trader").astype(np.int8)
    co["founder_sex"] = np.where(
        co["legal_group"] == "sole_trader",
        co["sexeUniteLegale"].fillna("U").replace({"[ND]": "U"}),
        "company",
    )

    # Stock employer flag (saved ONLY for leakage audit, NOT for modeling)
    co["is_emp_stock_audit"] = (co["caractereEmployeurEtablissement"] == "O").astype(np.int8)

    # Address key for exact-premises matching
    co["addr_key"] = build_address_key(co)

    # Mainland filter & cohort window (2012-2021)
    com_str = co["codeCommuneEtablissement"].fillna("").astype(str)
    co["mainland"] = (~com_str.str.startswith(("97", "98"))) & (com_str != "") & (com_str != "[ND]")

    # Precompute integer days since epoch for ultra-fast vectorized interval checks
    epoch = pd.Timestamp("1970-01-01")
    cre_d = (co["cre"] - epoch).dt.days.fillna(-999999).astype(np.int64).values
    clo_d = (co["clo"] - epoch).dt.days.fillna(999999).astype(np.int64).values
    co["cre_d"] = cre_d
    co["clo_d"] = clo_d

    # Save FULL 96.02A universe (needed by build_features.py for point-in-time competition!)
    univ_cols = [
        "siret", "siren", "codeCommuneEtablissement", "codePostalEtablissement",
        "x_m", "y_m", "has_coords", "cre", "clo", "cre_d", "clo_d",
        "closed_clean", "place_rm", "clientele", "is_company", "addr_key",
    ]
    co[univ_cols].to_parquet(os.path.join(OUT_DIR, "universe_9602A.parquet"), index=False)

    # ------------------------------------------------------------------
    # Build lookup structures across ALL 96.02A for:
    #  (a) moves (same SIREN opens another 96.02A within [-90, +90] days of closure)
    #  (b) prior_siren_estabs (same SIREN opened another 96.02A strictly before cre)
    #  (c) point-in-time chain size (>= 5 active establishments of same brand on cre)
    #  (d) reprise (different SIREN closed at same premises within [-365, 0] days before cre)
    #  (e) same-address handover (different SIREN opened at same premises within [-60, +180] days of clo)
    # ------------------------------------------------------------------
    print("Building event indexes (moves, chains, reprises, handovers)...")

    # (a) & (b) SIREN index
    siren_cre = defaultdict(list)
    for idx, sr, cd in zip(range(len(co)), co["siren"].values, cre_d):
        if cd > -900000:
            siren_cre[sr].append((cd, idx))

    # (c) Brand intervals for point-in-time chain count
    brand_intervals: dict[str, tuple[np.ndarray, np.ndarray]] = {}
    valid_b = co["brand"].notna() & (co["cre_d"] > -900000)
    for b, grp in co.loc[valid_b, ["brand", "cre_d", "clo_d"]].groupby("brand"):
        if len(grp) >= 5:
            brand_intervals[b] = (grp["cre_d"].values, grp["clo_d"].values)
    print(f"Candidate multi-site brands (>=5 historical sites): {len(brand_intervals):,}")

    # (d) & (e) Exact address index + spatial 25m KDTree index (mainland)
    addr_events = defaultdict(list)  # addr_key -> list of (idx, siren, cre_d, clo_d, closed_clean)
    for idx, ak, sr, cd, cld, cl in zip(
        range(len(co)),
        co["addr_key"].values,
        co["siren"].values,
        cre_d,
        clo_d,
        co["closed_clean"].values,
    ):
        if ak is not None and cd > -900000:
            addr_events[ak].append((idx, sr, cd, cld, bool(cl)))

    # Spatial KDTree on all geocoded 96.02A
    geo_mask = co["has_coords"].values & (cre_d > -900000)
    geo_idx = np.where(geo_mask)[0]
    geo_xy = co.loc[geo_mask, ["x_m", "y_m"]].values
    geo_tree = cKDTree(geo_xy)
    sirens_arr = co["siren"].values
    coms_arr = co["codeCommuneEtablissement"].values
    closed_arr = co["closed_clean"].values

    # Filter to cohort: 2012-01-01 to 2021-12-31, mainland, excluding 0-day non-starts
    in_window = (
        co["mainland"]
        & (co["cre"] >= "2012-01-01")
        & (co["cre"] <= "2021-12-31")
    )
    zero_day = in_window & co["closed_clean"] & (co["clo"] <= co["cre"])
    print(f"In-window 2012-2021 mainland: {int(in_window.sum()):,}; zero-day non-starts dropped: {int(zero_day.sum()):,}")

    coh_pos = np.where((in_window & ~zero_day).values)[0]
    n_coh = len(coh_pos)
    print(f"Final analytical cohort size: {n_coh:,}")

    # Query spatial 25m neighbours for geocoded cohort members in one batch
    coh_has_geo = co["has_coords"].values[coh_pos]
    coh_geo_subpos = np.where(coh_has_geo)[0]
    coh_geo_xy = co.iloc[coh_pos[coh_geo_subpos]][["x_m", "y_m"]].values
    nb25_list = geo_tree.query_ball_point(coh_geo_xy, r=25.0)
    nb25_map = {coh_pos[coh_geo_subpos[k]]: geo_idx[nb] for k, nb in enumerate(nb25_list)}

    censor_d = int((CENSOR_DATE - epoch).days)

    prior_estabs = np.zeros(n_coh, dtype=np.int32)
    chain_sites_pit = np.zeros(n_coh, dtype=np.int32)
    is_reprise = np.zeros(n_coh, dtype=np.int8)
    is_move = np.zeros(n_coh, dtype=np.int8)
    is_handover = np.zeros(n_coh, dtype=np.int8)

    brands_arr = co["brand"].values
    addr_arr = co["addr_key"].values

    for k, i in enumerate(coh_pos):
        sr = sirens_arr[i]
        cd = cre_d[i]
        cld = clo_d[i]
        ev_closed = bool(closed_arr[i]) and (cld <= censor_d)

        # Prior establishments of same SIREN & move check
        p_cnt = 0
        moved = False
        for o_cd, o_idx in siren_cre[sr]:
            if o_idx == i:
                continue
            if o_cd < cd:
                p_cnt += 1
            if ev_closed and (cld - 90 <= o_cd <= cld + 90):
                moved = True
        prior_estabs[k] = p_cnt
        if moved:
            is_move[k] = 1

        # Point-in-time chain size
        b = brands_arr[i]
        if b is not None and b in brand_intervals:
            b_cre, b_clo = brand_intervals[b]
            # Active on cd (created on or before cd, not closed before cd)
            chain_sites_pit[k] = int(np.sum((b_cre <= cd) & (b_clo >= cd)))

        # Candidate same-premises neighbours: union of exact addr_key and 25m same-commune
        cands = set()
        ak = addr_arr[i]
        if ak is not None:
            for o_idx, _, _, _, _ in addr_events[ak]:
                if o_idx != i:
                    cands.add(o_idx)
        if i in nb25_map:
            my_com = coms_arr[i]
            for o_idx in nb25_map[i]:
                if o_idx != i and coms_arr[o_idx] == my_com:
                    cands.add(int(o_idx))

        # Reprise (strictly pre-opening: different SIREN closed in [cd - 365, cd])
        # Handover (post-closure: different SIREN opened in [cld - 60, cld + 180])
        rep = False
        hand = False
        for o_idx in cands:
            if sirens_arr[o_idx] == sr:
                continue
            if not rep and closed_arr[o_idx]:
                o_cld = clo_d[o_idx]
                if cd - 365 <= o_cld <= cd:
                    rep = True
            if ev_closed and not moved and not hand:
                o_cd = cre_d[o_idx]
                if cld - 60 <= o_cd <= cld + 180:
                    hand = True
            if rep and (not ev_closed or moved or hand):
                break
        if rep:
            is_reprise[k] = 1
        if hand:
            is_handover[k] = 1

    coh = co.iloc[coh_pos].copy().reset_index(drop=True)
    coh["prior_siren_estabs"] = prior_estabs
    coh["is_expansion"] = (((coh["cre"] - coh["ul_cre"]).dt.days > 90) | (coh["prior_siren_estabs"] > 0)).astype(np.int8)
    coh["chain_sites_pit"] = chain_sites_pit
    coh["is_chain_pit"] = (coh["chain_sites_pit"] >= 5).astype(np.int8)
    coh["is_reprise"] = is_reprise
    coh["is_move"] = is_move
    coh["is_handover"] = is_handover

    # Outcomes censored at CENSOR_DATE = 2025-11-01
    event_obs = coh["closed_clean"] & (coh["clo"] <= CENSOR_DATE)
    end_date = coh["clo"].where(event_obs, CENSOR_DATE)
    coh["duration_days"] = (end_date - coh["cre"]).dt.days.astype(np.int32)
    coh["duration_years"] = coh["duration_days"] / 365.25
    coh["event_any"] = event_obs.astype(np.int8)
    coh["exit_type"] = np.select(
        [
            ~event_obs,
            coh["is_move"] == 1,
            coh["is_handover"] == 1,
        ],
        [0, 2, 3],
        default=1,
    ).astype(np.int8)
    # 0=censored, 1=clean closure, 2=move, 3=same-address handover

    coh["open_year"] = coh["cre"].dt.year.astype(np.int16)
    coh["open_quarter"] = coh["cre"].dt.quarter.astype(np.int8)
    coh["com"] = coh["codeCommuneEtablissement"].astype(str)

    # Fixed-horizon survival outcomes
    # 3-year horizon: well-defined for all 2012-2021 openings (latest 2021-12-31 + 3y = 2024-12-31 < 2025-11-01)
    coh["surv_3y_strict"] = (~((coh["event_any"] == 1) & (coh["duration_years"] <= 3.0))).astype(np.int8)
    coh["surv_3y_econ"] = (~((coh["exit_type"] == 1) & (coh["duration_years"] <= 3.0))).astype(np.int8)

    # 5-year horizon: defined for openings <= 2020-11-01
    elig_5y = coh["cre"] <= (CENSOR_DATE - pd.DateOffset(years=5))
    coh["elig_5y"] = elig_5y.astype(np.int8)
    coh["surv_5y_strict"] = np.where(
        elig_5y,
        (~((coh["event_any"] == 1) & (coh["duration_years"] <= 5.0))).astype(float),
        np.nan,
    )
    coh["surv_5y_econ"] = np.where(
        elig_5y,
        (~((coh["exit_type"] == 1) & (coh["duration_years"] <= 5.0))).astype(float),
        np.nan,
    )

    # Drop personal / unnecessary text columns before saving
    keep_cols = [
        "siret", "siren", "com", "codePostalEtablissement",
        "x_m", "y_m", "has_coords",
        "cre", "clo", "cre_d", "clo_d", "open_year", "open_quarter",
        "place_rm", "place_naf25_audit", "legal_group", "is_company", "founder_sex",
        "clientele", "afro", "has_enseigne",
        "prior_siren_estabs", "is_expansion", "chain_sites_pit", "is_chain_pit",
        "is_reprise", "is_emp_stock_audit",
        "duration_days", "duration_years", "event_any", "exit_type", "is_move", "is_handover",
        "surv_3y_strict", "surv_3y_econ", "elig_5y", "surv_5y_strict", "surv_5y_econ",
    ]
    coh = coh[keep_cols]
    out_path = os.path.join(OUT_DIR, "cohort_base.parquet")
    coh.to_parquet(out_path, index=False)

    # Print and save rich cohort summary + leakage audit!
    summary = {
        "n_cohort": int(len(coh)),
        "censor_date": str(CENSOR_DATE.date()),
        "zero_day_dropped": int(zero_day.sum()),
        "exit_type_counts": {
            "0_censored_alive": int((coh["exit_type"] == 0).sum()),
            "1_clean_closure": int((coh["exit_type"] == 1).sum()),
            "2_move": int((coh["exit_type"] == 2).sum()),
            "3_same_address_handover": int((coh["exit_type"] == 3).sum()),
        },
        "by_year": coh.groupby("open_year").agg(
            n=("siret", "size"),
            surv3_strict=("surv_3y_strict", "mean"),
            surv3_econ=("surv_3y_econ", "mean"),
            share_company=("is_company", "mean"),
            share_salon_rm=("place_rm", lambda s: (s == "salon").mean()),
            share_home_rm=("place_rm", lambda s: (s == "home").mean()),
            share_men=("clientele", lambda s: (s == "men").mean()),
            share_reprise=("is_reprise", "mean"),
        ).round(4).reset_index().to_dict("records"),
        "by_legal_and_place": coh.groupby(["is_company", "place_rm"]).agg(
            n=("siret", "size"),
            has_coords=("has_coords", "mean"),
            surv3_strict=("surv_3y_strict", "mean"),
            surv3_econ=("surv_3y_econ", "mean"),
            surv5_strict=("surv_5y_strict", "mean"),
            surv5_econ=("surv_5y_econ", "mean"),
            share_move=("is_move", "mean"),
            share_handover=("is_handover", "mean"),
        ).round(4).reset_index().to_dict("records"),
        "geocoding_bias_check": coh.groupby(["is_company", "event_any"]).agg(
            n=("siret", "size"),
            has_coords=("has_coords", "mean"),
            has_enseigne=("has_enseigne", "mean"),
            is_emp_stock=("is_emp_stock_audit", "mean"),
            has_naf25=("place_naf25_audit", lambda s: (s != "unknown").mean()),
        ).round(4).reset_index().to_dict("records"),
        "reprise_comparison": coh.groupby(["is_company", "is_reprise"]).agg(
            n=("siret", "size"),
            surv3_strict=("surv_3y_strict", "mean"),
            surv3_econ=("surv_3y_econ", "mean"),
            surv5_strict=("surv_5y_strict", "mean"),
        ).round(4).reset_index().to_dict("records"),
    }
    with open(os.path.join(OUT_DIR, "cohort_summary.json"), "w") as f:
        json.dump(summary, f, indent=2)

    print("\n=== EXIT TYPE BREAKDOWN ===")
    print(json.dumps(summary["exit_type_counts"], indent=2))
    print("\n=== BY LEGAL FORM x PLACE_RM ===")
    print(pd.DataFrame(summary["by_legal_and_place"]).to_string(index=False))
    print("\n=== LEAKAGE & GEOCODING BIAS AUDIT (is_company x event_any) ===")
    print(pd.DataFrame(summary["geocoding_bias_check"]).to_string(index=False))
    print("\n=== REPRISE (PREMISES TAKEOVER) vs GREENFIELD ===")
    print(pd.DataFrame(summary["reprise_comparison"]).to_string(index=False))
    print(f"\nSaved {out_path}")


if __name__ == "__main__":
    main()
