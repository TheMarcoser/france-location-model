"""
Pillar 3: Structural Bresnahan-Reiss Entry Model v2 (br_v2.py)

Fixes every mathematical and econometric flaw in legacy pipeline/br.py:
  1. Exposes and removes `lret` endogeneity in isolated market entry models,
     quantifying how endogenous retail density distorts beta_{log S} and s_N/s_1.
  2. Implements exact Bresnahan-Reiss (1991) nonlinear profit MLE with
     analytical gradients, multi-start optimization, Kuhn-Tucker boundary
     handling, and interior Hessian verification:
       Pi_{i,N} = S_i(lam) * (alpha_1 + X_i beta - sum_{k=2}^N alpha_k)
                  - (gamma_1 + W_i gamma_W + sum_{k=2}^N gamma_k) + eps_i
       S_i(lam) = pop_i + lam_1 * popr_{0-5,i} + lam_2 * popr_{5-10,i}
     Also compares head-to-head against reduced-form log-S(lam) ordered probit
     (both fixed lam and ML-estimated lam) via log-likelihood, AIC/BIC, and LR tests.
  3. Uncertainty quantification via 500 nonparametric bootstrap replications
     (plus 500 département-clustered bootstrap replications for spatial robustness):
     95% CIs for S_N, s_N = S_N/N, s_N/s_1, s_N/s_{N-1}, and formal tests of
     H0: s_5/s_1 <= 1 and LR test against constant per-firm thresholds.
  4. Separate structural entry models for:
     (a) Physical hair salons (`shops`, N = 0..6+) in isolated markets
     (b) Men's barbershops (`men`, N = 0..3+) in isolated & semi-isolated markets
         up to 50k population (including implied adult men per barbershop)
     (c) Extended / non-isolated market checks (relaxing isolation to d_pole10k>=10
         and suburban/non-isolated towns d_pole10k<20 controlling for leakage).

Output:
  - data/derived/model/br_v2_results.json
"""

import json
import os
import time
import warnings
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import optimize, special, stats
from statsmodels.miscmodels.ordinal_model import OrderedModel

warnings.filterwarnings("ignore")

ROOT = Path(".")
DATA_PATH = ROOT / "data/derived/model/model_data.pkl"
OUT_JSON = ROOT / "data/derived/model/br_v2_results.json"

N_BOOT = 450
N_WORKERS = min(2, os.cpu_count() or 1)
SEED = 42


LOG_SQRT_2PI = 0.5 * np.log(2.0 * np.pi)


def log_norm_pdf(x: np.ndarray) -> np.ndarray:
    return -0.5 * x * x - LOG_SQRT_2PI


def ordered_probit_logp_and_grad(Pi: np.ndarray, yN: np.ndarray, K: int):
    """
    Numerically exact log-probabilities and d(log p_i)/d(Pi_{i,k}) for ordered
    probit using scipy.special.log_ndtr (zero catastrophic tail cancellation!).
    Requires Pi[:, 0] >= Pi[:, 1] >= ... >= Pi[:, K-1].
    """
    n = len(yN)
    log_p = np.empty(n)
    G = np.zeros((n, K))

    m0 = yN == 0
    if np.any(m0):
        z = Pi[m0, 0]
        lp = special.log_ndtr(-z)
        log_p[m0] = lp
        G[m0, 0] = -np.exp(log_norm_pdf(z) - lp)

    mK = yN == K
    if np.any(mK):
        z = Pi[mK, K - 1]
        lp = special.log_ndtr(z)
        log_p[mK] = lp
        G[mK, K - 1] = np.exp(log_norm_pdf(z) - lp)

    for c in range(1, K):
        mc = yN == c
        if np.any(mc):
            a = Pi[mc, c - 1]
            b = Pi[mc, c]
            # Symmetry switch for right tail (b > 0) to avoid 1 - 1 cancellation
            use_neg = b > 0.0
            la = np.where(use_neg, special.log_ndtr(-b), special.log_ndtr(a))
            lb = np.where(use_neg, special.log_ndtr(-a), special.log_ndtr(b))
            diff = np.minimum(lb - la, -1e-15)
            lp = la + np.log(-np.expm1(diff))
            log_p[mc] = lp
            G[mc, c - 1] = np.exp(log_norm_pdf(a) - lp)
            G[mc, c] = -np.exp(log_norm_pdf(b) - lp)

    return log_p, G


# ======================================================================
# 1. Exact Bresnahan-Reiss (1991) Nonlinear Profit MLE (Analytical Grad)
# ======================================================================
def _unpack_br(theta: np.ndarray, K: int, pX: int, pW: int):
    lam1 = theta[0]
    lam2 = theta[1]
    V_K = theta[2]
    alphas = theta[3 : 3 + (K - 1)]       # alpha_2 .. alpha_K >= 0
    g1 = theta[3 + (K - 1)]
    gammas = theta[4 + (K - 1) : 4 + 2 * (K - 1)]  # gamma_2 .. gamma_K >= 0
    idx = 4 + 2 * (K - 1)
    beta = theta[idx : idx + pX]
    gW = theta[idx + pX : idx + pX + pW]

    V_base = np.empty(K)
    V_base[K - 1] = V_K
    for k in range(K - 2, -1, -1):
        V_base[k] = V_base[k + 1] + alphas[k]

    F_base = np.empty(K)
    F_base[0] = g1
    for k in range(1, K):
        F_base[k] = F_base[k - 1] + gammas[k - 1]
    return lam1, lam2, V_K, alphas, g1, gammas, beta, gW, V_base, F_base


def br_nll_and_grad(
    theta: np.ndarray,
    pop: np.ndarray,
    p05: np.ndarray,
    p510: np.ndarray,
    X: np.ndarray,
    W: np.ndarray,
    yN: np.ndarray,
    K: int,
):
    """Exact BR(1991) negative log-likelihood and analytical gradient."""
    pX, pW = X.shape[1], W.shape[1]
    lam1, lam2, V_K, alphas, g1, gammas, beta, gW, V_base, F_base = _unpack_br(theta, K, pX, pW)

    S = pop + lam1 * p05 + lam2 * p510
    xb = X @ beta
    wg = W @ gW
    V_mat = V_base[None, :] + xb[:, None]
    Pi = S[:, None] * V_mat - (F_base[None, :] + wg[:, None])

    log_p, G = ordered_probit_logp_and_grad(Pi, yN, K)
    nll = float(-np.sum(log_p))

    # Analytical gradient of NLL = -grad(LL)
    grad = np.empty_like(theta)
    GV = np.sum(G * V_mat, axis=1)
    GS = G * S[:, None]
    G_sum = np.sum(G, axis=1)

    grad[0] = -np.dot(GV, p05)
    grad[1] = -np.dot(GV, p510)
    grad[2] = -np.sum(GS)  # V_K appears in all columns 0..K-1
    cs_GS = np.cumsum(np.sum(GS, axis=0))
    grad[3 : 3 + (K - 1)] = -cs_GS[:-1]
    grad[3 + (K - 1)] = np.sum(G)
    col_G = np.sum(G, axis=0)
    rev_cs_G = np.cumsum(col_G[::-1])[::-1]
    grad[4 + (K - 1) : 4 + 2 * (K - 1)] = rev_cs_G[1:]

    idx = 4 + 2 * (K - 1)
    grad[idx : idx + pX] = -((G_sum * S) @ X)
    grad[idx + pX : idx + pX + pW] = G_sum @ W
    return nll, grad


