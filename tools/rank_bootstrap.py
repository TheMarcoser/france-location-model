"""Mission 5 — Département-clustered bootstrap 80% rank intervals across all three studies.

Resamples the 96 French départements with replacement (B=200, seed=42) and re-fits the
FULL ranking pipeline (model, shrinkage priors, standardization, scores, and shortlist checks)
inside every replicate:
  1. Hair (141 markets = 96 cities + 45 PLM arrondissements):
       Refits the 15-variable log-density OLS on bootstrapped towns (>=5k), updates each market's
       expected density & gap_pct, recomputes Empirical Bayes shrinkage priors & z-score moments on
       the bootstrapped départements, and scores all 141 markets under fixed baseline weights.
       Kept explicitly separate from Hair's existing `rank_p10..rank_p90` ("random weightings").
  2. Beauty (141 markets = 96 cities + 45 PLM arrondissements):
       Refits all 5 growth-forecast variants (4 OLS + 1 HistGradientBoostingRegressor) on the
       bootstrapped towns, aggregates cities & arrondissements identically to `beauty/final_rank.py`,
       computes mean rank over the 5 variants, and ranks all 141 markets.
  3. Driving (127 markets with >=10 schools + 30-market shortlist):
       Refits all 5 growth-forecast variants (RidgeCV / OLS / Ridge+GB) on the bootstrapped towns,
       ranks all 127 markets, AND re-runs the exact 3-check shortlist (worst<=40, cps>=med, pass1<med)
       on every replicate.

Outputs `data/derived/rank_bootstrap.json` containing:
  - per-market `boot_p10`, `boot_p50`, `boot_p90`, `top10_pct`, `top20_pct`
  - headline top-10 stability: how many of today's top 10 stay in the top 20 in >=80% of replicates.

Usage:
  python3 tools/rank_bootstrap.py
"""

from __future__ import annotations

import json
import os
import sys
import time
import warnings

import numpy as np
import pandas as pd
import statsmodels.api as sm
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import LinearRegression, RidgeCV
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore")

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_JSON = os.path.join(REPO, "data/derived/rank_bootstrap.json")
N_BOOT = 200
SEED = 42


def _dep_sample_indices(dep_vals: np.ndarray, unique_deps: np.ndarray, dep_draw: np.ndarray) -> np.ndarray:
    dep_to_idx = {d: np.where(dep_vals == d)[0] for d in unique_deps}
    return np.concatenate([dep_to_idx[d] for d in dep_draw if len(dep_to_idx[d]) > 0])


def _summarize_ranks(
    rank_mat: np.ndarray,
    keys: list[str],
    names: list[str],
    pub_ranks: list[int],
    deps: list[str],
) -> dict:
    """Compute per-market 80% rank intervals [p10, p90] and top-10 -> top-20 stability."""
    p10 = np.percentile(rank_mat, 10, axis=0)
    p50 = np.percentile(rank_mat, 50, axis=0)
    p90 = np.percentile(rank_mat, 90, axis=0)
    top10_pct = (rank_mat <= 10).mean(axis=0) * 100.0
    top20_pct = (rank_mat <= 20).mean(axis=0) * 100.0

    rows = []
    for i in range(len(keys)):
        rows.append(
            {
                "id": str(keys[i]),
                "name": str(names[i]),
                "dep": str(deps[i]),
                "pub_rank": int(pub_ranks[i]),
                "boot_p10": int(np.round(p10[i])),
                "boot_p50": int(np.round(p50[i])),
                "boot_p90": int(np.round(p90[i])),
                "top10_pct": round(float(top10_pct[i]), 1),
                "top20_pct": round(float(top20_pct[i]), 1),
            }
        )

    rows_sorted = sorted(rows, key=lambda r: r["pub_rank"])
    top10 = [r for r in rows_sorted if r["pub_rank"] <= 10]
    n_top10_stay_top20_80 = sum(1 for r in top10 if r["top20_pct"] >= 80.0)
    median_width_top30 = float(np.median([r["boot_p90"] - r["boot_p10"] for r in rows_sorted[:30]]))
    median_width_all = float(np.median([r["boot_p90"] - r["boot_p10"] for r in rows_sorted]))

    return {
        "n_markets": len(rows_sorted),
        "n_top10_stay_top20_in_80pct": int(n_top10_stay_top20_80),
        "top10_details": [
            {
                "pub_rank": r["pub_rank"],
                "name": r["name"],
                "boot_p10": r["boot_p10"],
                "boot_p90": r["boot_p90"],
                "top20_pct": r["top20_pct"],
            }
            for r in top10
        ],
        "median_80pct_width_top30": round(median_width_top30, 1),
        "median_80pct_width_all": round(median_width_all, 1),
        "by_id": {r["id"]: r for r in rows_sorted},
        "by_name": {r["name"]: r for r in rows_sorted},
    }


