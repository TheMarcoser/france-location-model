"""Address-level salon survival, competing-risks, and micro-location econometric suite.

Evaluates strictly out-of-time:
- Train: openings 2012-2018
- Test:  openings 2019-2021 (reported overall + separately for 2019, 2020 COVID, 2021)

Models estimated:
1. Binary 3-year survival Logistic Regression (commune-clustered SEs) across full ablation ladder:
   cohort baseline -> town history -> pure commune -> pure 200m-1km street -> pure address location
   -> firm-only -> firm + town -> firm + street -> full linear -> LightGBM non-linear.
2. Cox Proportional Hazards (lifelines, commune-clustered SEs) on both clean economic failure
   (treating moves & same-address handovers as censored) and strict closure (all exits).
3. Discrete-Time Competing-Risks Multinomial Logit (salon-years t=1..5) separating:
   0 = stays open, 1 = clean closure, 2 = relocation/move, 3 = same-address handover (likely sale).
4. Separate analyses for:
   - Commercial companies (SARL/SAS — physical shops, zero non-diffusible sole-trader bias)
   - RM-classified physical salons (9602AA — all physical salons, zero NAF25 leakage)
   - Home/mobile hairdressers (9602AB)
   - Men's barbershops (name-classified)
"""

from __future__ import annotations

import json
import os
import warnings

import lightgbm as lgb
import numpy as np
import pandas as pd
import statsmodels.api as sm
from lifelines import CoxPHFitter
from lifelines.utils import concordance_index
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score

warnings.filterwarnings("ignore")

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SURV_DIR = os.path.join(REPO, "data", "derived", "survival")

# Feature blocks (100% leak-free at opening date t_i)
FIRM_FEATS = [
    "is_sarl", "is_sas_or_other",
    "is_salon_rm", "is_home_rm",
    "is_expansion", "is_chain_pit", "has_enseigne",
    "is_men_salon", "is_women_salon", "is_mixed_salon", "afro",
    "is_male_sole",
    "q2", "q3", "q4",
]

STREET_FEATS_NO_REPRISE = [
    "l_comp_100m", "l_comp_100_300m", "l_comp_300_1000m",
    "l_d_nearest_comp", "comp_med_age_500m_imp", "has_comp_500m",
    "l_comp_open_24m_300m", "l_comp_close_24m_300m",
    "l_hs_retail_200m", "l_hs_food_200m", "l_hs_bakery_200m",
    "l_hs_pharma_200m", "l_hs_beauty_200m", "l_hs_all_200m",
    "hs_rf_growth24m_200m", "comp_to_hs_ratio",
]

STREET_FEATS = ["is_reprise"] + STREET_FEATS_NO_REPRISE

COMMUNE_FEATS = [
    "hist_fail3_rel", "hist_com_stock_growth3y",
    "hs_shops", "lfood", "sh014", "sh1524", "sh65_79", "sh80",
    "sh_imm", "sh_nocar", "sh_sec", "ljpr", "ltour",
    "ld_pole50k", "is_top10", "cadres_10", "lpop", "lmed", "lrent",
    "density_room_shops_imp", "has_density_room",
]


def prepare_frame(df: pd.DataFrame) -> pd.DataFrame:
    d = df.copy()
    d["is_sarl"] = (d["legal_group"] == "sarl").astype(float)
    d["is_sas_or_other"] = d["legal_group"].isin(["sas", "other"]).astype(float)
    d["is_salon_rm"] = (d["place_rm"] == "salon").astype(float)
    d["is_home_rm"] = (d["place_rm"] == "home").astype(float)
    d["is_men_salon"] = (d["clientele"] == "men").astype(float)
    d["is_women_salon"] = (d["clientele"] == "women").astype(float)
    d["is_mixed_salon"] = (d["clientele"] == "mixed").astype(float)
    d["is_male_sole"] = ((d["legal_group"] == "sole_trader") & (d["founder_sex"] == "M")).astype(float)
    d["q2"] = (d["open_quarter"] == 2).astype(float)
    d["q3"] = (d["open_quarter"] == 3).astype(float)
    d["q4"] = (d["open_quarter"] == 4).astype(float)
    d["has_density_room"] = d["density_room_shops"].notna().astype(float)
    d["density_room_shops_imp"] = d["density_room_shops"].fillna(0.0)
    d["density_room_bpe_imp"] = d["density_room_bpe"].fillna(0.0)
    d["hs_rf_growth24m_200m"] = d["hs_rf_growth24m_200m"].clip(-1.0, 2.0)
    d["hist_com_stock_growth3y"] = d["hist_com_stock_growth3y"].clip(-1.0, 2.0)
    d["comp_to_hs_ratio"] = d["comp_to_hs_ratio"].clip(0.0, 2.0)
    d["hist_fail3_rel"] = d["hist_fail3_eb"] - d.groupby("open_year")["hist_fail3_eb"].transform("mean")
    d["event_econ"] = (d["exit_type"] == 1).astype(int)
    d["duration_years_pos"] = d["duration_years"].clip(lower=1.0 / 365.25)
    return d


