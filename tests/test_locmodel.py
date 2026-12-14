"""Unit and integration tests for the shared `locmodel` engine (Round 3 Mission 4)."""

from __future__ import annotations

import os
import sys

import pandas as pd
import pytest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO not in sys.path:
    sys.path.insert(0, REPO)

from locmodel.config import list_studies, load_config  # noqa: E402
from locmodel.export import verify_study_ledger  # noqa: E402
from locmodel.features import FeatureStore, VintageLeakError  # noqa: E402
from locmodel.geo import assert_no_plm_double_count, plm_arrondissement_name  # noqa: E402
from locmodel.validate import paired_dep_bootstrap_ci, r2_score  # noqa: E402


def test_all_three_study_configs_load_cleanly() -> None:
    studies = list_studies()
    assert {"driving", "beauty", "hair"}.issubset(set(studies))
    for s in ("driving", "beauty", "hair"):
        cfg = load_config(s)
        assert cfg["study"] == s
        assert len(cfg["naf_codes"]) >= 1
        assert len(cfg["ledger_targets"]) >= 5


def test_feature_store_raises_on_post_cutoff_or_undated_features() -> None:
    store = FeatureStore()
    # Future vintage (2022) requested inside a 2019 backtest MUST fail
    with pytest.raises(VintageLeakError, match="Look-ahead violation"):
        store.check_vintage("v2022_ltour", cutoff_year=2019)
    with pytest.raises(VintageLeakError, match="Look-ahead violation"):
        store.check_vintage("v2022_lpop", cutoff_year=2019)

    # Un-dated / unregistered column MUST fail
    with pytest.raises(VintageLeakError, match="no vintage metadata"):
        store.check_vintage("pop_2023_untracked", cutoff_year=2019)

    # Requesting a future source_vintage bucket MUST fail
    with pytest.raises(VintageLeakError):
        store.vintage_covariates(
            pd.Series(["75101", "69381"]),
            cutoff_year=2019,
            base_cols=["lpop"],
            source_vintage=2022,
        )

    # Strictly pre-cut-off request succeeds
    df = store.vintage_covariates(
        pd.Series(["75101", "69381", "13201", "31555"]),
        cutoff_year=2019,
        base_cols=["lpop", "sh014", "lmed"],
    )
    assert len(df) == 4
    assert {"pop_v", "lpop", "sh014", "lmed"}.issubset(df.columns)
    assert (df["pop_v"] > 0).all()


def test_plm_double_count_guard_and_naming() -> None:
    # Mixing parent city code 75056 with Paris arrondissement 75101 MUST raise
    with pytest.raises(ValueError, match="PLM double-count"):
        assert_no_plm_double_count(["75056", "75101", "31555"], context="unit_test")

    # Clean arrondissements + non-PLM city pass
    assert_no_plm_double_count(["75101", "69381", "13201", "31555"], context="unit_test")
    assert plm_arrondissement_name("75101") == "Paris 1er"
    assert plm_arrondissement_name("75115") == "Paris 15e"
    assert plm_arrondissement_name("69387") == "Lyon 7e"
    assert plm_arrondissement_name("13203") == "Marseille 3e"


def test_validate_helpers() -> None:
    assert r2_score([1.0, 2.0, 3.0], [1.0, 2.0, 3.0]) == pytest.approx(1.0)
    ci = paired_dep_bootstrap_ci(
        groups=["01", "01", "02", "02", "03", "03", "04", "04"],
        stat_fn=lambda idx: float(idx.mean()),
        n_boot=50,
        seed=0,
    )
    assert ci["ci_lo"] <= ci["point"] <= ci["ci_hi"]


@pytest.mark.parametrize("study", ["driving", "beauty", "hair"])
def test_verify_study_ledger_reproduces_numbers_md(study: str) -> None:
    ok, msgs = verify_study_ledger(study, tol=0.005)
    assert ok, "\n".join(msgs)
