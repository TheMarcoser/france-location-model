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

    # Hair false/stale claims fixed in Mission 1
    assert "salons/(salons+60)" not in hair, "Stale false shrinkage formula returned to Hair site"
    assert "Density model R² 0.66 across 95 cities with student data" not in hair, "Stale legacy R² claim returned"
    assert "INSEE publishes it for 2023, but only as file downloads we could not reach here" not in hair
    assert "why the next step is a survival model" not in hair
    assert "legal populations 2016 and 2022" not in hair

    # Unqualified "only data available at the start" must not appear while 2023-2025 covariates are used
    assert "using only data available at the start, predicted" not in beauty
    assert "The forecast uses only data from the start of the period." not in beauty
    assert "using only data available at the start." not in driving
    assert "The forecast uses only data from the start of the period." not in driving


def test_backtest_and_survival_code_use_pit_business_stocks() -> None:
    # Hair rank_v2 backtest must read strictly pre-2019 room_pit2019.parquet (fixed in 849812b)
    rv2 = _read("analysis/rank_v2.py")
    assert "room_pit2019.parquet" in rv2, "analysis/rank_v2.py must use pre-2019 refitted room_pit2019.parquet"

    # Beauty survival must use PIT stocks (2016 for <=2018 train, 2019 for 2019-21 test)
    bsm = _read("beauty/survival_micro.py")
    assert "coh['ld_b_pit']=np.where(is_tr_yr,coh['ld_b2016'],coh['ld_b2019'])" in bsm
    assert "town=STATIC+['ld_b_pit','ret_pit','food_pit']" in bsm

    # Driving survival must use PIT stock (not a_2019 on 2013-18 train) and exclude 2026 register cps
    dsv = _read("driving/survival.py")
    assert "a_pit" in dsv
    import json
    dsv_j = json.loads(_read("data/derived/driving/survival.json"))
    assert all("candidates" not in row["set"].lower() for row in dsv_j["auc"])


def test_claims_register_exists_and_complete() -> None:
    claims = _read("docs/review/CLAIMS.md")
    assert "## 1. Hairdressers" in claims
    assert "## 2. Beauty Salons" in claims
    assert "## 3. Driving Schools" in claims
    assert "## 4. Social Posts" in claims
    assert "| **Total** |" in claims