def bootstrap_hair(rng: np.random.Generator, n_boot: int) -> dict:
    """Département-clustered bootstrap of the 141-market Hair ranking (re-fitting OLS + shrinkage + z-scores)."""
    t0 = time.time()
    c = pd.read_pickle(os.path.join(REPO, "data/derived/model/model_data.pkl"))
    towns = c[c["pop"] >= 5000].copy().reset_index(drop=True)
    towns["ldens"] = np.log((towns["bpe"] + 0.5) / towns["pop"] * 1000.0)
    towns["com"] = towns["com"].astype(str)
    towns["dep_code"] = towns["dep_code"].astype(str)

    feat_cols = [
        "lret", "lfood", "sh014", "sh1524", "sh65", "sh80", "sh_imm",
        "sh_nocar", "sh_sec", "ljpr", "ltour", "ld_pole50k", "is_top10", "cadres_10", "lpop",
    ]
    X_t = np.column_stack([np.ones(len(towns)), towns[feat_cols].astype(float).values])
    y_t = towns["ldens"].values.astype(float)
    dep_t = towns["dep_code"].values
    unique_deps = np.sort(np.unique(dep_t))
    t_dep_idx = {d: np.where(dep_t == d)[0] for d in unique_deps}

    # Published 141 ranked markets from rank_arr.json
    u = pd.read_json(os.path.join(REPO, "data/derived/analysis/rank_arr.json"), dtype={"c": str})
    u["dep"] = u["dep"].astype(str)
    com_to_tidx = {com: i for i, com in enumerate(towns["com"].values)}
    u_tidx = np.array([com_to_tidx[com] for com in u["c"].values])
    X_u = X_t[u_tidx]

    # Pre-extract raw market columns needed to recompute shrinkage + z-scores in each replicate
    coh = pd.read_parquet(
        os.path.join(REPO, "data/derived/survival/cohort.parquet"),
        columns=["com", "dep_code", "open_year", "surv_3y_econ", "is_company", "place_rm"],
    )
    coh = coh[((coh["is_company"] == 1) | (coh["place_rm"] == "salon")) & (coh["open_year"] >= 2019)].copy()
    coh["dep_code"] = coh["dep_code"].astype(str)
    coh_dep_sum = coh.groupby("dep_code")["surv_3y_econ"].agg(["sum", "count"]).to_dict("index")

    u_dep = u["dep"].values
    u_dep_idx = {d: np.where(u_dep == d)[0] for d in unique_deps}
    dens_actual = u["dens"].values.astype(float)
    scoh = u["scoh"].values.astype(float)
    ssurv = u["ssurv"].values.astype(float)
    shops21 = u["shops21"].values.astype(float)
    shops25 = u["shops25"].values.astype(float)
    shop_close5 = u["shop_close5"].values.astype(float)
    shop_net5 = u["shop_net5"].values.astype(float)
    shop_net1 = u["shop_net1"].values.astype(float)
    close1 = u["close"].values.astype(float)
    men_y = u["men_per10k_young"].values.astype(float)
    linc = np.log(u["inc"].values.astype(float))
    young = u["young"].values.astype(float)
    spr = u["spr"].values.astype(float)
    g_pop = u["g"].values.astype(float)

    # Pre-draw the exact same 3,000 Dirichlet weight vectors as analysis/rank_arr_fix.py (seed=99)
    # so the bootstrap holds the ranking rule fixed and isolates pure département-sampling uncertainty.
    rng_w = np.random.default_rng(99)
    W_dir = rng_w.dirichlet(np.ones(6) * 3.0, size=3000)  # (3000, 6)
    Rk = np.zeros((n_boot, len(u)), dtype=int)

    for b in range(n_boot):
        draw = rng.choice(unique_deps, size=len(unique_deps), replace=True)
        tr_idx = np.concatenate([t_dep_idx[d] for d in draw])
        # 1. Refit 15-variable density OLS on bootstrapped départements
        beta, *_ = np.linalg.lstsq(X_t[tr_idx], y_t[tr_idx], rcond=None)
        pred_dens_10k = np.exp(X_u @ beta) * 10.0  # per 1,000 -> per 10,000
        gap_b = (pred_dens_10k - dens_actual) / np.maximum(pred_dens_10k, 1e-6) * 100.0

        # 2. Recompute Empirical Bayes shrinkage priors on bootstrapped départements
        tot_s = sum(coh_dep_sum[d]["sum"] for d in draw if d in coh_dep_sum)
        tot_n = sum(coh_dep_sum[d]["count"] for d in draw if d in coh_dep_sum)
        NS_b = tot_s / max(tot_n, 1.0)

        u_tr = np.concatenate([u_dep_idx[d] for d in draw if len(u_dep_idx[d]) > 0])
        m_c5 = float(np.nanmean(shop_close5[u_tr]))
        m_n5 = float(np.nanmean(shop_net5[u_tr]))
        m_n1 = float(np.nanmean(shop_net1[u_tr]))
        m_c1 = float(np.nanmean(close1[u_tr]))

        ssurv_s = (scoh * np.where(np.isnan(ssurv), NS_b, ssurv) + 30.0 * NS_b) / (scoh + 30.0)
        K = 150.0
        c5_s = (shops21 * shop_close5 + K * m_c5) / (shops21 + K)
        n5_s = (shops21 * shop_net5 + K * m_n5) / (shops21 + K)
        n1_s = (shops25 * shop_net1 + K * m_n1) / (shops25 + K)
        c1_s = (shops25 * close1 + K * m_c1) / (shops25 + K)

        med_spr = float(np.nanmedian(spr[u_tr]))
        med_g = float(np.nanmedian(g_pop[u_tr]))
        spr_f = np.where(np.isnan(spr), med_spr, spr)
        g_f = np.where(np.isnan(g_pop), med_g, g_pop)

        # 3. Standardize using bootstrapped market moments (clipped to [-2, 2], matching rank_arr_fix.py)
        def Zb(arr: np.ndarray, sg: float = 1.0) -> np.ndarray:
            mu = float(np.mean(arr[u_tr]))
            sd = float(np.std(arr[u_tr], ddof=1))
            if sd < 1e-12:
                sd = 1.0
            return np.clip((arr - mu) / sd, -2.0, 2.0) * sg

        f_room = 0.6 * Zb(gap_b, 1.0) + 0.4 * Zb(men_y, -1.0)
        f_surv = (Zb(ssurv_s, 1.0) + Zb(c5_s, -1.0) + Zb(c1_s, -1.0)) / 3.0
        f_val = Zb(linc, 1.0)
        f_yng = (Zb(young, 1.0) + Zb(spr_f, 1.0)) / 2.0
        f_gro = Zb(g_f, 1.0)
        f_mom = (Zb(n5_s, 1.0) + Zb(n1_s, 1.0)) / 2.0

        Z_mat = np.column_stack([f_room, f_surv, f_val, f_yng, f_gro, f_mom])  # (141, 6)
        # Exact rank_arr_fix.py rule: average rank across the 3,000 weight vectors
        scores_all = W_dir @ Z_mat.T  # (3000, 141)
        ord_all = np.argsort(-scores_all, axis=1)
        ranks_all = np.empty_like(ord_all)
        rows_idx = np.arange(len(W_dir))[:, None]
        ranks_all[rows_idx, ord_all] = np.arange(1, len(u) + 1)[None, :]
        mean_r = ranks_all.mean(axis=0)

        order = np.argsort(mean_r)
        r = np.empty(len(u), dtype=int)
        r[order] = np.arange(1, len(u) + 1)
        Rk[b] = r

    res = _summarize_ranks(
        Rk,
        list(u["c"].values),
        list(u["ville"].values),
        list(u["robust_rank"].values),
        list(u["dep"].values),
    )
    res["elapsed_s"] = round(time.time() - t0, 1)
    print(
        f"[Hair]   B={n_boot} done in {res['elapsed_s']}s | "
        f"Top-10 staying Top-20 (>=80%): {res['n_top10_stay_top20_in_80pct']}/10 | "
        f"Med 80% width top-30: {res['median_80pct_width_top30']}",
        flush=True,
    )
    return res


