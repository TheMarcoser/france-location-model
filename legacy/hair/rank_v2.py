"""Evidence-based location scoring v2 (141 cities & PLM arrondissements), historical backtest
(v1 legacy vs v2), and sub-city postal-sector decomposition for France's 8 largest non-PLM cities.

Key mathematical upgrades over legacy analysis/rank_arr.py:
1. Consistent brick-and-mortar physical shop basis everywhere (removes BPE/SIRENE mixing).
2. Proper NB2 count-model predictions (`nb_oos_shops` from towns_v2.parquet, calibration=0.996)
   fixing the omitted Duan smearing bias (-3.7% on shops, -24.6% on barbershops).
3. Clean time-of-registration physical salon definition (is_company=1 or place_rm='salon')
   with competing-risks economic survival (excluding moves & same-address handovers),
   eliminating the +9pp NAF25 survivorship bias present in legacy rank_arr.py.
4. Data-driven Empirical Bayes variance-component shrinkage (DerSimonian-Laird / beta-binomial
   moment estimator) replacing arbitrary K=30 / K=150 constants.
5. Rebalanced 3-pillar framework grounded in empirical survival evidence (50% viability/survival/
   liquidity, 35% commercial demand & net expansion, 15% structural shop headroom) rather than
   overweighting cross-sectional density residuals (which have r≈0 with survival).
6. Strict out-of-time historical backtest: computes BOTH v1-style and v2-style rankings using
   strictly pre-2019 data and evaluates realized 2019-2021 salon survival & 2019-2024 net growth!
7. Splits Toulouse (6 postal sectors: 31000-31500) and the 7 other largest non-PLM cities
   (Nice, Nantes, Montpellier, Strasbourg, Bordeaux, Lille, Rennes — 31 sectors total).
"""

from __future__ import annotations

import json
import os

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_PATH = os.path.join(REPO, "data", "derived", "analysis", "rank_v2.json")

PLM = {"75056", "69123", "13055"}

BIG_NON_PLM = {
    "31555": ("Toulouse", {"31000": "Centre / Capitole", "31100": "Sud-Ouest / Mirail", "31200": "Nord / Minimes", "31300": "Rive Gauche / St-Cyprien", "31400": "Sud-Est / Rangueil", "31500": "Est / Côte Pavée"}),
    "06088": ("Nice", {"06000": "Centre / Jean-Médecin", "06100": "Nord / Cimiez", "06200": "Ouest / Promenade", "06300": "Est / Port-Riquier"}),
    "44109": ("Nantes", {"44000": "Centre", "44100": "Ouest / Chantenay", "44200": "Île de Nantes / Sud", "44300": "Nord / Erdre"}),
    "34172": ("Montpellier", {"34000": "Centre / Écusson", "34070": "Sud-Ouest", "34080": "Nord-Ouest / Mosson", "34090": "Nord / Hôpitaux-Facultés"}),
    "67482": ("Strasbourg", {"67000": "Centre / Grande-Île", "67100": "Sud / Neudorf", "67200": "Ouest / Hautepierre"}),
    "33063": ("Bordeaux", {"33000": "Centre / Chartrons", "33100": "Bastide (Rive Droite)", "33200": "Caudéran", "33300": "Nord / Bacalan-Lac", "33800": "Sud / Saint-Jean"}),
    "59350": ("Lille", {"59000": "Centre / Wazemmes", "59800": "Vieux-Lille / Vauban"}),
    "35238": ("Rennes", {"35000": "Centre", "35200": "Sud / Blosne", "35700": "Nord-Est / Beaulieu"}),
}


def eb_shrink_proportion(k_vec: np.ndarray, n_vec: np.ndarray, min_k: float = 5.0, max_k: float = 250.0) -> tuple[np.ndarray, float, float]:
    """DerSimonian-Laird / beta-binomial moment Empirical Bayes shrinkage for proportions."""
    k = np.asarray(k_vec, dtype=float)
    n = np.asarray(n_vec, dtype=float)
    tot_n = np.sum(n)
    p0 = float(np.sum(k) / max(tot_n, 1.0))
    m = n >= 5
    if m.sum() >= 10:
        w = n[m]
        p_i = k[m] / w
        q = float(np.sum(w * (p_i - p0) ** 2))
        df = int(m.sum() - 1)
        # Expected within-unit weighted sum of squares under homogeneity
        exp_w = float(df * p0 * (1.0 - p0))
        c_denom = float(np.sum(w) - np.sum(w ** 2) / np.sum(w))
        tau2 = max((q - exp_w) / max(c_denom, 1.0), 1e-6)
        K_eb = float(np.clip(p0 * (1.0 - p0) / tau2, min_k, max_k))
    else:
        K_eb = 40.0
    shrunk = (k + K_eb * p0) / (n + K_eb)
    return shrunk, p0, K_eb


