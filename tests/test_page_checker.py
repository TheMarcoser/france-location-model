"""Tests for tools/check_page_numbers.py (Mission 3 Gate) and stock/fold invariants."""

from __future__ import annotations

import os
import sys

import numpy as np
import pandas as pd
from sklearn.model_selection import LeaveOneGroupOut

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "tools"))

import check_page_numbers as cpn  # noqa: E402


def test_page_number_checker_passes_repo():
    """All 1,000+ page-number and source-of-truth checks must pass on current sites."""
    assert cpn.main() == 0


def test_page_number_checker_catches_mismatch():
    """Verify Checker fails cleanly when a page number drifts from its derived source."""
    ck = cpn.Checker()
    ck.eq("synthetic.exact", 84.0, 84.0, tol=0.05)
    assert len(ck.errors) == 0
    ck.eq("synthetic.drift", 84.5, 84.0, tol=0.05)
    assert len(ck.errors) == 1
    assert "MISMATCH" in ck.errors[0]


def test_lodo_folds_never_leak_test_departement():
    """Leave-one-département-out splits must never share any département between train and test."""
    deps = np.array(["75", "75", "69", "69", "13", "13", "31", "31", "59", "59"])
    X = np.arange(len(deps)).reshape(-1, 1)
    y = np.arange(len(deps), dtype=float)
    logo = LeaveOneGroupOut()
    for tr, te in logo.split(X, y, deps):
        assert set(deps[tr]).isdisjoint(set(deps[te]))


def test_hair_national_shop_stock_identity():
    """Verify stock(2026-05-01) == stock(2021-05-01) + openings - closures on Hair universe."""
    u = pd.read_parquet(os.path.join(REPO, "data/derived/survival/universe_9602A.parquet"))
    u["closed"] = u["clo"].notna()
    ph = u[(u["is_company"] == 1) | (u["place_rm"] == "salon")]
    S, Y5 = pd.Timestamp("2026-05-01"), pd.Timestamp("2021-05-01")
    s21 = int(((ph["cre"] < Y5) & (~ph["closed"] | (ph["clo"] >= Y5))).sum())
    s26 = int(((ph["cre"] < S) & ~ph["closed"]).sum())
    op5 = int(((ph["cre"] >= Y5) & (ph["cre"] < S)).sum())
    cl5 = int((ph["closed"] & (ph["clo"] >= Y5) & (ph["clo"] < S)).sum())
    assert s21 + op5 - cl5 == s26
