"""NAF-agnostic SIRENE panel, legal-form split, consistent shop definition, and competing-risks wrapper."""

from __future__ import annotations

import os
import sys
from typing import Iterable

import numpy as np
import pandas as pd

from locmodel import REPO_ROOT
from locmodel.geo import COG_SPECIAL_REMAP

# Shared competing-risks module (Round 2 Mission 2, BODACC-validated)
sys.path.insert(0, os.path.join(REPO_ROOT, "tools"))
import competing_risks as _cr  # noqa: E402


def load_sirene_naf(
    naf_codes: Iterable[str],
    snapshot_date: str = "2026-05-01",
    mainland_only: bool = True,
) -> pd.DataFrame:
    """Load SIRENE establishments for any list of NAF rev. 2 codes (e.g. ['96.02A'], ['96.02B'], ['85.53Z']).

    Harmonises COG 2025 special mergers (e.g. Pierrefitte 93059 -> Saint-Denis 93066) and joins legal category
    from `unites_legales/` so `is_company` (cat != '1000') is strictly fixed at legal-unit level.
    """
    codes = set(naf_codes)
    prefixes = sorted({c[:2] for c in codes})
    etab_dir = os.path.join(REPO_ROOT, "data/raw/sirene/etablissements")
    parts = []
    for pfx in prefixes:
        matches = sorted(fn for fn in os.listdir(etab_dir) if fn.startswith(f"naf_{pfx}") and fn.endswith(".parquet"))
        for fn in matches:
            df = pd.read_parquet(os.path.join(etab_dir, fn))
            sub = df[df["activitePrincipaleEtablissement"].isin(codes)].copy()
            if len(sub):
                parts.append(sub)
    if not parts:
        raise FileNotFoundError(f"No SIRENE rows found for NAF codes {sorted(codes)} in {etab_dir}")
    u = pd.concat(parts, ignore_index=True)

    u["com"] = u["codeCommuneEtablissement"].astype(str).replace(COG_SPECIAL_REMAP)
    if mainland_only:
        u = u[~u["com"].str.startswith(("97", "98", "99")) & (u["com"].str.len() == 5)].copy()

    # Join legal form (cat == '1000' -> sole trader; else company)
    ul_dir = os.path.join(REPO_ROOT, "data/raw/sirene/unites_legales")
    sirens = set(u["siren"].astype(str))
    ul_parts = []
    for fn in sorted(os.listdir(ul_dir)):
        if fn.endswith(".parquet"):
            ul = pd.read_parquet(os.path.join(ul_dir, fn), columns=["siren", "categorieJuridiqueUniteLegale"])
            ul = ul[ul["siren"].astype(str).isin(sirens)]
            if len(ul):
                ul_parts.append(ul)
    if ul_parts:
        ul_all = pd.concat(ul_parts, ignore_index=True).drop_duplicates("siren")
        u = u.merge(ul_all, on="siren", how="left")
        u["is_company"] = (u["categorieJuridiqueUniteLegale"].astype(str) != "1000").astype(int)
    else:
        u["is_company"] = 0

    # Consistent point-in-time dates (never use NAF25 or caractereEmployeur snapshot fields for survival/growth!)
    u["cre"] = pd.to_datetime(u["dateCreationEtablissement"], errors="coerce")
    u["clo"] = pd.to_datetime(u["dateDebut"], errors="coerce").where(
        u["etatAdministratifEtablissement"] == "F"
    )
    u["closed"] = u["clo"].notna()
    u["snapshot_date"] = pd.Timestamp(snapshot_date)
    return u


def point_in_time_stock(
    u: pd.DataFrame,
    dates: Iterable[str],
    group_col: str = "com",
    prefix: str = "a",
) -> pd.DataFrame:
    """Rebuild exact point-in-time active stocks on each date from creation & closure dates."""
    out = pd.DataFrame(index=sorted(u[group_col].dropna().unique()))
    for dstr in dates:
        ts = pd.Timestamp(dstr)
        yr = dstr[:4]
        active = (u["cre"] < ts) & (~u["closed"] | (u["clo"] >= ts))
        out[f"{prefix}_{yr}"] = u[active].groupby(group_col).size().reindex(out.index).fillna(0).astype(int)
    return out


def consistent_shop_mask(u: pd.DataFrame) -> pd.Series:
    """Consistent shop definition for Hair/Beauty: companies OR Craft Register salon code (fixed at registration).

    Never uses NAF 2025 (`96.21G`/`96.21H`) for historical growth or survival because NAF 2025 is populated
    almost exclusively on establishments still open at the May 2026 snapshot.
    """
    if "place_rm" in u.columns:
        return (u["is_company"] == 1) | (u["place_rm"] == "salon")
    return u["is_company"] == 1


def classify_competing_risks(
    df: pd.DataFrame,
    cohort_mask: np.ndarray | None = None,
) -> pd.DataFrame:
    """Delegate move & same-address handover classification to the BODACC-validated `tools/competing_risks.py`."""
    return _cr.classify_competing_risks(df, cohort_mask=cohort_mask)