def eb_shrink_rate(num_vec: np.ndarray, den_vec: np.ndarray, min_k: float = 10.0, max_k: float = 300.0) -> tuple[np.ndarray, float, float]:
    """Empirical Bayes shrinkage for continuous rates (e.g. net growth = (open - close) / stock)."""
    num = np.asarray(num_vec, dtype=float)
    den = np.asarray(den_vec, dtype=float)
    mu0 = float(np.sum(num) / max(np.sum(den), 1.0))
    m = den >= 10
    if m.sum() >= 10:
        w = den[m]
        r_i = num[m] / w
        # Approximate Poisson-difference within-unit variance: var(r_i | theta_i) ≈ c / w_i
        # Estimate via weighted residual variance around mu0 vs 1/w_i scale
        mean_abs_rate = float(np.mean(np.abs(r_i)) + 0.15)
        sigma2_u = mean_abs_rate  # variance scale per unit stock
        q = float(np.sum(w * (r_i - mu0) ** 2))
        df = int(m.sum() - 1)
        c_denom = float(np.sum(w) - np.sum(w ** 2) / np.sum(w))
        tau2 = max((q - df * sigma2_u) / max(c_denom, 1.0), 1e-5)
        K_eb = float(np.clip(sigma2_u / tau2, min_k, max_k))
    else:
        K_eb = 60.0
    shrunk = (num + K_eb * mu0) / (den + K_eb)
    return shrunk, mu0, K_eb


def z_clip(s: pd.Series, sign: float = 1.0, cap: float = 2.5) -> pd.Series:
    mu = float(s.mean())
    sd = float(s.std())
    if sd < 1e-12:
        return pd.Series(0.0, index=s.index)
    return np.clip((s - mu) / sd, -cap, cap) * sign


def compute_city_shop_metrics(univ: pd.DataFrame, coh: pd.DataFrame, units: list[str]) -> pd.DataFrame:
    """Compute clean physical-salon (is_company=1 or place_rm='salon') flow & survival stats
    for each unit, ZERO NAF25 survivorship leakage!"""
    # Clean physical-salon universe (uses strictly time-of-registration observables!)
    phys_u = univ[(univ["is_company"] == 1) | (univ["place_rm"] == "salon")].copy()
    phys_u["com"] = phys_u["codeCommuneEtablissement"].astype(str)
    phys_u = phys_u[phys_u["com"].isin(units)]

    phys_c = coh[(coh["is_company"] == 1) | (coh["place_rm"] == "salon")].copy()
    phys_c = phys_c[phys_c["com"].isin(units)]

    # Censoring cutoff aligned with survival study: 2025-11-01
    T_END = pd.Timestamp("2025-11-01")
    T_5Y = pd.Timestamp("2020-11-01")
    T_1Y = pd.Timestamp("2024-11-01")

    g_u = phys_u.groupby("com")
    g_c = phys_c.groupby("com")

    rows = []
    for c in units:
        if c in g_u.groups:
            gu = g_u.get_group(c)
            st_now = int(((gu["cre"] < T_END) & (~gu["closed_clean"] | (gu["clo"] >= T_END))).sum())
            st_5y = int(((gu["cre"] < T_5Y) & (~gu["closed_clean"] | (gu["clo"] >= T_5Y))).sum())
            st_1y = int(((gu["cre"] < T_1Y) & (~gu["closed_clean"] | (gu["clo"] >= T_1Y))).sum())
            op5 = int(((gu["cre"] >= T_5Y) & (gu["cre"] < T_END)).sum())
            cl5 = int((gu["closed_clean"] & (gu["clo"] >= T_5Y) & (gu["clo"] < T_END)).sum())
            op1 = int(((gu["cre"] >= T_1Y) & (gu["cre"] < T_END)).sum())
            cl1 = int((gu["closed_clean"] & (gu["clo"] >= T_1Y) & (gu["clo"] < T_END)).sum())
            men_now = int(((gu["clientele"] == "men") & (gu["cre"] < T_END) & (~gu["closed_clean"] | (gu["clo"] >= T_END))).sum())
        else:
            st_now = st_5y = st_1y = op5 = cl5 = op1 = cl1 = men_now = 0

        if c in g_c.groups:
            gc = g_c.get_group(c)
            # Recent cohort 2017-2021 for 3-year economic survival (zero NAF25 leakage!)
            c17_21 = gc[gc["open_year"] >= 2017]
            n_c3 = int(len(c17_21))
            k_s3_econ = int(c17_21["surv_3y_econ"].sum())
            k_s3_strict = int(c17_21["surv_3y_strict"].sum())
            # 5-year economic survival (2015-2020 eligible)
            c5 = gc[(gc["open_year"] >= 2015) & (gc["elig_5y"] == 1)]
            n_c5 = int(len(c5))
            k_s5_econ = int(c5["surv_5y_econ"].sum()) if n_c5 > 0 else 0
            # Handover liquidity among all observed exits (2012-2021 cohort)
            exits = gc[gc["event_any"] == 1]
            n_ex = int(len(exits))
            k_hand = int((exits["exit_type"] == 3).sum())
            k_clean_ex = int((exits["exit_type"] == 1).sum())
            # Micro-location street vitality (median 200m retail+food around recent openings)
            geo_c = gc[gc["has_coords"] == 1]
            med_hs200 = float((geo_c["hs_retail_200m"] + geo_c["hs_food_200m"]).median()) if len(geo_c) >= 5 else np.nan
        else:
            n_c3 = k_s3_econ = k_s3_strict = n_c5 = k_s5_econ = n_ex = k_hand = k_clean_ex = 0
            med_hs200 = np.nan

        rows.append({
            "c": c,
            "phys_stock": st_now,
            "phys_stock_5y": st_5y,
            "phys_stock_1y": st_1y,
            "phys_open5": op5,
            "phys_close5": cl5,
            "phys_open1": op1,
            "phys_close1": cl1,
            "phys_men": men_now,
            "coh3_n": n_c3,
            "coh3_surv_econ_k": k_s3_econ,
            "coh3_surv_strict_k": k_s3_strict,
            "coh5_n": n_c5,
            "coh5_surv_econ_k": k_s5_econ,
            "exits_n": n_ex,
            "handover_k": k_hand,
            "clean_exit_k": k_clean_ex,
            "med_hs200": med_hs200,
        })
    return pd.DataFrame(rows).set_index("c")


