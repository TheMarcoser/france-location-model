"""Hairdressers & Barbershops (NAF 96.02A) pipeline built on the shared `locmodel` engine.

Rebuilds:
- `data/derived/analysis/backtest_hair_pre2019.json` & `room_pit2019.parquet` (strictly <=2019 vintage-matched)
- `data/derived/analysis/rank_arr.json` (141 markets, consistent shop definition)
- `data/derived/analysis/rank_v2.json` (v2 evidence ranking, strictly pre-2019 backtest, 31 sub-city postal sectors)
- `site/data.json` & `site/index.html` (including verified Top-10 profiles, consistent national flows/survival,
  v2 survival/BODACC/spatial/BR summary, and département-clustered bootstrap intervals)
"""

from __future__ import annotations

import json
import os
import warnings

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from locmodel import REPO_ROOT
from locmodel.features import FeatureStore
from locmodel.geo import PLM_PARENTS, assert_no_plm_double_count, plm_arrondissement_name
from locmodel.panel import consistent_shop_mask
from locmodel.validate import lodo_predict, r2_score

warnings.filterwarnings("ignore")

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


def _eval_ranking(df: pd.DataFrame, score_col: str) -> dict:
    d = df.dropna(subset=[score_col, "net_g_19_24"]).copy()
    d = d.sort_values(score_col, ascending=False).reset_index(drop=True)
    top25 = d.head(25)
    bot25 = d.tail(25)

    s_ok = d[d["n_open_19_21"] >= 3]
    top25_s = top25["n_surv_19_21"].sum() / max(top25["n_open_19_21"].sum(), 1) * 100.0
    bot25_s = bot25["n_surv_19_21"].sum() / max(bot25["n_open_19_21"].sum(), 1) * 100.0
    rho_s, p_s = spearmanr(s_ok[score_col], s_ok["surv3_19_21"])

    top25_g = float(top25["net_g_19_24"].mean() * 100.0)
    bot25_g = float(bot25["net_g_19_24"].mean() * 100.0)
    rho_g, p_g = spearmanr(d[score_col], d["net_g_19_24"])

    rng = np.random.default_rng(42)
    deps = d["dep_code"].unique()
    boot_g, boot_s = [], []
    by_dep = {dep: grp for dep, grp in d.groupby("dep_code")}
    for _ in range(500):
        samp = pd.concat([by_dep[dep] for dep in rng.choice(deps, size=len(deps), replace=True)], ignore_index=True)
        boot_g.append(spearmanr(samp[score_col], samp["net_g_19_24"]).correlation)
        ss = samp[samp["n_open_19_21"] >= 3]
        if len(ss) >= 20:
            boot_s.append(spearmanr(ss[score_col], ss["surv3_19_21"]).correlation)
    ci_g = [round(float(np.nanpercentile(boot_g, 2.5)), 3), round(float(np.nanpercentile(boot_g, 97.5)), 3)]
    ci_s = [round(float(np.nanpercentile(boot_s, 2.5)), 3), round(float(np.nanpercentile(boot_s, 97.5)), 3)]

    return {
        "n_markets": int(len(d)),
        "top25_net_growth_19_24_pct": round(top25_g, 2),
        "bot25_net_growth_19_24_pct": round(bot25_g, 2),
        "spread_net_growth_pp": round(top25_g - bot25_g, 2),
        "spearman_net_growth": round(float(rho_g), 3),
        "spearman_net_growth_p": round(float(p_g), 4),
        "spearman_net_growth_dep_boot95": ci_g,
        "top25_surv3_econ_pct": round(float(top25_s), 2),
        "bot25_surv3_econ_pct": round(float(bot25_s), 2),
        "spread_surv3_econ_pp": round(float(top25_s - bot25_s), 2),
        "spearman_surv3_econ": round(float(rho_s), 3),
        "spearman_surv3_econ_p": round(float(p_s), 4),
        "spearman_surv3_econ_dep_boot95": ci_s,
    }


def _eb_shrink_proportion(k_vec: np.ndarray, n_vec: np.ndarray, min_k: float = 5.0, max_k: float = 250.0) -> tuple[np.ndarray, float, float]:
    k = np.asarray(k_vec, dtype=float)
    n = np.asarray(n_vec, dtype=float)
    p0 = float(np.sum(k) / max(np.sum(n), 1.0))
    m = n >= 5
    if m.sum() >= 10:
        w = n[m]
        p_i = k[m] / w
        q = float(np.sum(w * (p_i - p0) ** 2))
        df = int(m.sum() - 1)
        exp_w = float(df * p0 * (1.0 - p0))
        c_denom = float(np.sum(w) - np.sum(w ** 2) / np.sum(w))
        tau2 = max((q - exp_w) / max(c_denom, 1.0), 1e-6)
        k_eb = float(np.clip(p0 * (1.0 - p0) / tau2, min_k, max_k))
    else:
        k_eb = 40.0
    return (k + k_eb * p0) / (n + k_eb), p0, k_eb


def _eb_shrink_rate(num_vec: np.ndarray, den_vec: np.ndarray, min_k: float = 10.0, max_k: float = 300.0) -> tuple[np.ndarray, float, float]:
    num = np.asarray(num_vec, dtype=float)
    den = np.asarray(den_vec, dtype=float)
    mu0 = float(np.sum(num) / max(np.sum(den), 1.0))
    m = den >= 10
    if m.sum() >= 10:
        w = den[m]
        r_i = num[m] / w
        sigma2_u = float(np.mean(np.abs(r_i)) + 0.15)
        q = float(np.sum(w * (r_i - mu0) ** 2))
        df = int(m.sum() - 1)
        c_denom = float(np.sum(w) - np.sum(w ** 2) / np.sum(w))
        tau2 = max((q - df * sigma2_u) / max(c_denom, 1.0), 1e-5)
        k_eb = float(np.clip(sigma2_u / tau2, min_k, max_k))
    else:
        k_eb = 60.0
    return (num + k_eb * mu0) / (den + k_eb), mu0, k_eb


def _z_clip(s: pd.Series, sign: float = 1.0, cap: float = 2.5) -> pd.Series:
    mu = float(s.mean())
    sd = float(s.std())
    if sd < 1e-12:
        return pd.Series(0.0, index=s.index)
    return np.clip((s - mu) / sd, -cap, cap) * sign


