"""Reusable competing-risks exit classification for SIRENE establishment cohorts.

Ported from `survival/build_cohort.py` (Hair 96.02A) into a shared, NAF-agnostic module
applicable to Hair (96.02A), Beauty (96.02B), and Driving schools (85.53Z).

Competing risks decomposition (censored at CENSOR_DATE = 2025-11-01):
  - 0 = censored / still active at CENSOR_DATE
  - 1 = clean economic closure (real exit)
  - 2 = relocation / move (same SIREN opens another establishment in the same NAF
        within [-90, +90] days of closure)
  - 3 = same-address handover / likely business sale or succession (different SIREN opens
        in the same NAF at the exact normalized street address or within 25 m in the same
        commune within [-60, +180] days of closure; excludes shared domiciliation hubs
        where >= 15 distinct SIRENs share the exact same address key)

Fixed-horizon survival definitions:
  - strict:   SIRET did not close within H years (treats moves & handovers as failures)
  - economic: SIRET did not suffer a clean closure (`exit_type == 1`) within H years
              (treats moves & handovers as non-failures / right-censored exits)

Usage:
  python3 tools/competing_risks.py
"""

from __future__ import annotations

import glob
import json
import os
from collections import defaultdict

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_CENSOR_DATE = pd.Timestamp("2025-11-01")
DEFAULT_SNAPSHOT_DATE = pd.Timestamp("2026-05-01")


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


