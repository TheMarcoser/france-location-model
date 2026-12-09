"""Fair held-out LODO comparison of legacy pipeline/br.py vs structural pipeline/br_v2.py (Mission 4.2).

Compares all four entry-threshold specifications on the EXACT same 877 isolated markets
using leave-one-département-out (LODO) out-of-sample log-likelihood, McFadden pseudo-R²,
expected-count RMSE, and calibrated accuracy:
  1. `legacy_br_with_lret`:     unweighted 5 km log(S) + endogenous `lret` (as in pipeline/br.py)
  2. `exog_logS_fixed5km`:      unweighted 5 km log(S), NO endogenous `lret`
  3. `exog_logS_est_lambda`:    catchment-weighted log(S(lam)), NO `lret` (lam estimated on train folds only)
  4. `br_v2_exact_nonlinear`:   Bresnahan-Reiss (1991) nonlinear profit MLE S(lam)*V_N - F_N, NO `lret`

Saves `data/derived/model/br_comparison.json` with a département-clustered bootstrap CI on the
held-out log-likelihood difference (Round 2 Rule 8).

Usage:
  python3 tools/compare_br.py
"""

from __future__ import annotations

import json
import os
import sys
import warnings

import numpy as np
import pandas as pd
from scipy import optimize, special
from sklearn.model_selection import LeaveOneGroupOut
from statsmodels.miscmodels.ordinal_model import OrderedModel

warnings.filterwarnings("ignore")

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "pipeline"))
import br_v2  # noqa: E402

OUT_JSON = os.path.join(REPO, "data/derived/model/br_comparison.json")


