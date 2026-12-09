"""Unit & data-invariant tests for competing-risks classification, BODACC validation, and PLM hygiene."""

from __future__ import annotations

import json
import os
import sys

import numpy as np
import pandas as pd

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "tools"))

from competing_risks import build_address_key, classify_competing_risks  # noqa: E402


def test_competing_risks_synthetic_move_handover_reprise_clean():
    """Verify exact move, handover, reprise, clean closure, and domiciliation-cap logic."""
    rows = [
        # 0: Move — closes 2020-06-01, same SIREN reopens 2020-07-01 (+30d)
        {
            "siret": "11111111100010", "dateCreationEtablissement": "2019-01-01",
            "etatAdministratifEtablissement": "F", "dateDebut": "2020-06-01",
            "codeCommuneEtablissement": "75115", "numeroVoieEtablissement": "10",
            "libelleVoieEtablissement": "RUE DU COMMERCE",
            "coordonneeLambertAbscisseEtablissement": 648000.0, "coordonneeLambertOrdonneeEtablissement": 6860000.0,
        },
        # 1: New location of SIREN 111111111 (still open)
        {
            "siret": "11111111100028", "dateCreationEtablissement": "2020-07-01",
            "etatAdministratifEtablissement": "A", "dateDebut": "2020-07-01",
            "codeCommuneEtablissement": "75115", "numeroVoieEtablissement": "55",
            "libelleVoieEtablissement": "RUE LECOURBE",
            "coordonneeLambertAbscisseEtablissement": 648500.0, "coordonneeLambertOrdonneeEtablissement": 6860500.0,
        },
        # 2: Same-address handover — closes 2020-05-01, different SIREN opens same street 2020-06-15 (+45d)
        {
            "siret": "22222222200010", "dateCreationEtablissement": "2018-01-01",
            "etatAdministratifEtablissement": "F", "dateDebut": "2020-05-01",
            "codeCommuneEtablissement": "69387", "numeroVoieEtablissement": "12",
            "libelleVoieEtablissement": "AVENUE JEAN JAURES",
            "coordonneeLambertAbscisseEtablissement": 843000.0, "coordonneeLambertOrdonneeEtablissement": 6518000.0,
        },
        # 3: Buyer at same address (is_reprise == 1, still open)
        {
            "siret": "33333333300010", "dateCreationEtablissement": "2020-06-15",
            "etatAdministratifEtablissement": "A", "dateDebut": "2020-06-15",
            "codeCommuneEtablissement": "69387", "numeroVoieEtablissement": "12",
            "libelleVoieEtablissement": "Avenue Jean-Jaurès",
            "coordonneeLambertAbscisseEtablissement": 843005.0, "coordonneeLambertOrdonneeEtablissement": 6518003.0,
        },
        # 4: Clean closure — no move, no handover
        {
            "siret": "44444444400010", "dateCreationEtablissement": "2019-03-01",
            "etatAdministratifEtablissement": "F", "dateDebut": "2020-09-01",
            "codeCommuneEtablissement": "31555", "numeroVoieEtablissement": "8",
            "libelleVoieEtablissement": "RUE ALSACE LORRAINE",
            "coordonneeLambertAbscisseEtablissement": 574000.0, "coordonneeLambertOrdonneeEtablissement": 6279000.0,
        },
    ]
    df = pd.DataFrame(rows)
    out = classify_competing_risks(df)

    # Row 0: move -> exit_type 2, strict 0, econ 1
    assert out.loc[0, "is_move"] == 1
    assert out.loc[0, "exit_type"] == 2
    assert out.loc[0, "surv_3y_strict"] == 0.0
    assert out.loc[0, "surv_3y_econ"] == 1.0

    # Row 2: handover -> exit_type 3, strict 0, econ 1
    assert out.loc[2, "is_handover"] == 1
    assert out.loc[2, "exit_type"] == 3
    assert out.loc[2, "surv_3y_strict"] == 0.0
    assert out.loc[2, "surv_3y_econ"] == 1.0

    # Row 3: buyer -> is_reprise == 1, exit_type 0 (still open)
    assert out.loc[3, "is_reprise"] == 1
    assert out.loc[3, "exit_type"] == 0

    # Row 4: clean closure -> exit_type 1, strict 0, econ 0
    assert out.loc[4, "exit_type"] == 1
    assert out.loc[4, "surv_3y_strict"] == 0.0
    assert out.loc[4, "surv_3y_econ"] == 0.0


def test_domiciliation_hub_excluded_from_handovers():
    """Shared domiciliation addresses (>= 15 distinct SIRENs) must not trigger false handovers."""
    rows = []
    for k in range(18):
        rows.append({
            "siret": f"{500000000 + k}00010",
            "dateCreationEtablissement": f"2019-{(k % 12) + 1:02d}-01",
            "etatAdministratifEtablissement": "F" if k == 0 else "A",
            "dateDebut": "2019-06-01" if k == 0 else f"2019-{(k % 12) + 1:02d}-01",
            "codeCommuneEtablissement": "75108",
            "numeroVoieEtablissement": "66",
            "libelleVoieEtablissement": "AVENUE DES CHAMPS ELYSEES",
            "coordonneeLambertAbscisseEtablissement": 649000.0,
            "coordonneeLambertOrdonneeEtablissement": 6863500.0,
        })
    out = classify_competing_risks(pd.DataFrame(rows), max_sirens_per_addr=15)
    assert out.loc[0, "is_domicil_hub"] == 1
    assert out.loc[0, "is_handover"] == 0
    assert out.loc[0, "exit_type"] == 1


def test_bodacc_validation_separates_exit_types():
    """Official BODACC court records must validate moves and handovers in Beauty and Driving."""
    for study in ("beauty", "driving"):
        path = os.path.join(REPO, "data", "derived", study, "bodacc_validation.json")
        assert os.path.exists(path), f"Missing {path}"
        d = json.load(open(path, encoding="utf-8"))
        by_et = {r["exit_type"]: r for r in d["by_exit_type"]}
        # Handovers (3) must have >= 3x the BODACC sale (vente) rate of clean closures (1)
        assert by_et[3]["pct_exit_vente"] >= 3.0 * by_et[1]["pct_exit_vente"]
        # Moves (2) must have < 0.5x the court liquidation AND radiation rate of clean closures (1)
        assert by_et[2]["pct_exit_liquidation"] < 0.5 * by_et[1]["pct_exit_liquidation"]
        assert by_et[2]["pct_exit_radiation"] < 0.5 * by_et[1]["pct_exit_radiation"]


def test_no_plm_parent_double_counting():
    """Parent city codes 75056/69123/13055 must never appear alongside PLM arrondissements in rankings."""
    plm_parents = {"75056", "69123", "13055"}
    # Beauty
    bu = json.load(open(os.path.join(REPO, "data", "derived", "beauty", "rank_units.json"), encoding="utf-8"))
    b_codes = {str(r["unit"]) for r in bu}
    assert b_codes.isdisjoint(plm_parents)
    assert "75115" in b_codes and "69387" in b_codes and "13201" in b_codes

    # Driving
    du = json.load(open(os.path.join(REPO, "data", "derived", "driving", "rank_units.json"), encoding="utf-8"))
    d_codes = {str(r["com"]) for r in du}
    assert d_codes.isdisjoint(plm_parents)

    # Hair
    hs = json.load(open(os.path.join(REPO, "site", "data.json"), encoding="utf-8"))
    h_codes = {str(r["c"]) for r in hs["rank"]}
    assert h_codes.isdisjoint(plm_parents)