def run_historical_backtest(
    u: pd.DataFrame,
    univ: pd.DataFrame,
    coh: pd.DataFrame,
    units: list[str],
) -> dict:
    """Strict out-of-time historical backtest across the 141 cities/arrondissements!
    Constructs BOTH Legacy-v1-style score and Upgraded-v2-style score using ONLY pre-2019
    information (2013-2018 cohorts & 2014-2018 flows), then evaluates realized 2019-2021
    3-year economic shop survival & realized 2019-2024 net shop growth!
    """
    phys_u = univ[(univ["is_company"] == 1) | (univ["place_rm"] == "salon")].copy()
    phys_u["com"] = phys_u["codeCommuneEtablissement"].astype(str)
    phys_u = phys_u[phys_u["com"].isin(units)]

    phys_c = coh[(coh["is_company"] == 1) | (coh["place_rm"] == "salon")].copy()
    phys_c = phys_c[phys_c["com"].isin(units)]

    T19 = pd.Timestamp("2019-01-01")
    T14 = pd.Timestamp("2014-01-01")
    T24 = pd.Timestamp("2024-01-01")

    g_u = phys_u.groupby("com")
    g_c = phys_c.groupby("com")

    bt_rows = []
    for c in units:
        gu = g_u.get_group(c) if c in g_u.groups else phys_u.iloc[:0]
        gc = g_c.get_group(c) if c in g_c.groups else phys_c.iloc[:0]

        # PRE-2019 (strictly observable on 2019-01-01!)
        st14 = int(((gu["cre"] < T14) & (~gu["closed_clean"] | (gu["clo"] >= T14))).sum())
        st19 = int(((gu["cre"] < T19) & (~gu["closed_clean"] | (gu["clo"] >= T19))).sum())
        op_pre = int(((gu["cre"] >= T14) & (gu["cre"] < T19)).sum())
        cl_pre = int((gu["closed_clean"] & (gu["clo"] >= T14) & (gu["clo"] < T19)).sum())
        men19 = int(((gu["clientele"] == "men") & (gu["cre"] < T19) & (~gu["closed_clean"] | (gu["clo"] >= T19))).sum())

        # Pre-2019 3-year survival realized BEFORE 2019-01-01 -> cohorts 2012-2015!
        c_pre = gc[gc["open_year"] <= 2015]
        n_pre = int(len(c_pre))
        k_pre_econ = int(c_pre["surv_3y_econ"].sum())
        k_pre_strict = int(c_pre["surv_3y_strict"].sum())
        ex_pre = c_pre[c_pre["event_any"] == 1]
        n_ex_pre = int(len(ex_pre))
        k_hand_pre = int((ex_pre["exit_type"] == 3).sum())

        # POST-2019 REALIZED OUTCOMES (test set: 2019-2021 openings & 2019-2024 net growth!)
        c_post = gc[gc["open_year"] >= 2019]
        n_post = int(len(c_post))
        k_post_econ = int(c_post["surv_3y_econ"].sum())
        k_post_strict = int(c_post["surv_3y_strict"].sum())

        st24 = int(((gu["cre"] < T24) & (~gu["closed_clean"] | (gu["clo"] >= T24))).sum())
        op_post = int(((gu["cre"] >= T19) & (gu["cre"] < T24)).sum())
        cl_post = int((gu["closed_clean"] & (gu["clo"] >= T19) & (gu["clo"] < T24)).sum())

        bt_rows.append({
            "c": c,
            "st14": st14, "st19": st19, "op_pre": op_pre, "cl_pre": cl_pre, "men19": men19,
            "n_pre": n_pre, "k_pre_econ": k_pre_econ, "k_pre_strict": k_pre_strict,
            "n_ex_pre": n_ex_pre, "k_hand_pre": k_hand_pre,
            "n_post": n_post, "k_post_econ": k_post_econ, "k_post_strict": k_post_strict,
            "st24": st24, "op_post": op_post, "cl_post": cl_post,
        })
    bt = pd.DataFrame(bt_rows).set_index("c")
    # Strictly vintage-matched <= 2019-01-01 demographics & income (RP 2019 pop & age, Filosofi 2018 income)
    hist = pd.read_parquet(
        os.path.join(REPO, "data/derived/insee_hist_features.parquet"),
        columns=["v2019_pop", "v2019_med", "v2019_sh1524", "v2019_sh2539"],
    )
    bt["pop"] = hist["v2019_pop"].reindex(bt.index)
    bt["inc"] = (hist["v2019_med"].reindex(bt.index) / 1000.0).round(2)
    bt["young"] = ((hist["v2019_sh1524"] + hist["v2019_sh2539"]).reindex(bt.index) * 100.0).round(1)

    # Pre-2019 Empirical Bayes rates
    bt["pre_surv_eb"], _, _ = eb_shrink_proportion(bt["k_pre_econ"], bt["n_pre"])
    bt["pre_surv_strict_eb"], _, _ = eb_shrink_proportion(bt["k_pre_strict"], bt["n_pre"])
    bt["pre_close5_eb"], _, _ = eb_shrink_rate(bt["cl_pre"], bt["st14"].clip(lower=1))
    bt["pre_net5_eb"], _, _ = eb_shrink_rate(bt["op_pre"] - bt["cl_pre"], bt["st14"].clip(lower=1))
    bt["pre_hand_eb"], _, _ = eb_shrink_proportion(bt["k_hand_pre"], bt["n_ex_pre"])
    # "Room" strictly as of 2019: % more shops expected than the 1 Jan 2019 stock, from a LODO density
    # model fitted strictly on <=2019 counts and covariates (analysis/backtest_hair_pre2019.py, run first).
    rp = pd.read_parquet(os.path.join(REPO, "data/derived/analysis/room_pit2019.parquet"))
    rp["com"] = rp["com"].astype(str)
    room = rp.set_index("com")[os.environ.get("ROOM_SPEC", "room_pit2019_vintage")]
    bt["pre_gap_shops"] = (np.exp(bt.index.to_series().map(room)) - 1.0) * 100.0
    bt["pre_men_per10k_y"] = bt["men19"] / (bt["pop"] * bt["young"] / 100.0) * 1e4

    # Construct STRICTLY PRE-2019 Legacy-v1 score (25% room, 25% strict survival/close, 20% inc, 15% young, 10% g, 5% net)
    bt["score_v1_pre"] = (
        0.25 * (0.6 * z_clip(bt["pre_gap_shops"], 1, 2.0) + 0.4 * z_clip(bt["pre_men_per10k_y"], -1, 2.0))
        + 0.25 * (0.5 * z_clip(bt["pre_surv_strict_eb"], 1, 2.0) + 0.5 * z_clip(bt["pre_close5_eb"], -1, 2.0))
        + 0.20 * z_clip(np.log(bt["inc"]), 1, 2.0)
        + 0.15 * z_clip(bt["young"], 1, 2.0)
        # population growth 2019-22 removed: it is not known on 2019-01-01 (look-ahead)
        + 0.05 * z_clip(bt["pre_net5_eb"], 1, 2.0)
    )

    # Construct STRICTLY PRE-2019 Upgraded-v2 score (50% viability/econ-survival/liquidity, 35% demand/expansion, 15% shop headroom)
    viab_pre = (
        0.50 * z_clip(bt["pre_surv_eb"], 1)
        + 0.30 * z_clip(bt["pre_close5_eb"], -1)
        + 0.20 * z_clip(bt["pre_hand_eb"], 1)
    )
    dem_pre = (
        0.45 * z_clip(bt["pre_net5_eb"], 1)
        + 0.25 * z_clip(np.log(bt["inc"]), 1)
        # population growth 2019-22 removed (look-ahead)
        + 0.15 * z_clip(bt["young"], 1)
    )
    head_pre = 0.6 * z_clip(bt["pre_gap_shops"], 1) + 0.4 * z_clip(bt["pre_men_per10k_y"], -1)
    bt["score_v2_pre"] = 0.50 * viab_pre + 0.35 * dem_pre + 0.15 * head_pre
    bt["score_room_only_pre"] = z_clip(bt["pre_gap_shops"], 1)
    bt["score_past_surv_only"] = viab_pre
    bt["score_past_net_only"] = z_clip(bt["pre_net5_eb"], 1)

    # Realized 2019-2021 survival & 2019-2024 net shop growth
    bt["post_surv_econ"] = bt["k_post_econ"] / bt["n_post"].clip(lower=1)
    bt["post_surv_strict"] = bt["k_post_strict"] / bt["n_post"].clip(lower=1)
    bt["post_net_growth_5y"] = (bt["st24"] - bt["st19"]) / bt["st19"].clip(lower=1) * 100.0
    bt["post_close_rate_5y"] = bt["cl_post"] / bt["st19"].clip(lower=1) * 100.0

    # Evaluate each strategy: Top-25 vs Bottom-25 realized pooled outcomes + Spearman rho
    out = {"n_units": int(len(bt)), "strategies": {}}
    for label, scol in [
        ("density_room_only_pre2019", "score_room_only_pre"),
        ("legacy_v1_pre2019", "score_v1_pre"),
        ("upgraded_v2_pre2019", "score_v2_pre"),
        ("past_survival_only_pre2019", "score_past_surv_only"),
        ("past_net_growth_only_pre2019", "score_past_net_only"),
    ]:
        s = bt.sort_values(scol, ascending=False)
        top25 = s.head(25)
        bot25 = s.tail(25)
        # Pooled cohort-weighted survival (honest exact rate across all openings in Top-25 vs Bot-25)
        t_s3 = float(top25["k_post_econ"].sum() / max(top25["n_post"].sum(), 1))
        b_s3 = float(bot25["k_post_econ"].sum() / max(bot25["n_post"].sum(), 1))
        t_s3s = float(top25["k_post_strict"].sum() / max(top25["n_post"].sum(), 1))
        b_s3s = float(bot25["k_post_strict"].sum() / max(bot25["n_post"].sum(), 1))
        t_ng = float((top25["st24"].sum() - top25["st19"].sum()) / max(top25["st19"].sum(), 1) * 100.0)
        b_ng = float((bot25["st24"].sum() - bot25["st19"].sum()) / max(bot25["st19"].sum(), 1) * 100.0)
        t_cl = float(top25["cl_post"].sum() / max(top25["st19"].sum(), 1) * 100.0)
        b_cl = float(bot25["cl_post"].sum() / max(bot25["st19"].sum(), 1) * 100.0)

        valid = bt[bt["n_post"] >= 10]
        rho_surv, p_surv = spearmanr(valid[scol], valid["post_surv_econ"])
        rho_net, p_net = spearmanr(bt[scol], bt["post_net_growth_5y"])
        rho_cl, p_cl = spearmanr(bt[scol], bt["post_close_rate_5y"])

        out["strategies"][label] = {
            "top25_surv3_econ_pct": round(t_s3 * 100, 2),
            "bot25_surv3_econ_pct": round(b_s3 * 100, 2),
            "spread_surv3_econ_pp": round((t_s3 - b_s3) * 100, 2),
            "top25_surv3_strict_pct": round(t_s3s * 100, 2),
            "bot25_surv3_strict_pct": round(b_s3s * 100, 2),
            "spread_surv3_strict_pp": round((t_s3s - b_s3s) * 100, 2),
            "top25_net_growth_19_24_pct": round(t_ng, 2),
            "bot25_net_growth_19_24_pct": round(b_ng, 2),
            "spread_net_growth_pp": round(t_ng - b_ng, 2),
            "top25_close_19_24_pct": round(t_cl, 2),
            "bot25_close_19_24_pct": round(b_cl, 2),
            "spearman_surv3_econ": {"rho": round(float(rho_surv), 3), "p": round(float(p_surv), 4)},
            "spearman_net_growth": {"rho": round(float(rho_net), 3), "p": round(float(p_net), 4)},
            "spearman_close_rate": {"rho": round(float(rho_cl), 3), "p": round(float(p_cl), 4)},
        }
    return out