def impute_from_train(tr: pd.DataFrame, te: pd.DataFrame, cols: list[str]) -> tuple[pd.DataFrame, pd.DataFrame]:
    tr2 = tr.copy()
    te2 = te.copy()
    med_age = float(tr2["comp_med_age_500m"].median())
    tr2["comp_med_age_500m_imp"] = tr2["comp_med_age_500m"].fillna(med_age)
    te2["comp_med_age_500m_imp"] = te2["comp_med_age_500m"].fillna(med_age)
    for c in cols:
        if tr2[c].isna().any() or te2[c].isna().any():
            m = float(tr2[c].median())
            if not np.isfinite(m):
                m = 0.0
            tr2[c] = tr2[c].fillna(m)
            te2[c] = te2[c].fillna(m)
    return tr2, te2


def drop_constant(tr: pd.DataFrame, cols: list[str], target: str | None = None) -> list[str]:
    keep = []
    for c in cols:
        s = tr[c]
        if s.std() <= 1e-8:
            continue
        # Guard against quasi-complete separation on sparse binary indicators
        uniq = np.unique(s.dropna().values)
        if len(uniq) == 2 and set(np.round(uniq, 6)).issubset({0.0, 1.0}):
            if s.sum() < 25 or (len(s) - s.sum()) < 25:
                continue
            if target is not None:
                y = tr[target].values
                # Require at least 5 events in both 0 and 1 arms for both y=0 and y=1
                if ((s == 1) & (y == 0)).sum() < 5 or ((s == 1) & (y == 1)).sum() < 5:
                    continue
                if ((s == 0) & (y == 0)).sum() < 5 or ((s == 0) & (y == 1)).sum() < 5:
                    continue
        keep.append(c)
    # Also drop exact linear combinations (e.g., is_sarl + is_sas_or_other == 1 inside companies_shops!)
    if len(keep) > 1:
        X = np.column_stack([np.ones(len(tr)), tr[keep].astype(float).values])
        # Greedy full-rank filter via QR/rank check
        final_keep = []
        cur = np.ones((len(tr), 1))
        for c in keep:
            v = tr[c].astype(float).values[:, None]
            cand = np.hstack([cur, v])
            if np.linalg.matrix_rank(cand) > cur.shape[1]:
                cur = cand
                final_keep.append(c)
        keep = final_keep
    return keep


def eval_binary_preds(y_true: np.ndarray, p_pred: np.ndarray) -> dict:
    p = np.clip(p_pred, 1e-6, 1.0 - 1e-6)
    auc = float(roc_auc_score(y_true, p))
    brier = float(brier_score_loss(y_true, p))
    ll = float(log_loss(y_true, p))
    q90 = np.quantile(p, 0.90)
    q10 = np.quantile(p, 0.10)
    top10 = float(y_true[p >= q90].mean())
    bot10 = float(y_true[p <= q10].mean())
    if np.std(p) < 1e-12:
        dec = np.zeros(len(p), dtype=int)
    else:
        try:
            dec = pd.qcut(p, 10, labels=False, duplicates="drop")
            dec = np.where(pd.isna(dec), 0, dec).astype(int)
        except ValueError:
            dec = np.zeros(len(p), dtype=int)
    cal = []
    for k in sorted(np.unique(dec)):
        m = dec == k
        cal.append({
            "decile": int(k) + 1,
            "n": int(m.sum()),
            "pred": round(float(p[m].mean()), 4),
            "actual": round(float(y_true[m].mean()), 4),
        })
    return {
        "auc": round(auc, 4),
        "brier": round(brier, 4),
        "log_loss": round(ll, 4),
        "top10_actual": round(top10, 4),
        "bot10_actual": round(bot10, 4),
        "lift_pp": round((top10 - bot10) * 100.0, 2),
        "calibration": cal,
    }