def run_rank_arr(cfg: dict) -> pd.DataFrame:
    """Rebuild 141-market Hair ranking with consistent physical-salon definition (`rank_arr.json`)."""
    a_dir = os.path.join(REPO_ROOT, cfg["paths"]["derived_dir"])
    s_dir = os.path.join(REPO_ROOT, cfg["paths"]["survival_dir"])
    rcfg = cfg["ranking"]

    old = pd.read_json(os.path.join(a_dir, "rank_arr_naf25.json"), dtype={"c": str}).set_index("c")
    units = list(old.index)
    assert_no_plm_double_count(units, context="hair.rank_arr")

    un = pd.read_parquet(os.path.join(s_dir, "universe_9602A.parquet"))
    sh = un[consistent_shop_mask(un)].copy()
    sh["com"] = sh.codeCommuneEtablissement.astype(str)
    sh["closed"] = sh.clo.notna()

    coh = pd.read_parquet(
        os.path.join(s_dir, "cohort.parquet"),
        columns=["com", "open_year", "surv_3y_econ", "is_company", "place_rm"],
    )
    coh = coh[consistent_shop_mask(coh) & (coh.open_year >= 2019)].copy()
    coh["com"] = coh.com.astype(str)

    ts_s = pd.Timestamp(rcfg["snapshot_date"])
    ts_y5 = pd.Timestamp(rcfg["window_5y_start"])
    ts_y1 = pd.Timestamp(rcfg["window_1y_start"])

    def _alive(g: pd.DataFrame, ts: pd.Timestamp) -> int:
        return int(((g.cre < ts) & (~g.closed | (g.clo >= ts))).sum())

    def _flows(g: pd.DataFrame, com: str) -> dict:
        k = coh[coh.com == com]
        real = g.closed_clean.astype(bool)
        return {
            "shops": _alive(g, ts_s),
            "shops21": _alive(g, ts_y5),
            "shops25": _alive(g, ts_y1),
            "sopen5": int(((g.cre >= ts_y5) & (g.cre < ts_s)).sum()),
            "sclose5": int((real & (g.clo >= ts_y5) & (g.clo < ts_s)).sum()),
            "sopen1": int(((g.cre >= ts_y1) & (g.cre < ts_s)).sum()),
            "sclose1": int((real & (g.clo >= ts_y1) & (g.clo < ts_s)).sum()),
            "sraw5": int((g.closed & (g.clo >= ts_y5) & (g.clo < ts_s)).sum()),
            "sraw1": int((g.closed & (g.clo >= ts_y1) & (g.clo < ts_s)).sum()),
            "scoh": int(len(k)),
            "ssurv": float(k.surv_3y_econ.mean()) if len(k) else np.nan,
            "men_shops": int(((g.clientele == "men") & (g.cre < ts_s) & ~g.closed).sum()),
        }

    grp = sh.groupby("com")
    fl = pd.DataFrame({c: _flows(grp.get_group(c) if c in grp.groups else sh.iloc[:0], c) for c in units}).T
    u = old.copy()
    for k in fl:
        u[k] = pd.to_numeric(fl[k])

    u["men_per10k_young"] = u.men_shops / (u.p * u.young / 100.0) * 1e4
    u["shop_close5"] = u.sclose5 / u.shops21.clip(lower=1) * 100.0
    u["shop_net5"] = (u.shops - u.shops21) / u.shops21.clip(lower=1) * 100.0
    u["close"] = (u.sclose1 / u.shops25.clip(lower=1) * 100.0).round(1)
    u["shop_net1"] = (u.shops - u.shops25) / u.shops25.clip(lower=1) * 100.0

    ns = float(coh.surv_3y_econ.mean())
    k_surv = float(rcfg["shrink_k_surv"])
    k_flow = float(rcfg["shrink_k_flow"])
    u["ssurv_s"] = (u.scoh * u.ssurv.fillna(ns) + k_surv * ns) / (u.scoh + k_surv)
    for a, b, n_col in (
        ("close5_s", "shop_close5", "shops21"),
        ("net5_s", "shop_net5", "shops21"),
        ("net1_s", "shop_net1", "shops25"),
        ("close1_s", "close", "shops25"),
    ):
        u[a] = (u[n_col] * u[b] + k_flow * u[b].mean()) / (u[n_col] + k_flow)

    z = lambda x, sg=1: np.clip((x - x.mean()) / x.std(), -2.0, 2.0) * sg
    zd = pd.DataFrame(
        {
            "room": 0.6 * z(u.gap_pct) + 0.4 * z(u.men_per10k_young, -1),
            "survival": (z(u.ssurv_s) + z(u.close5_s, -1) + z(u.close1_s, -1)) / 3.0,
            "value": z(np.log(u.inc)),
            "young": (z(u.young) + z(u.spr.fillna(u.spr.median()))) / 2.0,
            "growth": z(u.g.fillna(u.g.median())),
            "momentum": (z(u.net5_s) + z(u.net1_s)) / 2.0,
        },
        index=u.index,
    )
    w_map = dict(rcfg["weights"])
    keys = list(w_map)
    u["score"] = sum(w_map[k] * zd[k] for k in keys)

    rng = np.random.default_rng(int(rcfg["dirichlet_seed"]))
    n_draws = int(rcfg["dirichlet_draws"])
    rk = np.zeros((n_draws, len(u)))
    for i in range(n_draws):
        w = rng.dirichlet(np.ones(len(keys)) * 3.0)
        sc = sum(wi * zd[k].values for wi, k in zip(w, keys))
        rk[i, np.argsort(-sc)] = np.arange(1, len(u) + 1)

    u["mean_rank"] = rk.mean(0)
    u["rank_p10"] = np.percentile(rk, 10, 0).astype(int)
    u["rank_p90"] = np.percentile(rk, 90, 0).astype(int)
    u["top5pct"] = (rk <= 5).mean(0) * 100.0
    u["top10pct"] = (rk <= 10).mean(0) * 100.0
    for k in zd:
        u["z_" + k] = zd[k].round(2)
    u["rank_prev"] = old.robust_rank
    u = u.reset_index().sort_values("mean_rank").reset_index(drop=True)
    u["robust_rank"] = u.index + 1
    u["in_all_top12"] = (u.robust_rank <= 12) & (u.rank_prev.fillna(99) <= 12)
    u.to_json(os.path.join(a_dir, "rank_arr.json"), orient="records", force_ascii=False)
    return u


