"""Mission 5 Pre-Registered Model Comparisons (`docs/review/MODEL_TESTS.md`).

Runs all four pre-registered experiments on the exact same units, folds, windows,
and strictly <= cut-off vintage covariates, reporting paired département-clustered
bootstrap 95% CIs (B = 500, seed = 42) per Rule 8:

  M5.1a — IRIS gravity accessibility (tau = 2 km, 5 km) for 45 PLM arrondissements (Hair/Beauty/Driving density)
  M5.1b — IRIS gravity accessibility (tau = 5 km, 10 km, total + youth 11-24) for Driving (density & 2019->26 growth)
  M5.2  — Département random effects (REML MixedLM) for Beauty & Driving (LODO primary + 5-fold within-dep secondary)
  M5.3  — Count models with population exposure offset (Poisson & NB2 GLM) on towns < 20,000 (n = 1,704)
  M5.4  — Pooled multi-window growth forecasting (2016->19 + 2019->22 with period FE) evaluated out-of-time & LODO

Usage:
  python3 tools/run_model_tests_m5.py
"""

from __future__ import annotations

import json
import os
import sys
import warnings

import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf
from scipy.spatial import cKDTree
from scipy.stats import spearmanr
from sklearn.model_selection import StratifiedKFold

warnings.filterwarnings("ignore")

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO not in sys.path:
    sys.path.insert(0, REPO)

from locmodel.config import load_config  # noqa: E402
from locmodel.features import BEAUTY_STATIC, FeatureStore, load_commune_base  # noqa: E402
from locmodel.geo import assert_no_plm_double_count, is_plm_arrondissement  # noqa: E402
from locmodel.models import fit_predict_hgb, fit_predict_ols, fit_predict_ridge  # noqa: E402
from locmodel.studies.driving import load_table as load_driving_table  # noqa: E402
from locmodel.validate import lodo_predict, paired_dep_bootstrap_ci, r2_score  # noqa: E402