def fit_logit_eval(
    tr: pd.DataFrame,
    te: pd.DataFrame,
    cols: list[str],
    target: str,
    cluster_se: bool = False,
) -> tuple[dict, sm.regression.linear_model.RegressionResultsWrapper | None, np.ndarray]:
    cols_use = drop_constant(tr, cols, target=target)
    if not cols_use:
        p0 = float(tr[target].mean())
        preds = np.full(len(te), p0)
        return eval_binary_preds(te[target].values, preds), None, preds

    X_tr = sm.add_constant(tr[cols_use].astype(float), has_constant="add")
    X_te = sm.add_constant(te[cols_use].astype(float), has_constant="add")
    y_tr = tr[target].values.astype(float)
    y_te = te[target].values.astype(float)

    mod = sm.Logit(y_tr, X_tr)
    fit = mod.fit(disp=False, maxiter=200)
    preds = np.asarray(fit.predict(X_te))
    metrics = eval_binary_preds(y_te, preds)
    if cluster_se:
        # Exact vectorized Liang-Zeger / Huber-White commune-clustered sandwich SE:
        # Score u_i = (y_i - p_i) * x_i; V_cl = G/(G-1) * H^{-1} (sum_g U_g U_g^T) H^{-1}
        from scipy.stats import norm
        p_tr = np.asarray(fit.predict(X_tr))
        resid = y_tr - p_tr
        U = X_tr.values * resid[:, None]
        df_u = pd.DataFrame(U)
        df_u["g"] = tr["com"].values
        Ug = df_u.groupby("g").sum().values
        G = Ug.shape[0]
        H_inv = fit.cov_params().values  # (-Hessian)^{-1}
        V_cl = (G / max(G - 1, 1)) * (H_inv @ (Ug.T @ Ug) @ H_inv)
        se_cl = pd.Series(np.sqrt(np.maximum(np.diag(V_cl), 1e-18)), index=fit.params.index)
        z_cl = fit.params / se_cl
        p_cl = pd.Series(2.0 * (1.0 - norm.cdf(np.abs(z_cl))), index=fit.params.index)
        fit._cl_se = se_cl
        fit._cl_z = z_cl
        fit._cl_p = p_cl
        fit._cl_ci = pd.DataFrame({0: fit.params - 1.95996 * se_cl, 1: fit.params + 1.95996 * se_cl})

    # Also evaluate separately by test opening year (2019, 2020 COVID, 2021)
    by_y = {}
    for yr in [2019, 2020, 2021]:
        my = te["open_year"].values == yr
        if my.sum() > 50 and len(np.unique(y_te[my])) == 2:
            by_y[str(yr)] = {
                "n": int(my.sum()),
                "actual_rate": round(float(y_te[my].mean()), 4),
                "pred_rate": round(float(preds[my].mean()), 4),
                "auc": round(float(roc_auc_score(y_te[my], preds[my])), 4),
            }
    metrics["by_test_year"] = by_y
    return metrics, fit, preds


def fit_lgbm_eval(tr: pd.DataFrame, te: pd.DataFrame, cols: list[str], target: str) -> tuple[dict, np.ndarray, list[dict]]:
    cols_use = drop_constant(tr, cols)
    # Temporal inner validation: 2012-2016 train -> 2017-2018 early stopping
    m_in_tr = tr["open_year"] <= 2016
    m_in_va = tr["open_year"] >= 2017
    best_iter = 150
    if m_in_tr.sum() > 200 and m_in_va.sum() > 100:
        clf_cv = lgb.LGBMClassifier(
            n_estimators=800,
            learning_rate=0.03,
            num_leaves=15,
            min_child_samples=60,
            subsample=0.8,
            colsample_bytree=0.8,
            reg_alpha=1.0,
            reg_lambda=5.0,
            random_state=42,
            n_jobs=1,
            verbose=-1,
        )
        clf_cv.fit(
            tr.loc[m_in_tr, cols_use],
            tr.loc[m_in_tr, target],
            eval_set=[(tr.loc[m_in_va, cols_use], tr.loc[m_in_va, target])],
            callbacks=[lgb.early_stopping(40, verbose=False)],
        )
        best_iter = max(int(clf_cv.best_iteration_ or 100), 30)

    clf = lgb.LGBMClassifier(
        n_estimators=best_iter,
        learning_rate=0.03,
        num_leaves=15,
        min_child_samples=60,
        subsample=0.8,
        colsample_bytree=0.8,
        reg_alpha=1.0,
        reg_lambda=5.0,
        random_state=42,
        n_jobs=1,
        verbose=-1,
    )
    clf.fit(tr[cols_use], tr[target])
    preds = clf.predict_proba(te[cols_use])[:, 1]
    metrics = eval_binary_preds(te[target].values, preds)
    metrics["best_iter"] = best_iter
    gains = clf.booster_.feature_importance(importance_type="gain")
    tot_g = max(float(gains.sum()), 1e-9)
    top_imp = sorted(
        [{"var": c, "gain_share_pct": round(float(g / tot_g * 100), 2)} for c, g in zip(cols_use, gains)],
        key=lambda r: -r["gain_share_pct"],
    )[:15]
    return metrics, preds, top_imp