def bootstrap_beauty(rng: np.random.Generator, n_boot: int) -> dict:
    """Département-clustered bootstrap of the 141-market Beauty ranking (re-fitting all 5 variants)."""
    t0 = time.time()
    sys.path.insert(0, REPO)
    from locmodel.features import BEAUTY_STATIC, load_commune_base  # noqa: E402

    _, t = load_commune_base()
    t = t.reset_index(drop=True)
    dep_t = t["dep_code"].astype(str).values
    unique_deps = np.sort(np.unique(dep_t))
    t_dep_idx = {d: np.where(dep_t == d)[0] for d in unique_deps}

    def feats(o: str, prev: str) -> pd.DataFrame:
        return pd.DataFrame(
            {
                "ld": t[f"ld_b{o}"],
                "mom": np.log((t[f"b_{o}"] + 0.5) / (t[f"b_{prev}"] + 0.5)),
                "ret": t[f"ret{o}"],
                "food": t[f"food{o}"],
                "ldh": t[f"ld_h{o}"],
                **{k: t[k] for k in BEAUTY_STATIC},
            },
            index=t.index,
        )

    F19 = feats("2019", "2016")
    F25 = feats("2025", "2022")
    F16 = feats("2016", "2016")
    F16["mom"] = 0.0
    F16m = F16.drop(columns="mom").values.astype(float)
    F25m = F25.drop(columns="mom").values.astype(float)

    X19_all = F19.values.astype(float)
    X25_all = F25.values.astype(float)
    small_cols = ["ld", "mom", "ret", "food", "lpop"]
    X19_sm = F19[small_cols].values.astype(float)
    X25_sm = F25[small_cols].values.astype(float)

    # Add intercept columns once for fast numpy OLS
    X19_all_1 = np.column_stack([np.ones(len(t)), X19_all])
    X25_all_1 = np.column_stack([np.ones(len(t)), X25_all])
    X19_sm_1 = np.column_stack([np.ones(len(t)), X19_sm])
    X25_sm_1 = np.column_stack([np.ones(len(t)), X25_sm])
    X16m_1 = np.column_stack([np.ones(len(t)), F16m])
    X25m_1 = np.column_stack([np.ones(len(t)), F25m])

    g4 = np.log((t["b_2023"].values + 0.5) / (t["b_2019"].values + 0.5))
    g3_16 = np.log((t["b_2019"].values + 0.5) / (t["b_2016"].values + 0.5))
    g7 = np.log((t["b_2026"].values + 0.5) / (t["b_2019"].values + 0.5))

    # Build sparse city/arrondissement aggregation mapping matching beauty/final_rank.py
    pub = pd.read_json(os.path.join(REPO, "data/derived/beauty/rank_units.json"), dtype={"unit": str})
    unit_ids = list(pub["unit"].values)
    w_town = (t["b_2025"].values + 0.5).astype(float)
    t_com = t["com"].astype(str).values
    t_parent = t["parent"].astype(str).values
    plm_mask = t["com"].astype(str).str.match(r"^(751\d\d|6938\d|132\d\d)$").values

    # For each unit u in pub: if PLM arrondissement, take exact com row; else weighted avg over parent == u
    unit_rows = []
    for uid in unit_ids:
        if uid[:3] in ("751", "693", "132") and len(uid) == 5:
            idx = np.where((t_com == uid) & plm_mask)[0]
            ww = np.ones(len(idx), dtype=float) / max(len(idx), 1)
        else:
            idx = np.where(t_parent == uid)[0]
            ww = w_town[idx] / np.sum(w_town[idx])
        unit_rows.append((idx, ww))

    Rk = np.zeros((n_boot, len(unit_ids)), dtype=int)
    for b in range(n_boot):
        draw = rng.choice(unique_deps, size=len(unique_deps), replace=True)
        tr = np.concatenate([t_dep_idx[d] for d in draw])

        # Variant 1: OLS all (2019->23)
        p1 = X25_all_1 @ np.linalg.lstsq(X19_all_1[tr], g4[tr], rcond=None)[0]
        # Variant 2: OLS small (2019->23)
        p2 = X25_sm_1 @ np.linalg.lstsq(X19_sm_1[tr], g4[tr], rcond=None)[0]
        # Variant 3: Boosted trees (2019->23) — exact hyperparams from beauty/rank_cities.py
        hgb = HistGradientBoostingRegressor(
            max_iter=300, learning_rate=0.04, max_leaf_nodes=15, min_samples_leaf=40, random_state=1
        )
        p3 = hgb.fit(X19_all[tr], g4[tr]).predict(X25_all)
        # Variant 4: OLS earlier period (2016->19)
        p4 = X25m_1 @ np.linalg.lstsq(X16m_1[tr], g3_16[tr], rcond=None)[0]
        # Variant 5: OLS long horizon (2019->26)
        p5 = X25_all_1 @ np.linalg.lstsq(X19_all_1[tr], g7[tr], rcond=None)[0]

        P_mat = np.column_stack([p1, p2, p3, p4, p5])  # (n_towns, 5)
        U_mat = np.empty((len(unit_ids), 5), dtype=float)
        for i, (idx, ww) in enumerate(unit_rows):
            U_mat[i] = ww @ P_mat[idx]

        # Rank each variant descending, then sort by mean_rank ascending
        v_ranks = np.empty_like(U_mat)
        for j in range(5):
            v_ranks[:, j] = pd.Series(U_mat[:, j]).rank(ascending=False).values
        mean_r = v_ranks.mean(axis=1)
        order = np.argsort(mean_r)
        r = np.empty(len(unit_ids), dtype=int)
        r[order] = np.arange(1, len(unit_ids) + 1)
        Rk[b] = r
        if (b + 1) % 50 == 0:
            print(f"  [Beauty] {b + 1}/{n_boot} ({time.time() - t0:.1f}s)", flush=True)

    res = _summarize_ranks(
        Rk,
        unit_ids,
        list(pub["ville"].values),
        list(pub["rank"].values),
        list(pub["dep"].astype(str).values),
    )
    res["elapsed_s"] = round(time.time() - t0, 1)
    print(
        f"[Beauty] B={n_boot} done in {res['elapsed_s']}s | "
        f"Top-10 staying Top-20 (>=80%): {res['n_top10_stay_top20_in_80pct']}/10 | "
        f"Med 80% width top-30: {res['median_80pct_width_top30']}",
        flush=True,
    )
    return res