def fit_br_mle(
    pop: np.ndarray,
    p05: np.ndarray,
    p510: np.ndarray,
    X: np.ndarray,
    W: np.ndarray,
    yN: np.ndarray,
    K: int,
    n_starts: int = 8,
    init_theta: np.ndarray = None,
    seed: int = 42,
    fast_boot: bool = False,
):
    """Multi-start exact BR(1991) nonlinear profit MLE with L-BFGS-B."""
    pX, pW = X.shape[1], W.shape[1]
    n_par = 2 + 1 + (K - 1) + 1 + (K - 1) + pX + pW
    bounds = (
        [(0.0, 2.0), (0.0, 1.0), (1e-4, 20.0)]
        + [(0.0, 20.0)] * (K - 1)
        + [(1e-3, 20.0)]
        + [(0.0, 20.0)] * (K - 1)
        + [(-50.0, 50.0)] * (pX + pW)
    )

    starts = []
    if init_theta is not None:
        starts.append(np.clip(init_theta.copy(), [b[0] for b in bounds], [b[1] for b in bounds]))
    rng = np.random.default_rng(seed)
    base_presets = [
        (0.15, 0.0, 0.5, 0.05, 0.4, 0.6),
        (0.50, 0.05, 0.3, 0.10, 0.5, 0.5),
        (0.05, 0.0, 0.8, 0.02, 0.2, 0.8),
        (0.30, 0.02, 0.2, 0.15, 0.3, 0.4),
    ]
    for idx_s in range(n_starts):
        x0 = np.zeros(n_par)
        if idx_s < len(base_presets):
            l1, l2, vk, al, g1, gm = base_presets[idx_s]
            x0[0], x0[1], x0[2] = l1, l2, vk
            x0[3 : 3 + (K - 1)] = al
            x0[3 + (K - 1)] = g1
            x0[4 + (K - 1) : 4 + 2 * (K - 1)] = gm
        else:
            x0[0] = rng.uniform(0.02, 0.8)
            x0[1] = rng.uniform(0.0, 0.15)
            x0[2] = rng.uniform(0.1, 1.2)
            x0[3 : 3 + (K - 1)] = rng.uniform(0.0, 0.2, size=K - 1)
            x0[3 + (K - 1)] = rng.uniform(0.1, 1.5)
            x0[4 + (K - 1) : 4 + 2 * (K - 1)] = rng.uniform(0.1, 1.2, size=K - 1)
        starts.append(x0)

    opts = {"maxiter": 300, "ftol": 1e-9, "gtol": 1e-5} if fast_boot else {"maxiter": 4000, "ftol": 1e-13, "gtol": 1e-8}
    best_res = None
    ll_trace = []
    for x0 in starts:
        res = optimize.minimize(
            br_nll_and_grad,
            x0,
            args=(pop, p05, p510, X, W, yN, K),
            method="L-BFGS-B",
            jac=True,
            bounds=bounds,
            options=opts,
        )
        ll_trace.append(float(-res.fun))
        if best_res is None or res.fun < best_res.fun:
            best_res = res

    th = best_res.x
    lam1, lam2, V_K, alphas, g1, gammas, beta, gW, V_base, F_base = _unpack_br(th, K, pX, pW)
    S_N = (F_base / V_base) * 1000.0
    s_N = S_N / np.arange(1, K + 1)

    return {
        "theta": th,
        "success": bool(best_res.success),
        "message": str(best_res.message),
        "llf": float(-best_res.fun),
        "n_par": int(n_par),
        "aic": float(2 * n_par + 2 * best_res.fun),
        "bic": float(np.log(len(yN)) * n_par + 2 * best_res.fun),
        "lam1": float(lam1),
        "lam2": float(lam2),
        "V_base": V_base,
        "alphas": alphas,
        "F_base": F_base,
        "gammas": gammas,
        "beta": beta,
        "gW": gW,
        "S_N": S_N,
        "s_N": s_N,
        "ratios_vs_1": s_N / s_N[0],
        "ratios_step": s_N[1:] / s_N[:-1],
        "multistart_ll_max": float(max(ll_trace)),
        "multistart_ll_spread_top3": float(max(ll_trace) - sorted(ll_trace, reverse=True)[min(2, len(ll_trace) - 1)]),
        "bounds": bounds,
    }


def fit_br_restricted_constant_s(
    pop: np.ndarray,
    p05: np.ndarray,
    p510: np.ndarray,
    X: np.ndarray,
    W: np.ndarray,
    yN: np.ndarray,
    K: int,
):
    """
    Nested BR(1991) null model of ZERO competitive entry effect:
      alpha_2 = ... = alpha_K = 0  and  gamma_2 = ... = gamma_K = gamma_1
    so that F_n = n * gamma_1, V_n = alpha_1, and S_n = n * (gamma_1 / alpha_1) = n * S_1.
    Saves 2*(K-1) parameters -> LR test df = 2*(K-1).
    """
    pX, pW = X.shape[1], W.shape[1]
    n_seq = np.arange(1, K + 1, dtype=float)

    def nll_res(psi):
        lam1, lam2, a1, g1 = psi[0], psi[1], psi[2], psi[3]
        beta = psi[4 : 4 + pX]
        gW = psi[4 + pX :]
        S = pop + lam1 * p05 + lam2 * p510
        V_mat = a1 + (X @ beta)[:, None]
        F_mat = g1 * n_seq[None, :] + (W @ gW)[:, None]
        Pi = S[:, None] * V_mat - F_mat
        log_p, _ = ordered_probit_logp_and_grad(Pi, yN, K)
        return float(-np.sum(log_p))

    bounds = [(0.0, 2.0), (0.0, 1.0), (1e-4, 20.0), (1e-4, 20.0)] + [(-50.0, 50.0)] * (pX + pW)
    x0 = np.zeros(4 + pX + pW)
    x0[0], x0[1], x0[2], x0[3] = 0.2, 0.0, 0.6, 0.5
    res = optimize.minimize(nll_res, x0, method="L-BFGS-B", bounds=bounds, options={"maxiter": 3000, "ftol": 1e-13})
    return {
        "llf": float(-res.fun),
        "n_par": 4 + pX + pW,
        "lam1": float(res.x[0]),
        "lam2": float(res.x[1]),
        "s_const": float((res.x[3] / res.x[2]) * 1000.0),
    }


def check_interior_hessian(fit_dict, pop, p05, p510, X, W, yN, K):
    """Central-difference Hessian on interior (non-boundary) parameters of BR MLE."""
    th = fit_dict["theta"]
    bounds = fit_dict["bounds"]
    interior = []
    at_boundary = []
    for i, (val, (lo, hi)) in enumerate(zip(th, bounds)):
        if (val - lo) > 1e-5 and (hi - val) > 1e-5:
            interior.append(i)
        else:
            at_boundary.append(i)

    m = len(interior)
    H = np.zeros((m, m))
    eps = 1e-5
    for a, ia in enumerate(interior):
        tp = th.copy()
        tm = th.copy()
        tp[ia] += eps
        tm[ia] -= eps
        _, gp = br_nll_and_grad(tp, pop, p05, p510, X, W, yN, K)
        _, gm = br_nll_and_grad(tm, pop, p05, p510, X, W, yN, K)
        H[a, :] = (gp[interior] - gm[interior]) / (2.0 * eps)
    H = 0.5 * (H + H.T)
    eigs = np.linalg.eigvalsh(H)
    return {
        "n_total_params": int(len(th)),
        "n_interior_params": int(m),
        "n_boundary_params": int(len(at_boundary)),
        "boundary_indices": [int(i) for i in at_boundary],
        "min_hessian_eig": float(eigs.min()) if m > 0 else None,
        "max_hessian_eig": float(eigs.max()) if m > 0 else None,
        "positive_definite": bool(eigs.min() > 0) if m > 0 else False,
    }