def classify_competing_risks(
    df: pd.DataFrame,
    censor_date: pd.Timestamp = DEFAULT_CENSOR_DATE,
    snapshot_date: pd.Timestamp = DEFAULT_SNAPSHOT_DATE,
    move_window: tuple[int, int] = (-90, 90),
    handover_window: tuple[int, int] = (-60, 180),
    reprise_window: tuple[int, int] = (-365, 0),
    radius_m: float = 25.0,
    max_sirens_per_addr: int | None = 15,
    cohort_mask: np.ndarray | pd.Series | None = None,
) -> pd.DataFrame:
    """Classify moves, same-address handovers, reprises, and clean closures across a full NAF universe.

    Parameters
    ----------
    df : DataFrame
        Full historical SIRENE establishment universe for a single NAF code. Must contain:
        `siret`, `dateCreationEtablissement`, `etatAdministratifEtablissement`, `dateDebut`,
        `codeCommuneEtablissement`, `numeroVoieEtablissement`, `libelleVoieEtablissement`,
        `coordonneeLambertAbscisseEtablissement`, `coordonneeLambertOrdonneeEtablissement`.
    max_sirens_per_addr : int or None
        Addresses hosting >= `max_sirens_per_addr` distinct SIRENs in the same NAF are treated
        as shared domiciliation hubs (e.g., Paris 8e virtual offices) and excluded from exact-address
        handover matching so unrelated domiciliated micro-entrepreneurs are not falsely matched.
        Set to None to reproduce raw unrestricted matching.
    cohort_mask : boolean array-like or None
        If provided, only rows where `cohort_mask` is True are evaluated and returned, while
        the full `df` is still used as the lookup universe for moves/handovers/reprises.
    """
    co = df.copy().reset_index(drop=True)
    co["siren"] = co["siret"].astype(str).str[:9]
    co["cre"] = pd.to_datetime(co["dateCreationEtablissement"], errors="coerce")
    co["closed_raw"] = co["etatAdministratifEtablissement"] == "F"
    clo_raw = pd.to_datetime(co["dateDebut"], errors="coerce").where(co["closed_raw"])
    bad_future = co["closed_raw"] & (clo_raw > snapshot_date)
    co["clo"] = clo_raw.where(~bad_future, pd.NaT)
    co["closed_clean"] = co["closed_raw"] & (~bad_future) & co["clo"].notna()

    co["x_m"] = pd.to_numeric(co["coordonneeLambertAbscisseEtablissement"], errors="coerce")
    co["y_m"] = pd.to_numeric(co["coordonneeLambertOrdonneeEtablissement"], errors="coerce")
    co["has_coords"] = co["x_m"].gt(100000) & co["y_m"].gt(6000000)
    co.loc[~co["has_coords"], ["x_m", "y_m"]] = np.nan

    co["addr_key"] = build_address_key(co)

    # Identify shared domiciliation hubs (if cap enabled)
    domicil_keys: set[str] = set()
    if max_sirens_per_addr is not None:
        valid_ak = co[co["addr_key"].notna()]
        siren_counts = valid_ak.groupby("addr_key")["siren"].nunique()
        domicil_keys = set(siren_counts[siren_counts >= max_sirens_per_addr].index)
    co["is_domicil_hub"] = co["addr_key"].isin(domicil_keys).astype(np.int8)

    epoch = pd.Timestamp("1970-01-01")
    cre_d = (co["cre"] - epoch).dt.days.fillna(-999999).astype(np.int64).values
    clo_d = (co["clo"] - epoch).dt.days.fillna(999999).astype(np.int64).values
    censor_d = int((censor_date - epoch).days)

    # Build lookup indexes across FULL universe
    siren_cre: dict[str, list[tuple[int, int]]] = defaultdict(list)
    for idx, sr, cd in zip(range(len(co)), co["siren"].values, cre_d):
        if cd > -900000:
            siren_cre[sr].append((int(cd), idx))

    addr_events: dict[str, list[int]] = defaultdict(list)
    for idx, ak, cd, dom in zip(range(len(co)), co["addr_key"].values, cre_d, co["is_domicil_hub"].values):
        if ak is not None and not dom and cd > -900000:
            addr_events[ak].append(idx)

    # Spatial 25m index excluding domiciliation hubs
    geo_mask = co["has_coords"].values & (cre_d > -900000) & (co["is_domicil_hub"].values == 0)
    geo_idx = np.where(geo_mask)[0]
    geo_tree = cKDTree(co.loc[geo_mask, ["x_m", "y_m"]].values) if len(geo_idx) > 0 else None

    sirens_arr = co["siren"].values
    coms_arr = co["codeCommuneEtablissement"].fillna("").astype(str).values
    closed_arr = co["closed_clean"].values
    addr_arr = co["addr_key"].values
    dom_arr = co["is_domicil_hub"].values

    if cohort_mask is None:
        coh_pos = np.arange(len(co))
    else:
        coh_pos = np.where(np.asarray(cohort_mask, dtype=bool))[0]

    # Batch spatial 25m query for geocoded non-domiciliation cohort members
    nb25_map: dict[int, np.ndarray] = {}
    if geo_tree is not None and len(coh_pos) > 0:
        coh_geo_subpos = np.where(co["has_coords"].values[coh_pos] & (dom_arr[coh_pos] == 0))[0]
        if len(coh_geo_subpos) > 0:
            coh_geo_xy = co.iloc[coh_pos[coh_geo_subpos]][["x_m", "y_m"]].values
            nb25_list = geo_tree.query_ball_point(coh_geo_xy, r=radius_m)
            # Exclude ultra-dense spatial clusters (>= max_sirens_per_addr distinct SIRENs within 25m)
            for k_idx, nb in enumerate(nb25_list):
                orig_i = int(coh_pos[coh_geo_subpos[k_idx]])
                cand_idxs = geo_idx[nb]
                if max_sirens_per_addr is None or len(set(sirens_arr[cand_idxs])) < max_sirens_per_addr:
                    nb25_map[orig_i] = cand_idxs

    n_coh = len(coh_pos)
    is_move = np.zeros(n_coh, dtype=np.int8)
    is_handover = np.zeros(n_coh, dtype=np.int8)
    is_reprise = np.zeros(n_coh, dtype=np.int8)
    prior_siren_estabs = np.zeros(n_coh, dtype=np.int32)

    m_lo, m_hi = move_window
    h_lo, h_hi = handover_window
    r_lo, r_hi = reprise_window

    for k, i in enumerate(coh_pos):
        sr = sirens_arr[i]
        cd = int(cre_d[i])
        cld = int(clo_d[i])
        ev_closed = bool(closed_arr[i]) and (cld <= censor_d)

        # (a) Move & prior same-SIREN establishments
        p_cnt = 0
        moved = False
        for o_cd, o_idx in siren_cre[sr]:
            if o_idx == i:
                continue
            if o_cd < cd:
                p_cnt += 1
            if ev_closed and (cld + m_lo <= o_cd <= cld + m_hi):
                moved = True
        prior_siren_estabs[k] = p_cnt
        if moved:
            is_move[k] = 1

        # (b) Candidate same-premises neighbours (exact addr_key U 25m same commune)
        cands: set[int] = set()
        ak = addr_arr[i]
        if ak is not None and not dom_arr[i]:
            for o_idx in addr_events[ak]:
                if o_idx != i:
                    cands.add(o_idx)
        if i in nb25_map:
            my_com = coms_arr[i]
            for o_idx in nb25_map[i]:
                o_i = int(o_idx)
                if o_i != i and coms_arr[o_i] == my_com:
                    cands.add(o_i)

        # (c) Reprise (pre-opening) & Handover (post-closure)
        rep = False
        hand = False
        for o_idx in cands:
            if sirens_arr[o_idx] == sr:
                continue
            if not rep and closed_arr[o_idx]:
                o_cld = int(clo_d[o_idx])
                if cd + r_lo <= o_cld <= cd + r_hi:
                    rep = True
            if ev_closed and not moved and not hand:
                o_cd = int(cre_d[o_idx])
                if cld + h_lo <= o_cd <= cld + h_hi:
                    hand = True
            if rep and (not ev_closed or moved or hand):
                break
        if rep:
            is_reprise[k] = 1
        if hand:
            is_handover[k] = 1

    out = co.iloc[coh_pos].copy().reset_index(drop=True)
    out["prior_siren_estabs"] = prior_siren_estabs
    out["is_move"] = is_move
    out["is_handover"] = is_handover
    out["is_reprise"] = is_reprise

    event_obs = out["closed_clean"] & (out["clo"] <= censor_date)
    end_date = out["clo"].where(event_obs, censor_date)
    out["duration_days"] = (end_date - out["cre"]).dt.days.fillna(0).astype(np.int32)
    out["duration_years"] = out["duration_days"] / 365.25
    out["event_any"] = event_obs.astype(np.int8)
    out["exit_type"] = np.select(
        [~event_obs, out["is_move"] == 1, out["is_handover"] == 1],
        [0, 2, 3],
        default=1,
    ).astype(np.int8)

    elig_3y = out["cre"] <= (censor_date - pd.DateOffset(years=3))
    elig_5y = out["cre"] <= (censor_date - pd.DateOffset(years=5))
    out["elig_3y"] = elig_3y.astype(np.int8)
    out["elig_5y"] = elig_5y.astype(np.int8)

    out["surv_3y_strict"] = np.where(elig_3y, (~((out["event_any"] == 1) & (out["duration_years"] <= 3.0))).astype(float), np.nan)
    out["surv_3y_econ"] = np.where(elig_3y, (~((out["exit_type"] == 1) & (out["duration_years"] <= 3.0))).astype(float), np.nan)
    out["surv_5y_strict"] = np.where(elig_5y, (~((out["event_any"] == 1) & (out["duration_years"] <= 5.0))).astype(float), np.nan)
    out["surv_5y_econ"] = np.where(elig_5y, (~((out["exit_type"] == 1) & (out["duration_years"] <= 5.0))).astype(float), np.nan)
    return out