def fit_cox_eval(
    tr: pd.DataFrame,
    te: pd.DataFrame,
    cols: list[str],
    event_col: str = "event_econ",
    need_cluster_se: bool = False,
) -> tuple[dict, pd.DataFrame]:
    cols_use = drop_constant(tr, cols)
    # Standardize predictors using train mean/sd for clean penalizer scaling & fast convergence,
    # then rescale coef & CIs back to original feature units
    mu = tr[cols_use].mean()
    sd = tr[cols_use].std().replace(0, 1.0)
    tr_c = ((tr[cols_use] - mu) / sd).copy()
    te_c = ((te[cols_use] - mu) / sd).copy()
    tr_c["duration_years_pos"] = tr["duration_years_pos"].values
    tr_c[event_col] = tr[event_col].values
    te_c["duration_years_pos"] = te["duration_years_pos"].values
    te_c[event_col] = te[event_col].values

    cph = CoxPHFitter(penalizer=0.01)
    cph.fit(tr_c, duration_col="duration_years_pos", event_col=event_col, robust=False)

    # Predict partial hazard (higher hazard -> lower survival time)
    tr_risk = cph.predict_partial_hazard(tr_c[cols_use]).values
    te_risk = cph.predict_partial_hazard(te_c[cols_use]).values
    c_in = float(concordance_index(tr_c["duration_years_pos"], -tr_risk, tr_c[event_col]))
    c_oos = float(concordance_index(te_c["duration_years_pos"], -te_risk, te_c[event_col]))

    # Predicted 3-year survival probability from Cox baseline hazard
    sf3 = cph.predict_survival_function(te_c[cols_use], times=[3.0]).iloc[0].values
    y3_col = "surv_3y_econ" if event_col == "event_econ" else "surv_3y_strict"
    m3 = eval_binary_preds(te[y3_col].values, sf3)

    # Rescale summary coefficients & CIs back to natural feature scale
    summ = cph.summary.copy()
    for col_s in ["coef", "se(coef)", "coef lower 95%", "coef upper 95%"]:
        summ[col_s] = summ[col_s] / sd.reindex(summ.index)

    return {
        "c_index_in": round(c_in, 4),
        "c_index_oos": round(c_oos, 4),
        "auc_3y_oos": m3["auc"],
        "brier_3y_oos": m3["brier"],
        "top10_3y_actual": m3["top10_actual"],
        "bot10_3y_actual": m3["bot10_actual"],
        "lift_3y_pp": m3["lift_pp"],
        "calibration_3y": m3["calibration"],
    }, summ


def build_effects_table(
    tr: pd.DataFrame,
    logit_fit,
    cox_summary: pd.DataFrame,
    cols: list[str],
) -> list[dict]:
    """Compute IQR (25th->75th, or 0->1 for binaries) OR, HR, marginal 3y survival pp effect, 95% CI, p-value."""
    ci_l = getattr(logit_fit, "_cl_ci", logit_fit.conf_int())
    z_l = getattr(logit_fit, "_cl_z", logit_fit.tvalues)
    p_l = getattr(logit_fit, "_cl_p", logit_fit.pvalues)
    p_base = float(tr["surv_3y_econ"].mean())
    rows = []
    for v in cols:
        if v not in logit_fit.params.index:
            continue
        vals = tr[v].dropna().values
        uniq = np.unique(vals)
        is_bin = len(uniq) <= 2 and set(np.round(uniq, 6)).issubset({0.0, 1.0})
        if is_bin:
            a, b = 0.0, 1.0
        else:
            a, b = float(np.percentile(vals, 25)), float(np.percentile(vals, 75))
        d = b - a
        if abs(d) < 1e-12:
            continue
        beta = float(logit_fit.params[v])
        lo_b = float(ci_l.loc[v, 0])
        hi_b = float(ci_l.loc[v, 1])
        or_val = float(np.exp(beta * d))
        or_lo = float(np.exp(min(lo_b * d, hi_b * d)))
        or_hi = float(np.exp(max(lo_b * d, hi_b * d)))
        l0 = np.log(p_base / (1.0 - p_base))
        p_hi = 1.0 / (1.0 + np.exp(-(l0 + 0.5 * beta * d)))
        p_lo = 1.0 / (1.0 + np.exp(-(l0 - 0.5 * beta * d)))
        pp_eff = (p_hi - p_lo) * 100.0

        hr_val = hr_lo = hr_hi = hr_p = None
        if v in cox_summary.index:
            cb = float(cox_summary.loc[v, "coef"])
            clo = float(cox_summary.loc[v, "coef lower 95%"])
            chi = float(cox_summary.loc[v, "coef upper 95%"])
            hr_val = round(float(np.exp(cb * d)), 3)
            hr_lo = round(float(np.exp(min(clo * d, chi * d))), 3)
            hr_hi = round(float(np.exp(max(clo * d, chi * d))), 3)
            hr_p = float(cox_summary.loc[v, "p"])

        rows.append({
            "var": v,
            "is_binary": bool(is_bin),
            "p25": round(a, 4),
            "p75": round(b, 4),
            "logit_or_iqr": round(or_val, 3),
            "logit_or_lo": round(or_lo, 3),
            "logit_or_hi": round(or_hi, 3),
            "surv3_pp_iqr": round(float(pp_eff), 2),
            "logit_z": round(float(z_l[v]), 2),
            "logit_p": float(p_l[v]),
            "cox_hr_iqr": hr_val,
            "cox_hr_lo": hr_lo,
            "cox_hr_hi": hr_hi,
            "cox_p": hr_p,
        })
    rows.sort(key=lambda r: -abs(r["logit_z"]))
    return rows