def mae_score(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    return float(np.mean(np.abs(np.asarray(y_true) - np.asarray(y_pred))))


def rmse_score(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    return float(np.sqrt(np.mean((np.asarray(y_true) - np.asarray(y_pred)) ** 2)))


def build_iris_gravity_features(towns_df: pd.DataFrame, pop_override: pd.Series | None = None) -> pd.DataFrame:
    """Compute exponential-decay IRIS population gravity sum_j w_j * exp(-d_ij / tau) around each town centroid.

    When `pop_override` (commune-level vintage population, e.g. v2019_pop) is supplied,
    each IRIS's 2022 share within its commune is rescaled so commune totals match `pop_override`
    strictly (zero post-cut-off population level leakage!).
    """
    ic = pd.read_parquet(os.path.join(REPO, "data/raw/geo/iris_centroids.parquet"))
    ir = pd.read_csv(
        os.path.join(REPO, "data/raw/insee/iris_struct_pop_2022.csv"),
        sep=";",
        usecols=["IRIS", "COM", "P22_POP", "P22_POP1117", "P22_POP1824"],
        dtype={"IRIS": str, "COM": str},
    )
    ir["P22_POP"] = pd.to_numeric(ir["P22_POP"], errors="coerce").fillna(0.0)
    ir["youth"] = (
        pd.to_numeric(ir["P22_POP1117"], errors="coerce").fillna(0.0)
        + pd.to_numeric(ir["P22_POP1824"], errors="coerce").fillna(0.0)
    )
    g = ic.merge(ir, left_on="iris_code", right_on="IRIS", how="inner")
    if pop_override is not None:
        com_tot = g.groupby("COM")["P22_POP"].transform("sum").replace(0.0, np.nan)
        scale = g["COM"].map(pop_override).fillna(com_tot) / com_tot
        scale = scale.replace([np.inf, -np.inf], np.nan).fillna(1.0).clip(0.2, 5.0)
        g["pop_w"] = g["P22_POP"] * scale
        g["youth_w"] = g["youth"] * scale
    else:
        g["pop_w"] = g["P22_POP"]
        g["youth_w"] = g["youth"]

    iris_xy = g[["x_km", "y_km"]].values.astype(float)
    pop_w = g["pop_w"].values.astype(float)
    youth_w = g["youth_w"].values.astype(float)
    tree = cKDTree(iris_xy)

    t_xy = towns_df[["x", "y"]].astype(float).fillna(0.0).values
    # Query up to 35 km radius (exp(-35/10) = 0.03, exp(-35/5) = 0.0009 -> accurate to >99.9%)
    nbrs = tree.query_ball_point(t_xy, 35.0)
    out = pd.DataFrame(index=towns_df.index)
    g2, g5, g10, gy5 = np.zeros(len(t_xy)), np.zeros(len(t_xy)), np.zeros(len(t_xy)), np.zeros(len(t_xy))
    for i, idx in enumerate(nbrs):
        if not idx:
            continue
        dx = iris_xy[idx, 0] - t_xy[i, 0]
        dy = iris_xy[idx, 1] - t_xy[i, 1]
        d = np.hypot(dx, dy)
        pw = pop_w[idx]
        yw = youth_w[idx]
        g2[i] = float(np.dot(pw, np.exp(-d / 2.0)))
        g5[i] = float(np.dot(pw, np.exp(-d / 5.0)))
        g10[i] = float(np.dot(pw, np.exp(-d / 10.0)))
        gy5[i] = float(np.dot(yw, np.exp(-d / 5.0)))
    out["grav_2km"] = np.log1p(g2)
    out["grav_5km"] = np.log1p(g5)
    out["grav_10km"] = np.log1p(g10)
    out["grav_youth_5km"] = np.log1p(gy5)
    return out


def paired_diff_r2(y: np.ndarray, p_inc: np.ndarray, p_chal: np.ndarray, groups: np.ndarray) -> dict:
    ci = paired_dep_bootstrap_ci(
        groups,
        lambda idx: r2_score(y[idx], p_chal[idx]) - r2_score(y[idx], p_inc[idx]),
        n_boot=500,
        seed=42,
    )
    return {
        "incumbent_r2": round(r2_score(y, p_inc), 4),
        "challenger_r2": round(r2_score(y, p_chal), 4),
        "delta_r2": ci["point"],
        "ci95": [ci["ci_lo"], ci["ci_hi"]],
        "rule8_pass": bool(ci["ci_lo"] > 0.0),
    }


def paired_diff_mae(y: np.ndarray, p_inc: np.ndarray, p_chal: np.ndarray, groups: np.ndarray) -> dict:
    ci = paired_dep_bootstrap_ci(
        groups,
        lambda idx: mae_score(y[idx], p_chal[idx]) - mae_score(y[idx], p_inc[idx]),
        n_boot=500,
        seed=42,
    )
    return {
        "incumbent_mae": round(mae_score(y, p_inc), 4),
        "challenger_mae": round(mae_score(y, p_chal), 4),
        "delta_mae": ci["point"],
        "ci95": [ci["ci_lo"], ci["ci_hi"]],
        "rule8_pass_lower": bool(ci["ci_hi"] < 0.0),
    }


def paired_diff_rho(y: np.ndarray, p_inc: np.ndarray, p_chal: np.ndarray, groups: np.ndarray) -> dict:
    ci = paired_dep_bootstrap_ci(
        groups,
        lambda idx: float(spearmanr(p_chal[idx], y[idx]).correlation - spearmanr(p_inc[idx], y[idx]).correlation),
        n_boot=500,
        seed=42,
    )
    return {
        "incumbent_rho": round(float(spearmanr(p_inc, y).correlation), 4),
        "challenger_rho": round(float(spearmanr(p_chal, y).correlation), 4),
        "delta_rho": ci["point"],
        "ci95": [ci["ci_lo"], ci["ci_hi"]],
        "rule8_pass": bool(ci["ci_lo"] > 0.0),
    }


def test_m5_1_iris_gravity(store: FeatureStore) -> dict:
    """M5.1a (PLM arrondissements across Hair/Beauty/Driving) + M5.1b (Driving density & 2019->2026 growth)."""
    print("\n=== M5.1: IRIS Gravity Accessibility ===", flush=True)
    dcfg = load_config("driving")
    t_drv = load_driving_table(dcfg).reset_index(drop=True)
    _, t_bt = load_commune_base(minpop=5000)
    t_bt = t_bt.reset_index(drop=True)
    assert_no_plm_double_count(t_drv["com"], context="m5.1")

    grav_live = build_iris_gravity_features(t_drv)
    plm_mask = is_plm_arrondissement(t_drv["com"]).values
    groups = t_drv["dep_code"].astype(str).values
    pop = t_drv["pop"].values

    # M5.1a: 45 PLM arrondissements + full 2,198 towns (Hair BPE, Beauty SIRENE 2026, Driving Register)
    res_1a = {}

    # Hair BPE density (exact 15-var model from model_v2.py)
    t_bt["sh65_79"] = t_bt["sh65"] - t_bt["sh80"]
    t_bt["lret_h"] = np.log1p(1000.0 * t_bt["retail"].clip(lower=0) / t_bt["pop"])
    hair_cols = [
        "lret_h", "lfood", "sh014", "sh1524", "sh65_79", "sh80", "sh_imm",
        "sh_nocar", "sh_sec", "ljpr", "ltour", "ld_pole50k", "is_top10", "cadres_10", "lpop",
    ]
    for c in hair_cols:
        t_bt[c] = t_bt[c].astype(float).fillna(t_bt[c].astype(float).median())
    grav_bt = build_iris_gravity_features(t_bt)
    y_hair = np.log((t_bt["bpe"].fillna(0).values + 0.5) / t_bt["pop"].values * 1000.0)
    g_bt = t_bt["dep_code"].astype(str).values
    plm_bt = is_plm_arrondissement(t_bt["com"]).values

    p_h_inc = lodo_predict(t_bt[hair_cols], y_hair, g_bt, fit_predict_ols)
    p_h_chal = lodo_predict(pd.concat([t_bt[hair_cols], grav_bt[["grav_2km", "grav_5km"]]], axis=1), y_hair, g_bt, fit_predict_ols)
    res_1a["hair_bpe_density"] = {
        "full_2198": paired_diff_r2(y_hair, p_h_inc, p_h_chal, g_bt),
        "plm_45_r2": {
            "incumbent_r2": round(r2_score(y_hair[plm_bt], p_h_inc[plm_bt]), 4),
            "challenger_r2": round(r2_score(y_hair[plm_bt], p_h_chal[plm_bt]), 4),
            "incumbent_mae": round(mae_score(y_hair[plm_bt], p_h_inc[plm_bt]), 4),
            "challenger_mae": round(mae_score(y_hair[plm_bt], p_h_chal[plm_bt]), 4),
        },
    }

    # Beauty 2026 SIRENE density
    b_cols = list(BEAUTY_STATIC) + ["ret2026", "food2026"]
    y_bty = t_bt["ld_b2026"].values
    p_b_inc = lodo_predict(t_bt[b_cols], y_bty, g_bt, fit_predict_ols)
    p_b_chal = lodo_predict(pd.concat([t_bt[b_cols], grav_bt[["grav_2km", "grav_5km"]]], axis=1), y_bty, g_bt, fit_predict_ols)
    res_1a["beauty_2026_density"] = {
        "full_2198": paired_diff_r2(y_bty, p_b_inc, p_b_chal, g_bt),
        "plm_45_r2": {
            "incumbent_r2": round(r2_score(y_bty[plm_bt], p_b_inc[plm_bt]), 4),
            "challenger_r2": round(r2_score(y_bty[plm_bt], p_b_chal[plm_bt]), 4),
            "incumbent_mae": round(mae_score(y_bty[plm_bt], p_b_inc[plm_bt]), 4),
            "challenger_mae": round(mae_score(y_bty[plm_bt], p_b_chal[plm_bt]), 4),
        },
    }

    # Driving 2026 register density (OLS and Blend OLS+HGB)
    base_d = list(dcfg["features"]["base"])
    sec_d = list(dcfg["features"]["sector"])
    reg_cols = base_d + ["ret2026", "food2026"] + sec_d + ["nb_reg", "nb_pop"]
    y_reg = np.log((t_drv["reg"].values + 0.5) / pop * 1000.0)
    p_d_ols_inc = lodo_predict(t_drv[reg_cols], y_reg, groups, fit_predict_ols)
    p_d_ols_chal_plm = lodo_predict(pd.concat([t_drv[reg_cols], grav_live[["grav_2km", "grav_5km"]]], axis=1), y_reg, groups, fit_predict_ols)
    res_1a["driving_reg_density_ols"] = {
        "full_2198": paired_diff_r2(y_reg, p_d_ols_inc, p_d_ols_chal_plm, groups),
        "plm_45_r2": {
            "incumbent_r2": round(r2_score(y_reg[plm_mask], p_d_ols_inc[plm_mask]), 4),
            "challenger_r2": round(r2_score(y_reg[plm_mask], p_d_ols_chal_plm[plm_mask]), 4),
            "incumbent_mae": round(mae_score(y_reg[plm_mask], p_d_ols_inc[plm_mask]), 4),
            "challenger_mae": round(mae_score(y_reg[plm_mask], p_d_ols_chal_plm[plm_mask]), 4),
        },
    }

    # M5.1b: Driving register density (OLS & Blend OLS+HGB) + strictly vintage-matched 2019->2026 growth (Ridge)
    x_reg_chal = pd.concat([t_drv[reg_cols], grav_live[["grav_5km", "grav_10km", "grav_youth_5km"]]], axis=1)
    p_d_ols_chal = lodo_predict(x_reg_chal, y_reg, groups, fit_predict_ols)
    blend = lambda A, y, B: 0.5 * (fit_predict_ols(A, y, B) + fit_predict_hgb(A, y, B))
    p_d_bl_inc = lodo_predict(t_drv[reg_cols], y_reg, groups, blend)
    p_d_bl_chal = lodo_predict(x_reg_chal, y_reg, groups, blend)

    # Also check all 4 Driving historical periods (2016->19, 2019->23, 2019->26, 2022->26) strictly vintage-matched
    t_all = load_driving_table(dcfg, minpop=0).reset_index(drop=True)
    all_4_periods = {}
    for o, e, prev in (("2016", "2019", None), ("2019", "2023", "2016"), ("2019", "2026", "2016"), ("2022", "2026", "2019")):
        vfo = store.driving_vintage_frame(t_all, t_drv, int(o), "a", base_d + sec_d)
        popo = store.hist_features[f"v{o}_pop"].dropna()
        gravo = build_iris_gravity_features(t_drv, pop_override=popo)
        xo = pd.DataFrame({"ld": vfo["ld"], "nb": vfo["nb"], "ret": vfo["ret"], "food": vfo["food"]})
        if prev:
            xo["mom"] = np.log((t_drv[f"a_{o}"] + 0.5) / (t_drv[f"a_{prev}"] + 0.5))
        for k in base_d + sec_d:
            xo[k] = vfo[k]
        xo_ch = pd.concat([xo, gravo[["grav_5km", "grav_10km", "grav_youth_5km"]]], axis=1)
        yo = np.log((t_drv[f"a_{e}"].values + 0.5) / (t_drv[f"a_{o}"].values + 0.5))
        pi = lodo_predict(xo, yo, groups, fit_predict_ridge)
        pc = lodo_predict(xo_ch, yo, groups, fit_predict_ridge)
        mo = (t_drv["unit"].values == 1) & (t_drv[f"a_{o}"].values >= 10)
        all_4_periods[f"{o}->{e}"] = {
            "r2_2198": paired_diff_r2(yo, pi, pc, groups),
            "rho_10plus": paired_diff_rho(yo[mo], pi[mo], pc[mo], groups[mo]),
        }

    res_1b = {
        "driving_reg_density_ols": paired_diff_r2(y_reg, p_d_ols_inc, p_d_ols_chal, groups),
        "driving_reg_density_blend": paired_diff_r2(y_reg, p_d_bl_inc, p_d_bl_chal, groups),
        "driving_growth_2019_2026_r2": all_4_periods["2019->2026"]["r2_2198"],
        "driving_growth_2019_2026_rho_10plus": all_4_periods["2019->2026"]["rho_10plus"],
        "driving_growth_all_4_periods": all_4_periods,
    }
    print("  M5.1a Hair PLM MAE:", res_1a["hair_bpe_density"]["plm_45_r2"], "Full ΔR²:", res_1a["hair_bpe_density"]["full_2198"]["delta_r2"], res_1a["hair_bpe_density"]["full_2198"]["ci95"])
    print("  M5.1a Beauty PLM MAE:", res_1a["beauty_2026_density"]["plm_45_r2"], "Full ΔR²:", res_1a["beauty_2026_density"]["full_2198"]["delta_r2"], res_1a["beauty_2026_density"]["full_2198"]["ci95"])
    print("  M5.1b Driving reg blend ΔR²:", res_1b["driving_reg_density_blend"]["delta_r2"], res_1b["driving_reg_density_blend"]["ci95"])
    for pk, pv in all_4_periods.items():
        print(f"  M5.1b Driving {pk:10s} ΔR²={pv['r2_2198']['delta_r2']:+.4f} {pv['r2_2198']['ci95']} | Δρ={pv['rho_10plus']['delta_rho']:+.4f} {pv['rho_10plus']['ci95']}", flush=True)
    return {"m5_1a_plm": res_1a, "m5_1b_driving": res_1b}


def _fit_reml_scaled(X_tr: np.ndarray, y_tr: np.ndarray, g_tr: np.ndarray, X_te: np.ndarray, g_te: np.ndarray, use_re: bool) -> tuple[np.ndarray, float]:
    """Fit standardised REML MixedLM (1 | dep_code) with exact analytical Empirical Bayes BLUP."""
    mu = X_tr.mean(axis=0)
    sd = X_tr.std(axis=0)
    sd[sd < 1e-12] = 1.0
    Z_tr = sm.add_constant((X_tr - mu) / sd, has_constant="add")
    Z_te = sm.add_constant((X_te - mu) / sd, has_constant="add")
    md = None
    for meth in ("lbfgs", "powell", "nm"):
        try:
            cand = sm.MixedLM(y_tr, Z_tr, groups=g_tr).fit(reml=True, method=meth, maxiter=300, disp=False)
            if np.isfinite(cand.llf) and np.all(np.isfinite(cand.fe_params)):
                md = cand
                break
        except Exception:
            continue
    if md is None:
        ols = sm.OLS(y_tr, Z_tr).fit()
        return ols.predict(Z_te), 0.0
    fe_tr = Z_tr @ md.fe_params
    fe_te = Z_te @ md.fe_params
    tau2 = max(float(np.asarray(md.cov_re).ravel()[0]), 0.0)
    sig2 = max(float(md.scale), 1e-12)
    icc = tau2 / (tau2 + sig2)
    if not use_re or tau2 <= 1e-12:
        return fe_te, icc
    resid = y_tr - fe_tr
    re_map = {}
    for dep in np.unique(g_tr):
        m = g_tr == dep
        ng = float(m.sum())
        re_map[dep] = (ng * tau2 / (ng * tau2 + sig2)) * float(resid[m].mean())
    re_te = np.array([re_map.get(dep, 0.0) for dep in g_te], dtype=float)
    return fe_te + re_te, icc


def _reml_mixed_lodo_and_wf5(X_df: pd.DataFrame, y: np.ndarray, groups: np.ndarray) -> dict:
    """Compare OLS vs REML MixedLM (1 | dep_code) on identical 96-fold LODO AND 5-fold stratified within-dep CV."""
    X_raw = X_df.astype(float).values
    Xv = sm.add_constant(X_raw, has_constant="add")
    g_arr = np.asarray(groups, dtype=str)

    # A. 96-fold LODO (unseen départements -> random effect = 0; only GLS slope re-weighting acts)
    p_ols_lodo = np.zeros(len(y))
    p_reml_lodo = np.zeros(len(y))
    for g in np.unique(g_arr):
        te = g_arr == g
        tr = ~te
        p_ols_lodo[te] = sm.OLS(y[tr], Xv[tr]).fit().predict(Xv[te])
        p_reml_lodo[te], _ = _fit_reml_scaled(X_raw[tr], y[tr], g_arr[tr], X_raw[te], g_arr[te], use_re=False)

    # B. 5-fold stratified CV within départements (random intercepts active for known départements!)
    dep_counts = pd.Series(g_arr).value_counts()
    strat_labels = np.where(pd.Series(g_arr).map(dep_counts) >= 5, g_arr, "_SMALL_")
    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    p_ols_wf5 = np.zeros(len(y))
    p_reml_wf5 = np.zeros(len(y))
    for tr, te in skf.split(Xv, strat_labels):
        p_ols_wf5[te] = sm.OLS(y[tr], Xv[tr]).fit().predict(Xv[te])
        p_reml_wf5[te], _ = _fit_reml_scaled(X_raw[tr], y[tr], g_arr[tr], X_raw[te], g_arr[te], use_re=True)

    _, icc = _fit_reml_scaled(X_raw, y, g_arr, X_raw[:1], g_arr[:1], use_re=False)

    return {
        "icc_full_sample": round(icc, 4),
        "lodo_96fold": paired_diff_r2(y, p_ols_lodo, p_reml_lodo, g_arr),
        "within_dep_5fold": paired_diff_r2(y, p_ols_wf5, p_reml_wf5, g_arr),
    }


def test_m5_2_random_effects(store: FeatureStore) -> dict:
    """M5.2: Département REML random effects for Beauty & Driving (density + vintage-matched growth)."""
    print("\n=== M5.2: Département Random Effects (REML MixedLM) ===", flush=True)
    _, t_bt = load_commune_base(minpop=5000)
    t_bt = t_bt.reset_index(drop=True)
    g_bt = t_bt["dep_code"].astype(str).values
    v19_bt = store.beauty_vintage_frame(t_bt, 2019, BEAUTY_STATIC)

    # 1. Beauty 2019->2023 vintage-matched growth
    xb_g = pd.DataFrame({
        "ld": v19_bt["ld_b2019"],
        "mom": np.log((t_bt["b_2019"] + 0.5) / (t_bt["b_2016"] + 0.5)),
        "ret": v19_bt["ret2019"],
        "food": v19_bt["food2019"],
        **{k: v19_bt[k] for k in BEAUTY_STATIC},
    })
    yb_g = np.log((t_bt["b_2023"].values + 0.5) / (t_bt["b_2019"].values + 0.5))
    r_bt_g = _reml_mixed_lodo_and_wf5(xb_g, yb_g, g_bt)

    # 2. Beauty 2026 density
    xb_d = t_bt[BEAUTY_STATIC + ["ret2026", "food2026"]]
    yb_d = t_bt["ld_b2026"].values
    r_bt_d = _reml_mixed_lodo_and_wf5(xb_d, yb_d, g_bt)

    # 3. Driving 2019->2026 vintage-matched growth & 2026 register density
    dcfg = load_config("driving")
    t_drv = load_driving_table(dcfg).reset_index(drop=True)
    t_all = load_driving_table(dcfg, minpop=0).reset_index(drop=True)
    base_d, sec_d = list(dcfg["features"]["base"]), list(dcfg["features"]["sector"])
    g_drv = t_drv["dep_code"].astype(str).values
    vf19 = store.driving_vintage_frame(t_all, t_drv, 2019, "a", base_d + sec_d)
    xd_g = pd.DataFrame({
        "ld": vf19["ld"],
        "nb": vf19["nb"],
        "ret": vf19["ret"],
        "food": vf19["food"],
        "mom": np.log((t_drv["a_2019"] + 0.5) / (t_drv["a_2016"] + 0.5)),
        **{k: vf19[k] for k in base_d + sec_d},
    })
    yd_g = np.log((t_drv["a_2026"].values + 0.5) / (t_drv["a_2019"].values + 0.5))
    r_drv_g = _reml_mixed_lodo_and_wf5(xd_g, yd_g, g_drv)

    xd_d = t_drv[base_d + ["ret2026", "food2026"] + sec_d + ["nb_reg", "nb_pop"]]
    yd_d = np.log((t_drv["reg"].values + 0.5) / t_drv["pop"].values * 1000.0)
    r_drv_d = _reml_mixed_lodo_and_wf5(xd_d, yd_d, g_drv)

    out = {
        "beauty_growth_2019_2023": r_bt_g,
        "beauty_density_2026": r_bt_d,
        "driving_growth_2019_2026": r_drv_g,
        "driving_reg_density_2026": r_drv_d,
    }
    for k, v in out.items():
        print(
            f"  {k:28s} | ICC={v['icc_full_sample']:.3f} | "
            f"LODO ΔR²={v['lodo_96fold']['delta_r2']:+.4f} {v['lodo_96fold']['ci95']} | "
            f"WF5 ΔR²={v['within_dep_5fold']['delta_r2']:+.4f} {v['within_dep_5fold']['ci95']}"
        )
    return out


def test_m5_3_count_models_small_towns() -> dict:
    """M5.3: Poisson & NB2 GLM with offset=log(pop/1000) vs OLS log((y+0.5)/pop*1000) on towns < 20,000 (n=1,704)."""
    print("\n=== M5.3: Count Models with Population Exposure Offset (Towns < 20,000) ===", flush=True)
    _, t_bt = load_commune_base(minpop=5000)
    t_bt = t_bt.reset_index(drop=True)
    dcfg = load_config("driving")
    t_drv = load_driving_table(dcfg).reset_index(drop=True)
    base_d, sec_d = list(dcfg["features"]["base"]), list(dcfg["features"]["sector"])

    def _run_target(df: pd.DataFrame, x_cols: list[str], y_cnt_col: str) -> dict:
        pop = df["pop"].values.astype(float)
        y_cnt = df[y_cnt_col].values.astype(float)
        y_ld = np.log((y_cnt + 0.5) / pop * 1000.0)
        groups = df["dep_code"].astype(str).values
        small = pop < 20000.0
        off = np.log(pop / 1000.0)
        Xv = sm.add_constant(df[x_cols].astype(float).values, has_constant="add")

        p_ols_ld = np.zeros(len(y_cnt))
        p_ols_cnt = np.zeros(len(y_cnt))
        p_pois_cnt = np.zeros(len(y_cnt))
        p_nb_cnt = np.zeros(len(y_cnt))

        for g in np.unique(groups):
            te = groups == g
            tr = ~te
            # Incumbent OLS on log-density with train-only Duan smearing for count back-transform
            ols_fit = sm.OLS(y_ld[tr], Xv[tr]).fit()
            smear = float(np.mean(np.exp(y_ld[tr] - ols_fit.fittedvalues)))
            p_ols_ld[te] = ols_fit.predict(Xv[te])
            p_ols_cnt[te] = np.maximum(np.exp(p_ols_ld[te]) * smear * pop[te] / 1000.0 - 0.5, 0.0)

            # Challenger 1: Poisson GLM with exposure offset
            pois_fit = sm.GLM(y_cnt[tr], Xv[tr], family=sm.families.Poisson(), offset=off[tr]).fit(maxiter=100)
            p_pois_cnt[te] = np.clip(pois_fit.predict(Xv[te], offset=off[te]), 0.0, 5e4)

            # Challenger 2: NB2 GLM (estimate dispersion alpha on train fold only via auxiliary moment)
            mu_tr = np.clip(pois_fit.fittedvalues, 1e-4, None)
            alpha_hat = float(
                np.clip(
                    np.sum(((y_cnt[tr] - mu_tr) ** 2 - mu_tr) / (mu_tr ** 2)) / max(len(mu_tr) - Xv.shape[1], 1),
                    0.01,
                    5.0,
                )
            )
            try:
                nb_fit = sm.GLM(
                    y_cnt[tr], Xv[tr], family=sm.families.NegativeBinomial(alpha=alpha_hat), offset=off[tr]
                ).fit(maxiter=100)
                p_nb_cnt[te] = np.clip(nb_fit.predict(Xv[te], offset=off[te]), 0.0, 5e4)
            except Exception:
                p_nb_cnt[te] = p_pois_cnt[te]

        # Compare strictly on small towns (5,000 <= pop < 20,000, n = 1,704) on BOTH matched log-density AND count scales
        p_pois_ld = np.log((p_pois_cnt + 0.5) / pop * 1000.0)
        p_nb_ld = np.log((p_nb_cnt + 0.5) / pop * 1000.0)
        g_s = groups[small]
        return {
            "n_small": int(small.sum()),
            "poisson_vs_ols_logdens_r2": paired_diff_r2(y_ld[small], p_ols_ld[small], p_pois_ld[small], g_s),
            "poisson_vs_ols_count_mae": paired_diff_mae(y_cnt[small], p_ols_cnt[small], p_pois_cnt[small], g_s),
            "nb2_vs_ols_logdens_r2": paired_diff_r2(y_ld[small], p_ols_ld[small], p_nb_ld[small], g_s),
            "nb2_vs_ols_count_mae": paired_diff_mae(y_cnt[small], p_ols_cnt[small], p_nb_cnt[small], g_s),
            "ols_count_rmse": round(rmse_score(y_cnt[small], p_ols_cnt[small]), 4),
            "poisson_count_rmse": round(rmse_score(y_cnt[small], p_pois_cnt[small]), 4),
            "nb2_count_rmse": round(rmse_score(y_cnt[small], p_nb_cnt[small]), 4),
        }

    out = {
        "beauty_b2026": _run_target(t_bt, BEAUTY_STATIC + ["ret2026", "food2026"], "b_2026"),
        "driving_reg_2026": _run_target(t_drv, base_d + ["ret2026", "food2026"] + sec_d + ["nb_reg", "nb_pop"], "reg"),
        "driving_a2026": _run_target(t_drv, base_d + ["ret2026", "food2026"] + sec_d + ["nb_a_2026", "nb_pop"], "a_2026"),
    }
    for k, v in out.items():
        print(
            f"  {k:20s} (n={v['n_small']}) | "
            f"NB2 ΔR²={v['nb2_vs_ols_logdens_r2']['delta_r2']:+.4f} {v['nb2_vs_ols_logdens_r2']['ci95']} | "
            f"NB2 ΔMAE={v['nb2_vs_ols_count_mae']['delta_mae']:+.4f} {v['nb2_vs_ols_count_mae']['ci95']} | "
            f"RMSE OLS={v['ols_count_rmse']:.3f} Pois={v['poisson_count_rmse']:.3f} NB2={v['nb2_count_rmse']:.3f}"
        )
    return out


def test_m5_4_pooled_growth_windows(store: FeatureStore) -> dict:
    """M5.4: Pooled multi-window growth forecasting (2016->19 + 2019->22 with period FE) vs single-window incumbent."""
    print("\n=== M5.4: Pooled Multi-Window Growth Forecasting (Strictly <= Origin Vintages) ===", flush=True)
    dcfg = load_config("driving")
    t_drv = load_driving_table(dcfg).reset_index(drop=True)
    t_all = load_driving_table(dcfg, minpop=0).reset_index(drop=True)
    base_d, sec_d = list(dcfg["features"]["base"]), list(dcfg["features"]["sector"])
    g_drv = t_drv["dep_code"].astype(str).values

    # Build strictly vintage-matched feature matrices at 2016, 2019, 2022 (common feature set without mom since 2016 has no prior 3y mom, AND with mom=0 indicator)
    vf_d = {yr: store.driving_vintage_frame(t_all, t_drv, int(yr), "a", base_d + sec_d) for yr in ("2016", "2019", "2022")}

    def _drv_x(yr: str) -> np.ndarray:
        vf = vf_d[yr]
        d = pd.DataFrame({"ld": vf["ld"], "nb": vf["nb"], "ret": vf["ret"], "food": vf["food"]})
        for k in base_d + sec_d:
            d[k] = vf[k]
        return d.values.astype(float)

    X16, X19, X22 = _drv_x("2016"), _drv_x("2019"), _drv_x("2022")
    # Annualised log growth rates: 2016->19 (3.0y), 2019->22 (3.0y), 2022->May 2026 (4.33y)
    y_1619 = np.log((t_drv["a_2019"].values + 0.5) / (t_drv["a_2016"].values + 0.5)) / 3.0
    y_1922 = np.log((t_drv["a_2022"].values + 0.5) / (t_drv["a_2019"].values + 0.5)) / 3.0
    yrs_2226 = (pd.Timestamp("2026-05-01") - pd.Timestamp("2022-01-01")).days / 365.25
    y_2226 = np.log((t_drv["a_2026"].values + 0.5) / (t_drv["a_2022"].values + 0.5)) / yrs_2226

    # Strict out-of-time AND LODO test on Driving 2022->2026:
    # Incumbent: Ridge fitted on single prior window 2019->2022 (on training départements)
    # Challenger: Ridge fitted on pooled 2016->2019 + 2019->2022 with period dummy (predicting with 2019->22 period intercept)
    p_d_inc = np.zeros(len(y_2226))
    p_d_pool = np.zeros(len(y_2226))
    for g in np.unique(g_drv):
        te = g_drv == g
        tr = ~te
        p_d_inc[te] = fit_predict_ridge(X19[tr], y_1922[tr], X22[te])
        # Pooled stack with period indicator (0 = 2016->19, 1 = 2019->22; test uses 1)
        X_tr_pool = np.vstack([
            np.column_stack([X16[tr], np.zeros(tr.sum())]),
            np.column_stack([X19[tr], np.ones(tr.sum())]),
        ])
        y_tr_pool = np.concatenate([y_1619[tr], y_1922[tr]])
        X_te_pool = np.column_stack([X22[te], np.ones(te.sum())])
        p_d_pool[te] = fit_predict_ridge(X_tr_pool, y_tr_pool, X_te_pool)

    # Also test exact same pooled vs single-window where incumbent HAS 2019->22 momentum vs pooled without/with momentum
    m10_22 = (t_drv["unit"].values == 1) & (t_drv["a_2022"].values >= 10)
    res_drv_oot = {
        "window_eval": "2022->May 2026 (strict out-of-time & LODO, trained <= 2022)",
        "all_2198_r2": paired_diff_r2(y_2226, p_d_inc, p_d_pool, g_drv),
        "markets_10plus_rho": paired_diff_rho(y_2226[m10_22], p_d_inc[m10_22], p_d_pool[m10_22], g_drv[m10_22]),
    }

    # Beauty: Test 4B1 (strict out-of-time 2022->2025 trained on <=2022: 2016->19 + 2019->22 vs 2019->22)
    # and Test 4B2 (2019->2023 LODO: pooling 2016->19 + 2019->23 inside each LODO fold vs single-window 2019->23)
    _, t_bt = load_commune_base(minpop=5000)
    t_bt = t_bt.reset_index(drop=True)
    g_bt = t_bt["dep_code"].astype(str).values
    vf_b = {yr: store.beauty_vintage_frame(t_bt, int(yr), BEAUTY_STATIC) for yr in ("2016", "2019", "2022")}

    def _bt_x(yr: str) -> np.ndarray:
        vf = vf_b[yr]
        d = pd.DataFrame({"ld": vf[f"ld_b{yr}"], "ret": vf[f"ret{yr}"], "food": vf[f"food{yr}"]})
        for k in BEAUTY_STATIC:
            d[k] = vf[k]
        return d.values.astype(float)

    Xb16, Xb19, Xb22 = _bt_x("2016"), _bt_x("2019"), _bt_x("2022")
    yb_1619 = np.log((t_bt["b_2019"].values + 0.5) / (t_bt["b_2016"].values + 0.5)) / 3.0
    yb_1922 = np.log((t_bt["b_2022"].values + 0.5) / (t_bt["b_2019"].values + 0.5)) / 3.0
    yb_1923 = np.log((t_bt["b_2023"].values + 0.5) / (t_bt["b_2019"].values + 0.5)) / 4.0
    yb_2225 = np.log((t_bt["b_2025"].values + 0.5) / (t_bt["b_2022"].values + 0.5)) / 3.0

    # 4B1: Beauty strict out-of-time 2022->2025 (train <= 2022)
    pb_oot_inc = np.zeros(len(yb_2225))
    pb_oot_pool = np.zeros(len(yb_2225))
    # 4B2: Beauty 2019->2023 LODO (train on 2016->19 + 2019->23 vs 2019->23 alone)
    pb_lodo_inc = np.zeros(len(yb_1923))
    pb_lodo_pool = np.zeros(len(yb_1923))

    for g in np.unique(g_bt):
        te = g_bt == g
        tr = ~te
        # OOT 2022->2025
        pb_oot_inc[te] = fit_predict_ols(Xb19[tr], yb_1922[tr], Xb22[te])
        X_tr_p = np.vstack([
            np.column_stack([Xb16[tr], np.zeros(tr.sum())]),
            np.column_stack([Xb19[tr], np.ones(tr.sum())]),
        ])
        pb_oot_pool[te] = fit_predict_ols(X_tr_p, np.concatenate([yb_1619[tr], yb_1922[tr]]), np.column_stack([Xb22[te], np.ones(te.sum())]))

        # LODO 2019->2023
        pb_lodo_inc[te] = fit_predict_ols(Xb19[tr], yb_1923[tr], Xb19[te])
        pb_lodo_pool[te] = fit_predict_ols(X_tr_p, np.concatenate([yb_1619[tr], yb_1923[tr]]), np.column_stack([Xb19[te], np.ones(te.sum())]))

    # Also evaluate 99-city Spearman rho on Beauty 2019->2023
    hr = pd.read_json(os.path.join(REPO, "data/derived/analysis/rank_final4.json"), dtype={"c": str}).set_index("c")
    cities99 = set(hr.index)
    t_bt["city"] = t_bt["parent"].astype(str)
    w19 = t_bt["b_2019"].values + 0.5
    c_df = pd.DataFrame({
        "city": t_bt["city"], "dep": g_bt, "w": w19,
        "p_inc": pb_lodo_inc, "p_pool": pb_lodo_pool,
        "b19": t_bt["b_2019"], "b23": t_bt["b_2023"],
    })
    cg = c_df[c_df["city"].isin(cities99)].groupby("city").apply(
        lambda s: pd.Series({
            "dep": s["dep"].iloc[0],
            "p_inc": np.average(s["p_inc"], weights=s["w"]),
            "p_pool": np.average(s["p_pool"], weights=s["w"]),
            "y_act": np.log((s["b23"].sum() + 0.5) / (s["b19"].sum() + 0.5)) / 4.0,
        })
    )

    res_bt_oot = {
        "window_eval": "2022->2025 (strict out-of-time & LODO, trained <= 2022)",
        "all_2198_r2": paired_diff_r2(yb_2225, pb_oot_inc, pb_oot_pool, g_bt),
    }
    res_bt_lodo = {
        "window_eval": "2019->2023 (LODO, pooling 2016->19 + 2019->23 vs 2019->23 alone)",
        "all_2198_r2": paired_diff_r2(yb_1923, pb_lodo_inc, pb_lodo_pool, g_bt),
        "cities_99_rho": paired_diff_rho(cg["y_act"].values, cg["p_inc"].values, cg["p_pool"].values, cg["dep"].values),
    }

    print("  Driving OOT 2022->26 ΔR²:", res_drv_oot["all_2198_r2"]["delta_r2"], res_drv_oot["all_2198_r2"]["ci95"], "| 10+ Δρ:", res_drv_oot["markets_10plus_rho"]["delta_rho"], res_drv_oot["markets_10plus_rho"]["ci95"])
    print("  Beauty OOT 2022->25 ΔR²:", res_bt_oot["all_2198_r2"]["delta_r2"], res_bt_oot["all_2198_r2"]["ci95"])
    print("  Beauty LODO 2019->23 ΔR²:", res_bt_lodo["all_2198_r2"]["delta_r2"], res_bt_lodo["all_2198_r2"]["ci95"], "| 99-city Δρ:", res_bt_lodo["cities_99_rho"]["delta_rho"], res_bt_lodo["cities_99_rho"]["ci95"])
    return {
        "driving_oot_2022_2026": res_drv_oot,
        "beauty_oot_2022_2025": res_bt_oot,
        "beauty_lodo_2019_2023": res_bt_lodo,
    }


def main() -> None:
    store = FeatureStore()
    results = {
        "m5_1_iris_gravity": test_m5_1_iris_gravity(store),
        "m5_2_random_effects": test_m5_2_random_effects(store),
        "m5_3_count_models_small_towns": test_m5_3_count_models_small_towns(),
        "m5_4_pooled_growth_windows": test_m5_4_pooled_growth_windows(store),
    }
    out_path = os.path.join(REPO, "data/derived/model_tests_m5.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    print(f"\nSaved {out_path}")


if __name__ == "__main__":
    main()
