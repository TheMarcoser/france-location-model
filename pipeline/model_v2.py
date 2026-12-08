"""
Pillar 2: Upgraded Spatial, Multilevel, Count & Regime Econometrics (model_v2.py)

Fixes and upgrades the town-level salon density model on French communes
(main sample: pop >= 5,000, n = 2,198; plus full 34,770-commune audit):
  1. Mutually exclusive age brackets (sh014, sh1524, sh65_79, sh80; ref: 25-64)
     fixing nested age collinearity (VIF 17.1 -> 7.6; 80+ VIF 9.1 -> 4.1).
  2. All three dependent variables estimated separately: bpe, shops, men.
  3. Leak-free validation splits: LODO CV (96 départements), Leave-One-AAV-Out
     CV (481 AAVs), and Within-France 5-fold Stratified-by-Département CV.
  4. Honest spatial inference: HC1, département-clustered, Conley Spatial HAC
     (Bartlett 30 km & 50 km), exact ML SEM, SAR, SLX, SDEM, plus explicit
     demonstration/quantification of target leakage in legacy OLS `lagy`.
  5. Multilevel REML/EB random intercepts (dep_code, AAV_CODE, crossed) and
     Universal Kriging (Spatial GP) evaluated strictly inside each CV fold.
  6. Count models (exact ML Negative Binomial NB2, Quasi-Poisson, LightGBM)
     and Duan smearing back-transformation audit on count & density scales.
  7. Non-linearity (natural cubic splines on hs_shops, lfood, lpop) and
     urban/rural regime heterogeneity (Chow & robust Wald tests + LODO CV).

Outputs:
  - data/derived/model/model_v2_results.json
  - data/derived/model/towns_v2.parquet
"""

import json
import os
import time
import warnings
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
import statsmodels.api as sm
from patsy import dmatrix
from scipy import linalg, optimize, sparse, special, stats
from scipy.sparse.linalg import splu
from scipy.spatial import cKDTree
from sklearn.model_selection import GroupKFold, LeaveOneGroupOut
from statsmodels.stats.outliers_influence import variance_inflation_factor

warnings.filterwarnings("ignore")

ROOT = Path(".")
DATA_PATH = ROOT / "data/derived/model/model_data.pkl"
OUT_JSON = ROOT / "data/derived/model/model_v2_results.json"
OUT_PARQUET = ROOT / "data/derived/model/towns_v2.parquet"

X_OLD = [
    "hs_shops", "lfood", "sh014", "sh1524", "sh65", "sh80",
    "sh_imm", "sh_nocar", "sh_sec", "ljpr", "ltour",
    "ld_pole50k", "is_top10", "cadres_10", "lpop",
]

X_SLIM = [
    "hs_shops", "lfood", "sh014", "sh1524", "sh65_79", "sh80",
    "sh_imm", "sh_nocar", "sh_sec", "ljpr", "ltour",
    "ld_pole50k", "is_top10", "cadres_10", "lpop",
]

BASE_BLOCKS = {
    "pop": ["lpop"],
    "people": [
        "sh014", "sh1524", "sh65_79", "sh80", "male2064", "cadres", "ouvriers",
        "lmed", "pov", "movers", "sh_nocar", "sh_sec", "sh_appt", "sh_imm",
        "ljpr", "ltour", "lrent", "sh65_10", "lmed_10", "cadres_10",
    ],
    "place": [
        "sh014", "sh1524", "sh65_79", "sh80", "male2064", "cadres", "ouvriers",
        "lmed", "pov", "movers", "sh_nocar", "sh_sec", "sh_appt", "sh_imm",
        "ljpr", "ltour", "lrent", "lpop", "lpopr_0_2", "lpopr_2_5",
        "lpopr_5_10", "lpopr_10_20", "ld_pole50k", "is_top10",
        "sh65_10", "lmed_10", "cadres_10",
    ],
    "full_slim": X_SLIM,
}

DVS = {
    "bpe": "All hairdressers incl. home (INSEE BPE 2025)",
    "shops": "Physical brick-and-mortar salons (SIRENE May 2026)",
    "men": "Men's barbershops, by name (SIRENE May 2026)",
}


def make_display_name(df: pd.DataFrame) -> pd.Series:
    arrn = {"751": "Paris", "6938": "Lyon", "132": "Marseille"}
    names = []
    for com, std in zip(df["com"].astype(str), df["nom_standard"].astype(str)):
        out = std
        for prefix, city in arrn.items():
            if (
                com.startswith(prefix)
                and com not in ("75056", "69123", "13055")
                and not (prefix == "132" and com == "13200")
            ):
                num = int(com[-2:])
                out = f"{city} {num}{'er' if num == 1 else 'e'}"
                break
        names.append(out)
    return pd.Series(names, index=df.index)