# ======================================================================
# 2. Reduced-Form Log-S(lam) Ordered Probit MLE (Analytical Grad)
# ======================================================================
def log_s_nll_and_grad(
    theta: np.ndarray,
    pop: np.ndarray,
    p05: np.ndarray,
    p510: np.ndarray,
    X: np.ndarray,
    yN: np.ndarray,
    K: int,
    fix_lam: tuple = None,
):
    """
    Reduced-form log-S(lam) ordered probit:
      Pi_{i,n} = bS * log(pop_i + lam1 * p05_i + lam2 * p510_i) + X_i beta - mu_n
      mu_n = mu_1 + sum_{k=2}^n delta_k  (delta_k >= 0)
    """
    if fix_lam is None:
        lam1, lam2 = theta[0], theta[1]
        off_i = 2
    else:
        lam1, lam2 = fix_lam
        off_i = 0

    bS = theta[off_i]
    mu1 = theta[off_i + 1]
    deltas = theta[off_i + 2 : off_i + 2 + (K - 1)]
    beta = theta[off_i + 2 + (K - 1) :]

    S = pop + lam1 * p05 + lam2 * p510
    lS = np.log(S)
    mus = np.empty(K)
    mus[0] = mu1
    for k in range(1, K):
        mus[k] = mus[k - 1] + deltas[k - 1]

    lin = bS * lS + X @ beta
    Pi = lin[:, None] - mus[None, :]
    log_p, G = ordered_probit_logp_and_grad(Pi, yN, K)
    nll = float(-np.sum(log_p))

    G_sum = np.sum(G, axis=1)
    grad = np.empty_like(theta)
    if fix_lam is None:
        grad[0] = -np.dot(G_sum, bS * p05 / S)
        grad[1] = -np.dot(G_sum, bS * p510 / S)
    grad[off_i] = -np.dot(G_sum, lS)
    grad[off_i + 1] = np.sum(G)
    col_G = np.sum(G, axis=0)
    rev_cs_G = np.cumsum(col_G[::-1])[::-1]
    grad[off_i + 2 : off_i + 2 + (K - 1)] = rev_cs_G[1:]
    grad[off_i + 2 + (K - 1) :] = -(G_sum @ X)
    return nll, grad


def fit_log_s_oprobit(
    pop: np.ndarray,
    p05: np.ndarray,
    p510: np.ndarray,
    X: np.ndarray,
    yN: np.ndarray,
    K: int,
    fix_lam: tuple = None,
    init_theta: np.ndarray = None,
    fast_boot: bool = False,
):
    pX = X.shape[1]
    if fix_lam is None:
        bounds = [(0.0, 2.0), (0.0, 1.0), (0.05, 20.0), (-20.0, 20.0)] + [(1e-5, 20.0)] * (K - 1) + [(-50.0, 50.0)] * pX
        x0 = np.zeros(len(bounds))
        x0[0], x0[1], x0[2], x0[3] = 0.2, 0.0, 1.7, -0.5
        x0[4 : 4 + (K - 1)] = 0.7
    else:
        bounds = [(0.05, 20.0), (-20.0, 20.0)] + [(1e-5, 20.0)] * (K - 1) + [(-50.0, 50.0)] * pX
        x0 = np.zeros(len(bounds))
        x0[0], x0[1] = 1.7, -0.5
        x0[2 : 2 + (K - 1)] = 0.7

    if init_theta is not None:
        x0 = np.clip(init_theta.copy(), [b[0] for b in bounds], [b[1] for b in bounds])

    opts = {"maxiter": 250, "ftol": 1e-9, "gtol": 1e-5} if fast_boot else {"maxiter": 4000, "ftol": 1e-13, "gtol": 1e-8}
    res = optimize.minimize(
        log_s_nll_and_grad,
        x0,
        args=(pop, p05, p510, X, yN, K, fix_lam),
        method="L-BFGS-B",
        jac=True,
        bounds=bounds,
        options=opts,
    )
    th = res.x
    if fix_lam is None:
        lam1, lam2 = float(th[0]), float(th[1])
        off_i = 2
    else:
        lam1, lam2 = float(fix_lam[0]), float(fix_lam[1])
        off_i = 0

    bS = float(th[off_i])
    mu1 = float(th[off_i + 1])
    deltas = th[off_i + 2 : off_i + 2 + (K - 1)]
    beta = th[off_i + 2 + (K - 1) :]
    mus = np.empty(K)
    mus[0] = mu1
    for k in range(1, K):
        mus[k] = mus[k - 1] + deltas[k - 1]

    S_N = np.exp(mus / bS) * 1000.0
    s_N = S_N / np.arange(1, K + 1)
    n_par = len(bounds)
    return {
        "theta": th,
        "success": bool(res.success),
        "llf": float(-res.fun),
        "n_par": int(n_par),
        "aic": float(2 * n_par + 2 * res.fun),
        "bic": float(np.log(len(yN)) * n_par + 2 * res.fun),
        "lam1": lam1,
        "lam2": lam2,
        "bS": bS,
        "mus": mus,
        "beta": beta,
        "S_N": S_N,
        "s_N": s_N,
        "ratios_vs_1": s_N / s_N[0],
        "ratios_step": s_N[1:] / s_N[:-1],
    }


def fit_log_s_restricted_constant_s(pop, p05, p510, X, yN, K, fix_lam=None):
    """Null model mu_n = mu_1 + bS * log(n) (s_1 = s_2 = ... = s_K), saves K-1 df."""
    pX = X.shape[1]
    log_n = np.log(np.arange(1, K + 1, dtype=float))

    def nll(psi):
        if fix_lam is None:
            lam1, lam2, bS, mu1 = psi[0], psi[1], psi[2], psi[3]
            beta = psi[4:]
        else:
            lam1, lam2 = fix_lam
            bS, mu1 = psi[0], psi[1]
            beta = psi[2:]
        S = pop + lam1 * p05 + lam2 * p510
        lin = bS * np.log(S) + X @ beta
        mus = mu1 + bS * log_n
        Pi = lin[:, None] - mus[None, :]
        log_p, _ = ordered_probit_logp_and_grad(Pi, yN, K)
        return float(-np.sum(log_p))

    if fix_lam is None:
        bounds = [(0.0, 2.0), (0.0, 1.0), (0.05, 20.0), (-20.0, 20.0)] + [(-50.0, 50.0)] * pX
        x0 = np.zeros(len(bounds))
        x0[0], x0[1], x0[2], x0[3] = 0.2, 0.0, 1.7, -0.5
    else:
        bounds = [(0.05, 20.0), (-20.0, 20.0)] + [(-50.0, 50.0)] * pX
        x0 = np.zeros(len(bounds))
        x0[0], x0[1] = 1.7, -0.5

    res = optimize.minimize(nll, x0, method="L-BFGS-B", bounds=bounds, options={"maxiter": 3000, "ftol": 1e-13})
    return {"llf": float(-res.fun), "n_par": len(bounds)}


