"""Shared estimators: OLS, RidgeCV, HistGradientBoosting, blends, and multi-variant growth forecaster."""

from __future__ import annotations

from typing import Callable

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import LinearRegression, RidgeCV
from sklearn.preprocessing import StandardScaler


def fit_predict_ols(X_tr: np.ndarray, y_tr: np.ndarray, X_te: np.ndarray) -> np.ndarray:
    return LinearRegression().fit(X_tr, y_tr).predict(X_te)


def fit_predict_ridge(
    X_tr: np.ndarray,
    y_tr: np.ndarray,
    X_te: np.ndarray,
    alphas: np.ndarray | None = None,
) -> np.ndarray:
    if alphas is None:
        alphas = np.logspace(-2, 3, 20)
    sc = StandardScaler().fit(X_tr)
    return RidgeCV(alphas=alphas).fit(sc.transform(X_tr), y_tr).predict(sc.transform(X_te))


def fit_predict_hgb(
    X_tr: np.ndarray,
    y_tr: np.ndarray,
    X_te: np.ndarray,
    *,
    max_iter: int = 250,
    learning_rate: float = 0.04,
    max_leaf_nodes: int = 12,
    min_samples_leaf: int = 30,
    l2_regularization: float = 1.0,
    random_state: int = 0,
) -> np.ndarray:
    return (
        HistGradientBoostingRegressor(
            max_iter=max_iter,
            learning_rate=learning_rate,
            max_leaf_nodes=max_leaf_nodes,
            min_samples_leaf=min_samples_leaf,
            l2_regularization=l2_regularization,
            random_state=random_state,
        )
        .fit(X_tr, y_tr)
        .predict(X_te)
    )


def make_estimator(name: str, **kwargs) -> Callable[[np.ndarray, np.ndarray, np.ndarray], np.ndarray]:
    if name == "ols":
        return fit_predict_ols
    if name == "ridge":
        return lambda A, y, B: fit_predict_ridge(A, y, B, **kwargs)
    if name == "hgb":
        return lambda A, y, B: fit_predict_hgb(A, y, B, **kwargs)
    if name == "blend_ols_hgb":
        return lambda A, y, B: 0.5 * (fit_predict_ols(A, y, B) + fit_predict_hgb(A, y, B, **kwargs))
    if name == "blend_ridge_hgb":
        return lambda A, y, B: 0.5 * (fit_predict_ridge(A, y, B) + fit_predict_hgb(A, y, B, **kwargs))
    raise ValueError(f"Unknown estimator {name!r}")


def annualise_growth_pct(log_pred: np.ndarray, horizon_years: float, target_years: float = 4.0) -> np.ndarray:
    """Convert log growth over `horizon_years` to percentage growth over `target_years`."""
    return (np.exp(np.asarray(log_pred, dtype=float) * (target_years / horizon_years)) - 1.0) * 100.0