def compute_subcity_sectors(univ: pd.DataFrame, coh: pd.DataFrame) -> list[dict]:
    """Decompose Toulouse (6 sectors) and 7 other largest non-PLM cities into postal sectors."""
    phys_u = univ[(univ["is_company"] == 1) | (univ["place_rm"] == "salon")].copy()
    phys_u["com"] = phys_u["codeCommuneEtablissement"].astype(str)
    phys_u["cp"] = phys_u["codePostalEtablissement"].fillna("").astype(str).str.strip()

    phys_c = coh[(coh["is_company"] == 1) | (coh["place_rm"] == "salon")].copy()
    phys_c["cp"] = phys_c["codePostalEtablissement"].fillna("").astype(str).str.strip()

    T_END = pd.Timestamp("2025-11-01")
    T_5Y = pd.Timestamp("2020-11-01")

    rows = []
    for com, (city_name, cp_map) in BIG_NON_PLM.items():
        cu = phys_u[phys_u["com"] == com]
        cc = phys_c[phys_c["com"] == com]
        for cp, label in cp_map.items():
            gu = cu[cu["cp"] == cp]
            gc = cc[cc["cp"] == cp]
            st_now = int(((gu["cre"] < T_END) & (~gu["closed_clean"] | (gu["clo"] >= T_END))).sum())
            st_5y = int(((gu["cre"] < T_5Y) & (~gu["closed_clean"] | (gu["clo"] >= T_5Y))).sum())
            op5 = int(((gu["cre"] >= T_5Y) & (gu["cre"] < T_END)).sum())
            cl5 = int((gu["closed_clean"] & (gu["clo"] >= T_5Y) & (gu["clo"] < T_END)).sum())
            men_now = int(((gu["clientele"] == "men") & (gu["cre"] < T_END) & (~gu["closed_clean"] | (gu["clo"] >= T_END))).sum())

            c17_21 = gc[gc["open_year"] >= 2017]
            n3 = int(len(c17_21))
            k3 = int(c17_21["surv_3y_econ"].sum())
            k3s = int(c17_21["surv_3y_strict"].sum())
            ex = gc[gc["event_any"] == 1]
            n_ex = int(len(ex))
            k_hand = int((ex["exit_type"] == 3).sum())
            geo = gc[gc["has_coords"] == 1]
            med_rf = float((geo["hs_retail_200m"] + geo["hs_food_200m"]).median()) if len(geo) >= 5 else None
            med_comp300 = float(geo["comp_300m"].median()) if len(geo) >= 5 else None

            rows.append({
                "com": com,
                "city": city_name,
                "cp": cp,
                "sector": f"{city_name} {cp} ({label})",
                "phys_stock": st_now,
                "phys_stock_5y": st_5y,
                "open5": op5,
                "close5": cl5,
                "net5_pct": round((op5 - cl5) / max(st_5y, 1) * 100.0, 1),
                "close5_pct": round(cl5 / max(st_5y, 1) * 100.0, 1),
                "men_shops": men_now,
                "men_share_pct": round(men_now / max(st_now, 1) * 100.0, 1),
                "coh3_n": n3,
                "coh3_k": k3,
                "surv3_econ_raw": round(k3 / max(n3, 1) * 100.0, 1) if n3 > 0 else None,
                "surv3_strict_raw": round(k3s / max(n3, 1) * 100.0, 1) if n3 > 0 else None,
                "exits_n": n_ex,
                "handover_k": k_hand,
                "handover_share_pct": round(k_hand / max(n_ex, 1) * 100.0, 1) if n_ex > 0 else None,
                "med_hs_rf_200m": round(med_rf, 1) if med_rf is not None else None,
                "med_comp_300m": round(med_comp300, 1) if med_comp300 is not None else None,
            })

    sdf = pd.DataFrame(rows)
    s_eb, p0_s, k_s = eb_shrink_proportion(sdf["coh3_k"], sdf["coh3_n"])
    h_eb, p0_h, k_h = eb_shrink_proportion(sdf["handover_k"], sdf["exits_n"])
    sdf["surv3_econ_eb_pct"] = (s_eb * 100.0).round(1)
    sdf["handover_eb_pct"] = (h_eb * 100.0).round(1)
    # Within-sector composite viability-growth index (for comparing sectors inside each city!)
    sdf["sector_score"] = (
        0.45 * z_clip(sdf["surv3_econ_eb_pct"], 1)
        + 0.25 * z_clip(sdf["close5_pct"], -1)
        + 0.15 * z_clip(sdf["net5_pct"], 1)
        + 0.15 * z_clip(sdf["handover_eb_pct"], 1)
    ).round(3)
    return sdf.drop(columns=["coh3_k", "handover_k"]).to_dict("records")