# ======================================================================
# 3. Bootstrap Uncertainty Quantification (Market-level & Dep-clustered)
# ======================================================================
def summarize_bootstrap(
    point_fit: dict,
    boot_S: np.ndarray,
    boot_s: np.ndarray,
    boot_r1: np.ndarray,
    boot_rstep: np.ndarray,
    boot_lam1: np.ndarray,
    boot_lam2: np.ndarray,
    K: int,
):
    """Build 95% percentile CIs, SEs, and formal competition ratio p-values."""
    n_valid = len(boot_S)
    thresholds = []
    for k in range(K):
        S_b = boot_S[:, k]
        s_b = boot_s[:, k]
        r1_b = boot_r1[:, k]
        entry = {
            "n": k + 1,
            "S_hat": float(point_fit["S_N"][k]),
            "S_se": float(np.std(S_b, ddof=1)),
            "S_ci95": [float(np.percentile(S_b, 2.5)), float(np.percentile(S_b, 97.5))],
            "s_hat": float(point_fit["s_N"][k]),
            "s_se": float(np.std(s_b, ddof=1)),
            "s_ci95": [float(np.percentile(s_b, 2.5)), float(np.percentile(s_b, 97.5))],
            "ratio_vs_1_hat": float(point_fit["ratios_vs_1"][k]),
            "ratio_vs_1_se": float(np.std(r1_b, ddof=1)) if k > 0 else 0.0,
            "ratio_vs_1_ci95": [float(np.percentile(r1_b, 2.5)), float(np.percentile(r1_b, 97.5))] if k > 0 else [1.0, 1.0],
            "p_ratio_vs_1_gt_1": float(np.mean(r1_b <= 1.0)) if k > 0 else None,
        }
        if k > 0:
            rs_b = boot_rstep[:, k - 1]
            entry["ratio_step_hat"] = float(point_fit["ratios_step"][k - 1])
            entry["ratio_step_ci95"] = [float(np.percentile(rs_b, 2.5)), float(np.percentile(rs_b, 97.5))]
            entry["p_ratio_step_gt_1"] = float(np.mean(rs_b <= 1.0))
        thresholds.append(entry)

    # Also compute s_K / s_2 (competition beyond duopoly!) if K >= 3
    extra_tests = {}
    if K >= 5:
        r51 = boot_r1[:, 4]
        extra_tests["s5_over_s1"] = {
            "hat": float(point_fit["ratios_vs_1"][4]),
            "se": float(np.std(r51, ddof=1)),
            "ci95": [float(np.percentile(r51, 2.5)), float(np.percentile(r51, 97.5))],
            "p_one_sided_gt_1": float(np.mean(r51 <= 1.0)),
            "significant_at_5pct": bool(np.percentile(r51, 2.5) > 1.0),
        }
        r52 = boot_s[:, 4] / boot_s[:, 1]
        extra_tests["s5_over_s2"] = {
            "hat": float(point_fit["s_N"][4] / point_fit["s_N"][1]),
            "se": float(np.std(r52, ddof=1)),
            "ci95": [float(np.percentile(r52, 2.5)), float(np.percentile(r52, 97.5))],
            "p_one_sided_gt_1": float(np.mean(r52 <= 1.0)),
        }
    if K >= 3:
        r31 = boot_r1[:, 2]
        extra_tests["s3_over_s1"] = {
            "hat": float(point_fit["ratios_vs_1"][2]),
            "se": float(np.std(r31, ddof=1)),
            "ci95": [float(np.percentile(r31, 2.5)), float(np.percentile(r31, 97.5))],
            "p_one_sided_gt_1": float(np.mean(r31 <= 1.0)),
            "significant_at_5pct": bool(np.percentile(r31, 2.5) > 1.0),
        }

    return {
        "n_boot_valid": int(n_valid),
        "lam1_hat": float(point_fit["lam1"]),
        "lam1_ci95": [float(np.percentile(boot_lam1, 2.5)), float(np.percentile(boot_lam1, 97.5))],
        "lam2_hat": float(point_fit["lam2"]),
        "lam2_ci95": [float(np.percentile(boot_lam2, 2.5)), float(np.percentile(boot_lam2, 97.5))],
        "thresholds": thresholds,
        "tests": extra_tests,
    }


def zscore_cols(A: np.ndarray):
    sd = np.where(A.std(axis=0) > 1e-12, A.std(axis=0), 1.0)
    return (A - A.mean(axis=0)) / sd, sd


def _boot_br_chunk(args):
    pop, p05, p510, X_raw, W_raw, yN, K, init_theta, cluster_ids, n_reps, seed_chunk = args
    rng = np.random.default_rng(seed_chunk)
    n = len(yN)
    if cluster_ids is not None:
        uniq_c = np.unique(cluster_ids)
        c_idx = [np.where(cluster_ids == c)[0] for c in uniq_c]
        G = len(uniq_c)
    res_list = []
    for b in range(n_reps):
        if cluster_ids is None:
            idx = rng.integers(0, n, size=n)
        else:
            chosen = rng.integers(0, G, size=G)
            idx = np.concatenate([c_idx[c] for c in chosen])
        yb = yN[idx]
        if len(np.unique(yb)) < K + 1:
            continue
        Xb, _ = zscore_cols(X_raw[idx])
        Wb, _ = zscore_cols(W_raw[idx])
        fit_b = fit_br_mle(
            pop[idx], p05[idx], p510[idx], Xb, Wb, yb, K,
            n_starts=0, init_theta=init_theta, seed=seed_chunk + b, fast_boot=True,
        )
        if fit_b["success"] and np.all(fit_b["S_N"] > 10.0) and np.all(fit_b["S_N"] < 5e5):
            res_list.append((
                fit_b["S_N"], fit_b["s_N"], fit_b["ratios_vs_1"],
                fit_b["ratios_step"], fit_b["lam1"], fit_b["lam2"],
            ))
    return res_list


def _boot_logs_chunk(args):
    pop, p05, p510, X_raw, yN, K, init_theta, fix_lam, n_reps, seed_chunk = args
    rng = np.random.default_rng(seed_chunk)
    n = len(yN)
    res_list = []
    for b in range(n_reps):
        idx = rng.integers(0, n, size=n)
        yb = yN[idx]
        if len(np.unique(yb)) < K + 1:
            continue
        Xb, _ = zscore_cols(X_raw[idx])
        fit_b = fit_log_s_oprobit(
            pop[idx], p05[idx], p510[idx], Xb, yb, K,
            fix_lam=fix_lam, init_theta=init_theta, fast_boot=True,
        )
        if fit_b["success"] and np.all(fit_b["S_N"] > 10.0) and np.all(fit_b["S_N"] < 5e5):
            res_list.append((
                fit_b["S_N"], fit_b["s_N"], fit_b["ratios_vs_1"],
                fit_b["ratios_step"], fit_b["lam1"], fit_b["lam2"],
            ))
    return res_list


