"""Geography utilities: COG 2025 commune history, Paris/Lyon/Marseille arrondissements, spatial lags."""

from __future__ import annotations

import os
import re
from typing import Iterable

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

from locmodel import REPO_ROOT

PLM_PARENTS = frozenset({"75056", "69123", "13055"})
PLM_ARR_RE = re.compile(r"^(751\d\d|6938\d|132\d\d)$")

# Known recent mergers mapped explicitly when historical files pre-date COG 2025
COG_SPECIAL_REMAP = {
    "93059": "93066",  # Pierrefitte-sur-Seine -> Saint-Denis (1 Jan 2025)
}


def is_plm_arrondissement(codes: pd.Series) -> pd.Series:
    """Boolean mask for the 45 Paris (75101-75120), Lyon (69381-69389), Marseille (13201-13216) arrondissements."""
    return codes.astype(str).str.match(PLM_ARR_RE.pattern)


def assert_no_plm_double_count(codes: Iterable[str], context: str = "table") -> None:
    """Guard against counting Paris/Lyon/Marseille parent communes alongside their 45 arrondissements."""
    code_set = {str(c) for c in codes}
    parents = code_set & PLM_PARENTS
    arrs = {c for c in code_set if PLM_ARR_RE.match(c)}
    if parents and arrs:
        raise ValueError(
            f"PLM double-counting detected in {context}: both parents {sorted(parents)} "
            f"and {len(arrs)} arrondissements are present."
        )


def plm_arrondissement_name(code: str, fallback: str = "") -> str:
    """Human-readable label for PLM arrondissements (e.g. 'Paris 15e', 'Lyon 1er')."""
    c = str(code)
    if c.startswith("751") and len(c) == 5:
        n = int(c[-2:])
        return f"Paris {n}{'er' if n == 1 else 'e'}"
    if c.startswith("6938") and len(c) == 5:
        n = int(c[-1])
        return f"Lyon {n}{'er' if n == 1 else 'e'}"
    if c.startswith("132") and len(c) == 5:
        n = int(c[-2:])
        return f"Marseille {n}{'er' if n == 1 else 'e'}"
    return fallback


def plm_parent_code(code: str) -> str:
    """Map an arrondissement code to its parent city code (or return commune code unchanged)."""
    c = str(code)
    if c.startswith("751"):
        return "75056"
    if c.startswith("6938"):
        return "69123"
    if c.startswith("132"):
        return "13055"
    return c


def load_cog2025_crosswalk(min_year: int = 2010) -> dict[str, str]:
    """Build transitive pre-2025 commune -> COG 2025 commune crosswalk from official INSEE v_mvt_commune_2025.csv."""
    path = os.path.join(REPO_ROOT, "data/raw/insee_hist/cog_mvt_commune_2025.csv")
    mapping = dict(COG_SPECIAL_REMAP)
    if not os.path.exists(path):
        return mapping
    mvt = pd.read_csv(path, dtype=str)
    mvt["yr"] = mvt["DATE_EFF"].str[:4].astype(int)
    mergers = mvt[mvt["MOD"].isin(["31", "32", "33", "34"]) & (mvt["yr"] >= min_year)]
    mergers = mergers.sort_values("DATE_EFF")
    for _, row in mergers.iterrows():
        src, dst = str(row["COM_AV"]), str(row["COM_AP"])
        if src != dst and not PLM_ARR_RE.match(src):
            mapping[src] = dst
    # Resolve transitive chains (A -> B -> C)
    for k in list(mapping):
        cur = mapping[k]
        seen = {k}
        while cur in mapping and cur not in seen:
            seen.add(cur)
            cur = mapping[cur]
        mapping[k] = cur
    return mapping


def spatial_neighbor_indices(xy_km: np.ndarray, radius_km: float = 15.0) -> list[list[int]]:
    """Return all neighbor indices within `radius_km` using a Euclidean KDTree on Lambert-93 km coordinates."""
    return cKDTree(np.asarray(xy_km, dtype=float)).query_ball_point(np.asarray(xy_km, dtype=float), radius_km)


def compute_neighbor_log_density(
    counts: np.ndarray,
    pop: np.ndarray,
    neighbors: list[list[int]],
    min_pop: float = 1000.0,
) -> tuple[np.ndarray, np.ndarray]:
    """Compute leave-self-out neighbor log density `log((sum_cnt + 0.5) / max(sum_pop, min_pop) * 1000)` and `log1p(sum_pop)`."""
    cnt = np.nan_to_num(np.asarray(counts, dtype=float), nan=0.0)
    pp = np.nan_to_num(np.asarray(pop, dtype=float), nan=0.0)
    sv = np.array([cnt[idx].sum() for idx in neighbors]) - cnt
    sp = np.array([pp[idx].sum() for idx in neighbors]) - pp
    nb_ld = np.log((sv + 0.5) / np.maximum(sp, min_pop) * 1000.0)
    nb_lpop = np.log1p(np.maximum(sp, 0.0))
    return nb_ld, nb_lpop
