"""Vintage-tagged feature store (`locmodel.features`).

Every historical feature carries its exact `max_year` from `data/derived/insee_hist_meta.json`.
Requesting a backtest frame for `cutoff_year` raises `VintageLeakError` if ANY covariate has
`max_year > cutoff_year` — guaranteeing zero post-cut-off look-ahead by construction.
"""

from __future__ import annotations

import json
import os
from typing import Iterable

import numpy as np
import pandas as pd

from locmodel import REPO_ROOT
from locmodel.geo import assert_no_plm_double_count, compute_neighbor_log_density, spatial_neighbor_indices


class VintageLeakError(ValueError):
    """Raised when a backtest requests a feature dated after its cut-off year."""


class FeatureStore:
    """Centralised, vintage-guarded feature loader shared across Hair, Beauty, and Driving."""

    def __init__(self, repo_root: str = REPO_ROOT) -> None:
        self.repo_root = repo_root
        self._meta_cache: dict[str, dict] | None = None
        self._hist_cache: pd.DataFrame | None = None
        self._base_model_cache: pd.DataFrame | None = None
        self._nb15_cache: dict[str, object] = {}

    @property
    def hist_meta(self) -> dict[str, dict]:
        if self._meta_cache is None:
            path = os.path.join(self.repo_root, "data/derived/insee_hist_meta.json")
            self._meta_cache = json.load(open(path, encoding="utf-8"))["variables"]
        return self._meta_cache

    @property
    def hist_features(self) -> pd.DataFrame:
        if self._hist_cache is None:
            path = os.path.join(self.repo_root, "data/derived/insee_hist_features.parquet")
            self._hist_cache = pd.read_parquet(path)
        return self._hist_cache

    def check_vintage(self, column: str, cutoff_year: int) -> int:
        """Verify `column` exists in the vintage registry and has `max_year <= cutoff_year`."""
        meta = self.hist_meta
        if column not in meta:
            raise VintageLeakError(
                f"Feature {column!r} has no vintage metadata in insee_hist_meta.json; "
                f"refusing un-dated covariate in cut-off {cutoff_year} backtest."
            )
        max_yr = int(meta[column]["max_year"])
        bucket_yr = int(meta[column].get("cutoff_year", max_yr))
        if max_yr > int(cutoff_year) or bucket_yr > int(cutoff_year):
            raise VintageLeakError(
                f"Look-ahead violation: feature {column!r} has max_year={max_yr}, "
                f"bucket={bucket_yr} > cutoff_year={cutoff_year}."
            )
        return max_yr

    def assert_vintage_columns(self, columns: Iterable[str], cutoff_year: int) -> dict[str, int]:
        """Validate a list of vintage-tagged feature columns against `cutoff_year`."""
        return {col: self.check_vintage(col, cutoff_year) for col in columns}

    def vintage_covariates(
        self,
        communes: pd.Series,
        cutoff_year: int,
        base_cols: Iterable[str],
        source_vintage: int | None = None,
    ) -> pd.DataFrame:
        """Fetch strictly pre-cut-off historical covariates aligned to `communes`.

        Args:
            communes: Series of COG 2025 commune/arrondissement codes (45 PLM arrondissements, no parents).
            cutoff_year: Backtest cut-off year (e.g. 2016, 2019, 2022). Every returned feature satisfies max_year <= cutoff_year.
            base_cols: Logical feature names (e.g. `['lpop', 'sh014', 'lmed', ...]`).
            source_vintage: Optional vintage bucket prefix (`2016`, `2019`, `2022`). Defaults to `cutoff_year`.
        """
        assert_no_plm_double_count(communes.astype(str), context=f"vintage_covariates({cutoff_year})")
        vyr = int(cutoff_year if source_vintage is None else source_vintage)
        if vyr > int(cutoff_year):
            raise VintageLeakError(
                f"Requested source_vintage={vyr} after cutoff_year={cutoff_year}."
            )
        pop_col = f"v{vyr}_pop"
        self.check_vintage(pop_col, cutoff_year)

        h = self.hist_features.reindex(communes.astype(str).values)
        h.index = communes.index
        out = pd.DataFrame(index=communes.index)
        out["pop_v"] = h[pop_col].astype(float).clip(lower=1.0)
        for name in base_cols:
            col = f"v{vyr}_{name}"
            self.check_vintage(col, cutoff_year)
            ser = h[col].astype(float)
            out[name] = ser.fillna(ser.median())
        return out

    def driving_vintage_frame(
        self,
        t_all: pd.DataFrame,
        t_sub: pd.DataFrame,
        cutoff_year: int,
        target_prefix: str,
        feature_names: Iterable[str],
    ) -> pd.DataFrame:
        """Build strictly vintage-matched Driving backtest frame including 15 km historical neighbor lags."""
        yr = str(int(cutoff_year))
        if "nb" not in self._nb15_cache:
            xy = t_all[["x", "y"]].astype(float).fillna(0.0).values
            self._nb15_cache["nb"] = spatial_neighbor_indices(xy, 15.0)
            self._nb15_cache["h0"] = self.hist_features.reindex(t_all["com"].astype(str).values)
            self._nb15_cache["com0"] = t_all["com"].astype(str).values
        nb = self._nb15_cache["nb"]
        h0 = self._nb15_cache["h0"]
        com0 = self._nb15_cache["com0"]

        self.check_vintage(f"v{yr}_pop", int(cutoff_year))
        pv0 = h0[f"v{yr}_pop"].fillna(0.0).values
        nb_ld0, nb_lpop0 = compute_neighbor_log_density(
            t_all[f"{target_prefix}_{yr}"].fillna(0.0).values,
            pv0,
            nb,  # type: ignore[arg-type]
        )
        nb_ld_ser = pd.Series(nb_ld0, index=com0)
        nb_lpop_ser = pd.Series(nb_lpop0, index=com0)

        out = self.vintage_covariates(t_sub["com"], int(cutoff_year), feature_names)
        pop_v = out["pop_v"]
        out["ld"] = np.log((t_sub[f"{target_prefix}_{yr}"] + 0.5) / pop_v * 1000.0)
        out["nb"] = nb_ld_ser.reindex(t_sub["com"].astype(str).values).values
        out["nb_pop"] = nb_lpop_ser.reindex(t_sub["com"].astype(str).values).values
        out["ret"] = np.log1p(1000.0 * t_sub[f"ret_{yr}"].fillna(0.0) / pop_v)
        out["food"] = np.log1p(1000.0 * t_sub[f"food_{yr}"].fillna(0.0) / pop_v)
        return out

    def beauty_vintage_frame(
        self,
        t_sub: pd.DataFrame,
        cutoff_year: int,
        feature_names: Iterable[str],
    ) -> pd.DataFrame:
        """Build strictly vintage-matched Beauty backtest frame (<= cutoff_year)."""
        yr = str(int(cutoff_year))
        out = self.vintage_covariates(t_sub["com"], int(cutoff_year), feature_names)
        pop_v = out["pop_v"]
        out[f"ret{yr}"] = np.log1p(1000.0 * t_sub[f"ret_{yr}"].fillna(0.0) / pop_v)
        out[f"food{yr}"] = np.log1p(1000.0 * t_sub[f"food_{yr}"].fillna(0.0) / pop_v)
        out[f"ld_b{yr}"] = np.log((t_sub[f"b_{yr}"] + 0.5) / pop_v * 1000.0)
        out[f"ld_h{yr}"] = np.log((t_sub[f"h_{yr}"] + 0.5) / pop_v * 1000.0)
        return out