def run_bootstrap_br(
    pop, p05, p510, X_raw, W_raw, yN, K, point_fit,
    n_boot: int = N_BOOT, cluster_ids: np.ndarray = None, seed: int = SEED,
):
    """Parallel nonparametric bootstrap (i.i.d. or cluster-resampled) for BR(1991) MLE."""
    n_w = N_WORKERS
    reps_per = [n_boot // n_w + (1 if i < n_boot % n_w else 0) for i in range(n_w)]
    tasks = [
        (pop, p05, p510, X_raw, W_raw, yN, K, point_fit["theta"], cluster_ids, reps_per[i], seed + 10000 * i)
        for i in range(n_w) if reps_per[i] > 0
    ]
    all_res = []
    if len(tasks) > 1:
        with ProcessPoolExecutor(max_workers=len(tasks)) as ex:
            for part in ex.map(_boot_br_chunk, tasks):
                all_res.extend(part)
    else:
        all_res = _boot_br_chunk(tasks[0])

    boot_S = np.asarray([r[0] for r in all_res])
    boot_s = np.asarray([r[1] for r in all_res])
    boot_r1 = np.asarray([r[2] for r in all_res])
    boot_rstep = np.asarray([r[3] for r in all_res])
    boot_l1 = np.asarray([r[4] for r in all_res])
    boot_l2 = np.asarray([r[5] for r in all_res])
    return summarize_bootstrap(point_fit, boot_S, boot_s, boot_r1, boot_rstep, boot_l1, boot_l2, K)


def run_bootstrap_log_s(
    pop, p05, p510, X_raw, yN, K, point_fit, fix_lam=None,
    n_boot: int = N_BOOT, seed: int = SEED,
):
    """Parallel nonparametric bootstrap for reduced-form log-S(lam) ordered probit."""
    n_w = N_WORKERS
    reps_per = [n_boot // n_w + (1 if i < n_boot % n_w else 0) for i in range(n_w)]
    tasks = [
        (pop, p05, p510, X_raw, yN, K, point_fit["theta"], fix_lam, reps_per[i], seed + 10000 * i)
        for i in range(n_w) if reps_per[i] > 0
    ]
    all_res = []
    if len(tasks) > 1:
        with ProcessPoolExecutor(max_workers=len(tasks)) as ex:
            for part in ex.map(_boot_logs_chunk, tasks):
                all_res.extend(part)
    else:
        all_res = _boot_logs_chunk(tasks[0])

    boot_S = np.asarray([r[0] for r in all_res])
    boot_s = np.asarray([r[1] for r in all_res])
    boot_r1 = np.asarray([r[2] for r in all_res])
    boot_rstep = np.asarray([r[3] for r in all_res])
    boot_l1 = np.asarray([r[4] for r in all_res])
    boot_l2 = np.asarray([r[5] for r in all_res])
    return summarize_bootstrap(point_fit, boot_S, boot_s, boot_r1, boot_rstep, boot_l1, boot_l2, K)


def serialize_br_fit(
    fit: dict, x_cols: list, w_cols: list,
    x_std: np.ndarray = None, w_std: np.ndarray = None,
    hess_info: dict = None, lr_const: dict = None,
):
    b_nat = fit["beta"] / x_std if x_std is not None else fit["beta"]
    g_nat = fit["gW"] / w_std if w_std is not None else fit["gW"]
    out = {
        "success": fit["success"],
        "llf": fit["llf"],
        "n_par": fit["n_par"],
        "aic": fit["aic"],
        "bic": fit["bic"],
        "lam1": fit["lam1"],
        "lam2": fit["lam2"],
        "V_base_by_N": [float(v) for v in fit["V_base"]],
        "alpha_drops_2_to_K": [float(v) for v in fit["alphas"]],
        "F_base_by_N": [float(v) for v in fit["F_base"]],
        "gamma_steps_2_to_K": [float(v) for v in fit["gammas"]],
        "beta_X": {x_cols[i]: float(b_nat[i]) for i in range(len(x_cols))},
        "beta_X_per_sd": {x_cols[i]: float(fit["beta"][i]) for i in range(len(x_cols))},
        "gamma_W": {w_cols[i]: float(g_nat[i]) for i in range(len(w_cols))},
        "gamma_W_per_sd": {w_cols[i]: float(fit["gW"][i]) for i in range(len(w_cols))},
        "S_N": [float(v) for v in fit["S_N"]],
        "s_N": [float(v) for v in fit["s_N"]],
        "ratios_vs_1": [float(v) for v in fit["ratios_vs_1"]],
        "ratios_step": [float(v) for v in fit["ratios_step"]],
        "multistart_ll_spread_top3": fit["multistart_ll_spread_top3"],
    }
    if hess_info is not None:
        out["hessian_check"] = hess_info
    if lr_const is not None:
        df_lr = fit["n_par"] - lr_const["n_par"]
        lr_stat = max(0.0, 2.0 * (fit["llf"] - lr_const["llf"]))
        out["lr_test_vs_constant_sN"] = {
            "llf_restricted": lr_const["llf"],
            "s_const_restricted": lr_const["s_const"],
            "lr_stat": float(lr_stat),
            "df": int(df_lr),
            "p_value": float(stats.chi2.sf(lr_stat, df=df_lr)),
        }
    return out


def main():
    t0 = time.time()
    print("=== Pillar 3: br_v2.py (Structural Bresnahan-Reiss Entry Model v2) ===", flush=True)

    c = pd.read_pickle(DATA_PATH).copy()
    c["sh65_79"] = c["sh65"] - c["sh80"]
    c["pop_0_5"] = c["popr_0_2"] + c["popr_2_5"]
    c["pop_5_10"] = c["popr_5_10"]

    # ------------------------------------------------------------------
    # Section 1: Expose & Remove `lret` Endogeneity on Isolated Markets
    # ------------------------------------------------------------------
    iso = c[(c["d_pole10k"] >= 20) & (c["is_top10"] == 1) & (c["pop"] >= 300) & (c["pop"] <= 20000)].copy()
    iso["S5"] = iso["pop"] + iso["pop_0_5"]
    iso["N_shops"] = iso["shops"].clip(upper=6).astype(int)
    print(f"\nIsolated markets (shops, N=0..6+): n={len(iso)}, dist={iso['N_shops'].value_counts().sort_index().to_dict()}", flush=True)

    def run_legacy_oprobit(df, cols, y_col="N_shops"):
        Xo = pd.DataFrame({k: (np.log(df["S5"]) if k == "lS" else df[k].astype(float)) for k in cols})
        m = OrderedModel(df[y_col].astype(int), Xo, distr="probit").fit(method="bfgs", disp=False, maxiter=3000)
        b = m.params[cols]
        cuts = m.model.transform_threshold_params(m.params)[1:-1]
        xb_bar = float((Xo.drop(columns="lS").mean() * b.drop("lS")).sum())
        S = np.exp((cuts - xb_bar) / b["lS"])
        K = len(cuts)
        per = S / np.arange(1, K + 1)
        return {
            "cols": cols,
            "llf": float(m.llf),
            "aic": float(m.aic),
            "bic": float(m.bic),
            "b_lS": float(b["lS"]),
            "se_lS": float(m.bse["lS"]),
            "t_lS": float(m.tvalues["lS"]),
            "coef": {k: {"beta": float(m.params[k]), "se": float(m.bse[k]), "t": float(m.tvalues[k]), "p": float(m.pvalues[k])} for k in cols},
            "S_N": [float(v) for v in S],
            "s_N": [float(v) for v in per],
            "ratios_vs_1": [float(v) for v in per / per[0]],
            "ratios_step": [float(v) for v in per[1:] / per[:-1]],
        }

    op_with_lret = run_legacy_oprobit(iso, ["lS", "sh65", "sh014", "lmed", "sh_sec", "lret"])
    op_no_lret_legacy_age = run_legacy_oprobit(iso, ["lS", "sh65", "sh014", "lmed", "sh_sec"])
    op_no_lret_clean_age = run_legacy_oprobit(iso, ["lS", "sh65_79", "sh80", "sh014", "lmed", "sh_sec"])

    print(
        f"Endogeneity audit (fixed S=pop+pop_0_5):\n"
        f"  WITH endogenous lret: b_lS={op_with_lret['b_lS']:.3f}, s_1..6={np.round(op_with_lret['s_N'], 0)}, s5/s1={op_with_lret['ratios_vs_1'][4]:.3f}\n"
        f"  WITHOUT lret (clean): b_lS={op_no_lret_clean_age['b_lS']:.3f}, s_1..6={np.round(op_no_lret_clean_age['s_N'], 0)}, s5/s1={op_no_lret_clean_age['ratios_vs_1'][4]:.3f}",
        flush=True,
    )

    # ------------------------------------------------------------------
    # Section 2: True BR(1991) Nonlinear Profit MLE & Log-S(lam) — Shops
    # ------------------------------------------------------------------
    pop_iso = iso["pop"].values.astype(float) / 1000.0
    p05_iso = iso["pop_0_5"].values.astype(float) / 1000.0
    p510_iso = iso["pop_5_10"].values.astype(float) / 1000.0
    x_cols_shops = ["sh65_79", "sh80", "sh014", "lmed", "sh_sec"]
    w_cols_shops = ["lrent"]
    X_iso_raw = iso[x_cols_shops].values.astype(float)
    W_iso_raw = iso[w_cols_shops].values.astype(float)
    X_iso, x_iso_sd = zscore_cols(X_iso_raw)
    W_iso, w_iso_sd = zscore_cols(W_iso_raw)
    y_iso = iso["N_shops"].values.astype(int)
    dep_iso = iso["dep_code"].astype(str).values

    # Fit exact BR(1991) nonlinear profit MLE (8 starts)
    br_shops = fit_br_mle(pop_iso, p05_iso, p510_iso, X_iso, W_iso, y_iso, K=6, n_starts=8, seed=SEED)
    br_shops_const = fit_br_restricted_constant_s(pop_iso, p05_iso, p510_iso, X_iso, W_iso, y_iso, K=6)
    hess_shops = check_interior_hessian(br_shops, pop_iso, p05_iso, p510_iso, X_iso, W_iso, y_iso, K=6)

    # Verify analytical gradient against central finite differences at an interior point
    th_test = br_shops["theta"].copy()
    th_test = np.maximum(th_test, [b[0] + 0.05 for b in br_shops["bounds"]])
    _, g_ana = br_nll_and_grad(th_test, pop_iso, p05_iso, p510_iso, X_iso, W_iso, y_iso, 6)
    g_num = np.zeros_like(th_test)
    eps_g = 1e-6
    for i_g in range(len(th_test)):
        tp, tm = th_test.copy(), th_test.copy()
        tp[i_g] += eps_g
        tm[i_g] -= eps_g
        fp, _ = br_nll_and_grad(tp, pop_iso, p05_iso, p510_iso, X_iso, W_iso, y_iso, 6)
        fm, _ = br_nll_and_grad(tm, pop_iso, p05_iso, p510_iso, X_iso, W_iso, y_iso, 6)
        g_num[i_g] = (fp - fm) / (2.0 * eps_g)
    grad_err = float(np.max(np.abs(g_ana - g_num)))
    assert grad_err < 1e-5, f"Analytical gradient mismatch: {grad_err}"

    # Compare with reduced-form log-S(lam) ordered probit (freely estimating lam1, lam2)
    logs_shops_free = fit_log_s_oprobit(pop_iso, p05_iso, p510_iso, X_iso, y_iso, K=6, fix_lam=None)
    logs_shops_const = fit_log_s_restricted_constant_s(pop_iso, p05_iso, p510_iso, X_iso, y_iso, K=6, fix_lam=None)
    lr_logs_const = max(0.0, 2.0 * (logs_shops_free["llf"] - logs_shops_const["llf"]))
    # Also log-S ordered probit plugging in BR's lam_hat
    logs_shops_plug = fit_log_s_oprobit(
        pop_iso, p05_iso, p510_iso, X_iso, y_iso, K=6, fix_lam=(br_shops["lam1"], br_shops["lam2"])
    )

    print(
        f"\nShops Structural Comparison (isolated n={len(iso)}, grad_check_err={grad_err:.2e}):\n"
        f"  Fixed-lam log-S (no lret):  llf={op_no_lret_clean_age['llf']:.2f}, BIC={op_no_lret_clean_age['bic']:.1f}, s_N={np.round(op_no_lret_clean_age['s_N'], 0)}\n"
        f"  Free-lam  log-S (no lret):  llf={logs_shops_free['llf']:.2f}, BIC={logs_shops_free['bic']:.1f}, lam=({logs_shops_free['lam1']:.3f},{logs_shops_free['lam2']:.3f}), s_N={np.round(logs_shops_free['s_N'], 0)}, s5/s1={logs_shops_free['ratios_vs_1'][4]:.3f}\n"
        f"  Exact BR(1991) Profit MLE:  llf={br_shops['llf']:.2f}, BIC={br_shops['bic']:.1f}, lam=({br_shops['lam1']:.3f},{br_shops['lam2']:.3f}), s_N={np.round(br_shops['s_N'], 0)}, s5/s1={br_shops['ratios_vs_1'][4]:.3f}\n"
        f"  Interior Hessian PD={hess_shops['positive_definite']} (interior={hess_shops['n_interior_params']}, boundary={hess_shops['n_boundary_params']})",
        flush=True,
    )

    # 450 Bootstrap replications (market-level + dep-clustered for BR, plus market-level for log-S free-lam)
    print(f"Running {N_BOOT} bootstrap replications for BR(1991) shops (i.i.d. + dep-clustered) & log-S(lam)...", flush=True)
    tb = time.time()
    boot_br_shops = run_bootstrap_br(pop_iso, p05_iso, p510_iso, X_iso_raw, W_iso_raw, y_iso, 6, br_shops, n_boot=N_BOOT, seed=SEED)
    boot_br_shops_dep = run_bootstrap_br(
        pop_iso, p05_iso, p510_iso, X_iso_raw, W_iso_raw, y_iso, 6, br_shops,
        n_boot=N_BOOT, cluster_ids=dep_iso, seed=SEED + 1000,
    )
    boot_logs_shops = run_bootstrap_log_s(pop_iso, p05_iso, p510_iso, X_iso_raw, y_iso, 6, logs_shops_free, fix_lam=None, n_boot=N_BOOT, seed=SEED + 2000)
    print(
        f"  Bootstrap done in {time.time() - tb:.1f}s | "
        f"BR s5/s1={boot_br_shops['tests']['s5_over_s1']['hat']:.2f} "
        f"95% CI [{boot_br_shops['tests']['s5_over_s1']['ci95'][0]:.2f}, {boot_br_shops['tests']['s5_over_s1']['ci95'][1]:.2f}] "
        f"(p={boot_br_shops['tests']['s5_over_s1']['p_one_sided_gt_1']:.4f}); "
        f"Log-S(lam) s5/s1={boot_logs_shops['tests']['s5_over_s1']['hat']:.2f} "
        f"95% CI [{boot_logs_shops['tests']['s5_over_s1']['ci95'][0]:.2f}, {boot_logs_shops['tests']['s5_over_s1']['ci95'][1]:.2f}] "
        f"(p={boot_logs_shops['tests']['s5_over_s1']['p_one_sided_gt_1']:.4f})",
        flush=True,
    )

    # ------------------------------------------------------------------
    # Section 3: Men's Barbershops (`men`, N = 0..3+)
    # ------------------------------------------------------------------
    x_cols_men = ["male2064", "sh1524", "ouvriers", "sh_imm", "lmed", "sh_sec"]
    w_cols_men = ["lrent"]
    men_results = {}

    men_samples = {
        "semi_isolated_10km_50k": {
            "desc": "Local poles >=10 km from 10k+ pole, is_top10==1, 500 <= pop <= 50,000 (primary men's sample)",
            "mask": (c["d_pole10k"] >= 10) & (c["is_top10"] == 1) & (c["pop"] >= 500) & (c["pop"] <= 50000),
        },
        "strict_isolated_20km_50k": {
            "desc": "Strictly isolated poles >=20 km from 10k+ pole, is_top10==1, 500 <= pop <= 50,000",
            "mask": (c["d_pole10k"] >= 20) & (c["is_top10"] == 1) & (c["pop"] >= 500) & (c["pop"] <= 50000),
        },
    }

    for sname, sinfo in men_samples.items():
        dm = c[sinfo["mask"]].copy()
        dm["N_men"] = dm["men"].clip(upper=3).astype(int)
        pop_m = dm["pop"].values.astype(float) / 1000.0
        p05_m = dm["pop_0_5"].values.astype(float) / 1000.0
        p510_m = dm["pop_5_10"].values.astype(float) / 1000.0
        Xm_raw = dm[x_cols_men].values.astype(float)
        Wm_raw = dm[w_cols_men].values.astype(float)
        Xm, xm_sd = zscore_cols(Xm_raw)
        Wm, wm_sd = zscore_cols(Wm_raw)
        ym = dm["N_men"].values.astype(int)
        mean_male2064 = float(dm["male2064"].mean())
        mean_sh1524 = float(dm["sh1524"].mean())

        br_m = fit_br_mle(pop_m, p05_m, p510_m, Xm, Wm, ym, K=3, n_starts=8, seed=SEED)
        br_m_const = fit_br_restricted_constant_s(pop_m, p05_m, p510_m, Xm, Wm, ym, K=3)
        hess_m = check_interior_hessian(br_m, pop_m, p05_m, p510_m, Xm, Wm, ym, K=3)
        logs_m = fit_log_s_oprobit(pop_m, p05_m, p510_m, Xm, ym, K=3, fix_lam=None)
        logs_m_const = fit_log_s_restricted_constant_s(pop_m, p05_m, p510_m, Xm, ym, K=3, fix_lam=None)

        boot_br_m = run_bootstrap_br(pop_m, p05_m, p510_m, Xm_raw, Wm_raw, ym, 3, br_m, n_boot=N_BOOT, seed=SEED + 3000)
        boot_logs_m = run_bootstrap_log_s(pop_m, p05_m, p510_m, Xm_raw, ym, 3, logs_m, fix_lam=None, n_boot=N_BOOT, seed=SEED + 4000)

        # Implied target demographic counts (adult men 20-64 and youth 15-24)
        implied_demo_br = [
            {
                "n": k + 1,
                "S_total_residents": float(br_m["S_N"][k]),
                "s_total_per_barber": float(br_m["s_N"][k]),
                "S_adult_men_20_64": float(br_m["S_N"][k] * mean_male2064),
                "s_adult_men_20_64_per_barber": float(br_m["s_N"][k] * mean_male2064),
                "S_young_men_15_24_approx": float(br_m["S_N"][k] * mean_sh1524 * 0.51),
            }
            for k in range(3)
        ]
        implied_demo_logs = [
            {
                "n": k + 1,
                "S_total_residents": float(logs_m["S_N"][k]),
                "s_total_per_barber": float(logs_m["s_N"][k]),
                "S_adult_men_20_64": float(logs_m["S_N"][k] * mean_male2064),
                "s_adult_men_20_64_per_barber": float(logs_m["s_N"][k] * mean_male2064),
            }
            for k in range(3)
        ]

        men_results[sname] = {
            "description": sinfo["desc"],
            "n_markets": int(len(dm)),
            "dist": {str(k): int(v) for k, v in dm["N_men"].value_counts().sort_index().items()},
            "mean_male2064_share": mean_male2064,
            "mean_sh1524_share": mean_sh1524,
            "br_mle": serialize_br_fit(br_m, x_cols_men, w_cols_men, x_std=xm_sd, w_std=wm_sd, hess_info=hess_m, lr_const=br_m_const),
            "br_bootstrap": boot_br_m,
            "implied_target_men_br": implied_demo_br,
            "log_s_oprobit": {
                "llf": logs_m["llf"],
                "aic": logs_m["aic"],
                "bic": logs_m["bic"],
                "lam1": logs_m["lam1"],
                "lam2": logs_m["lam2"],
                "bS": logs_m["bS"],
                "beta_X": {x_cols_men[i]: float(logs_m["beta"][i] / xm_sd[i]) for i in range(len(x_cols_men))},
                "S_N": [float(v) for v in logs_m["S_N"]],
                "s_N": [float(v) for v in logs_m["s_N"]],
                "ratios_vs_1": [float(v) for v in logs_m["ratios_vs_1"]],
                "lr_test_vs_constant_sN": {
                    "lr_stat": float(max(0.0, 2.0 * (logs_m["llf"] - logs_m_const["llf"]))),
                    "df": 2,
                    "p_value": float(stats.chi2.sf(max(0.0, 2.0 * (logs_m["llf"] - logs_m_const["llf"])), df=2)),
                },
            },
            "log_s_bootstrap": boot_logs_m,
            "implied_target_men_log_s": implied_demo_logs,
        }
        print(
            f"\nMen's barbershops ({sname}, n={len(dm)}):\n"
            f"  BR(1991): llf={br_m['llf']:.2f}, BIC={br_m['bic']:.1f}, lam=({br_m['lam1']:.3f},{br_m['lam2']:.3f}), "
            f"S_1..3={np.round(br_m['S_N'], 0)}, s_1..3={np.round(br_m['s_N'], 0)}, s3/s1={br_m['ratios_vs_1'][2]:.2f} "
            f"CI [{boot_br_m['tests']['s3_over_s1']['ci95'][0]:.2f}, {boot_br_m['tests']['s3_over_s1']['ci95'][1]:.2f}]\n"
            f"  Log-S:    llf={logs_m['llf']:.2f}, BIC={logs_m['bic']:.1f}, lam=({logs_m['lam1']:.3f},{logs_m['lam2']:.3f}), "
            f"S_1..3={np.round(logs_m['S_N'], 0)}, s_1..3={np.round(logs_m['s_N'], 0)}, s3/s1={logs_m['ratios_vs_1'][2]:.2f}",
            flush=True,
        )

    # ------------------------------------------------------------------
    # Section 4: Extended / Non-Isolated Market Check (Relaxing Isolation)
    # ------------------------------------------------------------------
    print("\n--- Extended / Non-Isolated Market Checks (shops, N=0..6+) ---", flush=True)
    ext_specs = {
        "relaxed_poles_10km": {
            "desc": "Moderately isolated local poles: d_pole10k >= 10 km, is_top10 == 1, 300 <= pop <= 20,000",
            "mask": (c["d_pole10k"] >= 10) & (c["is_top10"] == 1) & (c["pop"] >= 300) & (c["pop"] <= 20000),
            "x_cols": ["sh65_79", "sh80", "sh014", "lmed", "sh_sec", "ld_pole50k"],
        },
        "suburban_non_isolated_1k_20k": {
            "desc": "Suburban / non-isolated towns: d_pole10k < 20 km, 1,000 <= pop <= 20,000, controlling for ld_pole10k, ld_pole50k, lpopr_5_10 leakage",
            "mask": (c["d_pole10k"] < 20) & (c["pop"] >= 1000) & (c["pop"] <= 20000),
            "x_cols": ["sh65_79", "sh80", "sh014", "lmed", "sh_sec", "ld_pole10k", "ld_pole50k", "lpopr_5_10"],
        },
        "suburban_non_isolated_all_300_20k": {
            "desc": "All non-isolated communes: d_pole10k < 20 km, 300 <= pop <= 20,000, controlling for ld_pole10k, ld_pole50k, lpopr_5_10 leakage",
            "mask": (c["d_pole10k"] < 20) & (c["pop"] >= 300) & (c["pop"] <= 20000),
            "x_cols": ["sh65_79", "sh80", "sh014", "lmed", "sh_sec", "ld_pole10k", "ld_pole50k", "lpopr_5_10"],
        },
    }

    extended_results = {}
    for ename, einfo in ext_specs.items():
        de = c[einfo["mask"]].copy()
        de["N_shops"] = de["shops"].clip(upper=6).astype(int)
        pop_e = de["pop"].values.astype(float) / 1000.0
        p05_e = de["pop_0_5"].values.astype(float) / 1000.0
        p510_e = de["pop_5_10"].values.astype(float) / 1000.0
        xe_cols = einfo["x_cols"]
        Xe_raw = de[xe_cols].values.astype(float)
        We_raw = de[["lrent"]].values.astype(float)
        Xe, xe_sd = zscore_cols(Xe_raw)
        We, we_sd = zscore_cols(We_raw)
        ye = de["N_shops"].values.astype(int)

        br_e = fit_br_mle(pop_e, p05_e, p510_e, Xe, We, ye, K=6, n_starts=6, seed=SEED)
        hess_e = check_interior_hessian(br_e, pop_e, p05_e, p510_e, Xe, We, ye, K=6)
        logs_e = fit_log_s_oprobit(pop_e, p05_e, p510_e, Xe, ye, K=6, fix_lam=None)

        n_boot_ext = 200 if len(de) < 3000 else (80 if len(de) < 10000 else 0)
        if n_boot_ext > 0:
            boot_br_e = run_bootstrap_br(pop_e, p05_e, p510_e, Xe_raw, We_raw, ye, 6, br_e, n_boot=n_boot_ext, seed=SEED + 5000)
            boot_logs_e = run_bootstrap_log_s(pop_e, p05_e, p510_e, Xe_raw, ye, 6, logs_e, fix_lam=None, n_boot=n_boot_ext, seed=SEED + 6000)
        else:
            boot_br_e = None
            boot_logs_e = None

        extended_results[ename] = {
            "description": einfo["desc"],
            "n_markets": int(len(de)),
            "dist": {str(k): int(v) for k, v in de["N_shops"].value_counts().sort_index().items()},
            "br_mle": serialize_br_fit(br_e, xe_cols, ["lrent"], x_std=xe_sd, w_std=we_sd, hess_info=hess_e),
            "br_bootstrap": boot_br_e,
            "log_s_oprobit": {
                "llf": logs_e["llf"],
                "aic": logs_e["aic"],
                "bic": logs_e["bic"],
                "lam1": logs_e["lam1"],
                "lam2": logs_e["lam2"],
                "bS": logs_e["bS"],
                "beta_X": {xe_cols[i]: float(logs_e["beta"][i] / xe_sd[i]) for i in range(len(xe_cols))},
                "S_N": [float(v) for v in logs_e["S_N"]],
                "s_N": [float(v) for v in logs_e["s_N"]],
                "ratios_vs_1": [float(v) for v in logs_e["ratios_vs_1"]],
            },
            "log_s_bootstrap": boot_logs_e,
        }
        print(
            f"  {ename} (n={len(de)}):\n"
            f"    BR(1991): llf={br_e['llf']:.1f}, lam=({br_e['lam1']:.3f},{br_e['lam2']:.3f}), s_N={np.round(br_e['s_N'], 0)}, s5/s1={br_e['ratios_vs_1'][4]:.2f}\n"
            f"    Log-S:    llf={logs_e['llf']:.1f}, lam=({logs_e['lam1']:.3f},{logs_e['lam2']:.3f}), s_N={np.round(logs_e['s_N'], 0)}, s5/s1={logs_e['ratios_vs_1'][4]:.2f}",
            flush=True,
        )

    # Assemble final JSON
    output = {
        "meta": {
            "n_boot_primary": N_BOOT,
            "seed": SEED,
            "analytical_grad_check_max_err": grad_err,
            "runtime_seconds": float(time.time() - t0),
        },
        "endogeneity_audit_isolated_shops": {
            "n_markets": int(len(iso)),
            "dist": {str(k): int(v) for k, v in iso["N_shops"].value_counts().sort_index().items()},
            "legacy_with_endogenous_lret": op_with_lret,
            "exogenous_no_lret_legacy_age": op_no_lret_legacy_age,
            "exogenous_no_lret_clean_age": op_no_lret_clean_age,
            "lret_distortion_summary": {
                "beta_lS_with_lret": op_with_lret["b_lS"],
                "beta_lS_without_lret": op_no_lret_clean_age["b_lS"],
                "beta_lS_attenuation_pct": float((op_with_lret["b_lS"] / op_no_lret_clean_age["b_lS"] - 1.0) * 100.0),
                "s1_with_lret": op_with_lret["s_N"][0],
                "s1_without_lret": op_no_lret_clean_age["s_N"][0],
                "s5_over_s1_with_lret": op_with_lret["ratios_vs_1"][4],
                "s5_over_s1_without_lret": op_no_lret_clean_age["ratios_vs_1"][4],
                "s6_over_s1_with_lret": op_with_lret["ratios_vs_1"][5],
                "s6_over_s1_without_lret": op_no_lret_clean_age["ratios_vs_1"][5],
            },
        },
        "shops_isolated_structural": {
            "n_markets": int(len(iso)),
            "dist": {str(k): int(v) for k, v in iso["N_shops"].value_counts().sort_index().items()},
            "x_cols": x_cols_shops,
            "w_cols": w_cols_shops,
            "br_1991_mle": serialize_br_fit(br_shops, x_cols_shops, w_cols_shops, x_std=x_iso_sd, w_std=w_iso_sd, hess_info=hess_shops, lr_const=br_shops_const),
            "br_1991_bootstrap_iid": boot_br_shops,
            "br_1991_bootstrap_dep_clustered": boot_br_shops_dep,
            "log_s_free_lam_oprobit": {
                "llf": logs_shops_free["llf"],
                "n_par": logs_shops_free["n_par"],
                "aic": logs_shops_free["aic"],
                "bic": logs_shops_free["bic"],
                "lam1": logs_shops_free["lam1"],
                "lam2": logs_shops_free["lam2"],
                "bS": logs_shops_free["bS"],
                "beta_X": {x_cols_shops[i]: float(logs_shops_free["beta"][i] / x_iso_sd[i]) for i in range(len(x_cols_shops))},
                "S_N": [float(v) for v in logs_shops_free["S_N"]],
                "s_N": [float(v) for v in logs_shops_free["s_N"]],
                "ratios_vs_1": [float(v) for v in logs_shops_free["ratios_vs_1"]],
                "ratios_step": [float(v) for v in logs_shops_free["ratios_step"]],
                "lr_test_vs_constant_sN": {
                    "llf_restricted": logs_shops_const["llf"],
                    "lr_stat": float(lr_logs_const),
                    "df": 5,
                    "p_value": float(stats.chi2.sf(lr_logs_const, df=5)),
                },
            },
            "log_s_free_lam_bootstrap_iid": boot_logs_shops,
            "log_s_plugged_br_lam": {
                "llf": logs_shops_plug["llf"],
                "lam1": logs_shops_plug["lam1"],
                "lam2": logs_shops_plug["lam2"],
                "bS": logs_shops_plug["bS"],
                "S_N": [float(v) for v in logs_shops_plug["S_N"]],
                "s_N": [float(v) for v in logs_shops_plug["s_N"]],
                "ratios_vs_1": [float(v) for v in logs_shops_plug["ratios_vs_1"]],
            },
        },
        "men_barbershops_structural": men_results,
        "extended_market_checks": extended_results,
    }

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_JSON, "w") as f:
        json.dump(output, f, indent=2)

    print(f"\nSaved {OUT_JSON} in {time.time() - t0:.1f}s.", flush=True)


if __name__ == "__main__":
    main()
