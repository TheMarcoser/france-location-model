"""Mission 4 regression tests for Hair study hardening:
- Pickle removed from survival/score_address.py and scorer_artifacts.pkl deleted
- scorer_params.json + scorer_hs_points.parquet exist and are valid (<100 MB)
- Strictly pre-2019 Hair backtest artifact exists and covers all 141 markets
- Fair LODO Bresnahan-Reiss comparison artifact exists across all 877 isolated markets
- Dead scripts archived under legacy/ with legacy/README.md
"""

from __future__ import annotations

import json
import os
import re

import pyarrow.parquet as pq

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_scorer_pickle_removed() -> None:
    src = open(os.path.join(REPO, "survival/score_address.py"), encoding="utf-8").read()
    assert not re.search(r"^\s*import\s+pickle\b", src, re.M), "survival/score_address.py must not import pickle"
    assert not re.search(r"\bpickle\.(load|dump)\b", src), "survival/score_address.py must not call pickle.load/dump"
    assert not os.path.exists(
        os.path.join(REPO, "data/derived/survival/scorer_artifacts.pkl")
    ), "data/derived/survival/scorer_artifacts.pkl must be deleted"


def test_scorer_json_and_parquet_valid() -> None:
    p_json = os.path.join(REPO, "data/derived/survival/scorer_params.json")
    p_pq = os.path.join(REPO, "data/derived/survival/scorer_hs_points.parquet")
    assert os.path.exists(p_json), "scorer_params.json missing"
    assert os.path.exists(p_pq), "scorer_hs_points.parquet missing"
    assert os.path.getsize(p_json) < 10 * 1024 * 1024
    assert os.path.getsize(p_pq) < 100 * 1024 * 1024

    params = json.load(open(p_json, encoding="utf-8"))
    for k in (
        "firm_cols",
        "loc_cols",
        "params_econ",
        "params_strict",
        "params_loc",
        "pp_offset_econ",
        "medians",
        "loc_scores_ref",
    ):
        assert k in params, f"Missing key {k} in scorer_params.json"
    assert len(params["loc_scores_ref"]) > 1000

    pf = pq.ParquetFile(p_pq)
    cols = set(pf.schema.names)
    assert {"kind", "x_m", "y_m"}.issubset(cols)
    assert pf.metadata.num_rows > 1_000_000


def test_pre2019_hair_backtest_artifact() -> None:
    p = os.path.join(REPO, "data/derived/analysis/backtest_hair_pre2019.json")
    assert os.path.exists(p), "backtest_hair_pre2019.json missing"
    d = json.load(open(p, encoding="utf-8"))
    assert d["meta"]["n_towns_5k"] == 2198
    assert d["meta"]["n_ranked_markets"] == 141
    for strat in (
        "room_pit2019_slow_demo",
        "room_pit2019_no_census23",
        "room_leaky_2026fit_baseline",
        "naive_neg_density_2019",
        "past_surv_pre2019_only",
        "composite_strict_pre2019",
    ):
        assert strat in d["strategies"], f"Missing strategy {strat}"
        assert d["strategies"][strat]["n_markets"] == 141


def test_br_lodo_comparison_artifact() -> None:
    p = os.path.join(REPO, "data/derived/model/br_comparison.json")
    assert os.path.exists(p), "br_comparison.json missing"
    d = json.load(open(p, encoding="utf-8"))
    assert d["n_isolated_markets"] == 877
    assert d["n_departements"] >= 80
    for model_name in (
        "legacy_br_with_lret",
        "exog_logS_fixed5km",
        "exog_logS_est_lambda",
        "br_v2_exact_nonlinear",
    ):
        assert model_name in d["models_lodo"], f"Missing model {model_name}"
        m = d["models_lodo"][model_name]
        assert m["lodo_loglik"] < 0
        assert 0.0 < m["lodo_mcfadden_r2"] < 1.0


def test_legacy_archive_and_readme() -> None:
    readme = os.path.join(REPO, "legacy/README.md")
    assert os.path.exists(readme), "legacy/README.md missing"
    txt = open(readme, encoding="utf-8").read()
    for rel in (
        "legacy/analysis/edit_page.py",
        "legacy/analysis/rank_arr.py",
        "legacy/analysis/rank_final4.py",
        "legacy/analysis/analysis_v2.py",
        "legacy/analysis/gender.py",
        "legacy/pipeline/build_v1.py",
    ):
        assert os.path.exists(os.path.join(REPO, rel)), f"Expected archived file {rel}"
        assert rel in txt, f"{rel} not documented in legacy/README.md"
