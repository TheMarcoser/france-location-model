"""Automated snapshot leakage detector & active-pipeline anti-leak guards.

Runs on every PR via `.github/workflows/checks.yml` (`pytest -q tests`).
Checks:
1. `tools/leak_audit.py` helper functions behave correctly on synthetic leaky & clean inputs.
2. `data/derived/leak_audit.json` covers all three studies (96.02A, 96.02B, 85.53Z) and
   confirms known SIRENE snapshot leaks are flagged while registration-time codes are clean.
3. Active survival, backtest, ranking, and page-export scripts do not re-introduce known
   snapshot leaks (NAF25 on survival/growth, caractereEmployeur survival bars, un-geocoded
   has_coords predictors, or future-vintage macro/register look-ahead).
"""

from __future__ import annotations

import json
import os
import re
import sys

import numpy as np
import pandas as pd
import pytest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "tools"))

import leak_audit  # noqa: E402

AUDIT_JSON = os.path.join(REPO, "data", "derived", "leak_audit.json")


def _load_audit() -> dict:
    assert os.path.exists(AUDIT_JSON), f"Missing {AUDIT_JSON}; run `python3 tools/leak_audit.py`"
    with open(AUDIT_JSON, encoding="utf-8") as f:
        return json.load(f)


def _field_map(study_dict: dict) -> dict[str, dict]:
    return {row["field"]: row for row in study_dict["fields"]}


def test_leak_detector_unit_synthetic():
    """Verify leak detector catches a synthetic snapshot leak and clears a random field."""
    rng = np.random.default_rng(0)
    y = rng.integers(0, 2, size=1000)

    # Pure noise binary field -> solo AUC near 0.50
    clean = pd.Series(rng.integers(0, 2, size=1000))
    assert leak_audit.solo_auc_binary(clean, y) < 0.55

    # Snapshot field filled 95% for open (y==1) and 10% for closed (y==0) -> solo AUC > 0.85
    leaky_raw = pd.Series(
        np.where(
            y == 1,
            np.where(rng.random(1000) < 0.95, "96.21G", None),
            np.where(rng.random(1000) < 0.10, "96.21G", None),
        )
    )
    assert leak_audit.is_filled(leaky_raw).sum() > 400
    assert leak_audit.solo_auc_categorical(leaky_raw, y) > 0.85

    # [ND] and NN must count as unfilled
    masked = pd.Series(["[ND]", "NN", "", None, "SALON TEST"])
    assert list(leak_audit.is_filled(masked)) == [False, False, False, False, True]


@pytest.mark.parametrize("naf", ["96.02A", "96.02B", "85.53Z"])
def test_known_snapshot_leaks_flagged(naf: str):
    """All known SIRENE snapshot leaks must be flagged across all three studies."""
    audit = _load_audit()
    assert naf in audit["studies"]
    fm = _field_map(audit["studies"][naf])

    # NAF25 establishment code: ~100% open vs ~6% closed
    naf25 = fm["activitePrincipaleNAF25Etablissement"]
    assert naf25["flagged"] is True
    assert naf25["fill_gap_within_yr_pp"] > 80.0
    assert naf25["auc_s3_within_yr"] > 0.80

    # End-of-life employer flag (high prevalence in Hair/Driving -> solo AUC > 0.58; lower employer share in Beauty -> 0.539)
    emp = fm["caractereEmployeurEtablissement"]
    if naf in ("96.02A", "85.53Z"):
        assert emp["flagged"] is True
        assert emp["auc_s3_within_yr"] > 0.56
    else:
        assert emp["auc_s3_within_yr"] > 0.535

    # Effectif band & year
    assert fm["trancheEffectifsEtablissement"]["flagged"] is True
    assert fm["trancheEffectifsEtablissement"]["fill_gap_within_yr_pp"] > 14.0
    assert fm["anneeEffectifsEtablissement"]["flagged"] is True

    # BAN geocoding survivorship bias
    coords = fm["has_coords"]
    assert coords["flagged"] is True
    assert coords["fill_gap_within_yr_pp"] > 10.0

    # Non-diffusible [ND] masking more common on closed sole traders
    nd = fm["is_nd_masked"]
    assert nd["flagged"] is True
    assert nd["fill_gap_within_yr_pp"] < -5.0