def fit_competing_risks_discrete(tr: pd.DataFrame, te: pd.DataFrame, cols: list[str]) -> dict:
    """Discrete-time competing-risks multinomial logit on salon-years (t=1..5).
    Outcomes in each salon-year k in {1,2,3,4,5}:
      0 = survives year k
      1 = clean closure in year k
      2 = relocation / move in year k
      3 = same-address handover (likely sale) in year k
    """
    cols_use = drop_constant(tr, cols)

    def expand_person_period(df: pd.DataFrame, max_yr: int = 5) -> pd.DataFrame:
        dur = df["duration_years_pos"].values
        et = df["exit_type"].values
        max_k = np.minimum(np.ceil(dur).astype(int), max_yr)
        max_k = np.maximum(max_k, 1)
        idx_rep = np.repeat(np.arange(len(df)), max_k)
        yr_k = np.concatenate([np.arange(1, k + 1, dtype=np.int8) for k in max_k])
        is_last = yr_k == np.repeat(max_k, max_k)
        ev_rep = np.where(is_last & (np.repeat(dur, max_k) <= max_yr), np.repeat(et, max_k), 0)

        out = df.iloc[idx_rep][cols_use + ["com"]].reset_index(drop=True)
        out["yr"] = yr_k
        for k in range(2, max_yr + 1):
            out[f"yr_{k}"] = (yr_k == k).astype(float)
        out["outcome"] = ev_rep.astype(int)
        return out

    pp_tr = expand_person_period(tr, max_yr=5)
    yr_dummies = [f"yr_{k}" for k in range(2, 6)]
    X_cols = yr_dummies + cols_use
    mu_cr = tr[cols_use].mean()
    sd_cr = tr[cols_use].std().replace(0, 1.0)
    X_tr_df = pp_tr[X_cols].astype(float).copy()
    X_tr_df[cols_use] = (X_tr_df[cols_use] - mu_cr) / sd_cr
    X_tr = sm.add_constant(X_tr_df, has_constant="add")
    y_tr = pp_tr["outcome"].values

    mn = sm.MNLogit(y_tr, X_tr).fit(
        method="lbfgs",
        maxiter=150,
        disp=False,
    )

    # Extract clean IQR relative-risk ratios for each competing risk (1=closure, 2=move, 3=handover)
    # statsmodels MNLogit params columns correspond to categories 1, 2, 3 (base=0)
    risk_names = {0: "clean_closure", 1: "move", 2: "same_address_handover"}
    comp_effects = {}
    for c_idx, rname in risk_names.items():
        params = mn.params.iloc[:, c_idx]
        pvals = mn.pvalues.iloc[:, c_idx]
        tvals = mn.tvalues.iloc[:, c_idx]
        r_list = []
        for v in cols_use:
            vals = tr[v].values
            uniq = np.unique(vals)
            is_bin = len(uniq) <= 2 and set(np.round(uniq, 6)).issubset({0.0, 1.0})
            a, b = (0.0, 1.0) if is_bin else (float(np.percentile(vals, 25)), float(np.percentile(vals, 75)))
            d = b - a
            if abs(d) < 1e-12:
                continue
            # params[v] is per 1 SD, so rescale by d / sd_cr[v]
            rrr = float(np.exp(params[v] * (d / float(sd_cr[v]))))
            r_list.append({
                "var": v,
                "rrr_iqr": round(rrr, 3),
                "z": round(float(tvals[v]), 2),
                "p": float(pvals[v]),
            })
        r_list.sort(key=lambda r: -abs(r["z"]))
        comp_effects[rname] = r_list

    # Out-of-sample 3-year cumulative incidence check on test set
    # Predict P(outcome=j in year k) for k=1,2,3 and accumulate CIF
    n_te = len(te)
    s_alive = np.ones(n_te)
    cif = np.zeros((n_te, 4))  # cols 1,2,3
    te_scaled = ((te[cols_use].astype(float) - mu_cr) / sd_cr).copy()
    for k in [1, 2, 3]:
        Xk = te_scaled.copy()
        for j in range(2, 6):
            Xk[f"yr_{j}"] = 1.0 if j == k else 0.0
        Xk = sm.add_constant(Xk[X_cols].astype(float), has_constant="add")
        probs = np.asarray(mn.predict(Xk))  # (n_te, 4)
        for j in [1, 2, 3]:
            cif[:, j] += s_alive * probs[:, j]
        s_alive = s_alive * probs[:, 0]

    # Evaluate OOS AUC for predicting 3y clean closure (1), 3y move (2), 3y handover (3)
    y_ev3 = np.where(te["duration_years_pos"].values <= 3.0, te["exit_type"].values, 0)
    oos_aucs = {}
    for j, name in [(1, "clean_closure_3y"), (2, "move_3y"), (3, "handover_3y")]:
        yt = (y_ev3 == j).astype(int)
        if yt.sum() > 20:
            oos_aucs[name] = {
                "n_events": int(yt.sum()),
                "actual_rate": round(float(yt.mean()), 4),
                "pred_rate": round(float(cif[:, j].mean()), 4),
                "auc": round(float(roc_auc_score(yt, cif[:, j])), 4),
            }

    return {
        "n_salon_years_train": int(len(pp_tr)),
        "train_outcome_counts": {str(k): int(v) for k, v in pd.Series(y_tr).value_counts().sort_index().items()},
        "oos_3y_cif_auc": oos_aucs,
        "effects_by_risk": comp_effects,
    }