def r2_score_np(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    ss_res = np.sum((y_true - y_pred) ** 2)
    ss_tot = np.sum((y_true - np.mean(y_true)) ** 2)
    return float(1.0 - ss_res / ss_tot)


def rmse_np(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    return float(np.sqrt(np.mean((y_true - y_pred) ** 2)))


def mae_np(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    return float(np.mean(np.abs(y_true - y_pred)))


def poisson_deviance_explained(y_true: np.ndarray, mu: np.ndarray) -> float:
    y = np.asarray(y_true, dtype=float)
    m = np.clip(np.asarray(mu, dtype=float), 1e-9, None)
    ybar = np.clip(np.mean(y), 1e-9, None)
    dev = 2.0 * np.sum(np.where(y > 0, y * np.log(np.where(y > 0, y, 1.0) / m), 0.0) - (y - m))
    dev0 = 2.0 * np.sum(np.where(y > 0, y * np.log(np.where(y > 0, y, 1.0) / ybar), 0.0) - (y - ybar))
    return float(1.0 - dev / dev0)


def build_within_france_folds(dep_codes: np.ndarray, n_splits: int = 5, seed: int = 42):
    """Deterministic stratified-by-département CV folds (handles tiny deps cleanly)."""
    rng = np.random.default_rng(seed)
    n = len(dep_codes)
    fold_ids = np.full(n, -1, dtype=int)
    # Assign within each département in shuffled round-robin; tiny deps get staggered starts
    offset = 0
    for dep in sorted(pd.unique(dep_codes)):
        idx = np.where(dep_codes == dep)[0]
        perm = rng.permutation(idx)
        for j, i in enumerate(perm):
            fold_ids[i] = (offset + j) % n_splits
        offset = (offset + len(perm)) % n_splits
    splits = []
    for f in range(n_splits):
        te = np.where(fold_ids == f)[0]
        tr = np.where(fold_ids != f)[0]
        splits.append((tr, te))
    return splits, fold_ids


def build_knn_weights(coords: np.ndarray, k: int = 8):
    """Row-normalized k-nearest-neighbour sparse weight matrix (n x n)."""
    n = len(coords)
    tree = cKDTree(coords)
    _, nb = tree.query(coords, k=k + 1)
    rows = np.repeat(np.arange(n), k)
    cols = nb[:, 1:].ravel()
    data = np.full(n * k, 1.0 / k, dtype=float)
    W = sparse.csc_matrix((data, (rows, cols)), shape=(n, n))
    return W, nb[:, 1:]


def morans_i(resid: np.ndarray, W: sparse.spmatrix, n_perm: int = 499, seed: int = 42):
    """Global Moran's I for row-normalized W (S0 = n), with permutation test."""
    n = len(resid)
    z = resid - resid.mean()
    denom = float(np.dot(z, z))
    Wz = W.dot(z)
    I_obs = float(np.dot(z, Wz) / denom)  # since S0 = n for row-normalized W
    rng = np.random.default_rng(seed)
    perm_I = np.empty(n_perm)
    for b in range(n_perm):
        zp = rng.permutation(z)
        perm_I[b] = np.dot(zp, W.dot(zp)) / denom
    p_two = float((np.sum(np.abs(perm_I) >= abs(I_obs)) + 1) / (n_perm + 1))
    p_one = float((np.sum(perm_I >= I_obs) + 1) / (n_perm + 1))
    z_score = float((I_obs - perm_I.mean()) / (perm_I.std(ddof=1) + 1e-12))
    return {
        "moran_i": I_obs,
        "z_perm": z_score,
        "p_perm_one_sided": p_one,
        "p_perm_two_sided": p_two,
        "perm_mean": float(perm_I.mean()),
        "perm_max": float(perm_I.max()),
    }


def conley_se(X: np.ndarray, resid: np.ndarray, coords: np.ndarray, cutoff_km: float):
    """
    Conley (1999) Spatial HAC standard errors with Bartlett kernel
    K(d) = max(0, 1 - d / cutoff_km) on Lambert-93 km coordinates.
    """
    n, k = X.shape
    tree = cKDTree(coords)
    # Sparse pairwise distance matrix up to cutoff_km (includes 0 on diagonal)
    D_sp = tree.sparse_distance_matrix(tree, max_distance=cutoff_km, output_type="coo_matrix")
    weights = 1.0 - (D_sp.data / cutoff_km)
    K_mat = sparse.csr_matrix((weights, (D_sp.row, D_sp.col)), shape=(n, n))
    # Ensure diagonal is strictly 1.0 (cKDTree includes (i, i) with d=0 -> w=1)
    K_mat.setdiag(1.0)
    Xe = X * resid[:, None]
    meat = Xe.T @ (K_mat @ Xe)
    meat = 0.5 * (meat + meat.T)
    # Small-sample degree-of-freedom adjustment n / (n - k) matching HC1 convention
    dof = n / (n - k)
    XtX_inv = np.linalg.inv(X.T @ X)
    V = dof * (XtX_inv @ meat @ XtX_inv)
    # Verify PSD; if tiny numerical negative eigenvalue from 2D Bartlett, report & clip
    eigvals = np.linalg.eigvalsh(V)
    min_eig = float(eigvals.min())
    if min_eig < 0:
        eigvals_clipped = np.maximum(eigvals, 1e-12)
        _, eigvecs = np.linalg.eigh(V)
        V = eigvecs @ np.diag(eigvals_clipped) @ eigvecs.T
    se = np.sqrt(np.diag(V))
    return se, V, min_eig


def fit_sem_ml(X: np.ndarray, y: np.ndarray, W: sparse.csc_matrix, eigs_W: np.ndarray):
    """
    Exact Maximum Likelihood Spatial Error Model (SEM):
      y = X beta + u,  u = lam W u + eps,  eps ~ N(0, sigma^2 I)
    Uses exact eigenvalues of W for log|I - lam W| (cross-checked via sparse LU).
    """
    n, k = X.shape
    I_sp = sparse.eye(n, format="csc")
    lam_lo = max(-0.99, float(1.0 / eigs_W.real.min()) + 0.02) if eigs_W.real.min() < 0 else -0.99
    lam_hi = 0.98

    def neg_cll(lam):
        A = I_sp - lam * W
        yt = A.dot(y)
        Xt = A.dot(X)
        beta, _, _, _ = np.linalg.lstsq(Xt, yt, rcond=None)
        e = yt - Xt @ beta
        s2 = np.dot(e, e) / n
        # Exact log determinant via eigenvalues (real part of sum log(1 - lam*w))
        logdet = float(np.sum(np.log(np.abs(1.0 - lam * eigs_W))))
        ll = -0.5 * n * (np.log(2.0 * np.pi) + np.log(s2) + 1.0) + logdet
        return -ll

    opt = optimize.minimize_scalar(neg_cll, bounds=(lam_lo, lam_hi), method="bounded", options={"xatol": 1e-7})
    lam = float(opt.x)
    A = I_sp - lam * W
    yt = A.dot(y)
    Xt = A.dot(X)
    XtX_inv = np.linalg.inv(Xt.T @ Xt)
    beta = XtX_inv @ (Xt.T @ yt)
    eps = yt - Xt @ beta  # spatially filtered innovations
    u = y - X @ beta      # raw spatial error
    s2 = float(np.dot(eps, eps) / n)

    # Cross-check logdet with sparse LU
    lu = splu(A)
    logdet_lu = float(np.sum(np.log(np.abs(lu.U.diagonal()))))
    logdet_eig = float(np.sum(np.log(np.abs(1.0 - lam * eigs_W))))
    ll = float(-0.5 * n * (np.log(2.0 * np.pi) + np.log(s2) + 1.0) + logdet_lu)

    # Exact Fisher Information Matrix for (beta, s2, lam) — Anselin (1988)
    # In SEM, beta is block-diagonal with (s2, lam)
    se_beta = np.sqrt(np.diag(s2 * XtX_inv))
    # Compute G = W (I - lam W)^{-1} via dense solve (n=2198 takes ~0.15s)
    # Since A is sparse, solve A.T Z = W.T -> G = Z.T
    A_dense = A.toarray()
    W_dense = W.toarray()
    G = linalg.solve(A_dense.T, W_dense.T).T
    tr_G = float(np.trace(G))
    tr_G2 = float(np.sum(G * G.T))
    tr_GtG = float(np.sum(G * G))
    I_ll = tr_GtG + tr_G2
    I_ls = tr_G / s2
    I_ss = n / (2.0 * s2 * s2)
    info_2x2 = np.array([[I_ll, I_ls], [I_ls, I_ss]])
    cov_2x2 = np.linalg.inv(info_2x2)
    se_lam = float(np.sqrt(cov_2x2[0, 0]))

    # OLS log-likelihood for LR test
    b_ols = np.linalg.lstsq(X, y, rcond=None)[0]
    e_ols = y - X @ b_ols
    s2_ols = float(np.dot(e_ols, e_ols) / n)
    ll_ols = float(-0.5 * n * (np.log(2.0 * np.pi) + np.log(s2_ols) + 1.0))
    lr_stat = float(2.0 * (ll - ll_ols))
    lr_p = float(stats.chi2.sf(max(lr_stat, 0.0), df=1))

    return {
        "lam": lam,
        "se_lam": se_lam,
        "z_lam": float(lam / se_lam),
        "p_lam": float(2.0 * stats.norm.sf(abs(lam / se_lam))),
        "sigma2": s2,
        "beta": beta,
        "se_beta": se_beta,
        "t_beta": beta / se_beta,
        "p_beta": 2.0 * stats.norm.sf(np.abs(beta / se_beta)),
        "ll": ll,
        "ll_ols": ll_ols,
        "lr_stat": lr_stat,
        "lr_p": lr_p,
        "aic": float(2 * (k + 2) - 2 * ll),
        "bic": float(np.log(n) * (k + 2) - 2 * ll),
        "logdet_diff_lu_eig": abs(logdet_lu - logdet_eig),
        "eps_filtered": eps,
        "u_raw": u,
    }


def fit_sar_ml(X: np.ndarray, y: np.ndarray, W: sparse.csc_matrix, eigs_W: np.ndarray):
    """
    Exact Maximum Likelihood Spatial Lag Model (SAR):
      y = rho W y + X beta + eps,  eps ~ N(0, sigma^2 I)
    Computes exact concentrated MLE, Anselin (1988) asymptotic SEs, and
    LeSage & Pace (2009) direct / indirect / total average impacts.
    """
    n, k = X.shape
    I_sp = sparse.eye(n, format="csc")
    Wy = W.dot(y)
    XtX_inv = np.linalg.inv(X.T @ X)
    b0 = XtX_inv @ (X.T @ y)
    bL = XtX_inv @ (X.T @ Wy)
    e0 = y - X @ b0
    eL = Wy - X @ bL

    rho_lo = max(-0.99, float(1.0 / eigs_W.real.min()) + 0.02) if eigs_W.real.min() < 0 else -0.99
    rho_hi = 0.98

    def neg_cll(rho):
        e = e0 - rho * eL
        s2 = np.dot(e, e) / n
        logdet = float(np.sum(np.log(np.abs(1.0 - rho * eigs_W))))
        ll = -0.5 * n * (np.log(2.0 * np.pi) + np.log(s2) + 1.0) + logdet
        return -ll

    opt = optimize.minimize_scalar(neg_cll, bounds=(rho_lo, rho_hi), method="bounded", options={"xatol": 1e-7})
    rho = float(opt.x)
    beta = b0 - rho * bL
    eps = e0 - rho * eL
    s2 = float(np.dot(eps, eps) / n)
    A = I_sp - rho * W
    lu = splu(A)
    logdet_lu = float(np.sum(np.log(np.abs(lu.U.diagonal()))))
    ll = float(-0.5 * n * (np.log(2.0 * np.pi) + np.log(s2) + 1.0) + logdet_lu)

    # Full Fisher Information Matrix for (beta, rho, sigma^2) — Anselin (1988)
    A_dense = A.toarray()
    W_dense = W.toarray()
    A_inv = linalg.inv(A_dense)
    G = W_dense @ A_inv
    G_Xb = G @ (X @ beta)
    tr_G = float(np.trace(G))
    tr_G2 = float(np.sum(G * G.T))
    tr_GtG = float(np.sum(G * G))

    info = np.zeros((k + 2, k + 2))
    info[:k, :k] = (X.T @ X) / s2
    info[:k, k] = (X.T @ G_Xb) / s2
    info[k, :k] = info[:k, k]
    info[k, k] = tr_G2 + tr_GtG + float(np.dot(G_Xb, G_Xb)) / s2
    info[k, k + 1] = tr_G / s2
    info[k + 1, k] = info[k, k + 1]
    info[k + 1, k + 1] = n / (2.0 * s2 * s2)
    cov = np.linalg.inv(info)
    se_beta = np.sqrt(np.diag(cov)[:k])
    se_rho = float(np.sqrt(cov[k, k]))

    # Average direct, total, indirect scalar multipliers from (I - rho W)^{-1}
    avg_direct_mult = float(np.trace(A_inv) / n)
    avg_total_mult = float(np.sum(A_inv) / n)
    avg_indirect_mult = avg_total_mult - avg_direct_mult

    # OLS log-likelihood for LR test
    s2_ols = float(np.dot(e0, e0) / n)
    ll_ols = float(-0.5 * n * (np.log(2.0 * np.pi) + np.log(s2_ols) + 1.0))
    lr_stat = float(2.0 * (ll - ll_ols))
    lr_p = float(stats.chi2.sf(max(lr_stat, 0.0), df=1))

    return {
        "rho": rho,
        "se_rho": se_rho,
        "z_rho": float(rho / se_rho),
        "p_rho": float(2.0 * stats.norm.sf(abs(rho / se_rho))),
        "sigma2": s2,
        "beta": beta,
        "se_beta": se_beta,
        "ll": ll,
        "lr_stat": lr_stat,
        "lr_p": lr_p,
        "aic": float(2 * (k + 2) - 2 * ll),
        "bic": float(np.log(n) * (k + 2) - 2 * ll),
        "avg_direct_mult": avg_direct_mult,
        "avg_indirect_mult": avg_indirect_mult,
        "avg_total_mult": avg_total_mult,
        "eps": eps,
    }


def fit_reml_random_intercept(X: np.ndarray, y: np.ndarray, groups: np.ndarray):
    """
    Exact REML random-intercept linear mixed model:
      y_{ig} = X_{ig} beta + u_g + eps_{ig},  u_g ~ N(0, tau2),  eps ~ N(0, sig2)
    Fast O(n * p^2) closed-form block-diagonal Woodbury inversion per group.
    Returns exact REML variance components, GLS beta, and group BLUPs.
    """
    n, p = X.shape
    uniq, inv_idx = np.unique(groups, return_inverse=True)
    G = len(uniq)
    grp_indices = [np.where(inv_idx == g)[0] for g in range(G)]
    grp_sizes = np.array([len(idx) for idx in grp_indices], dtype=float)

    def neg_reml(log_ratio):
        # r = tau2 / sig2 >= 0; profile out sig2 and beta analytically
        r = np.exp(log_ratio)
        XtViX = np.zeros((p, p))
        XtViy = np.zeros(p)
        logdet_V = 0.0
        for g, idx in enumerate(grp_indices):
            ng = grp_sizes[g]
            Xg = X[idx]
            yg = y[idx]
            w = r / (1.0 + ng * r)
            logdet_V += np.log(1.0 + ng * r)
            sX = Xg.sum(axis=0)
            sy = yg.sum()
            XtViX += Xg.T @ Xg - w * np.outer(sX, sX)
            XtViy += Xg.T @ yg - w * sX * sy
        L_x = linalg.cho_factor(XtViX)
        beta = linalg.cho_solve(L_x, XtViy)
        logdet_XtViX = 2.0 * np.sum(np.log(np.diag(L_x[0])))
        # Compute quad form e' V^{-1} e
        e = y - X @ beta
        quad = 0.0
        for g, idx in enumerate(grp_indices):
            ng = grp_sizes[g]
            eg = e[idx]
            w = r / (1.0 + ng * r)
            quad += float(np.dot(eg, eg) - w * (eg.sum() ** 2))
        sig2 = quad / (n - p)
        # -2 * REML log-likelihood (up to additive constant)
        return float(0.5 * ((n - p) * np.log(sig2) + logdet_V + logdet_XtViX))

    opt = optimize.minimize_scalar(neg_reml, bounds=(-12.0, 4.0), method="bounded", options={"xatol": 1e-6})
    r_hat = float(np.exp(opt.x)) if opt.x > -11.5 else 0.0

    # Recompute exact GLS beta, sig2, tau2, BLUPs
    XtViX = np.zeros((p, p))
    XtViy = np.zeros(p)
    for g, idx in enumerate(grp_indices):
        ng = grp_sizes[g]
        Xg = X[idx]
        yg = y[idx]
        w = r_hat / (1.0 + ng * r_hat)
        sX = Xg.sum(axis=0)
        sy = yg.sum()
        XtViX += Xg.T @ Xg - w * np.outer(sX, sX)
        XtViy += Xg.T @ yg - w * sX * sy
    beta = linalg.solve(XtViX, XtViy, assume_a="pos")
    e = y - X @ beta
    quad = 0.0
    for g, idx in enumerate(grp_indices):
        ng = grp_sizes[g]
        eg = e[idx]
        w = r_hat / (1.0 + ng * r_hat)
        quad += float(np.dot(eg, eg) - w * (eg.sum() ** 2))
    sig2 = quad / (n - p)
    tau2 = r_hat * sig2
    icc = float(tau2 / (tau2 + sig2)) if (tau2 + sig2) > 0 else 0.0

    blups = {}
    for g, idx in enumerate(grp_indices):
        ng = grp_sizes[g]
        shrink = (ng * r_hat) / (1.0 + ng * r_hat)
        blups[uniq[g]] = float(shrink * e[idx].mean())

    # LR test vs OLS (using ML log-likelihood at REML ratio vs r=0)
    def ml_ll(r):
        XtViX_m = np.zeros((p, p))
        XtViy_m = np.zeros(p)
        ldV = 0.0
        for g, idx in enumerate(grp_indices):
            ng = grp_sizes[g]
            Xg = X[idx]
            yg = y[idx]
            w = r / (1.0 + ng * r)
            ldV += np.log(1.0 + ng * r)
            sX = Xg.sum(axis=0)
            sy = yg.sum()
            XtViX_m += Xg.T @ Xg - w * np.outer(sX, sX)
            XtViy_m += Xg.T @ yg - w * sX * sy
        b = linalg.solve(XtViX_m, XtViy_m, assume_a="pos")
        em = y - X @ b
        q = sum(float(np.dot(em[idx], em[idx]) - (r / (1.0 + grp_sizes[g] * r)) * (em[idx].sum() ** 2))
                for g, idx in enumerate(grp_indices))
        s2m = q / n
        return float(-0.5 * (n * np.log(2.0 * np.pi) + n * np.log(s2m) + ldV + n))

    lr_stat = max(0.0, 2.0 * (ml_ll(r_hat) - ml_ll(0.0)))
    # Boundary mixture 0.5 * chi2(0) + 0.5 * chi2(1)
    lr_p = float(0.5 * stats.chi2.sf(lr_stat, df=1)) if lr_stat > 0 else 1.0

    return {
        "beta": beta,
        "sig2": float(sig2),
        "tau2": float(tau2),
        "icc": icc,
        "blups": blups,
        "n_groups": int(G),
        "lr_stat": float(lr_stat),
        "lr_p": lr_p,
    }


def fit_crossed_eb_intercepts(X: np.ndarray, y: np.ndarray, g1: np.ndarray, g2: np.ndarray, n_iter: int = 12):
    """
    Crossed/nested Empirical Bayes random intercepts (dep_code + AAV_CODE) via
    exact sparse Henderson Mixed Model Equations with Henderson Method-3 / EM
    variance component updates. Fast and strictly leak-free inside CV folds.
    """
    n, p = X.shape
    u1, i1 = np.unique(g1, return_inverse=True)
    u2, i2 = np.unique(g2, return_inverse=True)
    G1, G2 = len(u1), len(u2)
    Z1 = sparse.csc_matrix((np.ones(n), (np.arange(n), i1)), shape=(n, G1))
    Z2 = sparse.csc_matrix((np.ones(n), (np.arange(n), i2)), shape=(n, G2))

    # Initialize from OLS
    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    r = y - X @ beta
    var_tot = float(np.var(r))
    tau1 = 0.08 * var_tot
    tau2 = 0.08 * var_tot
    sig2 = 0.84 * var_tot

    X_sp = sparse.csc_matrix(X)
    M = sparse.hstack([X_sp, Z1, Z2], format="csc")
    MtM = (M.T @ M).toarray()
    Mty = M.T @ y

    for _ in range(n_iter):
        lam1 = sig2 / max(tau1, 1e-8)
        lam2 = sig2 / max(tau2, 1e-8)
        C = MtM.copy()
        C[p:p + G1, p:p + G1] += np.diag(np.full(G1, lam1))
        C[p + G1:, p + G1:] += np.diag(np.full(G2, lam2))
        sol = linalg.solve(C, Mty, assume_a="pos")
        C_inv = linalg.inv(C)
        beta = sol[:p]
        b1 = sol[p:p + G1]
        b2 = sol[p + G1:]
        resid = y - X @ beta - Z1.dot(b1) - Z2.dot(b2)
        # EM/REML variance component updates
        tr1 = float(np.trace(C_inv[p:p + G1, p:p + G1]))
        tr2 = float(np.trace(C_inv[p + G1:, p + G1:]))
        tau1 = max(1e-8, float((np.dot(b1, b1) + sig2 * tr1) / G1))
        tau2 = max(1e-8, float((np.dot(b2, b2) + sig2 * tr2) / G2))
        # Effective degrees of freedom
        df_eff = n - p - (G1 - lam1 * tr1) - (G2 - lam2 * tr2)
        sig2 = max(1e-8, float(np.dot(resid, resid) / max(df_eff, 1.0)))

    tot = tau1 + tau2 + sig2
    return {
        "beta": beta,
        "tau_dep": float(tau1),
        "tau_aav": float(tau2),
        "sig2": float(sig2),
        "icc_dep": float(tau1 / tot),
        "icc_aav": float(tau2 / tot),
        "icc_total": float((tau1 + tau2) / tot),
        "blups_dep": {u1[i]: float(b1[i]) for i in range(G1)},
        "blups_aav": {u2[i]: float(b2[i]) for i in range(G2)},
    }


def matern32_kernel(D: np.ndarray, sig2_s: float, ell: float) -> np.ndarray:
    s = np.sqrt(3.0) * D / ell
    return sig2_s * (1.0 + s) * np.exp(-s)


def exp_kernel(D: np.ndarray, sig2_s: float, ell: float) -> np.ndarray:
    return sig2_s * np.exp(-D / ell)


def fit_universal_kriging_hyperparams(
    X: np.ndarray, y: np.ndarray, D: np.ndarray,
    kernel: str = "matern32", subsample_n: int = None, seed: int = 42,
):
    """
    Exact REML-GLS Universal Kriging hyperparameter estimation:
      y = X beta + z(s) + eps,  Cov(z + eps) = K(D; sig2_s, ell) + sig2_n I
    Maximizes exact restricted marginal log-likelihood (REML) over
    (log(sig2_s / sig2_n), log(ell)), profiling out sig2_n and beta_GLS!
    If subsample_n is provided and < len(y), optimizes the 2 hyperparameters
    on a deterministic subsample of size subsample_n (O(m^3) speedup), while
    final GLS/variance reporting or prediction uses the full training matrix.
    """
    n_full, p = X.shape
    kfn = matern32_kernel if kernel == "matern32" else exp_kernel

    if subsample_n is not None and subsample_n < n_full:
        rng = np.random.default_rng(seed)
        sub = np.sort(rng.choice(n_full, size=subsample_n, replace=False))
        X_opt, y_opt, D_opt = X[sub], y[sub], D[np.ix_(sub, sub)]
    else:
        X_opt, y_opt, D_opt = X, y, D
    n_opt = len(y_opt)

    def neg_reml(theta):
        log_ratio, log_ell = theta
        if not (-6.0 <= log_ratio <= 3.0) or not (np.log(2.0) <= log_ell <= np.log(300.0)):
            return 1e12
        ratio = np.exp(log_ratio)
        ell = np.exp(log_ell)
        C = kfn(D_opt, ratio, ell)
        C[np.diag_indices(n_opt)] += 1.0
        try:
            L = linalg.cho_factor(C)
        except linalg.LinAlgError:
            return 1e12
        logdet_C = 2.0 * np.sum(np.log(np.diag(L[0])))
        CiX = linalg.cho_solve(L, X_opt)
        Ciy = linalg.cho_solve(L, y_opt)
        XtCiX = X_opt.T @ CiX
        try:
            Lx = linalg.cho_factor(XtCiX)
        except linalg.LinAlgError:
            return 1e12
        beta = linalg.cho_solve(Lx, X_opt.T @ Ciy)
        logdet_XtCiX = 2.0 * np.sum(np.log(np.diag(Lx[0])))
        e = y_opt - X_opt @ beta
        quad = float(np.dot(e, linalg.cho_solve(L, e)))
        sig2_n = max(quad / (n_opt - p), 1e-12)
        return float(0.5 * ((n_opt - p) * np.log(sig2_n) + logdet_C + logdet_XtCiX))

    if subsample_n is None and n_full > 600:
        # Optimize 2D (ratio, ell) on fast 550-town subsample, then compute exact full-sample REML & GLS
        sub_res = fit_universal_kriging_hyperparams(X, y, D, kernel=kernel, subsample_n=550, seed=seed)
        ratio = sub_res["ratio"]
        ell = sub_res["ell_km"]
        full_neg_reml = neg_reml(np.array([np.log(ratio), np.log(ell)]))
    else:
        res = optimize.minimize(
            neg_reml,
            x0=np.array([np.log(0.3), np.log(35.0)]),
            method="Nelder-Mead",
            options={"maxfev": 24, "xatol": 0.05, "fatol": 0.05},
        )
        ratio = float(np.exp(np.clip(res.x[0], -6.0, 3.0)))
        ell = float(np.exp(np.clip(res.x[1], np.log(2.0), np.log(300.0))))
        full_neg_reml = float(res.fun)

    if subsample_n is not None:
        return {
            "kernel": kernel,
            "ratio": ratio,
            "ell_km": ell,
            "spatial_share": float(ratio / (1.0 + ratio)),
            "neg_reml_sub": full_neg_reml,
        }

    # Final exact full-sample GLS & variance estimates
    C = kfn(D, ratio, ell)
    C[np.diag_indices(n_full)] += 1.0
    L = linalg.cho_factor(C)
    CiX = linalg.cho_solve(L, X)
    Ciy = linalg.cho_solve(L, y)
    beta = linalg.solve(X.T @ CiX, X.T @ Ciy, assume_a="pos")
    e = y - X @ beta
    quad = float(np.dot(e, linalg.cho_solve(L, e)))
    sig2_n = float(quad / (n_full - p))
    sig2_s = float(ratio * sig2_n)
    return {
        "kernel": kernel,
        "ratio": ratio,
        "ell_km": ell,
        "sig2_s": sig2_s,
        "sig2_n": sig2_n,
        "spatial_share": float(sig2_s / (sig2_s + sig2_n)),
        "beta_gls": beta,
        "neg_reml": full_neg_reml,
    }


def predict_universal_kriging(
    X_tr: np.ndarray, y_tr: np.ndarray, D_tr: np.ndarray,
    X_te: np.ndarray, D_te_tr: np.ndarray,
    ratio: float, ell: float, kernel: str = "matern32",
):
    """Exact Universal Kriging BLUP prediction given (ratio, ell)."""
    kfn = matern32_kernel if kernel == "matern32" else exp_kernel
    n_tr = len(y_tr)
    C = kfn(D_tr, ratio, ell)
    C[np.diag_indices(n_tr)] += 1.0
    L = linalg.cho_factor(C)
    CiX = linalg.cho_solve(L, X_tr)
    Ciy = linalg.cho_solve(L, y_tr)
    beta = linalg.solve(X_tr.T @ CiX, X_tr.T @ Ciy, assume_a="pos")
    resid_tr = y_tr - X_tr @ beta
    alpha = linalg.cho_solve(L, resid_tr)
    K_cross = kfn(D_te_tr, ratio, ell)
    return X_te @ beta + K_cross @ alpha


def build_reml_projection(X: np.ndarray, D: np.ndarray, ratio: float, ell: float, kernel: str = "matern32"):
    """Precompute REML projection matrix P = C^{-1} - C^{-1}X(X'C^{-1}X)^{-1}X'C^{-1} for exact Dubrule (1983) block-LOO."""
    kfn = matern32_kernel if kernel == "matern32" else exp_kernel
    n = len(X)
    C = kfn(D, ratio, ell)
    C[np.diag_indices(n)] += 1.0
    L = linalg.cho_factor(C)
    C_inv = linalg.cho_solve(L, np.eye(n))
    CiX = C_inv @ X
    XtCiX_inv = linalg.inv(X.T @ CiX)
    P = C_inv - CiX @ XtCiX_inv @ CiX.T
    return 0.5 * (P + P.T)


def dubrule_block_loo(P: np.ndarray, Py: np.ndarray, y: np.ndarray, te: np.ndarray) -> np.ndarray:
    """Exact Leave-Block-Out Universal Kriging prediction: y_T - P_TT^{-1} (P y)_T."""
    P_tt = P[np.ix_(te, te)]
    return y[te] - linalg.solve(P_tt, Py[te], assume_a="pos")


def fit_nb2_profile_mle(X: np.ndarray, cnt: np.ndarray, offset: np.ndarray):
    """
    Exact NB2 Maximum Likelihood via profile likelihood over log(alpha),
    using IRLS/GLM for beta(alpha) at each alpha. Guaranteed convergence
    and exact ML dispersion alpha (instead of hardcoded alpha=0.05).
    """
    y = np.asarray(cnt, dtype=float)
    off = np.asarray(offset, dtype=float)

    def nb2_ll(alpha):
        try:
            m = sm.GLM(y, X, family=sm.families.NegativeBinomial(alpha=alpha), offset=off).fit(maxiter=100)
            mu = np.clip(m.mu, 1e-12, None)
        except Exception:
            return -1e15
        r = 1.0 / alpha
        ll = np.sum(
            special.gammaln(y + r) - special.gammaln(r) - special.gammaln(y + 1.0)
            + r * np.log(r / (r + mu)) + y * np.log(mu / (r + mu))
        )
        return float(ll)

    opt = optimize.minimize_scalar(
        lambda la: -nb2_ll(np.exp(la)),
        bounds=(-8.0, 2.5),
        method="bounded",
        options={"xatol": 1e-4},
    )
    alpha_hat = float(np.exp(opt.x))
    glm_fit = sm.GLM(y, X, family=sm.families.NegativeBinomial(alpha=alpha_hat), offset=off).fit(maxiter=200)
    # Approximate SE of log(alpha) from curvature of profile LL
    h = 1e-2
    f0 = -opt.fun
    fp = nb2_ll(np.exp(opt.x + h))
    fm = nb2_ll(np.exp(opt.x - h))
    d2 = (fp - 2 * f0 + fm) / (h * h)
    se_log_alpha = float(np.sqrt(-1.0 / d2)) if d2 < -1e-9 else np.nan
    se_alpha = float(alpha_hat * se_log_alpha) if np.isfinite(se_log_alpha) else np.nan
    return glm_fit, alpha_hat, se_alpha, float(f0)


def _lgbm_chunk(args):
    X_arr, y_log, cnt, off, chunk_splits, params_l2, params_pois = args
    out = []
    for tr, te in chunk_splits:
        m_l2 = lgb.LGBMRegressor(**params_l2)
        m_l2.fit(X_arr[tr], y_log[tr])
        p_log = m_l2.predict(X_arr[te])

        ds_tr = lgb.Dataset(X_arr[tr], label=cnt[tr], init_score=off[tr], free_raw_data=False)
        bst = lgb.train(
            {k: v for k, v in params_pois.items() if k != "n_estimators"},
            ds_tr,
            num_boost_round=params_pois["n_estimators"],
        )
        p_cnt = np.exp(bst.predict(X_arr[te], raw_score=True) + off[te])
        out.append((te, p_log, p_cnt))
    return out


def fit_lgbm_cv(X_df: pd.DataFrame, y_log: np.ndarray, cnt: np.ndarray, pop: np.ndarray, splits):
    """Fit regularized LightGBM on (a) log-density and (b) Poisson count with log(pop) offset."""
    X_arr = X_df.values.astype(float)
    off = np.log(pop / 1000.0)
    pred_log = np.zeros(len(y_log))
    pred_cnt_pois = np.zeros(len(y_log))

    params_l2 = dict(
        objective="regression",
        n_estimators=100,
        learning_rate=0.06,
        num_leaves=15,
        min_child_samples=30,
        max_bin=63,
        subsample=0.8,
        subsample_freq=1,
        colsample_bytree=0.8,
        reg_alpha=0.5,
        reg_lambda=2.0,
        force_col_wise=True,
        random_state=42,
        n_jobs=1,
        verbose=-1,
    )
    params_pois = dict(
        objective="poisson",
        n_estimators=100,
        learning_rate=0.06,
        num_leaves=15,
        min_child_samples=30,
        max_bin=63,
        subsample=0.8,
        subsample_freq=1,
        colsample_bytree=0.8,
        reg_alpha=0.5,
        reg_lambda=2.0,
        force_col_wise=True,
        random_state=42,
        n_jobs=1,
        verbose=-1,
    )

    n_w = min(2, os.cpu_count() or 1)
    if len(splits) >= 10 and n_w > 1:
        mid = len(splits) // 2
        chunks = [splits[:mid], splits[mid:]]
        tasks = [(X_arr, y_log, cnt, off, ch, params_l2, params_pois) for ch in chunks]
        with ProcessPoolExecutor(max_workers=2) as ex:
            for part in ex.map(_lgbm_chunk, tasks):
                for te, p_log, p_cnt in part:
                    pred_log[te] = p_log
                    pred_cnt_pois[te] = p_cnt
    else:
        for te, p_log, p_cnt in _lgbm_chunk((X_arr, y_log, cnt, off, splits, params_l2, params_pois)):
            pred_log[te] = p_log
            pred_cnt_pois[te] = p_cnt

    return pred_log, pred_cnt_pois


def build_natural_spline_basis(x_tr: np.ndarray, x_te: np.ndarray, df: int = 4):
    """
    Exact natural cubic spline basis (Hastie-Tibshirani-Friedman Eq. 5.4)
    with K = df + 1 knots placed at training quantiles (min, interior quantiles, max).
    Strictly fit on training fold; naturally linear beyond boundary knots.
    Returns (B_tr, B_te) of shape (n, df) WITHOUT intercept column (col 0 is linear x).
    """
    knots = np.quantile(x_tr, np.linspace(0.0, 1.0, df + 1))
    K = len(knots)

    def _eval(x):
        x = np.asarray(x, dtype=float)
        cols = [x]
        dk_last = (np.maximum(x - knots[K - 2], 0.0) ** 3 - np.maximum(x - knots[K - 1], 0.0) ** 3) / (
            knots[K - 1] - knots[K - 2] + 1e-12
        )
        for j in range(K - 2):
            dj = (np.maximum(x - knots[j], 0.0) ** 3 - np.maximum(x - knots[K - 1], 0.0) ** 3) / (
                knots[K - 1] - knots[j] + 1e-12
            )
            cols.append(dj - dk_last)
        return np.column_stack(cols)

    return _eval(x_tr), _eval(x_te)


def main():
    t_start = time.time()
    print("=== Pillar 2: model_v2.py ===", flush=True)

    c = pd.read_pickle(DATA_PATH).copy()
    c["hs_shops"] = np.log1p(1000.0 * c["retail"].clip(lower=0) / c["pop"])
    c["sh65_79"] = c["sh65"] - c["sh80"]
    c["name"] = make_display_name(c)

    # Verify exact hs_shops == lret identity
    hs_lret_max_diff = float(np.max(np.abs(c["hs_shops"] - c["lret"])))
    print(f"Loaded {len(c)} communes; max |hs_shops - lret| = {hs_lret_max_diff:.2e}", flush=True)

    t = c[c["pop"] >= 5000].copy().reset_index(drop=True)
    n = len(t)
    t["aav_group"] = np.where(
        t["AAV_CODE"].notna(),
        t["AAV_CODE"].astype(str),
        "NO_AAV_" + t["com"].astype(str),
    )
    t["regime"] = np.where(
        t["gd"].isin([1, 2]),
        "dense_urban",
        np.where(t["gd"].isin([3, 4]), "suburban_intermediate", "rural_small"),
    )

    print(
        f"Main sample (pop>=5000): n={n}, deps={t['dep_code'].nunique()}, "
        f"aavs={t['aav_group'].nunique()}, regimes={t['regime'].value_counts().to_dict()}",
        flush=True,
    )

    # ------------------------------------------------------------------
    # 1. VIF Audit (Age Multicollinearity Fix)
    # ------------------------------------------------------------------
    V_old_mat = sm.add_constant(t[X_OLD].astype(float)).values
    V_new_mat = sm.add_constant(t[X_SLIM].astype(float)).values
    X_no80 = [v for v in X_OLD if v != "sh80"]
    V_no80_mat = sm.add_constant(t[X_no80].astype(float)).values
    V_all_mat = sm.add_constant(c[X_SLIM].astype(float)).values

    vif_old = {X_OLD[i]: float(variance_inflation_factor(V_old_mat, i + 1)) for i in range(len(X_OLD))}
    vif_new = {X_SLIM[i]: float(variance_inflation_factor(V_new_mat, i + 1)) for i in range(len(X_SLIM))}
    vif_no80 = {X_no80[i]: float(variance_inflation_factor(V_no80_mat, i + 1)) for i in range(len(X_no80))}
    vif_all_34k = {X_SLIM[i]: float(variance_inflation_factor(V_all_mat, i + 1)) for i in range(len(X_SLIM))}

    age_corr = t[["sh014", "sh1524", "sh65_79", "sh80", "sh65"]].corr().to_dict()
    print(
        f"VIF fix: max old={max(vif_old.values()):.2f} (sh65={vif_old['sh65']:.2f}, sh80={vif_old['sh80']:.2f}) -> "
        f"max new={max(vif_new.values()):.2f} (sh65_79={vif_new['sh65_79']:.2f}, sh80={vif_new['sh80']:.2f})",
        flush=True,
    )

    # ------------------------------------------------------------------
    # 2. Validation Splits & Spatial Weight Matrix
    # ------------------------------------------------------------------
    dep_arr = t["dep_code"].astype(str).values
    aav_arr = t["aav_group"].astype(str).values
    splits_gkf5 = list(GroupKFold(5).split(t, groups=dep_arr))
    splits_lodo = list(LeaveOneGroupOut().split(t, groups=dep_arr))
    splits_aav = list(LeaveOneGroupOut().split(t, groups=aav_arr))
    splits_wf5, wf_fold_ids = build_within_france_folds(dep_arr, n_splits=5, seed=42)

    coords = t[["x", "y"]].values.astype(float)
    W, nb_idx = build_knn_weights(coords, k=8)
    print("Computing exact eigenvalues of row-normalized k=8 W (2198x2198)...", flush=True)
    eigs_W = np.linalg.eigvals(W.toarray())
    D_mat = np.hypot(coords[:, 0:1] - coords[:, 0:1].T, coords[:, 1:2] - coords[:, 1:2].T)

    # Build exogenous spatial lags WX for SLX / SDEM
    X_raw = t[X_SLIM].astype(float).values
    X_const = np.column_stack([np.ones(n), X_raw])
    col_names = ["const"] + X_SLIM
    WX_raw = W.dot(X_raw)
    X_slx = np.column_stack([np.ones(n), X_raw, WX_raw])
    slx_names = ["const"] + X_SLIM + ["W_" + v for v in X_SLIM]

    # Prepare output parquet dataframe
    out_df = t[
        ["com", "name", "dep_code", "reg_code", "AAV_CODE", "aav_group", "x", "y", "pop", "gd", "regime",
         "bpe", "shops", "men", "home", "retail"] + X_SLIM
    ].copy()
    out_df["wf_fold"] = wf_fold_ids

    results = {
        "meta": {
            "n_towns_5k": int(n),
            "n_communes_all": int(len(c)),
            "n_deps": int(t["dep_code"].nunique()),
            "n_aav_groups": int(t["aav_group"].nunique()),
            "n_lodo_folds": len(splits_lodo),
            "n_aav_folds": len(splits_aav),
            "n_wf_folds": len(splits_wf5),
            "hs_shops_vs_lret_max_abs_diff": hs_lret_max_diff,
            "features_slim": X_SLIM,
            "age_reference_group": "25-64 (sh2539 + sh4054 + sh5564)",
            "regime_counts": t["regime"].value_counts().to_dict(),
        },
        "vif_audit": {
            "old_nested_5k": vif_old,
            "new_exclusive_5k": vif_new,
            "no_sh80_5k": vif_no80,
            "new_exclusive_all_34k": vif_all_34k,
            "age_correlations_5k": age_corr,
            "note": (
                "Replacing nested (sh65, sh80) with mutually exclusive (sh65_79, sh80) "
                "drops the senior VIF from 17.14 to 7.56 and the 80+ VIF from 9.12 to 4.13 "
                "(all VIFs < 8). Residual VIF 5.3-7.6 on sh014/sh65_79 reflects genuine "
                "demographic negative correlation (r = -0.76) between child and retiree shares."
            ),
        },
        "dvs": {},
    }

    # ------------------------------------------------------------------
    # 3. Main Per-DV Econometric Battery (bpe, shops, men)
    # ------------------------------------------------------------------
    pop = t["pop"].values.astype(float)
    off = np.log(pop / 1000.0)

    def ols_cv_preds(X_mat, y_vec, splits):
        pr = np.zeros(len(y_vec))
        for tr, te in splits:
            b = np.linalg.lstsq(X_mat[tr], y_vec[tr], rcond=None)[0]
            pr[te] = X_mat[te] @ b
        return pr

    for dv, dv_label in DVS.items():
        print(f"\n--- Running DV: {dv} ({dv_label}) ---", flush=True)
        cnt = t[dv].values.astype(float)
        y = np.log((cnt + 0.5) / pop * 1000.0)
        out_df[f"y_{dv}"] = y

        # Progressive block OOS R2 under LODO CV & old 5-fold GroupKFold
        block_cv = {}
        for bname, bcols in BASE_BLOCKS.items():
            Xb = np.column_stack([np.ones(n), t[bcols].astype(float).values])
            block_cv[bname] = {
                "gkf5_dep": r2_score_np(y, ols_cv_preds(Xb, y, splits_gkf5)),
                "lodo_dep": r2_score_np(y, ols_cv_preds(Xb, y, splits_lodo)),
                "lo_aav": r2_score_np(y, ols_cv_preds(Xb, y, splits_aav)),
                "wf5_strat_dep": r2_score_np(y, ols_cv_preds(Xb, y, splits_wf5)),
            }

        # Main OLS slim predictions across splits
        pr_gkf5 = ols_cv_preds(X_const, y, splits_gkf5)
        pr_lodo = ols_cv_preds(X_const, y, splits_lodo)
        pr_aav = ols_cv_preds(X_const, y, splits_aav)
        pr_wf5 = ols_cv_preds(X_const, y, splits_wf5)
        out_df[f"oos_lodo_{dv}"] = pr_lodo
        out_df[f"oos_wf_{dv}"] = pr_wf5
        out_df[f"resid_lodo_{dv}"] = y - pr_lodo

        # Full-sample OLS & Honest Inference comparison
        ols_hc1 = sm.OLS(y, X_const).fit(cov_type="HC1")
        ols_dep = sm.OLS(y, X_const).fit(cov_type="cluster", cov_kwds={"groups": dep_arr})
        resid_ols = np.asarray(ols_hc1.resid)
        beta_ols = np.asarray(ols_hc1.params)

        se_hc1 = np.asarray(ols_hc1.bse)
        se_dep = np.asarray(ols_dep.bse)
        se_c30, _, min_eig_30 = conley_se(X_const, resid_ols, coords, cutoff_km=30.0)
        se_c50, _, min_eig_50 = conley_se(X_const, resid_ols, coords, cutoff_km=50.0)

        moran_ols = morans_i(resid_ols, W, n_perm=499, seed=42)

        # Exact ML SEM, SAR, SLX, SDEM
        sem = fit_sem_ml(X_const, y, W, eigs_W)
        moran_sem_eps = morans_i(sem["eps_filtered"], W, n_perm=499, seed=42)
        sar = fit_sar_ml(X_const, y, W, eigs_W)
        moran_sar_eps = morans_i(sar["eps"], W, n_perm=499, seed=42)

        # SLX (strictly exogenous WX)
        slx_hc1 = sm.OLS(y, X_slx).fit(cov_type="HC1")
        R_wx = np.zeros((len(X_SLIM), X_slx.shape[1]))
        for j in range(len(X_SLIM)):
            R_wx[j, 1 + len(X_SLIM) + j] = 1.0
        wx_wald = slx_hc1.wald_test(R_wx, scalar=True)
        slx_cv = {
            "in_sample": float(slx_hc1.rsquared),
            "lodo_dep": r2_score_np(y, ols_cv_preds(X_slx, y, splits_lodo)),
            "lo_aav": r2_score_np(y, ols_cv_preds(X_slx, y, splits_aav)),
            "wf5_strat_dep": r2_score_np(y, ols_cv_preds(X_slx, y, splits_wf5)),
            "wx_wald_chi2": float(wx_wald.statistic),
            "wx_wald_p": float(wx_wald.pvalue),
        }

        # SDEM (SLX + SEM)
        sdem = fit_sem_ml(X_slx, y, W, eigs_W)
        moran_sdem_eps = morans_i(sdem["eps_filtered"], W, n_perm=499, seed=42)

        # Target Leakage Audit (old diag.py OLS lagy bug)
        lagy_leaky = W.dot(y)
        X_leaky = np.column_stack([X_const, lagy_leaky])
        ols_lagy_in = sm.OLS(y, X_leaky).fit(cov_type="HC1")

        # Leak-free lagy: for each test town, average y of k=8 nearest TRAINING towns only
        def leakfree_lagy_cv(splits):
            pr = np.zeros(n)
            for tr, te in splits:
                tree_tr = cKDTree(coords[tr])
                # Train-side leave-self-out k=8 nearest training neighbours
                _, nb_tr = tree_tr.query(coords[tr], k=9)
                lag_tr = y[tr][nb_tr[:, 1:]].mean(axis=1)
                # Test-side k=8 nearest TRAINING neighbours only
                _, nb_te = tree_tr.query(coords[te], k=8)
                lag_te = y[tr][nb_te].mean(axis=1)
                Xtr_l = np.column_stack([X_const[tr], lag_tr])
                Xte_l = np.column_stack([X_const[te], lag_te])
                b = np.linalg.lstsq(Xtr_l, y[tr], rcond=None)[0]
                pr[te] = Xte_l @ b
            return pr

        leakage_audit = {
            "ols_baseline_gkf5": r2_score_np(y, pr_gkf5),
            "ols_baseline_lodo": r2_score_np(y, pr_lodo),
            "ols_baseline_wf5": r2_score_np(y, pr_wf5),
            "leaky_lagy_gkf5_legacy_bug": r2_score_np(y, ols_cv_preds(X_leaky, y, splits_gkf5)),
            "leaky_lagy_lodo_bug": r2_score_np(y, ols_cv_preds(X_leaky, y, splits_lodo)),
            "leakfree_lagy_gkf5": r2_score_np(y, leakfree_lagy_cv(splits_gkf5)),
            "leakfree_lagy_lodo": r2_score_np(y, leakfree_lagy_cv(splits_lodo)),
            "leakfree_lagy_wf5": r2_score_np(y, leakfree_lagy_cv(splits_wf5)),
            "slx_exogenous_lodo": slx_cv["lodo_dep"],
            "slx_exogenous_wf5": slx_cv["wf5_strat_dep"],
            "ols_lagy_coef_inconsistent": float(ols_lagy_in.params[-1]),
            "ml_sar_rho_consistent": float(sar["rho"]),
            "ols_simultaneity_bias_rho": float(ols_lagy_in.params[-1] - sar["rho"]),
        }

        # Coefficient & SE comparison table
        coef_table = []
        se_ratios_dep, se_ratios_c30, se_ratios_c50, se_ratios_sem = [], [], [], []
        sig_changes = []
        for idx_c, cname in enumerate(col_names):
            b_o = float(beta_ols[idx_c])
            b_s = float(sem["beta"][idx_c])
            p_hc1 = float(ols_hc1.pvalues[idx_c])
            p_dep = float(ols_dep.pvalues[idx_c])
            t_c30 = float(b_o / se_c30[idx_c])
            p_c30 = float(2.0 * stats.norm.sf(abs(t_c30)))
            t_c50 = float(b_o / se_c50[idx_c])
            p_c50 = float(2.0 * stats.norm.sf(abs(t_c50)))
            p_sem = float(sem["p_beta"][idx_c])

            if cname != "const":
                se_ratios_dep.append(float(se_dep[idx_c] / se_hc1[idx_c]))
                se_ratios_c30.append(float(se_c30[idx_c] / se_hc1[idx_c]))
                se_ratios_c50.append(float(se_c50[idx_c] / se_hc1[idx_c]))
                se_ratios_sem.append(float(sem["se_beta"][idx_c] / se_hc1[idx_c]))
                if (p_hc1 < 0.05) != (p_c50 < 0.05) or (p_hc1 < 0.05) != (p_sem < 0.05) or (p_hc1 < 0.05) != (p_dep < 0.05):
                    sig_changes.append({
                        "var": cname,
                        "p_hc1": p_hc1, "p_dep": p_dep,
                        "p_conley30": p_c30, "p_conley50": p_c50, "p_sem": p_sem,
                    })

            # IQR effect on natural scale (for non-const)
            iqr_eff = None
            if cname != "const":
                if cname == "is_top10":
                    d_iqr = 1.0
                else:
                    d_iqr = float(np.percentile(t[cname], 75) - np.percentile(t[cname], 25))
                iqr_eff = {
                    "ols_pct": float((np.exp(b_o * d_iqr) - 1.0) * 100.0),
                    "sem_pct": float((np.exp(b_s * d_iqr) - 1.0) * 100.0),
                    "conley50_lo_pct": float((np.exp((b_o - 1.96 * se_c50[idx_c]) * d_iqr) - 1.0) * 100.0),
                    "conley50_hi_pct": float((np.exp((b_o + 1.96 * se_c50[idx_c]) * d_iqr) - 1.0) * 100.0),
                }

            coef_table.append({
                "var": cname,
                "beta_ols": b_o,
                "beta_sem": b_s,
                "beta_sar": float(sar["beta"][idx_c]),
                "se_hc1": float(se_hc1[idx_c]),
                "se_dep": float(se_dep[idx_c]),
                "se_conley30": float(se_c30[idx_c]),
                "se_conley50": float(se_c50[idx_c]),
                "se_sem": float(sem["se_beta"][idx_c]),
                "t_hc1": float(ols_hc1.tvalues[idx_c]),
                "t_dep": float(ols_dep.tvalues[idx_c]),
                "t_conley30": t_c30,
                "t_conley50": t_c50,
                "t_sem": float(sem["t_beta"][idx_c]),
                "p_hc1": p_hc1,
                "p_dep": p_dep,
                "p_conley30": p_c30,
                "p_conley50": p_c50,
                "p_sem": p_sem,
                "iqr_effect": iqr_eff,
            })

        print(
            f"  OLS R2: in={ols_hc1.rsquared:.3f}, LODO={r2_score_np(y, pr_lodo):.3f}, "
            f"LO-AAV={r2_score_np(y, pr_aav):.3f}, WF5={r2_score_np(y, pr_wf5):.3f} | "
            f"Moran I: OLS={moran_ols['moran_i']:.4f} (p={moran_ols['p_perm_one_sided']:.3f}) -> "
            f"SEM(lam={sem['lam']:.3f}) eps={moran_sem_eps['moran_i']:.4f} (p={moran_sem_eps['p_perm_two_sided']:.3f})",
            flush=True,
        )

        # --------------------------------------------------------------
        # 4. Multilevel REML Random Intercepts & Universal Kriging
        # --------------------------------------------------------------
        re_dep_full = fit_reml_random_intercept(X_const, y, dep_arr)
        re_aav_full = fit_reml_random_intercept(X_const, y, aav_arr)
        re_both_full = fit_crossed_eb_intercepts(X_const, y, dep_arr, aav_arr)

        # Strictly leak-free CV for REML random intercepts
        def cv_re_single(grp_arr, splits):
            pr = np.zeros(n)
            for tr, te in splits:
                fit = fit_reml_random_intercept(X_const[tr], y[tr], grp_arr[tr])
                u_te = np.array([fit["blups"].get(g, 0.0) for g in grp_arr[te]])
                pr[te] = X_const[te] @ fit["beta"] + u_te
            return pr

        def cv_re_crossed(splits):
            pr = np.zeros(n)
            for tr, te in splits:
                fit = fit_crossed_eb_intercepts(X_const[tr], y[tr], dep_arr[tr], aav_arr[tr], n_iter=8)
                u1 = np.array([fit["blups_dep"].get(g, 0.0) for g in dep_arr[te]])
                u2 = np.array([fit["blups_aav"].get(g, 0.0) for g in aav_arr[te]])
                pr[te] = X_const[te] @ fit["beta"] + u1 + u2
            return pr

        re_dep_wf5 = cv_re_single(dep_arr, splits_wf5)
        re_aav_wf5 = cv_re_single(aav_arr, splits_wf5)
        re_both_wf5 = cv_re_crossed(splits_wf5)
        # On LODO (96 folds), test dep is unseen (u_dep=0), only GLS beta updates!
        re_dep_lodo = cv_re_single(dep_arr, splits_lodo)
        # On Leave-One-AAV-Out (481 folds), compute exact fold-specific dep-GLS & dep-BLUPs
        # using leak-free 5-fold GroupKFold-by-AAV variance ratio r_hat
        gkf5_aav = list(GroupKFold(5).split(t, groups=aav_arr))
        re_dep_aav = np.zeros(n)
        for tr_a, te_a in gkf5_aav:
            fit_outer = fit_reml_random_intercept(X_const[tr_a], y[tr_a], dep_arr[tr_a])
            r_outer = fit_outer["tau2"] / max(fit_outer["sig2"], 1e-12)
            # For each individual AAV inside te_a, compute exact leave-one-AAV-out dep BLUPs
            for a_code in np.unique(aav_arr[te_a]):
                te_idx = np.where(aav_arr == a_code)[0]
                tr_idx = np.where(aav_arr != a_code)[0]
                # Fast exact block-diagonal Woodbury GLS with r_outer
                u_d, inv_d = np.unique(dep_arr[tr_idx], return_inverse=True)
                p_x = X_const.shape[1]
                XtViX = np.zeros((p_x, p_x))
                XtViy = np.zeros(p_x)
                g_lists = [np.where(inv_d == g)[0] for g in range(len(u_d))]
                for idx_g in g_lists:
                    ng = float(len(idx_g))
                    Xg = X_const[tr_idx[idx_g]]
                    yg = y[tr_idx[idx_g]]
                    w = r_outer / (1.0 + ng * r_outer)
                    sX = Xg.sum(axis=0)
                    XtViX += Xg.T @ Xg - w * np.outer(sX, sX)
                    XtViy += Xg.T @ yg - w * sX * yg.sum()
                b_tr = linalg.solve(XtViX, XtViy, assume_a="pos")
                e_tr = y[tr_idx] - X_const[tr_idx] @ b_tr
                blup_map = {
                    u_d[g]: float((len(idx_g) * r_outer / (1.0 + len(idx_g) * r_outer)) * e_tr[idx_g].mean())
                    for g, idx_g in enumerate(g_lists)
                }
                u_te = np.array([blup_map.get(d, 0.0) for d in dep_arr[te_idx]])
                re_dep_aav[te_idx] = X_const[te_idx] @ b_tr + u_te

        out_df[f"oos_re_dep_{dv}"] = re_dep_wf5
        out_df[f"oos_re_aav_{dv}"] = re_aav_wf5
        out_df[f"oos_re_both_{dv}"] = re_both_wf5

        # Universal Kriging (Spatial GP) — compare Matérn-3/2 vs Exponential on full REML
        uk_m32_full = fit_universal_kriging_hyperparams(X_const, y, D_mat, kernel="matern32")
        uk_exp_full = fit_universal_kriging_hyperparams(X_const, y, D_mat, kernel="exp")
        best_kern = "matern32" if uk_m32_full["neg_reml"] <= uk_exp_full["neg_reml"] else "exp"
        uk_best_full = uk_m32_full if best_kern == "matern32" else uk_exp_full

        # Within-France 5-fold CV: optimize GP hyperparameters strictly INSIDE each fold!
        uk_wf5 = np.zeros(n)
        wf_hyp = []
        for f_i, (tr, te) in enumerate(splits_wf5):
            hyp = fit_universal_kriging_hyperparams(
                X_const[tr], y[tr], D_mat[np.ix_(tr, tr)], kernel=best_kern, subsample_n=550, seed=42 + f_i
            )
            wf_hyp.append({"ratio": hyp["ratio"], "ell_km": hyp["ell_km"], "spatial_share": hyp["spatial_share"]})
            uk_wf5[te] = predict_universal_kriging(
                X_const[tr], y[tr], D_mat[np.ix_(tr, tr)],
                X_const[te], D_mat[np.ix_(te, tr)],
                hyp["ratio"], hyp["ell_km"], kernel=best_kern,
            )

        # LODO CV (96 folds) via exact Dubrule (1983) block-LOO identity:
        # Hyperparameters fit strictly on 5-fold GroupKFold-by-dep complement (zero leakage!).
        uk_lodo = np.zeros(n)
        dubrule_verified = False
        for f_i, (tr_g, te_g) in enumerate(splits_gkf5):
            hyp_g = fit_universal_kriging_hyperparams(
                X_const[tr_g], y[tr_g], D_mat[np.ix_(tr_g, tr_g)], kernel=best_kern, subsample_n=550, seed=100 + f_i
            )
            P_g = build_reml_projection(X_const, D_mat, hyp_g["ratio"], hyp_g["ell_km"], kernel=best_kern)
            Py_g = P_g @ y
            for d_code in np.unique(dep_arr[te_g]):
                te_idx = np.where(dep_arr == d_code)[0]
                uk_lodo[te_idx] = dubrule_block_loo(P_g, Py_g, y, te_idx)
                if not dubrule_verified:
                    tr_idx = np.where(dep_arr != d_code)[0]
                    direct = predict_universal_kriging(
                        X_const[tr_idx], y[tr_idx], D_mat[np.ix_(tr_idx, tr_idx)],
                        X_const[te_idx], D_mat[np.ix_(te_idx, tr_idx)],
                        hyp_g["ratio"], hyp_g["ell_km"], kernel=best_kern,
                    )
                    assert np.max(np.abs(uk_lodo[te_idx] - direct)) < 1e-8, "Dubrule identity mismatch!"
                    dubrule_verified = True

        # Leave-One-AAV-Out Universal Kriging (481 folds) via exact Dubrule block-LOO
        uk_aav = np.zeros(n)
        for f_i, (tr_a, te_a) in enumerate(gkf5_aav):
            hyp_a = fit_universal_kriging_hyperparams(
                X_const[tr_a], y[tr_a], D_mat[np.ix_(tr_a, tr_a)], kernel=best_kern, subsample_n=550, seed=200 + f_i
            )
            P_a = build_reml_projection(X_const, D_mat, hyp_a["ratio"], hyp_a["ell_km"], kernel=best_kern)
            Py_a = P_a @ y
            for a_code in np.unique(aav_arr[te_a]):
                te_idx = np.where(aav_arr == a_code)[0]
                uk_aav[te_idx] = dubrule_block_loo(P_a, Py_a, y, te_idx)

        out_df[f"oos_lodo_krig_{dv}"] = uk_lodo
        out_df[f"oos_spatial_{dv}"] = uk_wf5
        out_df[f"resid_spatial_{dv}"] = y - uk_wf5

        # Also check département FE ceiling (in-sample only)
        dep_dummies = pd.get_dummies(t["dep_code"], drop_first=True).astype(float).values
        fe_in_r2 = float(sm.OLS(y, np.column_stack([X_const, dep_dummies])).fit().rsquared)

        print(
            f"  Multilevel & Kriging ({best_kern}, ell={uk_best_full['ell_km']:.1f}km, "
            f"sp_share={uk_best_full['spatial_share']:.2f}): "
            f"LODO Krig={r2_score_np(y, uk_lodo):.3f} | WF5: OLS={r2_score_np(y, pr_wf5):.3f}, "
            f"RE_dep={r2_score_np(y, re_dep_wf5):.3f} (ICC={re_dep_full['icc']:.2f}), "
            f"RE_aav={r2_score_np(y, re_aav_wf5):.3f} (ICC={re_aav_full['icc']:.2f}), "
            f"RE_both={r2_score_np(y, re_both_wf5):.3f}, Krig={r2_score_np(y, uk_wf5):.3f} | "
            f"DepFE in-sample={fe_in_r2:.3f}",
            flush=True,
        )

        # --------------------------------------------------------------
        # 5. Count Models & Duan Smearing Audit (LODO & WF5)
        # --------------------------------------------------------------
        # Full-sample NB2 MLE & Quasi-Poisson
        nb2_full, alpha_full, se_alpha_full, ll_nb2_full = fit_nb2_profile_mle(X_const, cnt, off)
        pois_full = sm.GLM(cnt, X_const, family=sm.families.Poisson(), offset=off).fit()
        pearson_phi = float(np.sum(((cnt - pois_full.mu) ** 2) / np.clip(pois_full.mu, 1e-9, None)) / (n - X_const.shape[1]))
        ll_pois_full = float(pois_full.llf)
        lr_nb_vs_pois = float(max(0.0, 2.0 * (ll_nb2_full - ll_pois_full)))

        # Full-sample Duan smearing & heteroskedasticity check
        smear_full = float(np.mean(np.exp(resid_ols)))
        exp_e = np.exp(resid_ols)
        het_smear_ols = sm.OLS(exp_e, sm.add_constant(t["lpop"].values)).fit(cov_type="HC1")
        het_smear_corr = float(np.corrcoef(t["lpop"].values, exp_e)[0, 1])

        def eval_count_suite(splits, label_prefix):
            cnt_ols_naive = np.zeros(n)
            cnt_ols_smear = np.zeros(n)
            cnt_pois = np.zeros(n)
            cnt_nb2 = np.zeros(n)
            cnt_nb_old05 = np.zeros(n)
            fold_smears = []
            fold_alphas = []

            # For LODO (96 folds), re-estimate NB2 alpha & GLM start_params via 5-fold GroupKFold-by-dep
            # (strictly leak-free!) to keep runtime fast, while WF5 re-estimates inside every fold
            if len(splits) > 10:
                dep_alpha = {}
                dep_sp_p, dep_sp_nb, dep_sp_nb05 = {}, {}, {}
                for tr_g, te_g in splits_gkf5:
                    mnb_g, a_g, _, _ = fit_nb2_profile_mle(X_const[tr_g], cnt[tr_g], off[tr_g])
                    mp_g = sm.GLM(cnt[tr_g], X_const[tr_g], family=sm.families.Poisson(), offset=off[tr_g]).fit(maxiter=80)
                    mnb05_g = sm.GLM(cnt[tr_g], X_const[tr_g], family=sm.families.NegativeBinomial(alpha=0.05), offset=off[tr_g]).fit(maxiter=80)
                    for dc in np.unique(dep_arr[te_g]):
                        dep_alpha[dc] = a_g
                        dep_sp_p[dc] = mp_g.params
                        dep_sp_nb[dc] = mnb_g.params
                        dep_sp_nb05[dc] = mnb05_g.params
            else:
                dep_alpha = None

            for tr, te in splits:
                # OLS + Duan smearing (strictly training fold smearing factor!)
                b = np.linalg.lstsq(X_const[tr], y[tr], rcond=None)[0]
                e_tr = y[tr] - X_const[tr] @ b
                sm_f = float(np.mean(np.exp(e_tr)))
                fold_smears.append(sm_f)
                yhat_te = X_const[te] @ b
                cnt_ols_naive[te] = np.clip(np.exp(yhat_te) * pop[te] / 1000.0 - 0.5, 0.0, None)
                cnt_ols_smear[te] = np.clip(sm_f * np.exp(yhat_te) * pop[te] / 1000.0 - 0.5, 0.0, None)

                dc = dep_arr[te[0]] if dep_alpha is not None else None
                # Poisson GLM
                mp = sm.GLM(cnt[tr], X_const[tr], family=sm.families.Poisson(), offset=off[tr]).fit(
                    start_params=dep_sp_p[dc] if dc is not None else None, maxiter=25, tol=1e-5
                )
                cnt_pois[te] = mp.predict(X_const[te], offset=off[te])

                # NB2 with ML alpha
                if dep_alpha is not None:
                    a_tr = dep_alpha[dc]
                    mnb = sm.GLM(cnt[tr], X_const[tr], family=sm.families.NegativeBinomial(alpha=a_tr), offset=off[tr]).fit(
                        start_params=dep_sp_nb[dc], maxiter=25, tol=1e-5
                    )
                else:
                    mnb, a_tr, _, _ = fit_nb2_profile_mle(X_const[tr], cnt[tr], off[tr])
                fold_alphas.append(a_tr)
                cnt_nb2[te] = mnb.predict(X_const[te], offset=off[te])

                # Legacy hardcoded NB(alpha=0.05) for comparison
                mnb05 = sm.GLM(cnt[tr], X_const[tr], family=sm.families.NegativeBinomial(alpha=0.05), offset=off[tr]).fit(
                    start_params=dep_sp_nb05[dc] if dc is not None else None, maxiter=25, tol=1e-5
                )
                cnt_nb_old05[te] = mnb05.predict(X_const[te], offset=off[te])

            # LightGBM (both log-density and Poisson count)
            lgb_log, lgb_cnt_pois = fit_lgbm_cv(t[X_SLIM], y, cnt, pop, splits)
            # Smearing for LightGBM log-density (approximate from OOS residuals? No — keep exact naive + poisson)
            lgb_cnt_from_log = np.clip(np.exp(lgb_log) * pop / 1000.0 - 0.5, 0.0, None)

            dens_true = cnt / pop * 1000.0

            def score_model(pred_cnt, pred_log_override=None):
                pred_cnt = np.clip(pred_cnt, 0.0, None)
                pred_log = (
                    pred_log_override
                    if pred_log_override is not None
                    else np.log((pred_cnt + 0.5) / pop * 1000.0)
                )
                pred_dens = pred_cnt / pop * 1000.0
                return {
                    "r2_log_density": r2_score_np(y, pred_log),
                    "r2_linear_density": r2_score_np(dens_true, pred_dens),
                    "r2_count": r2_score_np(cnt, pred_cnt),
                    "rmse_count": rmse_np(cnt, pred_cnt),
                    "mae_count": mae_np(cnt, pred_cnt),
                    "deviance_explained": poisson_deviance_explained(cnt, pred_cnt),
                    "total_pred": float(np.sum(pred_cnt)),
                    "total_actual": float(np.sum(cnt)),
                    "calibration_ratio": float(np.sum(pred_cnt) / np.sum(cnt)),
                }

            metrics = {
                "ols_naive_backtransform": score_model(cnt_ols_naive, pr_lodo if label_prefix == "lodo" else pr_wf5),
                "ols_duan_smearing": score_model(cnt_ols_smear, (pr_lodo if label_prefix == "lodo" else pr_wf5) + np.log(np.mean(fold_smears))),
                "poisson_glm": score_model(cnt_pois),
                "nb2_mle": score_model(cnt_nb2),
                "nb_legacy_alpha005": score_model(cnt_nb_old05),
                "lgbm_log_density": score_model(lgb_cnt_from_log, lgb_log),
                "lgbm_poisson_count": score_model(lgb_cnt_pois),
                "mean_fold_smear": float(np.mean(fold_smears)),
                "mean_fold_alpha": float(np.mean(fold_alphas)),
            }
            return metrics, {
                "smear": cnt_ols_smear,
                "nb2": cnt_nb2,
                "pois": cnt_pois,
                "lgbm_log": lgb_log,
                "lgbm_pois": lgb_cnt_pois,
            }

        count_lodo, preds_lodo = eval_count_suite(splits_lodo, "lodo")
        count_wf5, _ = eval_count_suite(splits_wf5, "wf5")

        out_df[f"smear_{dv}"] = preds_lodo["smear"]
        out_df[f"nb_oos_{dv}"] = preds_lodo["nb2"]
        out_df[f"pois_oos_{dv}"] = preds_lodo["pois"]
        out_df[f"lgbm_oos_log_{dv}"] = preds_lodo["lgbm_log"]
        out_df[f"lgbm_oos_cnt_{dv}"] = preds_lodo["lgbm_pois"]

        print(
            f"  Count & Smearing (LODO): smear={smear_full:.4f} (naive cal={count_lodo['ols_naive_backtransform']['calibration_ratio']:.3f} -> "
            f"smeared cal={count_lodo['ols_duan_smearing']['calibration_ratio']:.3f}) | "
            f"NB2 alpha_ML={alpha_full:.4f}±{se_alpha_full:.4f} (QP phi={pearson_phi:.2f}) | "
            f"Count RMSE: OLS+smear={count_lodo['ols_duan_smearing']['rmse_count']:.2f}, "
            f"NB2={count_lodo['nb2_mle']['rmse_count']:.2f}, Pois={count_lodo['poisson_glm']['rmse_count']:.2f}, "
            f"LGBM_pois={count_lodo['lgbm_poisson_count']['rmse_count']:.2f}",
            flush=True,
        )

        # --------------------------------------------------------------
        # 6. Non-Linearity (Natural Cubic Splines on hs_shops, lfood, lpop)
        # --------------------------------------------------------------
        spline_vars = ["hs_shops", "lfood", "lpop"]
        spline_results = {"baseline_linear_lodo": r2_score_np(y, pr_lodo), "baseline_linear_wf5": r2_score_np(y, pr_wf5)}

        for sp_label, sp_cols in [("hs_shops", ["hs_shops"]), ("lfood", ["lfood"]), ("lpop", ["lpop"]), ("all_three", spline_vars)]:
            other_cols = [v for v in X_SLIM if v not in sp_cols]
            X_other = t[other_cols].astype(float).values

            # In-sample F-test (df=4 natural cubic splines -> +3 extra params per variable)
            B_full_list = [np.ones((n, 1)), X_other]
            for sc in sp_cols:
                B_tr_f, _ = build_natural_spline_basis(t[sc].values, t[sc].values, df=4)
                B_full_list.append(B_tr_f)
            X_sp_full = np.hstack(B_full_list)
            ols_sp = sm.OLS(y, X_sp_full).fit()
            df_diff = X_sp_full.shape[1] - X_const.shape[1]
            f_stat = ((ols_hc1.ssr - ols_sp.ssr) / df_diff) / (ols_sp.ssr / (n - X_sp_full.shape[1]))
            f_p = float(stats.f.sf(max(f_stat, 0.0), df_diff, n - X_sp_full.shape[1]))

            # Strictly leak-free LODO & WF5 CV (knots fit on training fold only!)
            def spline_cv(splits):
                pr = np.zeros(n)
                for tr, te in splits:
                    tr_blocks = [np.ones((len(tr), 1)), X_other[tr]]
                    te_blocks = [np.ones((len(te), 1)), X_other[te]]
                    for sc in sp_cols:
                        B_tr, B_te = build_natural_spline_basis(t[sc].values[tr], t[sc].values[te], df=4)
                        tr_blocks.append(B_tr)
                        te_blocks.append(B_te)
                    Xtr_s = np.hstack(tr_blocks)
                    Xte_s = np.hstack(te_blocks)
                    b = np.linalg.lstsq(Xtr_s, y[tr], rcond=None)[0]
                    pr[te] = Xte_s @ b
                return pr

            r2_sp_lodo = r2_score_np(y, spline_cv(splits_lodo))
            r2_sp_wf5 = r2_score_np(y, spline_cv(splits_wf5))
            spline_results[sp_label] = {
                "df_added": int(df_diff),
                "f_stat": float(f_stat),
                "f_p": f_p,
                "r2_in": float(ols_sp.rsquared),
                "r2_lodo": r2_sp_lodo,
                "delta_lodo": float(r2_sp_lodo - r2_score_np(y, pr_lodo)),
                "r2_wf5": r2_sp_wf5,
                "delta_wf5": float(r2_sp_wf5 - r2_score_np(y, pr_wf5)),
            }

        # --------------------------------------------------------------
        # 7. Urban / Rural Regime Heterogeneity (Chow & Robust Wald Tests)
        # --------------------------------------------------------------
        regimes = ["dense_urban", "suburban_intermediate", "rural_small"]
        r_sub = (t["regime"] == "suburban_intermediate").astype(float).values
        r_rur = (t["regime"] == "rural_small").astype(float).values

        # Model 1: Regime intercepts only
        X_reg_int = np.column_stack([X_const, r_sub, r_rur])
        ols_reg_int = sm.OLS(y, X_reg_int).fit(cov_type="HC1")

        # Model 2: Full regime-interacted slopes
        X_reg_full = np.column_stack([
            X_const,
            r_sub[:, None] * X_const,
            r_rur[:, None] * X_const,
        ])
        ols_reg_full_hc1 = sm.OLS(y, X_reg_full).fit(cov_type="HC1")
        ols_reg_full_dep = sm.OLS(y, X_reg_full).fit(cov_type="cluster", cov_kwds={"groups": dep_arr})

        # Classical Chow F-test (full interacted vs pooled, df1 = 2 * k, df2 = n - 3 * k)
        k_base = X_const.shape[1]
        df1_chow = 2 * k_base
        df2_chow = n - 3 * k_base
        chow_f = float(((ols_hc1.ssr - ols_reg_full_hc1.ssr) / df1_chow) / (ols_reg_full_hc1.ssr / df2_chow))
        chow_p = float(stats.f.sf(max(chow_f, 0.0), df1_chow, df2_chow))

        # Slope-only test (interacted vs regime intercepts, df1 = 2 * (k-1))
        R_slopes = np.zeros((2 * (k_base - 1), 3 * k_base))
        row_i = 0
        for block in (1, 2):
            for j in range(1, k_base):
                R_slopes[row_i, block * k_base + j] = 1.0
                row_i += 1
        wald_slopes_hc1 = ols_reg_full_hc1.wald_test(R_slopes, scalar=True)
        wald_slopes_dep = ols_reg_full_dep.wald_test(R_slopes, scalar=True)

        # Separate regime regressions for clean side-by-side slope comparison
        regime_models = {}
        for rg in regimes:
            mask = (t["regime"] == rg).values
            m_rg = sm.OLS(y[mask], X_const[mask]).fit(cov_type="HC1")
            regime_models[rg] = {
                "n": int(mask.sum()),
                "r2_in": float(m_rg.rsquared),
                "mean_y": float(y[mask].mean()),
                "mean_density_per_1k": float((cnt[mask] / pop[mask] * 1000.0).mean()),
                "coef": {col_names[j]: float(m_rg.params[j]) for j in range(k_base)},
                "se_hc1": {col_names[j]: float(m_rg.bse[j]) for j in range(k_base)},
                "t_hc1": {col_names[j]: float(m_rg.tvalues[j]) for j in range(k_base)},
            }

        regime_heterogeneity = {
            "pooled_lodo": r2_score_np(y, pr_lodo),
            "regime_intercepts_lodo": r2_score_np(y, ols_cv_preds(X_reg_int, y, splits_lodo)),
            "regime_full_slopes_lodo": r2_score_np(y, ols_cv_preds(X_reg_full, y, splits_lodo)),
            "pooled_wf5": r2_score_np(y, pr_wf5),
            "regime_intercepts_wf5": r2_score_np(y, ols_cv_preds(X_reg_int, y, splits_wf5)),
            "regime_full_slopes_wf5": r2_score_np(y, ols_cv_preds(X_reg_full, y, splits_wf5)),
            "chow_f_all_params": chow_f,
            "chow_p_all_params": chow_p,
            "chow_df": [int(df1_chow), int(df2_chow)],
            "wald_slopes_only_hc1_chi2": float(wald_slopes_hc1.statistic),
            "wald_slopes_only_hc1_p": float(wald_slopes_hc1.pvalue),
            "wald_slopes_only_dep_chi2": float(wald_slopes_dep.statistic),
            "wald_slopes_only_dep_p": float(wald_slopes_dep.pvalue),
            "by_regime": regime_models,
        }

        print(
            f"  Splines (all 3): F={spline_results['all_three']['f_stat']:.2f} (p={spline_results['all_three']['f_p']:.2e}), "
            f"LODO delta={spline_results['all_three']['delta_lodo']:+.4f} | "
            f"Regimes Chow F={chow_f:.2f} (p={chow_p:.2e}), slopes-only dep-Wald p={regime_heterogeneity['wald_slopes_only_dep_p']:.2e}, "
            f"LODO: pool={regime_heterogeneity['pooled_lodo']:.3f}, int={regime_heterogeneity['regime_intercepts_lodo']:.3f}, "
            f"full={regime_heterogeneity['regime_full_slopes_lodo']:.3f}",
            flush=True,
        )

        # Save all DV metrics
        results["dvs"][dv] = {
            "label": dv_label,
            "total_count_5k": int(cnt.sum()),
            "zero_share_5k": float(np.mean(cnt == 0)),
            "in_sample_r2_ols": float(ols_hc1.rsquared),
            "in_sample_r2_dep_fe_ceiling": fe_in_r2,
            "resid_sd_ols": float(np.std(resid_ols)),
            "progressive_blocks_cv": block_cv,
            "ols_cv_summary": {
                "gkf5_dep_legacy": r2_score_np(y, pr_gkf5),
                "lodo_dep_96fold": r2_score_np(y, pr_lodo),
                "lo_aav_481fold": r2_score_np(y, pr_aav),
                "wf5_strat_dep": r2_score_np(y, pr_wf5),
            },
            "inference_and_spatial": {
                "moran_ols_resid": moran_ols,
                "conley30_min_eig": min_eig_30,
                "conley50_min_eig": min_eig_50,
                "se_inflation_vs_hc1_median": {
                    "dep_cluster": float(np.median(se_ratios_dep)),
                    "conley30": float(np.median(se_ratios_c30)),
                    "conley50": float(np.median(se_ratios_c50)),
                    "sem_ml": float(np.median(se_ratios_sem)),
                },
                "se_inflation_vs_hc1_max": {
                    "dep_cluster": float(np.max(se_ratios_dep)),
                    "conley30": float(np.max(se_ratios_c30)),
                    "conley50": float(np.max(se_ratios_c50)),
                    "sem_ml": float(np.max(se_ratios_sem)),
                },
                "significance_changes_at_5pct": sig_changes,
                "coefficients": coef_table,
                "sem_ml": {
                    "lam": sem["lam"],
                    "se_lam": sem["se_lam"],
                    "z_lam": sem["z_lam"],
                    "p_lam": sem["p_lam"],
                    "sigma2": sem["sigma2"],
                    "ll": sem["ll"],
                    "ll_ols": sem["ll_ols"],
                    "lr_stat": sem["lr_stat"],
                    "lr_p": sem["lr_p"],
                    "aic": sem["aic"],
                    "bic": sem["bic"],
                    "logdet_diff_lu_eig": sem["logdet_diff_lu_eig"],
                    "moran_filtered_eps": moran_sem_eps,
                },
                "sar_ml": {
                    "rho": sar["rho"],
                    "se_rho": sar["se_rho"],
                    "z_rho": sar["z_rho"],
                    "p_rho": sar["p_rho"],
                    "sigma2": sar["sigma2"],
                    "ll": sar["ll"],
                    "lr_stat": sar["lr_stat"],
                    "lr_p": sar["lr_p"],
                    "aic": sar["aic"],
                    "bic": sar["bic"],
                    "avg_direct_mult": sar["avg_direct_mult"],
                    "avg_indirect_mult": sar["avg_indirect_mult"],
                    "avg_total_mult": sar["avg_total_mult"],
                    "moran_eps": moran_sar_eps,
                },
                "slx": slx_cv,
                "sdem_ml": {
                    "lam": sdem["lam"],
                    "se_lam": sdem["se_lam"],
                    "z_lam": sdem["z_lam"],
                    "p_lam": sdem["p_lam"],
                    "ll": sdem["ll"],
                    "aic": sdem["aic"],
                    "bic": sdem["bic"],
                    "lr_vs_sem_stat": float(2.0 * (sdem["ll"] - sem["ll"])),
                    "lr_vs_sem_p": float(stats.chi2.sf(max(0.0, 2.0 * (sdem["ll"] - sem["ll"])), df=len(X_SLIM))),
                    "moran_filtered_eps": moran_sdem_eps,
                },
                "target_leakage_audit": leakage_audit,
            },
            "multilevel_and_kriging": {
                "reml_dep": {
                    "icc": re_dep_full["icc"],
                    "tau2": re_dep_full["tau2"],
                    "sig2": re_dep_full["sig2"],
                    "lr_stat": re_dep_full["lr_stat"],
                    "lr_p": re_dep_full["lr_p"],
                    "oos_lodo": r2_score_np(y, re_dep_lodo),
                    "oos_lo_aav": r2_score_np(y, re_dep_aav),
                    "oos_wf5": r2_score_np(y, re_dep_wf5),
                },
                "reml_aav": {
                    "icc": re_aav_full["icc"],
                    "tau2": re_aav_full["tau2"],
                    "sig2": re_aav_full["sig2"],
                    "lr_stat": re_aav_full["lr_stat"],
                    "lr_p": re_aav_full["lr_p"],
                    "oos_wf5": r2_score_np(y, re_aav_wf5),
                },
                "reml_crossed_dep_aav": {
                    "icc_dep": re_both_full["icc_dep"],
                    "icc_aav": re_both_full["icc_aav"],
                    "icc_total": re_both_full["icc_total"],
                    "tau_dep": re_both_full["tau_dep"],
                    "tau_aav": re_both_full["tau_aav"],
                    "sig2": re_both_full["sig2"],
                    "oos_wf5": r2_score_np(y, re_both_wf5),
                },
                "universal_kriging": {
                    "selected_kernel": best_kern,
                    "matern32_full": {k: v for k, v in uk_m32_full.items() if k != "beta_gls"},
                    "exp_full": {k: v for k, v in uk_exp_full.items() if k != "beta_gls"},
                    "wf5_fold_hyperparams": wf_hyp,
                    "oos_lodo": r2_score_np(y, uk_lodo),
                    "oos_lo_aav": r2_score_np(y, uk_aav),
                    "oos_wf5": r2_score_np(y, uk_wf5),
                    "delta_vs_ols_lodo": float(r2_score_np(y, uk_lodo) - r2_score_np(y, pr_lodo)),
                    "delta_vs_ols_wf5": float(r2_score_np(y, uk_wf5) - r2_score_np(y, pr_wf5)),
                },
            },
            "count_and_smearing_audit": {
                "full_sample_duan_smearing": smear_full,
                "duan_het_lpop_slope": float(het_smear_ols.params[1]),
                "duan_het_lpop_p": float(het_smear_ols.pvalues[1]),
                "duan_het_lpop_corr": het_smear_corr,
                "quasi_poisson_dispersion_phi": pearson_phi,
                "quasi_poisson_se_inflation": float(np.sqrt(max(pearson_phi, 1.0))),
                "nb2_alpha_mle": alpha_full,
                "nb2_alpha_se": se_alpha_full,
                "nb2_ll": ll_nb2_full,
                "poisson_ll": ll_pois_full,
                "lr_nb2_vs_poisson": lr_nb_vs_pois,
                "lodo_comparison": count_lodo,
                "wf5_comparison": count_wf5,
            },
            "nonlinearity_splines": spline_results,
            "regime_heterogeneity": regime_heterogeneity,
        }

    # ------------------------------------------------------------------
    # 8. All 34,770 Communes Audit (Zero-share, Poisson & NB2 LODO CV)
    # ------------------------------------------------------------------
    print("\n--- All 34,770 Communes Audit ---", flush=True)
    X_all = np.column_stack([np.ones(len(c)), c[X_SLIM].astype(float).values])
    pop_all = c["pop"].values.astype(float)
    off_all = np.log(pop_all / 1000.0)
    dep_all = c["dep_code"].astype(str).values
    big_mask = pop_all >= 5000.0
    splits_all_lodo = list(LeaveOneGroupOut().split(c, groups=dep_all))
    splits_all_gkf5 = list(GroupKFold(5).split(c, groups=dep_all))

    all_communes_audit = {"n_communes": int(len(c)), "n_deps": int(c["dep_code"].nunique()), "dvs": {}}
    for dv in ["bpe", "shops", "men"]:
        cnt_a = c[dv].values.astype(float)
        # Full-sample NB2 MLE dispersion across all 34,770 communes
        nb_a, alpha_a, se_alpha_a, ll_nb_a = fit_nb2_profile_mle(X_all, cnt_a, off_all)
        pois_a = sm.GLM(cnt_a, X_all, family=sm.families.Poisson(), offset=off_all).fit()
        phi_a = float(np.sum(((cnt_a - pois_a.mu) ** 2) / np.clip(pois_a.mu, 1e-9, None)) / (len(c) - X_all.shape[1]))

        # LODO CV (96 folds) for Poisson & NB2 (alpha & start_params via leak-free 5-fold GroupKFold)
        dep_a_map = {}
        dep_sp_pois = {}
        dep_sp_nb2 = {}
        for tr_g, te_g in splits_all_gkf5:
            mnb_g, a_g, _, _ = fit_nb2_profile_mle(X_all[tr_g], cnt_a[tr_g], off_all[tr_g])
            mp_g = sm.GLM(cnt_a[tr_g], X_all[tr_g], family=sm.families.Poisson(), offset=off_all[tr_g]).fit(maxiter=80)
            for dc in np.unique(dep_all[te_g]):
                dep_a_map[dc] = a_g
                dep_sp_pois[dc] = mp_g.params
                dep_sp_nb2[dc] = mnb_g.params

        mu_pois_lodo = np.zeros(len(c))
        mu_nb2_lodo = np.zeros(len(c))
        for tr, te in splits_all_lodo:
            dc = dep_all[te[0]]
            mp = sm.GLM(cnt_a[tr], X_all[tr], family=sm.families.Poisson(), offset=off_all[tr]).fit(
                start_params=dep_sp_pois[dc], maxiter=50
            )
            mu_pois_lodo[te] = mp.predict(X_all[te], offset=off_all[te])
            a_tr = dep_a_map[dc]
            mnb = sm.GLM(cnt_a[tr], X_all[tr], family=sm.families.NegativeBinomial(alpha=a_tr), offset=off_all[tr]).fit(
                start_params=dep_sp_nb2[dc], maxiter=50
            )
            mu_nb2_lodo[te] = mnb.predict(X_all[te], offset=off_all[te])

        y5_log = np.log((cnt_a[big_mask] + 0.5) / pop_all[big_mask] * 1000.0)
        d5_true = cnt_a[big_mask] / pop_all[big_mask] * 1000.0
        all_communes_audit["dvs"][dv] = {
            "total_count": int(cnt_a.sum()),
            "zero_share_all": float(np.mean(cnt_a == 0)),
            "zero_share_under_5k": float(np.mean(cnt_a[~big_mask] == 0)),
            "nb2_alpha_mle": alpha_a,
            "nb2_alpha_se": se_alpha_a,
            "quasi_poisson_phi": phi_a,
            "poisson_lodo_dev_explained_all": poisson_deviance_explained(cnt_a, mu_pois_lodo),
            "nb2_lodo_dev_explained_all": poisson_deviance_explained(cnt_a, mu_nb2_lodo),
            "poisson_lodo_r2_logdens_5k": r2_score_np(y5_log, np.log((mu_pois_lodo[big_mask] + 0.5) / pop_all[big_mask] * 1000.0)),
            "nb2_lodo_r2_logdens_5k": r2_score_np(y5_log, np.log((mu_nb2_lodo[big_mask] + 0.5) / pop_all[big_mask] * 1000.0)),
            "poisson_lodo_r2_lindens_5k": r2_score_np(d5_true, mu_pois_lodo[big_mask] / pop_all[big_mask] * 1000.0),
            "nb2_lodo_r2_lindens_5k": r2_score_np(d5_true, mu_nb2_lodo[big_mask] / pop_all[big_mask] * 1000.0),
        }
        print(
            f"  All-34k {dv}: zero={all_communes_audit['dvs'][dv]['zero_share_all']:.1%}, "
            f"NB2 alpha={alpha_a:.4f}, LODO dev={all_communes_audit['dvs'][dv]['nb2_lodo_dev_explained_all']:.3f}, "
            f"5k log-dens R2 (NB2/Pois)={all_communes_audit['dvs'][dv]['nb2_lodo_r2_logdens_5k']:.3f}/"
            f"{all_communes_audit['dvs'][dv]['poisson_lodo_r2_logdens_5k']:.3f}",
            flush=True,
        )

    results["all_communes_34k_audit"] = all_communes_audit
    results["meta"]["runtime_seconds"] = float(time.time() - t_start)

    # Save outputs
    OUT_PARQUET.parent.mkdir(parents=True, exist_ok=True)
    out_df.to_parquet(OUT_PARQUET, index=False)
    with open(OUT_JSON, "w") as f:
        json.dump(results, f, indent=2)

    print(f"\nSaved {OUT_PARQUET} ({out_df.shape}) and {OUT_JSON} in {time.time() - t_start:.1f}s.", flush=True)


if __name__ == "__main__":
    main()