def load_ul_legal_form(sirens: set[str]) -> pd.Series:
    parts = []
    for fp in sorted(glob.glob(os.path.join(REPO, "data/raw/sirene/unites_legales/unites_part*.parquet"))):
        u = pd.read_parquet(fp, columns=["siren", "categorieJuridiqueUniteLegale"])
        u = u[u["siren"].isin(sirens)]
        parts.append(u)
    ul = pd.concat(parts, ignore_index=True).drop_duplicates("siren")
    return ul.set_index("siren")["categorieJuridiqueUniteLegale"]


def summarize_group(df: pd.DataFrame) -> dict:
    n = len(df)
    if n == 0:
        return {"n": 0}
    e3 = df[df["elig_3y"] == 1]
    e5 = df[df["elig_5y"] == 1]
    closed_any = df[df["event_any"] == 1]
    n_clo = len(closed_any)
    n_move = int((df["exit_type"] == 2).sum())
    n_hand = int((df["exit_type"] == 3).sum())
    n_clean = int((df["exit_type"] == 1).sum())
    # Closed within 3 years breakdown
    clo3 = e3[(e3["event_any"] == 1) & (e3["duration_years"] <= 3.0)]
    n_clo3 = len(clo3)
    return {
        "n": int(n),
        "n_closed_any": int(n_clo),
        "n_clean_closure": n_clean,
        "n_move": n_move,
        "n_handover": n_hand,
        "share_closed_is_move_pct": round(100.0 * n_move / n_clo, 1) if n_clo else 0.0,
        "share_closed_is_handover_pct": round(100.0 * n_hand / n_clo, 1) if n_clo else 0.0,
        "share_closed_non_failure_pct": round(100.0 * (n_move + n_hand) / n_clo, 1) if n_clo else 0.0,
        "n_elig_3y": int(len(e3)),
        "surv_3y_strict_pct": round(float(e3["surv_3y_strict"].mean() * 100), 1) if len(e3) else None,
        "surv_3y_econ_pct": round(float(e3["surv_3y_econ"].mean() * 100), 1) if len(e3) else None,
        "delta_3y_pp": round(float((e3["surv_3y_econ"].mean() - e3["surv_3y_strict"].mean()) * 100), 1) if len(e3) else None,
        "clo3_move_pct": round(float((clo3["exit_type"] == 2).mean() * 100), 1) if n_clo3 else 0.0,
        "clo3_handover_pct": round(float((clo3["exit_type"] == 3).mean() * 100), 1) if n_clo3 else 0.0,
        "n_elig_5y": int(len(e5)),
        "surv_5y_strict_pct": round(float(e5["surv_5y_strict"].mean() * 100), 1) if len(e5) else None,
        "surv_5y_econ_pct": round(float(e5["surv_5y_econ"].mean() * 100), 1) if len(e5) else None,
        "delta_5y_pp": round(float((e5["surv_5y_econ"].mean() - e5["surv_5y_strict"].mean()) * 100), 1) if len(e5) else None,
        "reprise_rate_pct": round(float(df["is_reprise"].mean() * 100), 1),
    }