def bootstrap_driving(rng: np.random.Generator, n_boot: int) -> tuple[dict, dict]:
    """Département-clustered bootstrap of the 127-market Driving ranking AND 30-market shortlist."""
    t0 = time.time()
    sys.path.insert(0, REPO)
    from locmodel.config import load_config  # noqa: E402
    from locmodel.studies.driving import load_table  # noqa: E402

    dcfg = load_config("driving")
    t = load_table(dcfg).reset_index(drop=True)
    pop = t["pop"].values.astype(float)
    dep_t = t["dep_code"].astype(str).values
    unique_deps = np.sort(np.unique(dep_t))
    t_dep_idx = {d: np.where(dep_t == d)[0] for d in unique_deps}

    def build_X(o: str, p: str) -> np.ndarray:
        D = pd.DataFrame(
            {
                "ld": np.log((t[f"a_{o}"] + 0.5) / pop * 1000.0),
                "mom": np.log((t[f"a_{o}"] + 0.5) / (t[f"a_{p}"] + 0.5)),
                "nb": t[f"nb_a_{o}"],
                "ret": t[f"ret{o}" if o != "2023" else "ret2022"],
                "food": t[f"food{o}" if o != "2023" else "food2022"],
            }
        )
        for k in list(dcfg["features"]["base"]) + list(dcfg["features"]["sector"]):
            D[k] = t[k]
        return D.values.astype(float)

    X_1916 = build_X("2019", "2016")
    X_2219 = build_X("2022", "2019")
    X_now = build_X("2026", "2023")

    def y_and_scale(o: str, e: str) -> tuple[np.ndarray, float]:
        y = np.log((t[f"a_{e}"].values + 0.5) / (t[f"a_{o}"].values + 0.5))
        yrs = (
            pd.Timestamp(f"{e}-05-01" if e == "2026" else f"{e}-01-01") - pd.Timestamp(f"{o}-01-01")
        ).days / 365.25
        return y, 4.0 / yrs

    y_1923, sc_1923 = y_and_scale("2019", "2023")
    y_1926, sc_1926 = y_and_scale("2019", "2026")
    y_2226, sc_2226 = y_and_scale("2022", "2026")

    # Align to exact published 127 ranked markets from driving/rank_units.json
    pub = pd.read_json(os.path.join(REPO, "data/derived/driving/rank_units.json"), dtype={"com": str})
    pub_short = pd.read_json(os.path.join(REPO, "data/derived/driving/shortlist.json"), dtype={"com": str})

    com_to_idx = {c: i for i, c in enumerate(t["com"].astype(str).values)}
    u_idx = np.array([com_to_idx[c] for c in pub["com"].values])
    X_now_u = X_now[u_idx]
    u_cps = pub["cps"].values.astype(float)
    u_pass1 = pub["pass1"].values.astype(float)
    u_dep = pub["dep"].astype(str).values
    u_dep_idx = {d: np.where(u_dep == d)[0] for d in unique_deps}

    # Map published shortlist coms -> index in pub (0..126)
    com_to_u = {c: i for i, c in enumerate(pub["com"].values)}
    sh_uidx = np.array([com_to_u[c] for c in pub_short["com"].values])

    alphas = np.logspace(-2, 3, 20)
    Rk = np.zeros((n_boot, len(pub)), dtype=int)
    # Shortlist metrics per replicate for the 30 published shortlisted markets
    Sh_rank = np.zeros((n_boot, len(pub_short)), dtype=int)  # shortlist rank (31 if outside top 30)
    Sh_in_top30 = np.zeros((n_boot, len(pub_short)), dtype=bool)
    Sh_checks3 = np.zeros((n_boot, len(pub_short)), dtype=bool)

    for b in range(n_boot):
        draw = rng.choice(unique_deps, size=len(unique_deps), replace=True)
        tr = np.concatenate([t_dep_idx[d] for d in draw])

        # Standardize once per training feature matrix
        s19 = StandardScaler().fit(X_1916[tr])
        X19_tr_s = s19.transform(X_1916[tr])
        Xnow_19_s = s19.transform(X_now_u)

        s22 = StandardScaler().fit(X_2219[tr])
        X22_tr_s = s22.transform(X_2219[tr])
        Xnow_22_s = s22.transform(X_now_u)

        # 5 exact variants from driving/rank.py
        pr_r1923 = RidgeCV(alphas=alphas).fit(X19_tr_s, y_1923[tr]).predict(Xnow_19_s)
        pr_r1926 = RidgeCV(alphas=alphas).fit(X19_tr_s, y_1926[tr]).predict(Xnow_19_s)
        pr_r2226 = RidgeCV(alphas=alphas).fit(X22_tr_s, y_2226[tr]).predict(Xnow_22_s)
        pr_ols1926 = LinearRegression().fit(X_1916[tr], y_1926[tr]).predict(X_now_u)
        pr_gb1926 = (
            HistGradientBoostingRegressor(
                max_iter=250, learning_rate=0.04, max_leaf_nodes=12, min_samples_leaf=30,
                l2_regularization=1.0, random_state=0,
            )
            .fit(X_1916[tr], y_1926[tr])
            .predict(X_now_u)
        )

        Fu = np.column_stack(
            [
                (np.exp(pr_r1923 * sc_1923) - 1.0) * 100.0,
                (np.exp(pr_r1926 * sc_1926) - 1.0) * 100.0,
                (np.exp(pr_r2226 * sc_2226) - 1.0) * 100.0,
                (np.exp(pr_ols1926 * sc_1926) - 1.0) * 100.0,
                (np.exp(0.5 * (pr_r1926 + pr_gb1926) * sc_1926) - 1.0) * 100.0,
            ]
        )
        v_ranks = np.empty_like(Fu)
        for j in range(5):
            v_ranks[:, j] = pd.Series(Fu[:, j]).rank(ascending=False).values
        mean_r = v_ranks.mean(axis=1)
        worst_r = v_ranks.max(axis=1)
        order = np.argsort(mean_r)
        r = np.empty(len(pub), dtype=int)
        r[order] = np.arange(1, len(pub) + 1)
        Rk[b] = r

        # Re-run shortlist logic inside this replicate (bootstrapped median thresholds for cps & pass1)
        u_tr = np.concatenate([u_dep_idx[d] for d in draw if len(u_dep_idx[d]) > 0])
        mc_b = float(np.nanmedian(u_cps[u_tr]))
        mp_b = float(np.nanmedian(u_pass1[u_tr]))
        c_stable = worst_r <= 40
        c_demand = u_cps >= mc_b
        c_weak = u_pass1 < mp_b
        checks = c_stable.astype(int) + c_demand.astype(int) + c_weak.astype(int)

        top30_mask = r <= 30
        top30_idx = np.where(top30_mask)[0]
        # Sort top30 by (-checks, r) identically to driving/shortlist.py
        sh_order = top30_idx[np.lexsort((r[top30_idx], -checks[top30_idx]))]
        sh_pos = {int(ui): pos + 1 for pos, ui in enumerate(sh_order)}

        for j, ui in enumerate(sh_uidx):
            in30 = bool(top30_mask[ui])
            Sh_in_top30[b, j] = in30
            Sh_checks3[b, j] = in30 and (checks[ui] == 3)
            Sh_rank[b, j] = sh_pos.get(int(ui), 31)

        if (b + 1) % 50 == 0:
            print(f"  [Driving] {b + 1}/{n_boot} ({time.time() - t0:.1f}s)", flush=True)

    res_rank = _summarize_ranks(
        Rk,
        list(pub["com"].values),
        list(pub["name"].values),
        list(pub["rank"].values),
        list(pub["dep"].astype(str).values),
    )
    res_rank["elapsed_s"] = round(time.time() - t0, 1)

    # Summarize driving shortlist stability
    sh_rows = []
    for j, row in pub_short.iterrows():
        ui = sh_uidx[j]
        fc_p10 = int(np.round(np.percentile(Rk[:, ui], 10)))
        fc_p90 = int(np.round(np.percentile(Rk[:, ui], 90)))
        sh_p10 = int(np.round(np.percentile(Sh_rank[:, j], 10)))
        sh_p90 = int(np.round(np.percentile(Sh_rank[:, j], 90)))
        sh_rows.append(
            {
                "id": str(row["com"]),
                "name": str(row["name"]),
                "dep": str(row["dep"]),
                "pub_shortlist_rank": int(row["final"]),
                "pub_tier": str(row["tier"]),
                "pub_forecast_rank": int(row["rank"]),
                "forecast_boot_p10": fc_p10,
                "forecast_boot_p90": fc_p90,
                "shortlist_boot_p10": sh_p10,
                "shortlist_boot_p90": sh_p90,
                "in_top30_pct": round(float(Sh_in_top30[:, j].mean() * 100.0), 1),
                "top20_shortlist_pct": round(float((Sh_rank[:, j] <= 20).mean() * 100.0), 1),
                "recommended_3checks_pct": round(float(Sh_checks3[:, j].mean() * 100.0), 1),
            }
        )
    top10_sh = [r for r in sh_rows if r["pub_shortlist_rank"] <= 10]
    n_sh_top10_stay_top20 = sum(1 for r in top10_sh if r["top20_shortlist_pct"] >= 80.0)
    res_short = {
        "n_shortlisted": len(sh_rows),
        "n_top10_stay_top20_in_80pct": int(n_sh_top10_stay_top20),
        "n_recommended_pub": int((pub_short["tier"] == "Recommended").sum()),
        "top10_details": [
            {
                "pub_shortlist_rank": r["pub_shortlist_rank"],
                "name": r["name"],
                "pub_tier": r["pub_tier"],
                "forecast_boot_p10": r["forecast_boot_p10"],
                "forecast_boot_p90": r["forecast_boot_p90"],
                "shortlist_boot_p10": r["shortlist_boot_p10"],
                "shortlist_boot_p90": r["shortlist_boot_p90"],
                "top20_shortlist_pct": r["top20_shortlist_pct"],
                "recommended_3checks_pct": r["recommended_3checks_pct"],
            }
            for r in top10_sh
        ],
        "by_id": {r["id"]: r for r in sh_rows},
        "by_name": {r["name"]: r for r in sh_rows},
    }

    print(
        f"[Driving] B={n_boot} done in {res_rank['elapsed_s']}s | "
        f"Forecast Top-10 staying Top-20 (>=80%): {res_rank['n_top10_stay_top20_in_80pct']}/10 | "
        f"Shortlist Top-10 staying Top-20 (>=80%): {res_short['n_top10_stay_top20_in_80pct']}/10",
        flush=True,
    )
    return res_rank, res_short


def main() -> None:
    rng = np.random.default_rng(SEED)
    print(f"Running Mission 5 département-clustered bootstrap (B={N_BOOT}, seed={SEED})...", flush=True)
    hair = bootstrap_hair(rng, N_BOOT)
    beauty = bootstrap_beauty(rng, N_BOOT)
    driving_rank, driving_short = bootstrap_driving(rng, N_BOOT)

    out = {
        "meta": {
            "n_boot": N_BOOT,
            "seed": SEED,
            "cluster_unit": "departement",
            "interval_level": "80% (10th to 90th percentile across resampled départements)",
            "note": (
                "Each replicate resamples French départements with replacement and refits the full "
                "model, shrinkage priors, standardization, and scores. Distinct from Hair's random-weightings "
                "range (which varies factor weights on fixed data) and Beauty/Driving's 5-variant range "
                "(which compares model specifications on fixed data)."
            ),
        },
        "hair": hair,
        "beauty": beauty,
        "driving_rank": driving_rank,
        "driving_shortlist": driving_short,
    }
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
    print(f"Saved {OUT_JSON}")


if __name__ == "__main__":
    main()
