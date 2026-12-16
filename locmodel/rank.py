"""Shared ranking & shortlist tiering helpers (`locmodel.rank`)."""

from __future__ import annotations

import numpy as np
import pandas as pd


def rank_from_variants(
    df: pd.DataFrame,
    variant_cols: list[str],
    ascending: bool = False,
) -> pd.DataFrame:
    """Compute mean rank, best rank, worst rank, and integer published rank across forecast variants."""
    out = df.copy()
    rk = out[variant_cols].rank(ascending=ascending)
    out["rank_mean"] = rk.mean(axis=1).values
    out["best"] = rk.min(axis=1).astype(int).values
    out["worst"] = rk.max(axis=1).astype(int).values
    out = out.sort_values("rank_mean").reset_index(drop=True)
    out["rank"] = np.arange(1, len(out) + 1)
    return out


def assign_shortlist_tiers(
    df: pd.DataFrame,
    check_cols: list[str],
    rank_col: str = "rank",
) -> pd.DataFrame:
    """Order shortlisted markets by `(-checks, rank)` and map 3 -> Recommended, 2 -> Conditional, 0/1 -> Downgraded."""
    out = df.copy()
    out["checks"] = out[check_cols].sum(axis=1).astype(int)
    out = out.sort_values(["checks", rank_col], ascending=[False, True]).reset_index(drop=True)
    out["final"] = np.arange(1, len(out) + 1)
    out["tier"] = out["checks"].map({3: "Recommended", 2: "Conditional", 1: "Downgraded", 0: "Downgraded"})
    return out
