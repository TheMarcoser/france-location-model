"""Mission 5 regression tests for département-clustered bootstrap 80% rank intervals."""

from __future__ import annotations

import json
import os

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_rank_bootstrap_artifact_structure() -> None:
    p = os.path.join(REPO, "data/derived/rank_bootstrap.json")
    assert os.path.exists(p), "data/derived/rank_bootstrap.json missing"
    d = json.load(open(p, encoding="utf-8"))
    assert d["meta"]["n_boot"] == 200
    assert d["meta"]["cluster_unit"] == "departement"

    for key, expected_n in (("hair", 141), ("beauty", 141), ("driving_rank", 132)):
        sec = d[key]
        assert sec["n_markets"] == expected_n
        assert 0 <= sec["n_top10_stay_top20_in_80pct"] <= 10
        assert len(sec["top10_details"]) == 10
        for row in sec["by_id"].values():
            assert 1 <= row["boot_p10"] <= row["boot_p50"] <= row["boot_p90"] <= expected_n

    sh = d["driving_shortlist"]
    assert sh["n_shortlisted"] == 30
    assert 0 <= sh["n_top10_stay_top20_in_80pct"] <= 10
    for row in sh["by_id"].values():
        assert 1 <= row["shortlist_boot_p10"] <= row["shortlist_boot_p90"] <= 31


def test_hair_random_weightings_kept_separate_from_dep_bootstrap() -> None:
    site = json.load(open(os.path.join(REPO, "site/data.json"), encoding="utf-8"))
    html = open(os.path.join(REPO, "site/index.html"), encoding="utf-8").read()
    assert "Weight range (80%)" in html and "Model range (80%)" in html
    assert "Data range" not in html
    for r in site["rank"][:10]:
        assert "rank_p10" in r and "rank_p90" in r
        assert "boot_p10" in r and "boot_p90" in r
        # Weight-choice range and département-bootstrap range are distinct fields
        assert r["boot_p10"] <= r["boot_p90"]