def eval_ordered_probit_preds(probs: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Return per-observation log-likelihood and expected count E[N]."""
    p_obs = np.clip(probs[np.arange(len(y)), y], 1e-15, 1.0)
    ll_i = np.log(p_obs)
    exp_n = probs @ np.arange(probs.shape[1], dtype=float)
    return ll_i, exp_n


def br_probs_from_Pi(Pi: np.ndarray) -> np.ndarray:
    """Convert latent profit thresholds Pi (n x K) into ordered probit probabilities (n x (K+1))."""
    n, K = Pi.shape
    cdf = special.ndtr(Pi)  # P(N >= k+1) = Phi(Pi[:, k])
    probs = np.empty((n, K + 1), dtype=float)
    probs[:, 0] = 1.0 - cdf[:, 0]
    for k in range(1, K):
        probs[:, k] = cdf[:, k - 1] - cdf[:, k]
    probs[:, K] = cdf[:, K - 1]
    return np.clip(probs, 1e-15, 1.0)


def fit_logS_est_lambda(pop_c, pop_05, pop_510, X_dem, y, K=6):
    """Fit reduced-form ordered probit with catchment weights S(lam) = pop + lam1*pop_05 + lam2*pop_510 via direct MLE."""
    pX = X_dem.shape[1]
    # Standardize X_dem internally for stable optimization
    mu_x = X_dem.mean(0)
    sd_x = np.where(X_dem.std(0) > 0, X_dem.std(0), 1.0)
    Xs = (X_dem - mu_x) / sd_x

    def nll(theta):
        l1, l2 = theta[0], theta[1]
        bS = theta[2]
        bX = theta[3 : 3 + pX]
        c0 = theta[3 + pX]
        dcs = theta[4 + pX : 4 + pX + (K - 1)]
        cuts = c0 + np.concatenate([[0.0], np.cumsum(dcs)])
        S = np.maximum(pop_c + l1 * pop_05 + l2 * pop_510, 1.0)
        lin = bS * np.log(S) + Xs @ bX
        Pi = lin[:, None] - cuts[None, :]
        lp, _ = br_v2.ordered_probit_logp_and_grad(Pi, y, K)
        return float(-np.sum(lp))

    bounds = (
        [(0.0, 2.0), (0.0, 1.0), (-20.0, 20.0)]
        + [(-20.0, 20.0)] * pX
        + [(-50.0, 50.0)]
        + [(1e-4, 20.0)] * (K - 1)
    )
    x0 = np.zeros(4 + pX + (K - 1))
    x0[0], x0[1], x0[2] = 0.2, 0.02, 1.5
    x0[3 + pX] = 9.0
    x0[4 + pX :] = 0.7
    res = optimize.minimize(nll, x0, method="L-BFGS-B", bounds=bounds, options={"maxiter": 600, "ftol": 1e-10})
    th = res.x
    l1, l2 = float(th[0]), float(th[1])
    bS = float(th[2])
    bX = th[3 : 3 + pX]
    c0 = float(th[3 + pX])
    cuts = c0 + np.concatenate([[0.0], np.cumsum(th[4 + pX :])])

    def predict(pc, p05, p510, X_new):
        S_new = np.maximum(pc + l1 * p05 + l2 * p510, 1.0)
        lin = bS * np.log(S_new) + ((X_new - mu_x) / sd_x) @ bX
        return br_probs_from_Pi(lin[:, None] - cuts[None, :])

    return l1, l2, predict


def main() -> None:
    c = pd.read_pickle(os.path.join(REPO, "data/derived/model/model_data.pkl"))
    iso = c[(c["d_pole10k"] >= 20) & (c["is_top10"] == 1) & (c["pop"] >= 300) & (c["pop"] <= 20000)].copy().reset_index(drop=True)
    iso["pop_05"] = iso["popr_0_2"] + iso["popr_2_5"]
    iso["pop_510"] = iso["popr_5_10"]
    iso["S_raw5"] = iso["pop"] + iso["pop_05"]
    iso["N"] = iso["shops"].clip(upper=6).astype(int)
    iso["sh65_79"] = iso["sh65"] - iso["sh80"]
    iso["lmed"] = np.log(iso["med"])

    y = iso["N"].values
    G = iso["dep_code"].astype(str).values
    n = len(iso)
    K = 6

    # Null model LODO log-likelihood (empirical class shares on train folds)
    logo = LeaveOneGroupOut()
    ll_null = np.zeros(n)
    for tr, te in logo.split(iso, y, G):
        counts = np.bincount(y[tr], minlength=K + 1) + 0.5
        p0 = counts / counts.sum()
        ll_null[te] = np.log(p0[y[te]])

    # Features
    exog_cols = ["sh65", "sh014", "lmed", "sh_sec"]
    X_exog = iso[exog_cols].astype(float).values
    X_legacy = iso[exog_cols + ["lret"]].astype(float).values
    lS_raw = np.log(iso["S_raw5"].values)
    pop_c = iso["pop"].values.astype(float)
    pop_05 = iso["pop_05"].values.astype(float)
    pop_510 = iso["pop_510"].values.astype(float)

    # Full-sample parameter comparison (for transparent interpretation of thresholds)
    l1_full, l2_full, _ = fit_logS_est_lambda(pop_c, pop_05, pop_510, X_exog, y, K)

    # Load br_v2 exact nonlinear full-sample result for reference
    br_v2_res = json.load(open(os.path.join(REPO, "data/derived/model/br_v2_results.json")))
    br_v2_prim = br_v2_res["shops_isolated_structural"]["br_1991_mle"]

    # Exact LODO cross-validation across all 81 départements on the exact same 877 markets
    ll = {k: np.zeros(n) for k in ("legacy_br_with_lret", "exog_logS_fixed5km", "exog_logS_est_lambda", "br_v2_exact_nonlinear")}
    en = {k: np.zeros(n) for k in ll}

    X_v2_cols = ["sh65_79", "sh80", "sh014", "lmed", "sh_sec"]
    X_v2_raw = iso[X_v2_cols].astype(float).values
    W_v2_raw = iso[["lrent"]].astype(float).fillna(iso["lrent"].median()).values

    has_br_fit = hasattr(br_v2, "fit_br_mle")
    n_deps = len(np.unique(G))
    print(f"Running exact LODO across {n_deps} départements (n={n} isolated markets, has_br_fit={has_br_fit})...", flush=True)

    for fi, (tr, te) in enumerate(logo.split(iso, y, G)):
        # 1. Legacy br.py (unweighted 5km + endogenous lret)
        m1 = OrderedModel(y[tr], np.column_stack([lS_raw[tr], X_legacy[tr]]), distr="probit").fit(method="bfgs", disp=False, maxiter=1000)
        p1 = np.asarray(m1.model.predict(m1.params, exog=np.column_stack([lS_raw[te], X_legacy[te]])))
        ll["legacy_br_with_lret"][te], en["legacy_br_with_lret"][te] = eval_ordered_probit_preds(p1, y[te])

        # 2. Exogenous unweighted 5km (no lret)
        m2 = OrderedModel(y[tr], np.column_stack([lS_raw[tr], X_exog[tr]]), distr="probit").fit(method="bfgs", disp=False, maxiter=1000)
        p2 = np.asarray(m2.model.predict(m2.params, exog=np.column_stack([lS_raw[te], X_exog[te]])))
        ll["exog_logS_fixed5km"][te], en["exog_logS_fixed5km"][te] = eval_ordered_probit_preds(p2, y[te])

        # 3. Exogenous catchment-weighted log(S(lam)) (lam estimated strictly on train fold!)
        _, _, pred3 = fit_logS_est_lambda(pop_c[tr], pop_05[tr], pop_510[tr], X_exog[tr], y[tr], K)
        p3 = pred3(pop_c[te], pop_05[te], pop_510[te], X_exog[te])
        ll["exog_logS_est_lambda"][te], en["exog_logS_est_lambda"][te] = eval_ordered_probit_preds(p3, y[te])

        # 4. Exact nonlinear BR profit MLE (fit strictly on train fold!)
        if has_br_fit:
            mu_x = X_v2_raw[tr].mean(0)
            sd_x = np.where(X_v2_raw[tr].std(0) > 0, X_v2_raw[tr].std(0), 1.0)
            mu_w = W_v2_raw[tr].mean(0)
            sd_w = np.where(W_v2_raw[tr].std(0) > 0, W_v2_raw[tr].std(0), 1.0)
            fit4 = br_v2.fit_br_mle(
                pop_c[tr] / 1000.0, pop_05[tr] / 1000.0, pop_510[tr] / 1000.0,
                (X_v2_raw[tr] - mu_x) / sd_x, (W_v2_raw[tr] - mu_w) / sd_w,
                y[tr], K=K, n_starts=2, seed=42, fast_boot=True,
            )
            th = fit4["theta"]
            lam1_4, lam2_4, _, _, _, _, beta_4, gW_4, V_base, F_base = br_v2._unpack_br(
                th, K, X_v2_raw.shape[1], W_v2_raw.shape[1]
            )
            S4_te = (pop_c[te] + lam1_4 * pop_05[te] + lam2_4 * pop_510[te]) / 1000.0
            X4_te = (X_v2_raw[te] - mu_x) / sd_x
            W4_te = (W_v2_raw[te] - mu_w) / sd_w
            Pi_te = S4_te[:, None] * (V_base[None, :] + (X4_te @ beta_4)[:, None]) - (F_base[None, :] + (W4_te @ gW_4)[:, None])
            p4 = br_probs_from_Pi(Pi_te)
            ll["br_v2_exact_nonlinear"][te], en["br_v2_exact_nonlinear"][te] = eval_ordered_probit_preds(p4, y[te])

        if (fi + 1) % 20 == 0 or (fi + 1) == n_deps:
            print(f"  completed {fi + 1}/{n_deps} départements", flush=True)

    summary = {}
    for name in ll:
        if name == "br_v2_exact_nonlinear" and not has_br_fit:
            continue
        tot_ll = float(ll[name].sum())
        tot_null = float(ll_null.sum())
        pseudo_r2 = float(1.0 - tot_ll / tot_null)
        rmse = float(np.sqrt(np.mean((y - en[name]) ** 2)))
        mae = float(np.mean(np.abs(y - en[name])))
        summary[name] = {
            "lodo_loglik": round(tot_ll, 2),
            "lodo_mcfadden_r2": round(pseudo_r2, 4),
            "lodo_count_rmse": round(rmse, 4),
            "lodo_count_mae": round(mae, 4),
        }

    # Département-clustered bootstrap 95% CI on pairwise LODO log-likelihood differences (Rule 8!)
    rng = np.random.default_rng(42)
    deps = np.unique(G)
    dep_idx = {d: np.where(G == d)[0] for d in deps}
    pairs = [
        ("exog_logS_est_lambda", "exog_logS_fixed5km"),
        ("br_v2_exact_nonlinear", "exog_logS_fixed5km"),
        ("br_v2_exact_nonlinear", "exog_logS_est_lambda"),
        ("br_v2_exact_nonlinear", "legacy_br_with_lret"),
        ("exog_logS_est_lambda", "legacy_br_with_lret"),
    ]
    pair_tests = {}
    for a, b in pairs:
        if a not in summary or b not in summary:
            continue
        diff_obs = float((ll[a] - ll[b]).sum())
        boots = []
        for _ in range(1000):
            idx = np.concatenate([dep_idx[d] for d in rng.choice(deps, size=len(deps), replace=True)])
            boots.append(float((ll[a][idx] - ll[b][idx]).sum()))
        lo, hi = float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))
        pair_tests[f"{a}_minus_{b}"] = {
            "delta_lodo_ll": round(diff_obs, 2),
            "dep_boot95_ci": [round(lo, 2), round(hi, 2)],
            "excludes_zero": bool((lo > 0) or (hi < 0)),
        }

    out = {
        "n_isolated_markets": int(n),
        "n_departements": int(len(deps)),
        "null_lodo_loglik": round(float(ll_null.sum()), 2),
        "full_sample_catchment_weights_rf": {"lam_0_5km": round(l1_full, 4), "lam_5_10km": round(l2_full, 4)},
        "br_v2_primary_thresholds": {
            "S_N": br_v2_prim["S_N"],
            "s_N": br_v2_prim["s_N"],
            "lam1": br_v2_prim["lam1"],
            "lam2": br_v2_prim["lam2"],
        },
        "models_lodo": summary,
        "pairwise_dep_bootstrap_ll_diff": pair_tests,
    }
    with open(OUT_JSON, "w") as f:
        json.dump(out, f, indent=2)

    print("\n=== HELD-OUT LODO COMPARISON: br.py vs br_v2.py (877 isolated markets) ===")
    for k, v in summary.items():
        print(f"  {k:26s} | LODO LL={v['lodo_loglik']:8.2f} | McFadden R2={v['lodo_mcfadden_r2']:.4f} | RMSE={v['lodo_count_rmse']:.4f}")
    print("\n=== PAIRWISE DEPARTEMENT-BOOTSTRAP LL DIFFS (Rule 8) ===")
    for k, v in pair_tests.items():
        print(f"  {k:48s} | dLL={v['delta_lodo_ll']:+7.2f} | 95% CI={v['dep_boot95_ci']} | sig={v['excludes_zero']}")


if __name__ == "__main__":
    main()
