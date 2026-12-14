"""Shared France business location-modelling engine (`locmodel`).

Modules:
- `config`: YAML study configuration loader (`configs/{hair,beauty,driving}.yaml`)
- `geo`: COG 2025 commune history, Paris/Lyon/Marseille 45-arrondissement handling, spatial lags
- `panel`: NAF-agnostic SIRENE point-in-time stock/flow builder, legal-form split, consistent shop definition, competing risks
- `features`: Vintage-tagged feature store that refuses any feature dated after a backtest cut-off (`VintageLeakError`)
- `validate`: LODO CV, strict time splits, département-clustered bootstrap, leak audits
- `models`: Shared OLS, RidgeCV, HistGradientBoosting, blends, and multi-variant growth forecasts
- `rank`: Multi-variant ranking, Dirichlet sensitivity, and shortlist tier checks
- `export`: Study builders, site HTML/data.json/lab.json exporters, and NUMBERS.md ledger verifier
"""

from __future__ import annotations

import os

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
__all__ = ["REPO_ROOT"]