@pytest.mark.parametrize("naf", ["96.02A", "96.02B", "85.53Z"])
def test_craft_register_code_is_clean(naf: str):
    """Craft Register code (9602AA/AB, 9602BA/BB) is fixed at registration (|fill gap| < 2.5 pp)."""
    audit = _load_audit()
    fm = _field_map(audit["studies"][naf])
    rm = fm["activitePrincipaleRegistreMetiersEtablissement"]
    assert abs(rm["fill_gap_within_yr_pp"]) < 2.5


def test_name_derived_segment_flags_clean():
    """Segment regex indicators (nails, clientele_men, afro) have no fill or solo-AUC leak."""
    audit = _load_audit()
    beauty = _field_map(audit["studies"]["96.02B"])
    assert abs(beauty["nails"]["fill_gap_within_yr_pp"]) < 2.5
    assert beauty["nails"]["auc_s3_within_yr"] < 0.55

    hair = _field_map(audit["studies"]["96.02A"])
    for fld in ("clientele_men", "afro"):
        assert abs(hair[fld]["fill_gap_within_yr_pp"]) < 2.5
        assert hair[fld]["auc_s3_within_yr"] < 0.55


def test_active_scripts_free_of_fixed_leaks():
    """Static guard ensuring fixed leaks are not re-introduced in active scripts."""
    # 1. analysis/beauty_extract.py must NOT classify hair place via NAF25 96.21G / 96.21H
    be = open(os.path.join(REPO, "analysis", "beauty_extract.py"), encoding="utf-8").read()
    assert 'n25.eq("96.21G")' not in be and 'n25.eq("96.21H")' not in be

    # 2. locmodel/studies/beauty.py must NOT export employer / non_employer survival rows
    ep = open(os.path.join(REPO, "locmodel", "studies", "beauty.py"), encoding="utf-8").read()
    assert "'employer'" not in ep and '"employer"' not in ep
    assert "'non_employer'" not in ep and '"non_employer"' not in ep

    # 3. locmodel/studies/beauty.py survival must use point-in-time stocks (no noxy, masks [ND])
    assert "noxy" not in ep
    assert "ld_b_pit" in ep
    assert "replace('[ND]','')" in ep or 'replace("[ND]", "")' in ep

    # 4. locmodel/studies/driving.py survival must not use 2019 stock on 2013-18 train or 2026 register cps
    ds = open(os.path.join(REPO, "locmodel", "studies", "driving.py"), encoding="utf-8").read()
    ds_surv = ds[ds.index("def run_survival"):ds.index("def run_backtest")]
    assert "a_2019" not in ds_surv
    assert "'cps'" not in ds_surv and '"cps"' not in ds_surv
    assert "a_pit" in ds_surv

    # 5. survival/train_models.py must not feed snapshot leaks into model feature lists
    hm = open(os.path.join(REPO, "survival", "train_models.py"), encoding="utf-8").read()
    for banned in ("activitePrincipaleNAF25", "caractereEmployeur", "trancheEffectifs"):
        assert banned not in hm, f"Banned snapshot field {banned} found in survival/train_models.py"

    # 6. locmodel/studies/hair.py must not use NAF25 for historical shop growth
    rf = open(os.path.join(REPO, "locmodel", "studies", "hair.py"), encoding="utf-8").read()
    assert "96.21G" not in rf and "96.21H" not in rf


def test_exported_sites_free_of_leaked_rows():
    """Verify rebuilt client JSONs do not ship removed leaky survival rows."""
    sb = json.load(open(os.path.join(REPO, "site_beauty", "data.json"), encoding="utf-8"))
    labels_b = [r["g"].lower() for r in sb["surv"]]
    assert "employer" not in labels_b and "no staff" not in labels_b

    sd = json.load(open(os.path.join(REPO, "site_driving", "data.json"), encoding="utf-8"))
    sets_d = [r["set"].lower() for r in sd["surv"]["auc"]]
    assert not any("register" in s or "candidates per school" in s for s in sets_d)