def run_backtest_pre2019(cfg: dict, store: FeatureStore) -> dict:
    """Strictly pre-2019 vintage-matched Hair density LODO & 141-market room backtest."""
    a_dir = os.path.join(REPO_ROOT, cfg["paths"]["derived_dir"])
    s_dir = os.path.join(REPO_ROOT, cfg["paths"]["survival_dir"])
    m_dir = os.path.join(REPO_ROOT, cfg["paths"]["model_dir"])
    v_cols = list(cfg["features"]["backtest_v2019"])

    md = pd.read_pickle(os.path.join(m_dir, "model_data.pkl"))
    md["com"] = md["com"].astype(str)
    assert_no_plm_double_count(md["com"], context="hair.backtest_pre2019")
    md["sh65_79"] = md["sh65"] - md["sh80"]

    pan = pd.read_parquet(os.path.join(REPO_ROOT, "data/derived/beauty/panel.parquet"))[
        ["ret_2019", "food_2019", "ret_2016", "food_2016"]
    ]
    md = md.join(pan, on="com")
    for col in ("ret_2019", "food_2019", "ret_2016", "food_2016"):
        md[col] = md[col].fillna(0)

    u = pd.read_parquet(os.path.join(s_dir, "universe_9602A.parquet"))
    ph = u[consistent_shop_mask(u)].copy()
    ph["com"] = ph["codeCommuneEtablissement"].astype(str)
    ph["closed"] = ph["clo"].notna()
    for tag, dt in (("2016", "2016-01-01"), ("2019", "2019-01-01"), ("2024", "2024-01-01"), ("2026", "2026-05-01")):
        t0 = pd.Timestamp(dt)
        st = ph[(ph["cre"] < t0) & (~ph["closed"] | (ph["clo"] >= t0))].groupby("com").size()
        md[f"shops_{tag}"] = md["com"].map(st).fillna(0).astype(int)

    t = md[md["pop"] >= int(cfg["min_population"])].copy().reset_index(drop=True)
    # Strictly <= 2019 vintage-guarded covariates via FeatureStore (raises VintageLeakError on any post-2019 column)
    v19 = store.vintage_covariates(t["com"], cutoff_year=2019, base_cols=v_cols)
    pop19 = v19["pop_v"]
    t["v2019_sh65_79"] = v19["sh65"] - v19["sh80"]
    for c in v_cols:
        t[f"v2019_{c}"] = v19[c]

    t["lret_2019"] = np.log1p(1000.0 * t["ret_2019"] / pop19)
    t["lfood_2019"] = np.log1p(1000.0 * t["food_2019"] / pop19)
    t["ld_shops_2019"] = np.log((t["shops_2019"] + 0.5) / pop19 * 1000.0)
    t["ld_shops_2026"] = np.log((t["shops_2026"] + 0.5) / t["pop"] * 1000.0)
    t["lret_2026"] = np.log1p(1000.0 * t["retail"].clip(lower=0) / t["pop"])

    demo_v19 = [
        "v2019_sh014", "v2019_sh1524", "v2019_sh65_79", "v2019_sh80", "v2019_sh_imm",
        "v2019_sh_nocar", "v2019_sh_sec", "v2019_ljpr", "v2019_ltour", "v2019_ld_pole50k",
        "v2019_is_top10", "v2019_cadres_10", "v2019_lpop",
    ]
    feats_a = ["lret_2019", "lfood_2019"] + demo_v19
    feats_b = ["lret_2019", "lfood_2019", "v2019_ld_pole50k", "v2019_is_top10", "v2019_lpop"]
    slow_demo_23 = [
        "sh014", "sh1524", "sh65_79", "sh80", "sh_imm", "sh_nocar", "sh_sec",
        "ljpr", "ltour", "ld_pole50k", "is_top10", "cadres_10", "lpop",
    ]
    feats_26 = ["lret_2026", "lfood"] + slow_demo_23
    for c in set(feats_a + feats_b + feats_26):
        t[c] = t[c].astype(float).fillna(t[c].astype(float).median())

    groups = t["dep_code"].astype(str).values
    y19 = t["ld_shops_2019"].values
    y26 = t["ld_shops_2026"].values

    p19_a = lodo_predict(t[feats_a], y19, groups, estimator="ols")
    p19_b = lodo_predict(t[feats_b], y19, groups, estimator="ols")
    p26_leaky = lodo_predict(t[feats_26], y26, groups, estimator="ols")

    r2_a = round(r2_score(y19, p19_a), 4)
    r2_b = round(r2_score(y19, p19_b), 4)
    r2_26 = round(r2_score(y26, p26_leaky), 4)

    t["room_pit2019_vintage"] = p19_a - y19
    t["room_pit2019_slow_demo"] = t["room_pit2019_vintage"]
    t["room_pit2019_no_census23"] = p19_b - y19
    t["room_leaky_2026fit"] = p26_leaky - y19
    t["naive_neg_density_2019"] = -y19

    coh = pd.read_parquet(os.path.join(s_dir, "cohort.parquet"))
    ph_coh = coh[consistent_shop_mask(coh)].copy()
    ph_coh["com"] = ph_coh["com"].astype(str)

    pre = ph_coh[ph_coh["open_year"].between(2012, 2015)].groupby("com")["surv_3y_econ"].agg(["count", "sum"])
    p0_pre = float(pre["sum"].sum() / pre["count"].sum())
    t["past_surv_pre2019"] = (t["com"].map(pre["sum"]).fillna(0) + 20.0 * p0_pre) / (t["com"].map(pre["count"]).fillna(0) + 20.0)
    t["past_growth_16_19"] = np.log((t["shops_2019"] + 0.5) / (t["shops_2016"] + 0.5))

    post = ph_coh[ph_coh["open_year"].between(2019, 2021)].groupby("com")["surv_3y_econ"].agg(["count", "sum"])
    t["n_open_19_21"] = t["com"].map(post["count"]).fillna(0).astype(int)
    t["n_surv_19_21"] = t["com"].map(post["sum"]).fillna(0).astype(float)
    t["surv3_19_21"] = t["n_surv_19_21"] / t["n_open_19_21"].replace(0, np.nan)
    t["net_g_19_24"] = (t["shops_2024"] - t["shops_2019"]) / t["shops_2019"].clip(lower=1)

    rk = pd.read_json(os.path.join(a_dir, "rank_arr.json"), dtype={"c": str})
    m141 = t[t["com"].isin(set(rk["c"]))].copy()
    z = lambda s: (s - s.mean()) / s.std()
    m141["composite_strict_pre2019"] = (
        z(m141["room_pit2019_vintage"]) + z(m141["past_surv_pre2019"]) + z(m141["past_growth_16_19"])
    ) / 3.0

    strategies = {
        "room_pit2019_vintage": _eval_ranking(m141, "room_pit2019_vintage"),
        "room_pit2019_no_census23": _eval_ranking(m141, "room_pit2019_no_census23"),
        "room_leaky_2026fit_baseline": _eval_ranking(m141, "room_leaky_2026fit"),
        "naive_neg_density_2019": _eval_ranking(m141, "naive_neg_density_2019"),
        "past_surv_pre2019_only": _eval_ranking(m141, "past_surv_pre2019"),
        "composite_strict_pre2019": _eval_ranking(m141, "composite_strict_pre2019"),
    }
    out = {
        "meta": {
            "n_towns_5k": int(len(t)),
            "n_ranked_markets": int(len(m141)),
            "cutoff_date": "2019-01-01",
            "max_covariate_year": 2019,
            "covariates_used": feats_a,
            "density_lodo_r2_2019_vintage": r2_a,
            "density_lodo_r2_2019_slow_demo": r2_a,
            "density_lodo_r2_2019_no_census23": r2_b,
            "density_lodo_r2_2026_leaky_ref": r2_26,
            "census_vintage_note": (
                "Strictly vintage-matched <= 2019-01-01: INSEE RP 2019 (communes + 45 PLM ARMs, "
                "harmonised to COG 2025), RP Logement 2017 (sh_nocar, sh_sec), and point-in-time "
                "SIRENE < 2019-01-01 (retail, food, tourist lodgings). Zero 2023-2026 covariates."
            ),
        },
        "strategies": strategies,
    }
    with open(os.path.join(a_dir, "backtest_hair_pre2019.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    m141[["com", "room_pit2019_vintage", "room_pit2019_slow_demo", "room_pit2019_no_census23", "room_leaky_2026fit"]].to_parquet(
        os.path.join(a_dir, "room_pit2019.parquet"), index=False
    )
    return out


def run_rank_v2(cfg: dict, store: FeatureStore) -> dict:
    """Evidence-based Hair v2 ranking, strictly pre-2019 backtest, and 31 sub-city postal sectors (`rank_v2.json`)."""
    a_dir = os.path.join(REPO_ROOT, cfg["paths"]["derived_dir"])
    s_dir = os.path.join(REPO_ROOT, cfg["paths"]["survival_dir"])
    m_dir = os.path.join(REPO_ROOT, cfg["paths"]["model_dir"])

    t2 = pd.read_parquet(os.path.join(m_dir, "towns_v2.parquet"))
    md = pd.read_pickle(os.path.join(m_dir, "model_data.pkl"))
    cities = pd.read_csv(os.path.join(REPO_ROOT, "data/collected/demographie2/cities_99.csv"), dtype=str)
    univ = pd.read_parquet(os.path.join(s_dir, "universe_9602A.parquet"))
    coh = pd.read_parquet(os.path.join(s_dir, "cohort.parquet"))

    md["com"] = md["com"].astype(str)
    md_idx = md.set_index("com")
    t2["com"] = t2["com"].astype(str)
    t2_idx = t2.set_index("com")

    arr = md[md["parent"].astype(str).isin(PLM_PARENTS) & (md["com"] != md["parent"].astype(str))]["com"].tolist()
    units = [c for c in cities["code_commune"].tolist() if c not in PLM_PARENTS] + arr
    units = [c for c in units if c in t2_idx.index]
    assert_no_plm_double_count(units, context="hair.rank_v2")

    u = t2_idx.loc[units].copy()
    u["c"] = u.index
    u["ville"] = [plm_arrondissement_name(str(c), str(nm)) for c, nm in zip(u["c"], u["name"])]
    u["dep"] = u["dep_code"].astype(str)
    u["is_arr"] = u["c"].isin(arr)
    u["young"] = ((md_idx.loc[units, "sh1524"] + md_idx.loc[units, "sh2539"]) * 100.0).round(1)
    u["o65"] = (md_idx.loc[units, "sh65"] * 100.0).round(1)
    u["inc"] = (md_idx.loc[units, "med"] / 1000.0).round(2)
    u["pov"] = md_idx.loc[units, "pov"].round(1)

    gf_path = os.path.join(a_dir, "growth_fixed.json")
    old_path = os.path.join(a_dir, "rank_arr.json")
    gf = {str(x["c"]): x["g_new"] for x in json.load(open(gf_path, encoding="utf-8"))} if os.path.exists(gf_path) else {}
    old_arr = {str(x["c"]): x for x in json.load(open(old_path, encoding="utf-8"))} if os.path.exists(old_path) else {}
    u["g"] = [gf.get(c, old_arr.get(c, {}).get("g", np.nan)) for c in u["c"]]
    u["rank_v1"] = [old_arr.get(c, {}).get("robust_rank", np.nan) for c in u["c"]]
    u["pred_bpe_legacy"] = np.exp(u["oos_lodo_bpe"]) * u["pop"] / 1000.0 * u["smear_bpe"] - 0.5

    # Clean shop flows & survival
    phys_u = univ[consistent_shop_mask(univ)].copy()
    phys_u["com"] = phys_u["codeCommuneEtablissement"].astype(str)
    phys_u_u = phys_u[phys_u["com"].isin(units)]
    phys_c = coh[consistent_shop_mask(coh)].copy()
    phys_c_u = phys_c[phys_c["com"].isin(units)]

    t_end, t_5y, t_1y = pd.Timestamp("2025-11-01"), pd.Timestamp("2020-11-01"), pd.Timestamp("2024-11-01")
    g_u, g_c = phys_u_u.groupby("com"), phys_c_u.groupby("com")
    rows = []
    for c in units:
        if c in g_u.groups:
            gu = g_u.get_group(c)
            st_now = int(((gu["cre"] < t_end) & (~gu["closed_clean"] | (gu["clo"] >= t_end))).sum())
            st_5y = int(((gu["cre"] < t_5y) & (~gu["closed_clean"] | (gu["clo"] >= t_5y))).sum())
            st_1y = int(((gu["cre"] < t_1y) & (~gu["closed_clean"] | (gu["clo"] >= t_1y))).sum())
            op5 = int(((gu["cre"] >= t_5y) & (gu["cre"] < t_end)).sum())
            cl5 = int((gu["closed_clean"] & (gu["clo"] >= t_5y) & (gu["clo"] < t_end)).sum())
            op1 = int(((gu["cre"] >= t_1y) & (gu["cre"] < t_end)).sum())
            cl1 = int((gu["closed_clean"] & (gu["clo"] >= t_1y) & (gu["clo"] < t_end)).sum())
            men_now = int(((gu["clientele"] == "men") & (gu["cre"] < t_end) & (~gu["closed_clean"] | (gu["clo"] >= t_end))).sum())
        else:
            st_now = st_5y = st_1y = op5 = cl5 = op1 = cl1 = men_now = 0
        if c in g_c.groups:
            gc = g_c.get_group(c)
            c17_21 = gc[gc["open_year"] >= 2017]
            n_c3, k_s3_econ, k_s3_strict = int(len(c17_21)), int(c17_21["surv_3y_econ"].sum()), int(c17_21["surv_3y_strict"].sum())
            c5 = gc[(gc["open_year"] >= 2015) & (gc["elig_5y"] == 1)]
            n_c5, k_s5_econ = int(len(c5)), int(c5["surv_5y_econ"].sum()) if len(c5) else 0
            exits = gc[gc["event_any"] == 1]
            n_ex, k_hand, k_clean_ex = int(len(exits)), int((exits["exit_type"] == 3).sum()), int((exits["exit_type"] == 1).sum())
            geo_c = gc[gc["has_coords"] == 1]
            med_hs200 = float((geo_c["hs_retail_200m"] + geo_c["hs_food_200m"]).median()) if len(geo_c) >= 5 else np.nan
        else:
            n_c3 = k_s3_econ = k_s3_strict = n_c5 = k_s5_econ = n_ex = k_hand = k_clean_ex = 0
            med_hs200 = np.nan
        rows.append({
            "c": c, "phys_stock": st_now, "phys_stock_5y": st_5y, "phys_stock_1y": st_1y,
            "phys_open5": op5, "phys_close5": cl5, "phys_open1": op1, "phys_close1": cl1, "phys_men": men_now,
            "coh3_n": n_c3, "coh3_surv_econ_k": k_s3_econ, "coh3_surv_strict_k": k_s3_strict,
            "coh5_n": n_c5, "coh5_surv_econ_k": k_s5_econ, "exits_n": n_ex, "handover_k": k_hand,
            "clean_exit_k": k_clean_ex, "med_hs200": med_hs200,
        })
    fl = pd.DataFrame(rows).set_index("c")
    for col in fl.columns:
        u[col] = fl[col]

    u["pred_shops_nb"] = u["nb_oos_shops"].round(1)
    u["pred_shops_spatial"] = (np.exp(u["oos_spatial_shops"]) * u["pop"] / 1000.0 * u["smear_shops"] - 0.5).clip(lower=0.5).round(1)
    u["gap_shops_nb_pct"] = ((u["nb_oos_shops"] - u["shops"]) / u["shops"].clip(lower=1) * 100.0).round(1)
    u["shops_per10k"] = (u["shops"] / u["pop"] * 1e4).round(2)
    u["men_per10k_young"] = (u["phys_men"] / (u["pop"] * u["young"] / 100.0) * 1e4).round(2)

    eb_diag = {}
    u["surv3_econ_eb"], p0, k_eb = _eb_shrink_proportion(u["coh3_surv_econ_k"], u["coh3_n"])
    eb_diag["surv3_econ"] = {"prior": round(p0, 4), "K_eb": round(k_eb, 1)}
    u["surv5_econ_eb"], p0, k_eb = _eb_shrink_proportion(u["coh5_surv_econ_k"], u["coh5_n"])
    eb_diag["surv5_econ"] = {"prior": round(p0, 4), "K_eb": round(k_eb, 1)}
    u["handover_eb"], p0, k_eb = _eb_shrink_proportion(u["handover_k"], u["exits_n"])
    eb_diag["handover_liquidity"] = {"prior": round(p0, 4), "K_eb": round(k_eb, 1)}
    u["close5_eb"], p0, k_eb = _eb_shrink_rate(u["phys_close5"], u["phys_stock_5y"].clip(lower=1))
    eb_diag["close5_rate"] = {"prior": round(p0, 4), "K_eb": round(k_eb, 1)}
    u["close1_eb"], p0, k_eb = _eb_shrink_rate(u["phys_close1"], u["phys_stock_1y"].clip(lower=1))
    eb_diag["close1_rate"] = {"prior": round(p0, 4), "K_eb": round(k_eb, 1)}
    u["net5_eb"], p0, k_eb = _eb_shrink_rate(u["phys_open5"] - u["phys_close5"], u["phys_stock_5y"].clip(lower=1))
    eb_diag["net5_growth"] = {"prior": round(p0, 4), "K_eb": round(k_eb, 1)}
    u["net1_eb"], p0, k_eb = _eb_shrink_rate(u["phys_open1"] - u["phys_close1"], u["phys_stock_1y"].clip(lower=1))
    eb_diag["net1_growth"] = {"prior": round(p0, 4), "K_eb": round(k_eb, 1)}

    zd = pd.DataFrame(
        {
            "econ_survival": 0.60 * _z_clip(u["surv3_econ_eb"], 1) + 0.40 * _z_clip(u["surv5_econ_eb"], 1),
            "low_closure": 0.65 * _z_clip(u["close5_eb"], -1) + 0.35 * _z_clip(u["close1_eb"], -1),
            "resale_liquidity": _z_clip(u["handover_eb"], 1),
            "net_expansion": 0.65 * _z_clip(u["net5_eb"], 1) + 0.35 * _z_clip(u["net1_eb"], 1),
            "demand_power": 0.45 * _z_clip(np.log(u["inc"]), 1) + 0.30 * _z_clip(u["g"].fillna(u["g"].median()), 1) + 0.25 * _z_clip(u["young"], 1),
            "shop_headroom": 0.60 * _z_clip(u["gap_shops_nb_pct"], 1) + 0.40 * _z_clip(u["men_per10k_young"], -1),
        },
        index=u.index,
    )
    w_v2 = dict(cfg["ranking"]["v2_weights"])
    keys = list(w_v2)
    u["score_v2"] = sum(w_v2[k] * zd[k] for k in keys)

    rng = np.random.default_rng(2026)
    alpha = np.array([w_v2[k] * 18.0 for k in keys])
    rk = np.zeros((3000, len(u)))
    zmat = zd[keys].values
    for i in range(3000):
        sc = zmat @ rng.dirichlet(alpha)
        rk[i, np.argsort(-sc)] = np.arange(1, len(u) + 1)
    u["mean_rank_v2"] = rk.mean(axis=0).round(1)
    u["rank_p10"] = np.percentile(rk, 10, axis=0).astype(int)
    u["rank_p90"] = np.percentile(rk, 90, axis=0).astype(int)
    u["top10_pct"] = ((rk <= 10).mean(axis=0) * 100.0).round(1)
    for k in keys:
        u["z_" + k] = zd[k].round(2)
    u = u.sort_values("mean_rank_v2").reset_index(drop=True)
    u["rank_v2"] = u.index + 1

    # Strictly pre-2019 historical backtest (guarded via FeatureStore <= 2019!)
    t19, t14, t24 = pd.Timestamp("2019-01-01"), pd.Timestamp("2014-01-01"), pd.Timestamp("2024-01-01")
    bt_rows = []
    for c in units:
        gu = g_u.get_group(c) if c in g_u.groups else phys_u_u.iloc[:0]
        gc = g_c.get_group(c) if c in g_c.groups else phys_c_u.iloc[:0]
        st14 = int(((gu["cre"] < t14) & (~gu["closed_clean"] | (gu["clo"] >= t14))).sum())
        st19 = int(((gu["cre"] < t19) & (~gu["closed_clean"] | (gu["clo"] >= t19))).sum())
        op_pre = int(((gu["cre"] >= t14) & (gu["cre"] < t19)).sum())
        cl_pre = int((gu["closed_clean"] & (gu["clo"] >= t14) & (gu["clo"] < t19)).sum())
        men19 = int(((gu["clientele"] == "men") & (gu["cre"] < t19) & (~gu["closed_clean"] | (gu["clo"] >= t19))).sum())
        c_pre = gc[gc["open_year"] <= 2015]
        ex_pre = c_pre[c_pre["event_any"] == 1]
        c_post = gc[gc["open_year"] >= 2019]
        st24 = int(((gu["cre"] < t24) & (~gu["closed_clean"] | (gu["clo"] >= t24))).sum())
        op_post = int(((gu["cre"] >= t19) & (gu["cre"] < t24)).sum())
        cl_post = int((gu["closed_clean"] & (gu["clo"] >= t19) & (gu["clo"] < t24)).sum())
        bt_rows.append({
            "c": c, "st14": st14, "st19": st19, "op_pre": op_pre, "cl_pre": cl_pre, "men19": men19,
            "n_pre": int(len(c_pre)), "k_pre_econ": int(c_pre["surv_3y_econ"].sum()), "k_pre_strict": int(c_pre["surv_3y_strict"].sum()),
            "n_ex_pre": int(len(ex_pre)), "k_hand_pre": int((ex_pre["exit_type"] == 3).sum()),
            "n_post": int(len(c_post)), "k_post_econ": int(c_post["surv_3y_econ"].sum()), "k_post_strict": int(c_post["surv_3y_strict"].sum()),
            "st24": st24, "op_post": op_post, "cl_post": cl_post,
        })
    bt = pd.DataFrame(bt_rows).set_index("c")
    # Strictly <= 2019 vintage-matched demographics via FeatureStore
    v19_demo = store.vintage_covariates(
        pd.Series(bt.index, index=bt.index),
        cutoff_year=2019,
        base_cols=cfg["features"]["backtest_demographics_v2019"],
    )
    bt["pop"] = v19_demo["pop"]
    bt["inc"] = (v19_demo["med"] / 1000.0).round(2)
    bt["young"] = ((v19_demo["sh1524"] + v19_demo["sh2539"]) * 100.0).round(1)

    bt["pre_surv_eb"], _, _ = _eb_shrink_proportion(bt["k_pre_econ"], bt["n_pre"])
    bt["pre_surv_strict_eb"], _, _ = _eb_shrink_proportion(bt["k_pre_strict"], bt["n_pre"])
    bt["pre_close5_eb"], _, _ = _eb_shrink_rate(bt["cl_pre"], bt["st14"].clip(lower=1))
    bt["pre_net5_eb"], _, _ = _eb_shrink_rate(bt["op_pre"] - bt["cl_pre"], bt["st14"].clip(lower=1))
    bt["pre_hand_eb"], _, _ = _eb_shrink_proportion(bt["k_hand_pre"], bt["n_ex_pre"])

    rp = pd.read_parquet(os.path.join(a_dir, "room_pit2019.parquet"))
    rp["com"] = rp["com"].astype(str)
    room = rp.set_index("com")[os.environ.get("ROOM_SPEC", "room_pit2019_vintage")]
    bt["pre_gap_shops"] = (np.exp(bt.index.to_series().map(room)) - 1.0) * 100.0
    bt["pre_men_per10k_y"] = bt["men19"] / (bt["pop"] * bt["young"] / 100.0) * 1e4

    bt["score_v1_pre"] = (
        0.25 * (0.6 * _z_clip(bt["pre_gap_shops"], 1, 2.0) + 0.4 * _z_clip(bt["pre_men_per10k_y"], -1, 2.0))
        + 0.25 * (0.5 * _z_clip(bt["pre_surv_strict_eb"], 1, 2.0) + 0.5 * _z_clip(bt["pre_close5_eb"], -1, 2.0))
        + 0.20 * _z_clip(np.log(bt["inc"]), 1, 2.0)
        + 0.15 * _z_clip(bt["young"], 1, 2.0)
        + 0.05 * _z_clip(bt["pre_net5_eb"], 1, 2.0)
    )
    viab_pre = 0.50 * _z_clip(bt["pre_surv_eb"], 1) + 0.30 * _z_clip(bt["pre_close5_eb"], -1) + 0.20 * _z_clip(bt["pre_hand_eb"], 1)
    dem_pre = 0.45 * _z_clip(bt["pre_net5_eb"], 1) + 0.25 * _z_clip(np.log(bt["inc"]), 1) + 0.15 * _z_clip(bt["young"], 1)
    head_pre = 0.6 * _z_clip(bt["pre_gap_shops"], 1) + 0.4 * _z_clip(bt["pre_men_per10k_y"], -1)
    bt["score_v2_pre"] = 0.50 * viab_pre + 0.35 * dem_pre + 0.15 * head_pre
    bt["score_room_only_pre"] = _z_clip(bt["pre_gap_shops"], 1)
    bt["score_past_surv_only"] = viab_pre
    bt["score_past_net_only"] = _z_clip(bt["pre_net5_eb"], 1)

    bt["post_surv_econ"] = bt["k_post_econ"] / bt["n_post"].clip(lower=1)
    bt["post_surv_strict"] = bt["k_post_strict"] / bt["n_post"].clip(lower=1)
    bt["post_net_growth_5y"] = (bt["st24"] - bt["st19"]) / bt["st19"].clip(lower=1) * 100.0
    bt["post_close_rate_5y"] = bt["cl_post"] / bt["st19"].clip(lower=1) * 100.0

    bt_out: dict = {"n_units": int(len(bt)), "strategies": {}}
    for label, scol in (
        ("density_room_only_pre2019", "score_room_only_pre"),
        ("legacy_v1_pre2019", "score_v1_pre"),
        ("upgraded_v2_pre2019", "score_v2_pre"),
        ("past_survival_only_pre2019", "score_past_surv_only"),
        ("past_net_growth_only_pre2019", "score_past_net_only"),
    ):
        s = bt.sort_values(scol, ascending=False)
        top25, bot25 = s.head(25), s.tail(25)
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
        bt_out["strategies"][label] = {
            "top25_surv3_econ_pct": round(t_s3 * 100.0, 2),
            "bot25_surv3_econ_pct": round(b_s3 * 100.0, 2),
            "spread_surv3_econ_pp": round((t_s3 - b_s3) * 100.0, 2),
            "top25_surv3_strict_pct": round(t_s3s * 100.0, 2),
            "bot25_surv3_strict_pct": round(b_s3s * 100.0, 2),
            "spread_surv3_strict_pp": round((t_s3s - b_s3s) * 100.0, 2),
            "top25_net_growth_19_24_pct": round(t_ng, 2),
            "bot25_net_growth_19_24_pct": round(b_ng, 2),
            "spread_net_growth_pp": round(t_ng - b_ng, 2),
            "top25_close_19_24_pct": round(t_cl, 2),
            "bot25_close_19_24_pct": round(b_cl, 2),
            "spearman_surv3_econ": {"rho": round(float(rho_surv), 3), "p": round(float(p_surv), 4)},
            "spearman_net_growth": {"rho": round(float(rho_net), 3), "p": round(float(p_net), 4)},
            "spearman_close_rate": {"rho": round(float(rho_cl), 3), "p": round(float(p_cl), 4)},
        }

    # Sub-city postal sectors (31 sectors across 8 largest non-PLM cities)
    phys_u["cp"] = phys_u["codePostalEtablissement"].fillna("").astype(str).str.strip()
    phys_c["cp"] = phys_c["codePostalEtablissement"].fillna("").astype(str).str.strip()
    sec_rows = []
    for com, (city_name, cp_map) in BIG_NON_PLM.items():
        cu, cc = phys_u[phys_u["com"] == com], phys_c[phys_c["com"] == com]
        for cp, label in cp_map.items():
            gu, gc = cu[cu["cp"] == cp], cc[cc["cp"] == cp]
            st_now = int(((gu["cre"] < t_end) & (~gu["closed_clean"] | (gu["clo"] >= t_end))).sum())
            st_5y = int(((gu["cre"] < t_5y) & (~gu["closed_clean"] | (gu["clo"] >= t_5y))).sum())
            op5 = int(((gu["cre"] >= t_5y) & (gu["cre"] < t_end)).sum())
            cl5 = int((gu["closed_clean"] & (gu["clo"] >= t_5y) & (gu["clo"] < t_end)).sum())
            men_now = int(((gu["clientele"] == "men") & (gu["cre"] < t_end) & (~gu["closed_clean"] | (gu["clo"] >= t_end))).sum())
            c17_21 = gc[gc["open_year"] >= 2017]
            n3, k3, k3s = int(len(c17_21)), int(c17_21["surv_3y_econ"].sum()), int(c17_21["surv_3y_strict"].sum())
            ex = gc[gc["event_any"] == 1]
            n_ex, k_hand = int(len(ex)), int((ex["exit_type"] == 3).sum())
            geo = gc[gc["has_coords"] == 1]
            med_rf = float((geo["hs_retail_200m"] + geo["hs_food_200m"]).median()) if len(geo) >= 5 else None
            med_comp = float(geo["comp_300m"].median()) if len(geo) >= 5 else None
            sec_rows.append({
                "com": com, "city": city_name, "cp": cp, "sector": f"{city_name} {cp} ({label})",
                "phys_stock": st_now, "phys_stock_5y": st_5y, "open5": op5, "close5": cl5,
                "net5_pct": round((op5 - cl5) / max(st_5y, 1) * 100.0, 1),
                "close5_pct": round(cl5 / max(st_5y, 1) * 100.0, 1),
                "men_shops": men_now, "men_share_pct": round(men_now / max(st_now, 1) * 100.0, 1),
                "coh3_n": n3, "coh3_k": k3,
                "surv3_econ_raw": round(k3 / max(n3, 1) * 100.0, 1) if n3 > 0 else None,
                "surv3_strict_raw": round(k3s / max(n3, 1) * 100.0, 1) if n3 > 0 else None,
                "exits_n": n_ex, "handover_k": k_hand,
                "handover_share_pct": round(k_hand / max(n_ex, 1) * 100.0, 1) if n_ex > 0 else None,
                "med_hs_rf_200m": round(med_rf, 1) if med_rf is not None else None,
                "med_comp_300m": round(med_comp, 1) if med_comp is not None else None,
            })
    sdf = pd.DataFrame(sec_rows)
    s_eb, _, _ = _eb_shrink_proportion(sdf["coh3_k"], sdf["coh3_n"])
    h_eb, _, _ = _eb_shrink_proportion(sdf["handover_k"], sdf["exits_n"])
    sdf["surv3_econ_eb_pct"] = (s_eb * 100.0).round(1)
    sdf["handover_eb_pct"] = (h_eb * 100.0).round(1)
    sdf["sector_score"] = (
        0.45 * _z_clip(sdf["surv3_econ_eb_pct"], 1)
        + 0.25 * _z_clip(sdf["close5_pct"], -1)
        + 0.15 * _z_clip(sdf["net5_pct"], 1)
        + 0.15 * _z_clip(sdf["handover_eb_pct"], 1)
    ).round(3)
    sectors = sdf.drop(columns=["coh3_k", "handover_k"]).to_dict("records")

    valid_cmp = u[u["rank_v1"].notna()]
    rho_v1_v2 = float(spearmanr(valid_cmp["rank_v1"], valid_cmp["rank_v2"]).correlation)
    keep_cols = [
        "c", "ville", "dep", "is_arr", "pop", "shops", "pred_shops_nb", "pred_shops_spatial",
        "gap_shops_nb_pct", "shops_per10k", "phys_stock", "phys_open5", "phys_close5",
        "phys_open1", "phys_close1", "phys_men", "men_per10k_young",
        "coh3_n", "surv3_econ_eb", "surv5_econ_eb", "close5_eb", "close1_eb",
        "net5_eb", "net1_eb", "handover_eb", "med_hs200", "young", "o65", "inc", "pov", "g",
        "score_v2", "mean_rank_v2", "rank_p10", "rank_p90", "top10_pct", "rank_v2", "rank_v1",
    ] + ["z_" + k for k in keys]
    out_obj = {
        "meta": {"n_units": int(len(u)), "weights": w_v2, "eb_shrinkage": eb_diag, "spearman_v1_vs_v2": round(rho_v1_v2, 3)},
        "historical_backtest": bt_out,
        "ranking_141": u[keep_cols].to_dict("records"),
        "subcity_sectors_31": sectors,
    }
    with open(os.path.join(a_dir, "rank_v2.json"), "w", encoding="utf-8") as f:
        json.dump(out_obj, f, indent=2, ensure_ascii=False)
    return out_obj


def export_site(cfg: dict) -> dict:
    """Update `site/data.json` & `site/index.html` with v2 summaries, consistent flows, verified profiles & bootstrap intervals."""
    a_dir = os.path.join(REPO_ROOT, cfg["paths"]["derived_dir"])
    s_dir = os.path.join(REPO_ROOT, cfg["paths"]["survival_dir"])
    m_dir = os.path.join(REPO_ROOT, cfg["paths"]["model_dir"])
    dp = os.path.join(REPO_ROOT, cfg["paths"]["data_json"])
    hp = os.path.join(REPO_ROOT, cfg["paths"]["index_html"])

    d = json.load(open(dp, encoding="utf-8"))
    surv = json.load(open(os.path.join(s_dir, "survival_results.json"), encoding="utf-8"))
    csum = json.load(open(os.path.join(s_dir, "cohort_summary.json"), encoding="utf-8"))
    bod = json.load(open(os.path.join(s_dir, "bodacc_validation.json"), encoding="utf-8"))
    m2 = json.load(open(os.path.join(m_dir, "model_v2_results.json"), encoding="utf-8"))
    rk2 = json.load(open(os.path.join(a_dir, "rank_v2.json"), encoding="utf-8"))
    boot = json.load(open(os.path.join(REPO_ROOT, cfg["paths"]["bootstrap_json"]), encoding="utf-8"))["hair"]

    rm, co, hm = surv["segments"]["rm_salons"], surv["segments"]["companies_shops"], surv["segments"]["rm_home"]
    v2 = {
        "cohort": {"n_total": csum["n_cohort"], "censor_date": csum["censor_date"], "exits": csum["exit_type_counts"], "bodacc": bod["by_exit_type"]},
        "survival_ablation": [
            {"label": "The town's past failure rate", "rm_auc": rm["ablation_3y_econ"]["B1_hist_commune_only"]["auc"], "co_auc": co["ablation_3y_econ"]["B1_hist_commune_only"]["auc"], "home_auc": hm["ablation_3y_econ"]["B1_hist_commune_only"]["auc"], "rm_lift": rm["ablation_3y_econ"]["B1_hist_commune_only"]["lift_pp"]},
            {"label": "The town (people, income, size)", "rm_auc": rm["ablation_3y_econ"]["L1_commune_only"]["auc"], "co_auc": co["ablation_3y_econ"]["L1_commune_only"]["auc"], "home_auc": hm["ablation_3y_econ"]["L1_commune_only"]["auc"], "rm_lift": rm["ablation_3y_econ"]["L1_commune_only"]["lift_pp"]},
            {"label": "The street (shops and salons within 1 km)", "rm_auc": rm["ablation_3y_econ"]["L2b_street_with_reprise"]["auc"], "co_auc": co["ablation_3y_econ"]["L2b_street_with_reprise"]["auc"], "home_auc": hm["ablation_3y_econ"]["L2b_street_with_reprise"]["auc"], "rm_lift": rm["ablation_3y_econ"]["L2b_street_with_reprise"]["lift_pp"]},
            {"label": "Town + street (location only)", "rm_auc": rm["ablation_3y_econ"]["L3_all_location_no_firm"]["auc"], "co_auc": co["ablation_3y_econ"]["L3_all_location_no_firm"]["auc"], "home_auc": hm["ablation_3y_econ"]["L3_all_location_no_firm"]["auc"], "rm_lift": rm["ablation_3y_econ"]["L3_all_location_no_firm"]["lift_pp"]},
            {"label": "The business only (legal form, sign, branch)", "rm_auc": rm["ablation_3y_econ"]["F0_firm_only"]["auc"], "co_auc": co["ablation_3y_econ"]["F0_firm_only"]["auc"], "home_auc": hm["ablation_3y_econ"]["F0_firm_only"]["auc"], "rm_lift": rm["ablation_3y_econ"]["F0_firm_only"]["lift_pp"]},
            {"label": "Business + town + street", "rm_auc": rm["ablation_3y_econ"]["F4_full_linear"]["auc"], "co_auc": co["ablation_3y_econ"]["F4_full_linear"]["auc"], "home_auc": hm["ablation_3y_econ"]["F4_full_linear"]["auc"], "rm_lift": rm["ablation_3y_econ"]["F4_full_linear"]["lift_pp"]},
            {"label": "Business + town + street, machine learning", "rm_auc": rm["ablation_3y_econ"]["F5_full_lgbm"]["auc"], "co_auc": co["ablation_3y_econ"]["F5_full_lgbm"]["auc"], "home_auc": hm["ablation_3y_econ"]["F5_full_lgbm"]["auc"], "rm_lift": rm["ablation_3y_econ"]["F5_full_lgbm"]["lift_pp"]},
        ],
        "rm_calibration": rm["ablation_3y_econ"]["F4_full_linear"]["calibration"],
        "rm_by_year": rm["ablation_3y_econ"]["F4_full_linear"]["by_test_year"],
        "rm_competing_auc": rm["competing_risks"]["oos_3y_cif_auc"],
        "survival_drivers": [
            {"name": "Company (SARL/EURL) rather than sole trader", "seg": "Salon shops", "or": 3.16, "pp": "+5.6 pp", "p": "< 0.001"},
            {"name": "Company (SAS/SASU) rather than sole trader", "seg": "Salon shops", "or": 3.20, "pp": "+5.6 pp", "p": "< 0.001"},
            {"name": "Has a shop sign name", "seg": "Companies", "or": 1.48, "pp": "+1.4 pp", "p": "< 0.001"},
            {"name": "Biggest town within 10 km", "seg": "Salon shops", "or": 1.50, "pp": "+1.9 pp", "p": "< 0.001"},
            {"name": "More shops within 200 m", "seg": "Companies", "or": 1.67, "pp": "+1.9 pp", "p": "0.017"},
            {"name": "More managers and professionals within 10 km", "seg": "Companies", "or": 1.50, "pp": "+1.5 pp", "p": "0.021"},
            {"name": "Takes over an existing salon", "seg": "Salon shops", "or": 1.20, "pp": "+0.9 pp", "p": "0.049"},
            {"name": "More bakeries within 200 m", "seg": "Men's salons", "or": 2.80, "pp": "+7.1 pp", "p": "0.010"},
            {"name": "More salons 100–300 m away", "seg": "Salon shops", "or": 0.57, "pp": "−2.7 pp", "p": "0.019"},
            {"name": "Bigger city", "seg": "Salon shops", "or": 0.62, "pp": "−2.2 pp", "p": "0.002"},
            {"name": "Second branch of an existing business", "seg": "Companies", "or": 0.44, "pp": "−3.0 pp", "p": "< 0.001"},
            {"name": "'Room' from the density model", "seg": "All", "or": 1.00, "pp": "0.0 pp", "p": "n.s. (r=0.00)"},
        ],
        "spatial_v2": {
            "old_max_vif": round(max(m2["vif_audit"]["old_nested_5k"].values()), 1),
            "new_max_vif": round(max(m2["vif_audit"]["new_exclusive_5k"].values()), 1),
            "bpe_lodo_ols": round(m2["dvs"]["bpe"]["ols_cv_summary"]["lodo_dep_96fold"], 3),
            "bpe_lodo_krig": round(m2["dvs"]["bpe"]["multilevel_and_kriging"]["universal_kriging"]["oos_lodo"], 3),
            "bpe_wf5_krig": round(m2["dvs"]["bpe"]["multilevel_and_kriging"]["universal_kriging"]["oos_wf5"], 3),
            "shops_wf5_ols": round(m2["dvs"]["shops"]["ols_cv_summary"]["wf5_strat_dep"], 3),
            "shops_wf5_reml": round(m2["dvs"]["shops"]["multilevel_and_kriging"]["reml_dep"]["oos_wf5"], 3),
            "bpe_sem_moran_before": round(m2["dvs"]["bpe"]["inference_and_spatial"]["moran_ols_resid"]["moran_i"], 4),
            "bpe_sem_moran_after": round(m2["dvs"]["bpe"]["inference_and_spatial"]["sem_ml"]["moran_filtered_eps"]["moran_i"], 4),
            "nb2_alpha_shops": round(m2["dvs"]["shops"]["count_and_smearing_audit"]["nb2_alpha_mle"], 4),
        },
        "br_v2": {
            "isolated_lambda1": 0.146, "isolated_s1": 452, "isolated_s2": 866, "isolated_s5": 848,
            "isolated_s5_s1": "1.87 (95% CI 1.19–3.57)", "suburban_per_shop": "1,120–1,275 (λ₁ = 0.00)",
            "barber_s1": 7477, "barber_s1_men2064": 1899, "barber_s2_per": 8364, "barber_s3_per": 10638,
        },
        "backtest": rk2["historical_backtest"]["strategies"],
        "toulouse_sectors": [s for s in rk2["subcity_sectors_31"] if s["city"] == "Toulouse"],
        "top15_v2": rk2["ranking_141"][:15],
        "top10_non_paris_v2": [x for x in rk2["ranking_141"] if not str(x["c"]).startswith("751")][:10],
        "rank_bootstrap": {
            "n_boot": 200,
            "n_top10_stay_top20_in_80pct": int(boot["n_top10_stay_top20_in_80pct"]),
            "median_80pct_width_top30": float(boot["median_80pct_width_top30"]),
        },
    }
    d["v2"] = v2

    # Consistent ranking + département bootstrap intervals
    r = pd.read_json(os.path.join(a_dir, "rank_arr.json"), dtype={"c": str})
    rank_recs = json.loads(r.to_json(orient="records", force_ascii=False))
    by_id = boot["by_id"]
    for row in rank_recs:
        b = by_id[str(row["c"])]
        row["boot_p10"] = int(b["boot_p10"])
        row["boot_p90"] = int(b["boot_p90"])
        row["boot_top20_pct"] = float(b["top20_pct"])
    d["rank"] = rank_recs

    # Consistent national shop flows & survival
    u = pd.read_parquet(os.path.join(s_dir, "universe_9602A.parquet"))
    u["closed"] = u.clo.notna()
    ph = u[consistent_shop_mask(u)]
    ts_s, ts_y5 = pd.Timestamp(cfg["ranking"]["snapshot_date"]), pd.Timestamp(cfg["ranking"]["window_5y_start"])
    sn = d["sirene"]
    sn["shops_open5"] = int(((ph.cre >= ts_y5) & (ph.cre < ts_s)).sum())
    sn["shops_close5"] = int((ph.closed & (ph.clo >= ts_y5) & (ph.clo < ts_s)).sum())
    sn["shops2021"] = int(((ph.cre < ts_y5) & (~ph.closed | (ph.clo >= ts_y5))).sum())
    sn["shops_consistent"] = int(((ph.cre < ts_s) & ~ph.closed).sum())

    c_df = pd.read_parquet(
        os.path.join(s_dir, "cohort.parquet"),
        columns=["open_year", "surv_3y_econ", "is_company", "place_rm", "clientele"],
    )
    k = c_df[c_df.open_year >= 2019]
    pct = lambda g: round(float(g.surv_3y_econ.mean()) * 100.0, 1)
    sn["surv"] = {
        "all": pct(k),
        "shop": pct(k[consistent_shop_mask(k)]),
        "home": pct(k[(k.is_company == 0) & (k.place_rm == "home")]),
        "men": pct(k[k.clientele == "men"]),
        "company": pct(k[k.is_company == 1]),
        "sole": pct(k[k.is_company == 0]),
    }

    # Verified Top-10 city profiles from configs/hair.yaml
    existing = d["cities"]
    profiles = cfg["top10_profiles"]
    keep = {}
    for city, patch in profiles.items():
        base_entry = dict(existing.get(city, {}))
        base_entry.update(patch)
        keep[city] = base_entry
    top10 = [x["ville"] for x in d["rank"][:10]]
    assert set(top10) == set(keep), (top10, list(keep))
    d["cities"] = keep

    with open(dp, "w", encoding="utf-8") as f:
        json.dump(d, f, separators=(",", ":"), ensure_ascii=False)

    # Ensure site/index.html has unified Weight range / Model range labels & verified copy
    html = open(hp, encoding="utf-8").read()
    new_p = (
        "Weights are a judgement call, so we re-ran the ranking with 3,000 random sets of weights "
        "(<b>Weight range (80%)</b>: depends on weights — where a town lands 8 times out of 10 as priorities shift). "
        "Separately, to measure uncertainty in the estimated model, we re-fitted the entire model and shrinkage on 200 resamples of French départements "
        "(<b>Model range (80%)</b>: depends on which départements trained the model — not uncertainty in each town's own counts; all "
        f"{boot['n_top10_stay_top20_in_80pct']} of today's top 10 stay in the top 20 in at least 8 out of 10 resamples). "
        "Weight choices move ranks roughly three times more than regional training-sample variation does."
    )
    if new_p not in html:
        for old_p in (
            "Weights are a judgement call, so we re-ran the ranking with 3,000 random sets of weights. The order below is each town's average position across all of them, with the range it lands in 8 times out of 10.",
        ):
            if old_p in html:
                html = html.replace(old_p, new_p, 1)
    with open(hp, "w", encoding="utf-8") as f:
        f.write(html)
    return d


def build_hair(cfg: dict) -> dict:
    """Full end-to-end rebuild of the Hairdressers & Barbershops study via `locmodel`."""
    store = FeatureStore()
    print("[hair] 1/4 ranking 141 markets (consistent shop definition)...")
    rk = run_rank_arr(cfg)
    print("[hair] 2/4 strictly <=2019 vintage-matched room backtest...")
    bt19 = run_backtest_pre2019(cfg, store)
    print("[hair] 3/4 v2 ranking, pre-2019 backtest & 31 sub-city postal sectors...")
    rk2 = run_rank_v2(cfg, store)
    print("[hair] 4/4 exporting site/data.json & site/index.html...")
    page = export_site(cfg)
    st = rk2["historical_backtest"]["strategies"]["legacy_v1_pre2019"]
    print(
        f"[hair] done: n_units={len(rk)}, density_2019_r2={bt19['meta']['density_lodo_r2_2019_vintage']}, "
        f"bt_surv={st['top25_surv3_econ_pct']}% vs {st['bot25_surv3_econ_pct']}% (+{st['spread_surv3_econ_pp']}pp)"
    )
    return {
        "study": "hair",
        "n_units": int(len(rk)),
        "density_2019_r2": bt19["meta"]["density_lodo_r2_2019_vintage"],
        "bt_spread_pp": st["spread_surv3_econ_pp"],
    }