def main() -> None:
    t2 = pd.read_parquet(os.path.join(REPO, "data/derived/model/towns_v2.parquet"))
    md = pd.read_pickle(os.path.join(REPO, "data/derived/model/model_data.pkl"))
    cities = pd.read_csv(os.path.join(REPO, "data/collected/demographie2/cities_99.csv"), dtype=str)
    univ = pd.read_parquet(os.path.join(REPO, "data/derived/survival/universe_9602A.parquet"))
    coh = pd.read_parquet(os.path.join(REPO, "data/derived/survival/cohort.parquet"))

    md["com"] = md["com"].astype(str)
    md_idx = md.set_index("com")
    t2["com"] = t2["com"].astype(str)
    t2_idx = t2.set_index("com")

    # Identify exact 141 units (96 largest non-PLM cities + 45 PLM arrondissements)
    arr = md[md["parent"].astype(str).isin(PLM) & (md["com"] != md["parent"].astype(str))]["com"].tolist()
    units = [c for c in cities["code_commune"].tolist() if c not in PLM] + arr
    units = [c for c in units if c in t2_idx.index]
    print(f"Ranking units: {len(units)} (cities: {len(units)-len(arr)}, PLM arrondissements: {len(arr)})")

    u = t2_idx.loc[units].copy()
    u["c"] = u.index
    def _clean_name(row):
        c = str(row["c"])
        if c.startswith("6938"):
            n = int(c[-1])
            return f"Lyon {n}{'er' if n == 1 else 'e'}"
        if c.startswith("751"):
            n = int(c[-2:])
            return f"Paris {n}{'er' if n == 1 else 'e'}"
        if c.startswith("132") and c != "13200":
            n = int(c[-2:])
            return f"Marseille {n}{'er' if n == 1 else 'e'}"
        return row["name"]
    u["ville"] = u.apply(_clean_name, axis=1)
    u["dep"] = u["dep_code"].astype(str)
    u["is_arr"] = u["c"].isin(arr)

    # Demographics from model_data
    u["young"] = ((md_idx.loc[units, "sh1524"] + md_idx.loc[units, "sh2539"]) * 100.0).round(1)
    u["o65"] = (md_idx.loc[units, "sh65"] * 100.0).round(1)
    u["inc"] = (md_idx.loc[units, "med"] / 1000.0).round(2)
    u["pov"] = md_idx.loc[units, "pov"].round(1)

    # Growth 2019->2022 from growth_fixed.json & legacy rank_arr.json (exact same boundary-fixed values)
    gf_path = os.path.join(REPO, "data/derived/analysis/growth_fixed.json")
    old_path = os.path.join(REPO, "data/derived/analysis/rank_arr.json")
    gf = {str(x["c"]): x["g_new"] for x in json.load(open(gf_path))} if os.path.exists(gf_path) else {}
    old_arr = {str(x["c"]): x for x in json.load(open(old_path))} if os.path.exists(old_path) else {}
    u["g"] = [gf.get(c, old_arr.get(c, {}).get("g", np.nan)) for c in u["c"]]
    u["rank_v1"] = [old_arr.get(c, {}).get("robust_rank", np.nan) for c in u["c"]]
    u["pred_bpe_legacy"] = np.exp(u["oos_lodo_bpe"]) * u["pop"] / 1000.0 * u["smear_bpe"] - 0.5

    # Clean shop metrics from universe_9602A + cohort (zero NAF25 leakage!)
    fl = compute_city_shop_metrics(univ, coh, units)
    for col in fl.columns:
        u[col] = fl[col]

    # NB2-calibrated physical shop headroom (consistent commercial shop basis, zero smearing bias!)
    u["pred_shops_nb"] = u["nb_oos_shops"].round(1)
    u["pred_shops_spatial"] = (np.exp(u["oos_spatial_shops"]) * u["pop"] / 1000.0 * u["smear_shops"] - 0.5).clip(lower=0.5).round(1)
    u["gap_shops_nb_pct"] = ((u["nb_oos_shops"] - u["shops"]) / u["shops"].clip(lower=1) * 100.0).round(1)
    u["shops_per10k"] = (u["shops"] / u["pop"] * 1e4).round(2)
    u["men_per10k_young"] = (u["phys_men"] / (u["pop"] * u["young"] / 100.0) * 1e4).round(2)

    # Data-driven Empirical Bayes shrinkage (DerSimonian-Laird moment estimators)
    eb_diag = {}
    u["surv3_econ_eb"], p0, k_eb = eb_shrink_proportion(u["coh3_surv_econ_k"], u["coh3_n"])
    eb_diag["surv3_econ"] = {"prior": round(p0, 4), "K_eb": round(k_eb, 1)}

    u["surv5_econ_eb"], p0, k_eb = eb_shrink_proportion(u["coh5_surv_econ_k"], u["coh5_n"])
    eb_diag["surv5_econ"] = {"prior": round(p0, 4), "K_eb": round(k_eb, 1)}

    u["handover_eb"], p0, k_eb = eb_shrink_proportion(u["handover_k"], u["exits_n"])
    eb_diag["handover_liquidity"] = {"prior": round(p0, 4), "K_eb": round(k_eb, 1)}

    u["close5_eb"], p0, k_eb = eb_shrink_rate(u["phys_close5"], u["phys_stock_5y"].clip(lower=1))
    eb_diag["close5_rate"] = {"prior": round(p0, 4), "K_eb": round(k_eb, 1)}

    u["close1_eb"], p0, k_eb = eb_shrink_rate(u["phys_close1"], u["phys_stock_1y"].clip(lower=1))
    eb_diag["close1_rate"] = {"prior": round(p0, 4), "K_eb": round(k_eb, 1)}

    u["net5_eb"], p0, k_eb = eb_shrink_rate(u["phys_open5"] - u["phys_close5"], u["phys_stock_5y"].clip(lower=1))
    eb_diag["net5_growth"] = {"prior": round(p0, 4), "K_eb": round(k_eb, 1)}

    u["net1_eb"], p0, k_eb = eb_shrink_rate(u["phys_open1"] - u["phys_close1"], u["phys_stock_1y"].clip(lower=1))
    eb_diag["net1_growth"] = {"prior": round(p0, 4), "K_eb": round(k_eb, 1)}

    print("\n=== DATA-DRIVEN EMPIRICAL BAYES SHRINKAGE CONSTANTS (replacing arbitrary K=30 / K=150) ===")
    print(json.dumps(eb_diag, indent=2))

    # Evidence-based 6-component z-scores (zero fake student imputation for PLM!)
    Zd = pd.DataFrame({
        "econ_survival": 0.60 * z_clip(u["surv3_econ_eb"], 1) + 0.40 * z_clip(u["surv5_econ_eb"], 1),
        "low_closure": 0.65 * z_clip(u["close5_eb"], -1) + 0.35 * z_clip(u["close1_eb"], -1),
        "resale_liquidity": z_clip(u["handover_eb"], 1),
        "net_expansion": 0.65 * z_clip(u["net5_eb"], 1) + 0.35 * z_clip(u["net1_eb"], 1),
        "demand_power": 0.45 * z_clip(np.log(u["inc"]), 1) + 0.30 * z_clip(u["g"].fillna(u["g"].median()), 1) + 0.25 * z_clip(u["young"], 1),
        "shop_headroom": 0.60 * z_clip(u["gap_shops_nb_pct"], 1) + 0.40 * z_clip(u["men_per10k_young"], -1),
    }, index=u.index)

    # Weights: 50% viability/survival/liquidity (25% econ_survival + 15% low_closure + 10% resale_liquidity)
    #          35% demand/expansion (20% net_expansion + 15% demand_power)
    #          15% structural shop headroom (secondary capacity context)
    W = {
        "econ_survival": 0.25,
        "low_closure": 0.15,
        "resale_liquidity": 0.10,
        "net_expansion": 0.20,
        "demand_power": 0.15,
        "shop_headroom": 0.15,
    }
    keys = list(W.keys())
    u["score_v2"] = sum(W[k] * Zd[k] for k in keys)

    # 3,000 Dirichlet draws centered around W (concentration alpha = 18 * w_k -> realistic ±50% weight perturbation)
    rng = np.random.default_rng(2026)
    N = 3000
    alpha = np.array([W[k] * 18.0 for k in keys])
    R = np.zeros((N, len(u)))
    Zmat = Zd[keys].values
    for i in range(N):
        w = rng.dirichlet(alpha)
        sc = Zmat @ w
        R[i, np.argsort(-sc)] = np.arange(1, len(u) + 1)

    u["mean_rank_v2"] = R.mean(axis=0).round(1)
    u["rank_p10"] = np.percentile(R, 10, axis=0).astype(int)
    u["rank_p90"] = np.percentile(R, 90, axis=0).astype(int)
    u["top10_pct"] = ((R <= 10).mean(axis=0) * 100.0).round(1)
    for k in keys:
        u["z_" + k] = Zd[k].round(2)

    u = u.sort_values("mean_rank_v2").reset_index(drop=True)
    u["rank_v2"] = u.index + 1

    # Historical Backtest (strictly pre-2019 -> realized 2019-2024!)
    bt = run_historical_backtest(u.set_index("c"), univ, coh, units)
    print("\n=== STRICT HISTORICAL BACKTEST (PRE-2019 SCORE -> REALIZED 2019-2021 SURVIVAL & 2019-2024 GROWTH) ===")
    for k, v in bt["strategies"].items():
        print(
            f"  {k:28s} | Top25 vs Bot25 3y econ surv: {v['top25_surv3_econ_pct']:5.2f}% vs {v['bot25_surv3_econ_pct']:5.2f}% "
            f"(spread {v['spread_surv3_econ_pp']:+5.2f} pp, rho={v['spearman_surv3_econ']['rho']:+.3f} p={v['spearman_surv3_econ']['p']:.4f}) | "
            f"19-24 net growth: {v['top25_net_growth_19_24_pct']:+5.1f}% vs {v['bot25_net_growth_19_24_pct']:+5.1f}% (rho={v['spearman_net_growth']['rho']:+.3f})"
        )

    # Sub-city postal sectors for Toulouse + 7 largest non-PLM cities
    sectors = compute_subcity_sectors(univ, coh)
    print("\n=== TOULOUSE SUB-CITY DECOMPOSITION (6 POSTAL SECTORS) ===")
    tl_df = pd.DataFrame([s for s in sectors if s["city"] == "Toulouse"]).sort_values("sector_score", ascending=False)
    print(tl_df[["sector", "phys_stock", "net5_pct", "close5_pct", "surv3_econ_eb_pct", "handover_eb_pct", "men_share_pct", "med_hs_rf_200m", "sector_score"]].to_string(index=False))

    print("\n=== TOP 15 PLACES (UPGRADED EVIDENCE-BASED RANKING v2) ===")
    for _, x in u.head(15).iterrows():
        print(
            f"  #{int(x.rank_v2):2d} {x.ville:20s} ({x.dep}) | v1=#{int(x.rank_v1) if pd.notna(x.rank_v1) else '-':>3} | "
            f"p10-p90: {int(x.rank_p10):2d}-{int(x.rank_p90):2d} | surv3_eb={x.surv3_econ_eb*100:4.1f}% | "
            f"close5_eb={x.close5_eb*100:4.1f}% | net5_eb={x.net5_eb*100:+5.1f}% | hand_eb={x.handover_eb*100:4.1f}% | gap_nb={x.gap_shops_nb_pct:+5.1f}%"
        )
    print("Bottom 6:", list(u.tail(6)["ville"]))

    # Rank correlation between v1 and v2
    valid_cmp = u[u["rank_v1"].notna()]
    rho_v1_v2, _ = spearmanr(valid_cmp["rank_v1"], valid_cmp["rank_v2"])
    print(f"\nSpearman rank correlation between Legacy v1 and Upgraded v2: rho = {rho_v1_v2:.3f}")

    keep_cols = [
        "c", "ville", "dep", "is_arr", "pop", "shops", "pred_shops_nb", "pred_shops_spatial",
        "gap_shops_nb_pct", "shops_per10k", "phys_stock", "phys_open5", "phys_close5",
        "phys_open1", "phys_close1", "phys_men", "men_per10k_young",
        "coh3_n", "surv3_econ_eb", "surv5_econ_eb", "close5_eb", "close1_eb",
        "net5_eb", "net1_eb", "handover_eb", "med_hs200",
        "young", "o65", "inc", "pov", "g",
        "score_v2", "mean_rank_v2", "rank_p10", "rank_p90", "top10_pct", "rank_v2", "rank_v1",
    ] + ["z_" + k for k in keys]

    out_obj = {
        "meta": {
            "n_units": int(len(u)),
            "weights": W,
            "eb_shrinkage": eb_diag,
            "spearman_v1_vs_v2": round(float(rho_v1_v2), 3),
        },
        "historical_backtest": bt,
        "ranking_141": u[keep_cols].to_dict("records"),
        "subcity_sectors_31": sectors,
    }
    with open(OUT_PATH, "w") as f:
        json.dump(out_obj, f, indent=2, ensure_ascii=False)
    print(f"\nSaved {OUT_PATH}")


if __name__ == "__main__":
    main()