BEAUTY_STATIC = [
    "sh014", "sh1524", "sh65", "sh80", "sh_imm", "sh_nocar", "sh_sec",
    "ljpr", "ltour", "ld_pole50k", "is_top10", "cadres_10", "lpop",
    "physio", "women", "hyper", "clothes", "transit", "derm", "parttime",
]


def load_commune_base(minpop: int = 5000, repo_root: str = REPO_ROOT) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Shared commune + PLM arrondissement base table (used by Beauty and Driving studies)."""
    c = pd.read_pickle(os.path.join(repo_root, "data/derived/model/model_data.pkl"))
    assert_no_plm_double_count(c["com"].astype(str), context="load_commune_base")
    b = pd.read_csv(
        os.path.join(repo_root, "data/raw/beauty/bpe2025_selected_commune.csv"),
        dtype={"depcom": str, "DEP": str},
    ).set_index("depcom")
    n = pd.read_csv(
        os.path.join(repo_root, "data/raw/insee_beauty/beauty_new_features.csv"),
        dtype={"com": str},
    ).set_index("com")
    p = pd.read_parquet(os.path.join(repo_root, "data/derived/beauty/panel.parquet"))
    rp = pd.read_parquet(
        os.path.join(repo_root, "data/raw/insee/rp2023_struct_pop_communes_arm.parquet")
    ).set_index("Code géographique")
    ws = (
        rp["Pop Femmes 20-64 ans (princ)"]
        / (rp["Pop Femmes 20-64 ans (princ)"] + rp["Pop Hommes 20-64 ans (princ)"])
    ).rename("women_2064")
    c = (
        c.join(b.drop(columns=["DEP", "LIBCOM", "population_rp2023"]), on="com")
        .join(n, on="com")
        .join(p, on="com")
        .join(ws, on="com")
    )
    t = c[c["pop"] >= minpop].copy()
    for k in p.columns:
        t[k] = t[k].fillna(0)
    log1p_rate = lambda s: np.log1p(1000.0 * s.fillna(0) / t["pop"])
    t["physio"] = log1p_rate(t.D279_masseur_kinesitherapeute)
    t["derm"] = log1p_rate(t.D267_dermatologie_venereologie)
    t["clothes"] = log1p_rate(t.B302_magasin_vetements)
    t["hyper"] = (t.B104_hypermarche_grand_magasin.fillna(0) > 0).astype(float)
    t["women"] = t.women_2064
    t["transit"] = t["commute by public transport"]
    t["parttime"] = t["part-time share of local jobs"]
    for y in ("2016", "2019", "2022", "2025", "2026"):
        t[f"ret{y}"] = log1p_rate(t[f"ret_{y}"])
        t[f"food{y}"] = log1p_rate(t[f"food_{y}"])
        t[f"ld_b{y}"] = np.log((t[f"b_{y}"] + 0.5) / t["pop"] * 1000.0)
        t[f"ld_h{y}"] = np.log((t[f"h_{y}"] + 0.5) / t["pop"] * 1000.0)
    for k in BEAUTY_STATIC:
        t[k] = t[k].astype(float).fillna(t[k].median())
    return c, t


DEFAULT_STORE = FeatureStore()