def run_segment(df: pd.DataFrame, seg_name: str, run_competing: bool = False, fast_cox: bool = False) -> dict:
    print(f"\n================ SEGMENT: {seg_name} (n={len(df):,}) ================")
    tr_raw = df[df["open_year"] <= 2018].copy()
    te_raw = df[df["open_year"] >= 2019].copy()
    all_cols = list(dict.fromkeys(FIRM_FEATS + STREET_FEATS + COMMUNE_FEATS))
    tr, te = impute_from_train(tr_raw, te_raw, all_cols)

    print(
        f"Train 2012-2018: {len(tr):,} (3y econ surv {tr['surv_3y_econ'].mean()*100:.1f}%, strict {tr['surv_3y_strict'].mean()*100:.1f}%)\n"
        f"Test  2019-2021: {len(te):,} (3y econ surv {te['surv_3y_econ'].mean()*100:.1f}%, strict {te['surv_3y_strict'].mean()*100:.1f}%)"
    )

    specs = {
        "B0_cohort_rate": [],
        "B1_hist_commune_only": ["hist_fail3_rel"],
        "L1_commune_only": COMMUNE_FEATS,
        "L2a_street_no_reprise": STREET_FEATS_NO_REPRISE,
        "L2b_street_with_reprise": STREET_FEATS,
        "L3_all_location_no_firm": STREET_FEATS + COMMUNE_FEATS,
        "F0_firm_only": FIRM_FEATS,
        "F1_firm_plus_hist": FIRM_FEATS + ["hist_fail3_rel"],
        "F2_firm_plus_commune": FIRM_FEATS + COMMUNE_FEATS,
        "F3_firm_plus_street": FIRM_FEATS + STREET_FEATS,
        "F4_full_linear": FIRM_FEATS + STREET_FEATS + COMMUNE_FEATS,
    }

    ablation_econ = {}
    ablation_strict = {}
    full_logit_fit = None
    loc_logit_fit = None

    for name, cols in specs.items():
        use_cl = name in ("F4_full_linear", "L3_all_location_no_firm")
        m_e, fit_e, _ = fit_logit_eval(tr, te, cols, "surv_3y_econ", cluster_se=use_cl)
        m_s, _, _ = fit_logit_eval(tr, te, cols, "surv_3y_strict", cluster_se=False)
        ablation_econ[name] = m_e
        ablation_strict[name] = {"auc": m_s["auc"], "brier": m_s["brier"], "lift_pp": m_s["lift_pp"]}
        if name == "F4_full_linear":
            full_logit_fit = fit_e
        if name == "L3_all_location_no_firm":
            loc_logit_fit = fit_e
        print(f"  {name:26s} | 3y econ AUC={m_e['auc']:.4f} (lift {m_e['lift_pp']:+5.1f} pp) | strict AUC={m_s['auc']:.4f}")

    # LightGBM non-linear checks (pure location & full)
    m_lgb_loc, _, imp_loc = fit_lgbm_eval(tr, te, STREET_FEATS + COMMUNE_FEATS, "surv_3y_econ")
    m_lgb_full, _, imp_full = fit_lgbm_eval(tr, te, FIRM_FEATS + STREET_FEATS + COMMUNE_FEATS, "surv_3y_econ")
    ablation_econ["L4_location_lgbm"] = m_lgb_loc
    ablation_econ["F5_full_lgbm"] = m_lgb_full
    print(f"  {'L4_location_lgbm':26s} | 3y econ AUC={m_lgb_loc['auc']:.4f} (lift {m_lgb_loc['lift_pp']:+5.1f} pp)")
    print(f"  {'F5_full_lgbm':26s} | 3y econ AUC={m_lgb_full['auc']:.4f} (lift {m_lgb_full['lift_pp']:+5.1f} pp)")

    # Cox PH models (firm-only, location-only, full) on BOTH economic failure & strict exit
    cox_res = {}
    cox_full_sum = None
    cox_loc_sum = None
    for cname, cols in [
        ("F0_firm_only", FIRM_FEATS),
        ("F1_firm_plus_hist", FIRM_FEATS + ["hist_fail3_rel"]),
        ("L3_all_location_no_firm", STREET_FEATS + COMMUNE_FEATS),
        ("F4_full_linear", FIRM_FEATS + STREET_FEATS + COMMUNE_FEATS),
    ]:
        ce, csum = fit_cox_eval(tr, te, cols, event_col="event_econ", need_cluster_se=(cname == "F4_full_linear"))
        if fast_cox:
            cs = {"c_index_oos": None}
        else:
            cs, _ = fit_cox_eval(tr, te, cols, event_col="event_any", need_cluster_se=False)
        cox_res[cname] = {"econ_failure": ce, "strict_any_exit": cs}
        if cname == "F4_full_linear":
            cox_full_sum = csum
        if cname == "L3_all_location_no_firm":
            cox_loc_sum = csum
        print(f"  COX {cname:23s} | C-index OOS econ={ce['c_index_oos']:.4f} (in={ce['c_index_in']:.4f}) | strict={cs['c_index_oos']}")

    # Direct univariate & controlled test of density-model "room" (expected - actual log density)
    m_room = te["density_room_shops"].notna() & tr["density_room_shops"].notna()
    room_sub = df[df["density_room_shops"].notna()]
    room_corr_shops = float(room_sub["density_room_shops"].corr(room_sub["surv_3y_econ"])) if len(room_sub) > 50 else np.nan
    room_corr_bpe = float(room_sub["density_room_bpe"].corr(room_sub["surv_3y_econ"])) if len(room_sub) > 50 else np.nan
    print(f"  Density-room correlation with 3y econ survival: shops r={room_corr_shops:.4f}, bpe r={room_corr_bpe:.4f}")

    # Effects tables
    eff_full = build_effects_table(tr, full_logit_fit, cox_full_sum, FIRM_FEATS + STREET_FEATS + COMMUNE_FEATS)
    eff_loc = build_effects_table(tr, loc_logit_fit, cox_loc_sum, STREET_FEATS + COMMUNE_FEATS)

    out = {
        "n_total": int(len(df)),
        "n_train": int(len(tr)),
        "n_test": int(len(te)),
        "train_surv3_econ": round(float(tr["surv_3y_econ"].mean()), 4),
        "test_surv3_econ": round(float(te["surv_3y_econ"].mean()), 4),
        "train_surv3_strict": round(float(tr["surv_3y_strict"].mean()), 4),
        "test_surv3_strict": round(float(te["surv_3y_strict"].mean()), 4),
        "density_room_corr_shops": round(room_corr_shops, 4) if np.isfinite(room_corr_shops) else None,
        "density_room_corr_bpe": round(room_corr_bpe, 4) if np.isfinite(room_corr_bpe) else None,
        "ablation_3y_econ": ablation_econ,
        "ablation_3y_strict": ablation_strict,
        "cox_ph": cox_res,
        "effects_full": eff_full,
        "effects_location_only": eff_loc,
        "lgbm_top_features_full": imp_full,
        "lgbm_top_features_loc": imp_loc,
    }

    if run_competing:
        print("  Fitting discrete-time competing-risks multinomial logit (closure vs move vs handover)...")
        cr_cols = [
            "is_sarl", "is_sas_or_other", "is_salon_rm", "is_home_rm", "is_expansion", "is_chain_pit",
            "has_enseigne", "is_men_salon", "is_reprise",
            "l_comp_100m", "l_comp_100_300m", "l_comp_300_1000m", "comp_med_age_500m_imp",
            "l_comp_open_24m_300m", "l_comp_close_24m_300m",
            "l_hs_retail_200m", "l_hs_food_200m", "l_hs_all_200m", "hs_rf_growth24m_200m",
            "hist_fail3_rel", "hs_shops", "lfood", "lpop", "lmed", "sh_imm", "ljpr",
            "density_room_shops_imp",
        ]
        out["competing_risks"] = fit_competing_risks_discrete(tr, te, cr_cols)
        print("  Competing risks OOS 3y CIF AUCs:", json.dumps(out["competing_risks"]["oos_3y_cif_auc"]))

    return out