def run_study(naf: str, etab_file: str, out_dir: str, start_year: int, end_year: int, ul_cj: pd.Series) -> dict:
    raw = pd.read_parquet(os.path.join(REPO, etab_file))
    df = raw[raw["activitePrincipaleEtablissement"] == naf].copy()
    com = df["codeCommuneEtablissement"].fillna("").astype(str)
    cre = pd.to_datetime(df["dateCreationEtablissement"], errors="coerce")
    closed_raw = df["etatAdministratifEtablissement"] == "F"
    clo_raw = pd.to_datetime(df["dateDebut"], errors="coerce").where(closed_raw)
    bad_future = closed_raw & (clo_raw > DEFAULT_SNAPSHOT_DATE)
    clo = clo_raw.where(~bad_future, pd.NaT)
    closed_clean = closed_raw & (~bad_future) & clo.notna()

    mainland = (~com.str.startswith(("97", "98"))) & (com != "") & (com != "[ND]")
    in_win = mainland & (cre >= f"{start_year}-01-01") & (cre <= f"{end_year}-12-31")
    zero_day = in_win & closed_clean & (clo <= cre)
    coh_mask = (in_win & ~zero_day).values

    coh = classify_competing_risks(df, cohort_mask=coh_mask)
    coh["open_year"] = coh["cre"].dt.year.astype(int)
    cj = pd.to_numeric(coh["siren"].map(ul_cj), errors="coerce").fillna(-1).astype(int)
    coh["is_sole"] = (cj == 1000).astype(np.int8)
    coh["is_company"] = (cj != 1000).astype(np.int8)

    if naf == "96.02B":
        rm = coh["activitePrincipaleRegistreMetiersEtablissement"].fillna("")
        coh["place_rm"] = np.where(rm == "9602BA", "shop", np.where(rm == "9602BB", "home", "unknown"))
    elif naf == "96.02A":
        rm = coh["activitePrincipaleRegistreMetiersEtablissement"].fillna("")
        coh["place_rm"] = np.where(rm == "9602AA", "shop", np.where(rm == "9602AB", "home", "unknown"))
    else:
        coh["place_rm"] = np.where(coh["is_company"] == 1, "company", "sole_trader")

    # Save lightweight cohort parquet for downstream BODACC validation & survival models (no personal names)
    keep = [
        "siret", "siren", "codeCommuneEtablissement", "cre", "clo", "open_year",
        "closed_clean", "has_coords", "x_m", "y_m", "is_domicil_hub",
        "is_sole", "is_company", "place_rm", "prior_siren_estabs",
        "is_move", "is_handover", "is_reprise", "event_any", "exit_type",
        "duration_days", "duration_years", "elig_3y", "elig_5y",
        "surv_3y_strict", "surv_3y_econ", "surv_5y_strict", "surv_5y_econ",
    ]
    os.makedirs(out_dir, exist_ok=True)
    coh[keep].to_parquet(os.path.join(out_dir, "cohort_competing_risks.parquet"), index=False)

    groups = {
        "all": summarize_group(coh),
        "company": summarize_group(coh[coh["is_company"] == 1]),
        "sole_trader": summarize_group(coh[coh["is_sole"] == 1]),
        "geocoded_all": summarize_group(coh[coh["has_coords"]]),
        "geocoded_company": summarize_group(coh[coh["has_coords"] & (coh["is_company"] == 1)]),
        "geocoded_sole_trader": summarize_group(coh[coh["has_coords"] & (coh["is_sole"] == 1)]),
    }
    if naf in ("96.02A", "96.02B"):
        groups["shop"] = summarize_group(coh[coh["place_rm"] == "shop"])
        groups["home"] = summarize_group(coh[coh["place_rm"] == "home"])
        groups["place_unknown"] = summarize_group(coh[coh["place_rm"] == "unknown"])
        groups["recent_2019_2021_all"] = summarize_group(coh[coh["open_year"].between(2019, 2021)])
        groups["recent_2019_2021_shop"] = summarize_group(coh[coh["open_year"].between(2019, 2021) & (coh["place_rm"] == "shop")])
        groups["recent_2019_2021_home"] = summarize_group(coh[coh["open_year"].between(2019, 2021) & (coh["place_rm"] == "home")])
        groups["recent_2019_2021_company"] = summarize_group(coh[coh["open_year"].between(2019, 2021) & (coh["is_company"] == 1)])
        groups["recent_2019_2021_sole"] = summarize_group(coh[coh["open_year"].between(2019, 2021) & (coh["is_sole"] == 1)])

    # Also compute sensitivity WITHOUT domiciliation cap (max_sirens_per_addr=None) to check robustness
    coh_nocap = classify_competing_risks(df, max_sirens_per_addr=None, cohort_mask=coh_mask)
    dom_stats = {
        "n_in_domicil_hub": int(coh["is_domicil_hub"].sum()),
        "handovers_with_cap": int((coh["exit_type"] == 3).sum()),
        "handovers_without_cap": int((coh_nocap["exit_type"] == 3).sum()),
        "surv_3y_econ_with_cap_pct": groups["all"]["surv_3y_econ_pct"],
        "surv_3y_econ_without_cap_pct": round(float(coh_nocap.loc[coh_nocap["elig_3y"] == 1, "surv_3y_econ"].mean() * 100), 2),
    }

    res = {
        "naf": naf,
        "window": f"{start_year}-{end_year} mainland",
        "censor_date": str(DEFAULT_CENSOR_DATE.date()),
        "domiciliation_sensitivity": dom_stats,
        "groups": groups,
    }
    out_json = os.path.join(out_dir, "competing_risks.json")
    with open(out_json, "w") as f:
        json.dump(res, f, indent=2)
    print(f"\n=== {naf} ({start_year}-{end_year}, n={len(coh):,}) ===")
    print("  Domiciliation check:", dom_stats)
    for gname, vals in groups.items():
        if vals.get("n", 0) > 0:
            print(
                f"  {gname:26s} n={vals['n']:7,d} | "
                f"3y strict={vals['surv_3y_strict_pct']:5.1f}% -> econ={vals['surv_3y_econ_pct']:5.1f}% ({vals['delta_3y_pp']:+5.1f} pp) | "
                f"5y strict={str(vals['surv_5y_strict_pct']):>5s}% -> econ={str(vals['surv_5y_econ_pct']):>5s}% | "
                f"closures: move={vals['share_closed_is_move_pct']:4.1f}% hand={vals['share_closed_is_handover_pct']:4.1f}%"
            )
    return res


def main() -> None:
    sirens: set[str] = set()
    for naf, fp in [
        ("96.02B", "data/raw/sirene/etablissements/naf_96.parquet"),
        ("85.53Z", "data/raw/sirene/etablissements/naf_85.parquet"),
    ]:
        d = pd.read_parquet(os.path.join(REPO, fp), columns=["siret", "activitePrincipaleEtablissement"])
        sirens.update(d.loc[d["activitePrincipaleEtablissement"] == naf, "siret"].str[:9].unique())
    print(f"Loading legal forms for {len(sirens):,} unique SIRENs (Beauty 96.02B + Driving 85.53Z)...")
    ul_cj = load_ul_legal_form(sirens)

    # Beauty: 2012-2021 (matches beauty_extract.py / site_beauty table window)
    run_study("96.02B", "data/raw/sirene/etablissements/naf_96.parquet", os.path.join(REPO, "data/derived/beauty"), 2012, 2021, ul_cj)
    # Driving: 2013-2022 (matches driving/survival.py / site_driving window)
    run_study("85.53Z", "data/raw/sirene/etablissements/naf_85.parquet", os.path.join(REPO, "data/derived/driving"), 2013, 2022, ul_cj)


if __name__ == "__main__":
    main()
