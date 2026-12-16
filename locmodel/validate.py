"""Shared validation utilities: 96-fold LODO CV, time splits, département bootstrap, and leak audits."""

from __future__ import annotations

from typing import Callable

import numpy as np
import pandas as pd
from scipy.stats import spearmanr


def r2_score(y_true: np.ndarray, y_pred: np.ndarray, weights: np.ndarray | None = None) -> float:
    y = np.asarray(y_true, dtype=float)
    p = np.asarray(y_pred, dtype=float)
    if weights is None:
        denom = float(((y - y.mean()) ** 2).sum())
        if denom == 0.0:
            return 0.0
        return float(1.0 - ((y - p) ** 2).sum() / denom)
    w = np.asarray(weights, dtype=float)
    m = float(np.average(y, weights=w))
    denom = float(np.sum(w * (y - m) ** 2))
    if denom == 0.0:
        return 0.0
    return float(1.0 - np.sum(w * (y - p) ** 2) / denom)


def lodo_predict(
    X: np.ndarray | pd.DataFrame,
    y: np.ndarray,
    groups: np.ndarray,
    fit_predict: Callable[[np.ndarray, np.ndarray, np.ndarray], np.ndarray] | None = None,
    *,
    estimator: str | None = None,
) -> np.ndarray:
    """Strict Leave-One-Département-Out (LODO) out-of-sample predictions."""
    if fit_predict is None:
        from locmodel.models import make_estimator

        fit_predict = make_estimator(estimator or "ols")
    Xv = X.values if isinstance(X, pd.DataFrame) else np.asarray(X, dtype=float)
    yv = np.asarray(y, dtype=float)
    gv = np.asarray(groups)
    pred = np.zeros(len(yv), dtype=float)
    for g in np.unique(gv):
        te = gv == g
        pred[te] = fit_predict(Xv[~te], yv[~te], Xv[te])
    return pred


def quintile_growth_pct(pred: np.ndarray, y_log_growth: np.ndarray) -> list[float]:
    """Actual mean percentage growth `expm1(mean(y)) * 100` in each predicted fifth."""
    q = pd.qcut(np.asarray(pred, dtype=float), 5, labels=False)
    y = np.asarray(y_log_growth, dtype=float)
    return [round(float(np.expm1(y[q == i].mean()) * 100.0), 1) for i in range(5)]


def paired_dep_bootstrap_ci(
    groups: np.ndarray,
    stat_fn: Callable[[np.ndarray], float],
    n_boot: int = 500,
    seed: int = 42,
    alpha: float = 0.05,
) -> dict[str, float]:
    """Département-clustered bootstrap CI for any scalar statistic or paired model difference (Rule 8)."""
    gv = np.asarray(groups)
    uniq = np.unique(gv)
    by_dep = {g: np.where(gv == g)[0] for g in uniq}
    rng = np.random.default_rng(seed)
    point = float(stat_fn(np.arange(len(gv))))
    draws = np.empty(n_boot, dtype=float)
    for b in range(n_boot):
        picked = rng.choice(uniq, size=len(uniq), replace=True)
        idx = np.concatenate([by_dep[g] for g in picked])
        draws[b] = float(stat_fn(idx))
    lo, hi = np.quantile(draws, [alpha / 2.0, 1.0 - alpha / 2.0])
    return {
        "point": round(point, 4),
        "ci_lo": round(float(lo), 4),
        "ci_hi": round(float(hi), 4),
        "excludes_zero": bool((lo > 0.0) or (hi < 0.0)),
    }


def time_split_mask(years: pd.Series, train_end: int, test_start: int, test_end: int) -> tuple[np.ndarray, np.ndarray]:
    """Return strictly non-overlapping `(train_mask, test_mask)` boolean arrays."""
    yr = years.astype(int).values
    if train_end >= test_start:
        raise ValueError(f"Temporal overlap: train_end={train_end} >= test_start={test_start}")
    return (yr <= train_end), ((yr >= test_start) & (yr <= test_end))


def spearman_summary(x: np.ndarray, y: np.ndarray) -> dict[str, float]:
    res = spearmanr(x, y)
    return {"rho": round(float(res.correlation), 4), "p": round(float(res.pvalue), 6)}