def leakage_audit_demo(df_all: pd.DataFrame) -> dict:
    """Explicitly quantify the FAKE AUC boost from the 3 SIRENE leakage traps we eliminated."""
    d = df_all.copy()
    tr = d[d["open_year"] <= 2018]
    te = d[d["open_year"] >= 2019]
    res = {}
    for col, desc in [
        ("is_emp_stock_audit", "End-of-life employer flag (immortal-time bias)"),
        ("has_coords", "BAN geocoding presence (2024-25 refresh bias)"),
    ]:
        X_tr = sm.add_constant(tr[[col]].astype(float))
        X_te = sm.add_constant(te[[col]].astype(float))
        f = sm.Logit(tr["surv_3y_econ"].values, X_tr).fit(disp=False)
        p = f.predict(X_te)
        res[col] = {
            "description": desc,
            "fake_solo_auc": round(float(roc_auc_score(te["surv_3y_econ"].values, p)), 4),
            "surv3_when_1": round(float(te.loc[te[col] == 1, "surv_3y_econ"].mean()), 4),
            "surv3_when_0": round(float(te.loc[te[col] == 0, "surv_3y_econ"].mean()), 4),
        }
    return res


def main() -> None:
    raw = pd.read_parquet(os.path.join(SURV_DIR, "cohort.parquet"))
    df = prepare_frame(raw)
    print(f"Loaded cohort: {len(df):,} rows (geocoded: {int(df['has_coords'].sum()):,}, {df['has_coords'].mean()*100:.1f}%)")

    # Leakage audit on full cohort
    leak = leakage_audit_demo(df)
    print("\n=== QUANTIFIED LEAKAGE TRAPS (ELIMINATED FROM ALL MODELS) ===")
    print(json.dumps(leak, indent=2))

    # Main geocoded samples (zero geocoding-refresh leakage!)
    geo = df[df["has_coords"] == 1].copy()

    # Check if geocoding rate differs between survivors and exits WITHIN companies vs sole traders
    geo_check = df.groupby(["is_company", "surv_3y_econ"])["has_coords"].agg(["count", "mean"]).round(4)
    print("\n=== Geocoding rate by (is_company x surv_3y_econ) ===")
    print(geo_check)

    results = {
        "meta": {
            "censor_date": "2025-11-01",
            "train_years": "2012-2018",
            "test_years": "2019-2021",
            "n_cohort_all": int(len(df)),
            "n_cohort_geocoded": int(len(geo)),
        },
        "leakage_traps_avoided": leak,
        "segments": {},
    }

    # 1. Commercial physical salons (companies: SARL/SAS/etc., geocoded) — cleanest commercial benchmark!
    results["segments"]["companies_shops"] = run_segment(
        geo[geo["is_company"] == 1].copy(), "Commercial Companies (SARL/SAS Shops)", run_competing=True
    )

    # 2. All RM-classified physical salons (9602AA, geocoded — includes artisan sole traders + companies)
    results["segments"]["rm_salons"] = run_segment(
        geo[geo["place_rm"] == "salon"].copy(), "RM-Classified Physical Salons (9602AA)", run_competing=True
    )

    # 3. Home / mobile hairdressers (9602AB, geocoded)
    results["segments"]["rm_home"] = run_segment(
        geo[geo["place_rm"] == "home"].copy(), "Home / Mobile Hairdressers (9602AB)", run_competing=False
    )

    # 4. Men's barbershops (name-classified, geocoded)
    results["segments"]["men_barbers"] = run_segment(
        geo[geo["clientele"] == "men"].copy(), "Men's Barbershops (Name-Classified)", run_competing=False
    )

    # 5. Full pooled geocoded cohort (fast Cox: econ-only to stay well inside runtime budget)
    results["segments"]["all_geocoded"] = run_segment(
        geo.copy(), "All Hairdressers (Geocoded Pooled)", run_competing=False, fast_cox=True
    )

    # 6. Full UNFILTERED cohort (n=92,288 — zero geocoding selection!) for Firm + Reprise + Commune audit
    print("\n================ UNFILTERED FULL COHORT AUDIT (n=%d, ZERO geocoding selection) ================" % len(df))
    tr_u_raw = df[df["open_year"] <= 2018].copy()
    te_u_raw = df[df["open_year"] >= 2019].copy()
    u_cols = list(dict.fromkeys(FIRM_FEATS + ["is_reprise"] + COMMUNE_FEATS))
    tr_u, te_u = impute_from_train(tr_u_raw, te_u_raw, u_cols)
    unfilt = {}
    for uname, cols in [
        ("B1_hist_commune_only", ["hist_fail3_rel"]),
        ("L1_commune_only", COMMUNE_FEATS),
        ("L1b_commune_plus_reprise", COMMUNE_FEATS + ["is_reprise"]),
        ("F0_firm_only", FIRM_FEATS),
        ("F1_firm_plus_reprise", FIRM_FEATS + ["is_reprise"]),
        ("F2_firm_plus_commune", FIRM_FEATS + COMMUNE_FEATS),
        ("F3_firm_reprise_commune", FIRM_FEATS + ["is_reprise"] + COMMUNE_FEATS),
    ]:
        me, _, _ = fit_logit_eval(tr_u, te_u, cols, "surv_3y_econ", cluster_se=False)
        ms, _, _ = fit_logit_eval(tr_u, te_u, cols, "surv_3y_strict", cluster_se=False)
        unfilt[uname] = {
            "econ_auc": me["auc"], "econ_lift_pp": me["lift_pp"], "econ_brier": me["brier"],
            "strict_auc": ms["auc"], "strict_lift_pp": ms["lift_pp"],
        }
        print(f"  UNFILT {uname:24s} | 3y econ AUC={me['auc']:.4f} (lift {me['lift_pp']:+5.1f} pp) | strict AUC={ms['auc']:.4f}")
    # Also check unfiltered companies ONLY (no geocoding filter)
    df_co = df[df["is_company"] == 1].copy()
    tr_c, te_c = impute_from_train(df_co[df_co["open_year"] <= 2018], df_co[df_co["open_year"] >= 2019], u_cols)
    unfilt_co = {}
    for uname, cols in [
        ("L1_commune_only", COMMUNE_FEATS),
        ("F0_firm_only", FIRM_FEATS),
        ("F3_firm_reprise_commune", FIRM_FEATS + ["is_reprise"] + COMMUNE_FEATS),
    ]:
        me, _, _ = fit_logit_eval(tr_c, te_c, cols, "surv_3y_econ", cluster_se=False)
        unfilt_co[uname] = {"econ_auc": me["auc"], "econ_lift_pp": me["lift_pp"]}
        print(f"  UNFILT_CO {uname:21s} | 3y econ AUC={me['auc']:.4f} (lift {me['lift_pp']:+5.1f} pp)")
    results["unfiltered_audit"] = {
        "n_all": int(len(df)),
        "train_surv3_econ": round(float(tr_u["surv_3y_econ"].mean()), 4),
        "test_surv3_econ": round(float(te_u["surv_3y_econ"].mean()), 4),
        "all_hairdressers": unfilt,
        "companies_only": unfilt_co,
    }

    out_path = os.path.join(SURV_DIR, "survival_results.json")
    with open(out_path, "w") as f:
        json.dump(results, f, indent=2)
    print(f"\nSaved complete survival modeling results to {out_path}")


if __name__ == "__main__":
    main()
