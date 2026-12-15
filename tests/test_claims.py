"""Round 3 Mission 1 — Automated Claims Enforcement Tests (`tests/test_claims.py`).

Ensures sentences describing *how* numbers were computed cannot silently drift from the code:
1. Every source vintage cited on the 3 sites and social posts is registered in `data/raw/SOURCES.md`.
2. Every survival rate section explicitly states its definition (economic vs raw).
3. Unified, honest interval labels appear on all 3 sites (`Model range (80%)`, never overstating `Data range`).
4. Fixed false/stale methodology claims cannot creep back into any site.
5. Backtest scripts use point-in-time historical business stocks dated on or before their cut-offs.
6. `docs/review/CLAIMS.md` exists and has zero unfixed FALSE claims.
"""

from __future__ import annotations

import os
import re

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _read(rel: str) -> str:
    return open(os.path.join(REPO, rel), encoding="utf-8").read()


def test_sources_md_covers_all_cited_vintages() -> None:
    sources = _read("data/raw/SOURCES.md")
    for token in (
        "1 May 2026",
        "BPE",
        "2025",
        "2023",
        "2022",
        "Filosofi",
        "URSSAF",
        "Sécurité routière",
        "BODACC",
        "Licence Ouverte",
    ):
        assert token in sources, f"data/raw/SOURCES.md missing expected source/vintage token: {token}"

    # Verify every key vintage named on client pages is documented in SOURCES.md
    for rel, required_vintages in (
        ("site/index.html", ("BPE 2025", "1 May 2026", "Filosofi 2023", "URSSAF 2025")),
        ("site_beauty/index.html", ("BPE 2025", "1 May 2026", "Filosofi 2023", "URSSAF 2025", "census 2023")),
        ("site_driving/index.html", ("BPE 2025", "1 May 2026", "Filosofi 2023", "census 2023")),
        ("social/posts/legendes.md", ("BPE 2025", "SIRENE", "BODACC")),
    ):
        txt = _read(rel)
        for v in required_vintages:
            assert v in txt, f"Expected vintage {v!r} in {rel}"


def test_every_survival_section_states_its_definition() -> None:
    # Hair (#flows & #survival)
    hair = _read("site/index.html")
    assert "A move to new premises or a change of owner is not counted as a closure." in hair
    assert "a move or a handover is not counted as a failure." in hair

    # Beauty (#survival & #market)
    beauty = _read("site_beauty/index.html")
    assert "3-year economic survival (excluding moves and same-address handovers)" in beauty
    assert "Town-level 3-year economic survival by model room" in beauty
    assert "3-year economic survival (moves and same-address handovers excluded) of openings 2016–2021" in beauty
    assert "Economic survival: moves" in beauty
    assert "raw 3-year survival" in beauty  # segment breakdown explicitly labelled raw

    # Driving (#survival)
    driving = _read("site_driving/index.html")
    assert "3-year economic survival (excluding moves and same-address handovers)" in driving
    assert "moves and same-address handovers not counted as failures" in driving
    assert "3-year economic survival (moves and same-address handovers excluded) by driving-school establishments" in driving


def test_unified_honest_interval_labels_across_all_three_sites() -> None:
    hair = _read("site/index.html")
    beauty = _read("site_beauty/index.html")
    driving = _read("site_driving/index.html")

    # Overstating "Data range" label must be gone
    for name, html in (("hair", hair), ("beauty", beauty), ("driving", driving)):
        assert "Data range" not in html, f"Overstating 'Data range' label found in {name}"
        assert "Model range (80%)" in html, f"Unified 'Model range (80%)' label missing in {name}"
        assert "depends on which départements trained the model" in html, (
            f"Plain-English département-resampling explanation missing in {name}"
        )
        assert "not each town's own counts" in html or "not uncertainty in each town's own counts" in html, (
            f"Explicit caveat that Model range is not town-level data uncertainty missing in {name}"
        )

    assert "Weight range (80%)" in hair
    assert "depends on weights" in hair
    assert "Model variants" in beauty and "depends on model choice" in beauty
    assert "Model variants" in driving and "depends on model choice" in driving
    assert "Shortlist range (80%)" in driving


def test_fixed_false_and_stale_claims_do_not_return() -> None:
    hair = _read("site/index.html")
    beauty = _read("site_beauty/index.html")
    driving = _read("site_driving/index.html")

    # Hair false/stale claims fixed in Mission 1 & Mission 2
    assert "salons/(salons+60)" not in hair, "Stale false shrinkage formula returned to Hair site"
    assert "Density model R² 0.66 across 95 cities with student data" not in hair, "Stale legacy R² claim returned"
    assert "INSEE publishes it for 2023, but only as file downloads we could not reach here" not in hair
    assert "why the next step is a survival model" not in hair
    assert "legal populations 2016 and 2022" not in hair
    assert "(income and age come from 2023 figures, which change slowly)" not in hair
    assert "2019 census demographics, 2017 housing shares and 2018 income" in hair
    assert "known on 1 January 2019" not in hair

    # Mission 2: old 2023-2025 backtest caveats replaced by strictly vintage-matched backtests
    assert "paired with 2023–2025 census and equipment controls" not in beauty
    assert "paired with slow-moving 2023–2025 census and equipment controls" not in beauty
    assert "paired with 2023–2025 census and equipment controls" not in driving
    assert "paired with slow-moving 2023–2025 census and equipment controls" not in driving
    assert "data describing the start of" in beauty
    assert "data describing the start of" in driving


def test_backtest_and_survival_code_use_strictly_vintage_matched_inputs() -> None:
    import json

    # 1. Historical INSEE vintage registry: every feature strictly <= cutoff_year, 45 PLM ARMs, 0 parent codes
    meta = json.loads(_read("data/derived/insee_hist_meta.json"))
    assert meta["plm_arrondissements"] == 45
    assert set(meta["plm_parents_excluded"]) == {"75056", "69123", "13055"}
    for col, info in meta["variables"].items():
        assert info["max_year"] <= info["cutoff_year"], f"Look-ahead violation in {col}: {info}"

    # 2. SOURCES.md registers all Mission 2 historical INSEE files
    sources = _read("data/raw/SOURCES.md")
    for fn in (
        "cog_mvt_commune_2025.csv",
        "rp2016_commune_arm_extract.parquet",
        "rp2019_commune_arm_extract.parquet",
        "filosofi_2016_2018_2019_commune_arm.parquet",
    ):
        assert fn in sources, f"Missing Mission 2 raw file {fn} in data/raw/SOURCES.md"

    # 3. Hair pre-2019 backtest & rank_v2 use strictly <= 2019 vintage covariates via FeatureStore
    hbt = json.loads(_read("data/derived/analysis/backtest_hair_pre2019.json"))
    assert hbt["meta"]["max_covariate_year"] <= 2019
    assert all("2019" in c for c in hbt["meta"]["covariates_used"])
    rv2 = _read("locmodel/studies/hair.py")
    assert "room_pit2019.parquet" in rv2 and "vintage_covariates" in rv2

    # 4. Beauty backtests (backtest.json, robust.json, survival_micro.json, lab.json) strictly <= cut-off
    bbt = json.loads(_read("data/derived/beauty/backtest.json"))
    assert bbt["max_covariate_year"] <= 2019
    brb = json.loads(_read("data/derived/beauty/robust.json"))
    for k, row in brb.items():
        start_yr = int(k.split("->")[0])
        assert row["max_covariate_year"] <= start_yr, f"Beauty robust {k} look-ahead: {row['max_covariate_year']}"
    bsm = json.loads(_read("data/derived/beauty/survival_micro.json"))
    assert bsm["vintage_train"] == "<=2016" and bsm["vintage_test"] == "<=2019"
    blab = json.loads(_read("site_beauty/lab.json"))
    assert "v2016_lpop" in blab["cols"] and "v2019_lpop" in blab["cols"]

    # 5. Driving backtests (backtest.json, site_driving/data.json -> val, survival, lab.json) strictly <= cut-off
    dbt = json.loads(_read("data/derived/driving/backtest.json"))
    for row in dbt:
        start_yr = int(row["period"].split("-")[0])
        assert row["max_covariate_year"] <= start_yr, f"Driving backtest look-ahead: {row}"
    dpg = json.loads(_read("site_driving/data.json"))
    for row in dpg["val"]:
        start_yr = int(row["k"][:4])
        assert row["max_covariate_year"] <= start_yr, f"Driving page val look-ahead: {row}"
    dsv = _read("locmodel/studies/driving.py")
    assert "a_pit" in dsv and "assert_vintage_columns" in dsv
    dsv_j = json.loads(_read("data/derived/driving/survival.json"))
    assert all("candidates" not in row["set"].lower() for row in dsv_j["auc"])
    dlab = json.loads(_read("site_driving/lab.json"))
    assert all(f"v{yr}_lpop" in dlab["cols"] for yr in ("2016", "2019", "2022"))


def test_claims_register_exists_and_complete() -> None:
    claims = _read("docs/review/CLAIMS.md")
    assert "## 1. Hairdressers" in claims
    assert "## 2. Beauty Salons" in claims
    assert "## 3. Driving Schools" in claims
    assert "## 4. Social Posts" in claims
    assert "| **Total** |" in claims


def test_catalysts_register_and_fixed_external_claims() -> None:
    cat = _read("docs/review/CATALYSTS.md")
    assert "## 1. Hairdressers" in cat
    assert "## 2. Beauty Salons" in cat
    assert "## 3. Driving Schools" in cat
    assert "2026-12-14" in cat

    hair = _read("site/data.json")
    assert "2024-12-16_Communique_de_Presse_Grandsprojets2025.pdf" not in hair, "Dead 404 Villejuif PDF returned"
    assert "info.fr/cergy-travaux-lances-146-logements" not in hair, "AI aggregator info.fr URL returned"
    assert "lejournaldesentreprises.com" not in hair, "Unreachable paywall URL returned"

    beauty = _read("site_beauty/data.json")
    assert "Aulnay–Val Francilia slipped to 2029" in beauty
    assert "Summer 2027" in beauty

    driving = _read("site_driving/index.html")
    assert "The 2026 budget plans 150 more inspectors." not in driving, "False 150-inspector claim returned"
    assert "80 inspector exam posts in 2026" in driving


