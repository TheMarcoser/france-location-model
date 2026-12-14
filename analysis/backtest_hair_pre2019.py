"""Strictly pre-2019 backtest of Hair 'room' (Mission 4.1).

Fixes the look-ahead leak in `analysis/rank_v2.py`, which compared 2019 shop counts
against a density model fitted on May 2026 counts (`towns_v2.parquet`) and used 2019-22
population growth.

Here we refit the Hair density model strictly on:
  - Target: 1 Jan 2019 SIRENE physical shop stock (company or Craft Register salon 9602AA)
            rebuilt point-in-time from `data/derived/survival/universe_9602A.parquet`.
  - High-street covariates: 1 Jan 2019 retail (`ret_2019`) & food (`food_2019`) from
            `data/derived/beauty/panel.parquet` (point-in-time SIRENE 47.*/56.*).
  - Two covariate specs (since raw INSEE 2016/2018 commune census files are not in this repo):
      (A) `pit2019_slow_demo`: 2019 high-street + slow-moving demographics (2023 census cross-section,
          explicitly NO 2019-22 pop growth and NO 2026 counts).
      (B) `pit2019_no_census23`: strictly 2019 high-street + physical geography (`ld_pole50k`,
          `is_top10`, `lpop`) with ZERO 2023 census/Filosofi covariates.
  - All predictions are out-of-sample leave-one-département-out (96-fold LODO) on towns >= 5,000.

Evaluated on 141 ranked markets against strictly post-2019 outcomes:
  1. Net shop stock growth: 1 Jan 2019 -> 1 Jan 2024 (consistent shop definition).
  2. 3-year economic survival of 2019-2021 shop openings (moves & handovers excluded).

Usage:
  python3 analysis/backtest_hair_pre2019.py
"""

from __future__ import annotations

import json
import os
import warnings

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy.stats import spearmanr
from sklearn.model_selection import LeaveOneGroupOut

warnings.filterwarnings("ignore")

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_JSON = os.path.join(REPO, "data/derived/analysis/backtest_hair_pre2019.json")


def lodo_ols(X: pd.DataFrame, y: np.ndarray, groups: np.ndarray) -> np.ndarray:
    Xm = sm.add_constant(X.astype(float), has_constant="add")
    pr = np.zeros(len(y))
    logo = LeaveOneGroupOut()
    for tr, te in logo.split(Xm, y, groups):
        fit = sm.OLS(y[tr], Xm.iloc[tr]).fit()
        pr[te] = fit.predict(Xm.iloc[te])
    return pr


def eval_ranking(df: pd.DataFrame, score_col: str) -> dict:
    d = df.dropna(subset=[score_col, "net_g_19_24"]).copy()
    d = d.sort_values(score_col, ascending=False).reset_index(drop=True)
    top25 = d.head(25)
    bot25 = d.tail(25)

    # Survival weighted by 2019-21 shop openings (markets with >= 3 openings for Spearman)
    s_ok = d[d["n_open_19_21"] >= 3]
    top25_s = top25["n_surv_19_21"].sum() / max(top25["n_open_19_21"].sum(), 1) * 100.0
    bot25_s = bot25["n_surv_19_21"].sum() / max(bot25["n_open_19_21"].sum(), 1) * 100.0
    rho_s, p_s = spearmanr(s_ok[score_col], s_ok["surv3_19_21"])

    top25_g = float(top25["net_g_19_24"].mean() * 100.0)
    bot25_g = float(bot25["net_g_19_24"].mean() * 100.0)
    rho_g, p_g = spearmanr(d[score_col], d["net_g_19_24"])

    # Département-clustered bootstrap 95% CI on Spearman rho_g and rho_s (B=500)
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


def main() -> None:
    md = pd.read_pickle(os.path.join(REPO, "data/derived/model/model_data.pkl"))
    md["com"] = md["com"].astype(str)
    md["sh65_79"] = md["sh65"] - md["sh80"]

    # Point-in-time 2019 high-street retail & food from beauty/panel.parquet
    pan = pd.read_parquet(os.path.join(REPO, "data/derived/beauty/panel.parquet"))[["ret_2019", "food_2019", "ret_2016", "food_2016"]]
    # Strictly vintage-matched pre-2019 INSEE & SIRENE features (RP 2019, Logement 2017, Filosofi 2018, SIRENE < 2019-01-01)
    hist = pd.read_parquet(os.path.join(REPO, "data/derived/insee_hist_features.parquet"))
    v19_cols = [c for c in hist.columns if c.startswith("v2019_")]
    md = md.join(pan, on="com").join(hist[v19_cols], on="com")
    for col in ("ret_2019", "food_2019", "ret_2016", "food_2016"):
        md[col] = md[col].fillna(0)

    # Point-in-time Hair physical shop stocks (company OR RM salon 9602AA) from universe_9602A.parquet
    u = pd.read_parquet(os.path.join(REPO, "data/derived/survival/universe_9602A.parquet"))
    ph = u[(u["is_company"] == 1) | (u["place_rm"] == "salon")].copy()
    ph["com"] = ph["codeCommuneEtablissement"].astype(str)
    ph["closed"] = ph["clo"].notna()
    for tag, dt in [("2016", "2016-01-01"), ("2019", "2019-01-01"), ("2024", "2024-01-01"), ("2026", "2026-05-01")]:
        t0 = pd.Timestamp(dt)
        st = ph[(ph["cre"] < t0) & (~ph["closed"] | (ph["clo"] >= t0))].groupby("com").size()
        md[f"shops_{tag}"] = md["com"].map(st).fillna(0).astype(int)

    # Filter to towns >= 5,000 (standard density modeling sample, n=2,198)
    t = md[md["pop"] >= 5000].copy().reset_index(drop=True)
    pop19 = t["v2019_pop"].clip(lower=1.0)
    t["v2019_sh65_79"] = t["v2019_sh65"] - t["v2019_sh80"]
    t["lret_2019"] = np.log1p(1000.0 * t["ret_2019"] / pop19)
    t["lfood_2019"] = np.log1p(1000.0 * t["food_2019"] / pop19)
    t["ld_shops_2019"] = np.log((t["shops_2019"] + 0.5) / pop19 * 1000.0)
    t["ld_shops_2026"] = np.log((t["shops_2026"] + 0.5) / t["pop"] * 1000.0)
    t["lret_2026"] = np.log1p(1000.0 * t["retail"].clip(lower=0) / t["pop"])

    # Spec A (PRIMARY, Mission 2): strictly vintage-matched <= 2019-01-01 (RP 2019, Logement 2017, SIRENE < 2019-01-01)
    demo_v19 = [
        "v2019_sh014", "v2019_sh1524", "v2019_sh65_79", "v2019_sh80", "v2019_sh_imm",
        "v2019_sh_nocar", "v2019_sh_sec", "v2019_ljpr", "v2019_ltour", "v2019_ld_pole50k",
        "v2019_is_top10", "v2019_cadres_10", "v2019_lpop",
    ]
    feats_a = ["lret_2019", "lfood_2019"] + demo_v19
    # Spec B: minimal pre-2019 (2019 SIRENE high-street + physical geography + 2019 population only)
    feats_b = ["lret_2019", "lfood_2019", "v2019_ld_pole50k", "v2019_is_top10", "v2019_lpop"]
    # Incumbent leaky comparison (reference only): model fitted on 2026 shop stock + 2023 census
    slow_demo_23 = ["sh014", "sh1524", "sh65_79", "sh80", "sh_imm", "sh_nocar", "sh_sec", "ljpr", "ltour", "ld_pole50k", "is_top10", "cadres_10", "lpop"]
    feats_26 = ["lret_2026", "lfood"] + slow_demo_23

    for c in set(feats_a + feats_b + feats_26):
        t[c] = t[c].astype(float).fillna(t[c].astype(float).median())

    G = t["dep_code"].astype(str).values
    y19 = t["ld_shops_2019"].values
    y26 = t["ld_shops_2026"].values

    p19_a = lodo_ols(t[feats_a], y19, G)
    p19_b = lodo_ols(t[feats_b], y19, G)
    p26_leaky = lodo_ols(t[feats_26], y26, G)

    r2 = lambda y, p: float(1.0 - np.sum((y - p) ** 2) / np.sum((y - y.mean()) ** 2))
    r2_a = round(r2(y19, p19_a), 4)
    r2_b = round(r2(y19, p19_b), 4)
    r2_26 = round(r2(y26, p26_leaky), 4)

    t["room_pit2019_vintage"] = p19_a - y19
    t["room_pit2019_slow_demo"] = t["room_pit2019_vintage"]  # alias kept for backward compatibility
    t["room_pit2019_no_census23"] = p19_b - y19
    t["room_leaky_2026fit"] = p26_leaky - y19
    t["naive_neg_density_2019"] = -y19

    # Also compute strictly pre-2019 historical economic survival (2012-2015 openings, 3y outcome known by 2018-12-31!)
    coh = pd.read_parquet(os.path.join(REPO, "data/derived/survival/cohort.parquet"))
    ph_coh = coh[(coh["is_company"] == 1) | (coh["place_rm"] == "salon")].copy()
    ph_coh["com"] = ph_coh["com"].astype(str)

    pre = ph_coh[ph_coh["open_year"].between(2012, 2015)].groupby("com")["surv_3y_econ"].agg(["count", "sum"])
    p0_pre = float(pre["sum"].sum() / pre["count"].sum())
    t["past_surv_pre2019"] = (t["com"].map(pre["sum"]).fillna(0) + 20.0 * p0_pre) / (t["com"].map(pre["count"]).fillna(0) + 20.0)
    t["past_growth_16_19"] = np.log((t["shops_2019"] + 0.5) / (t["shops_2016"] + 0.5))

    # Post-2019 outcomes on 141 ranked markets
    post = ph_coh[ph_coh["open_year"].between(2019, 2021)].groupby("com")["surv_3y_econ"].agg(["count", "sum"])
    t["n_open_19_21"] = t["com"].map(post["count"]).fillna(0).astype(int)
    t["n_surv_19_21"] = t["com"].map(post["sum"]).fillna(0).astype(float)
    t["surv3_19_21"] = t["n_surv_19_21"] / t["n_open_19_21"].replace(0, np.nan)
    t["net_g_19_24"] = (t["shops_2024"] - t["shops_2019"]) / t["shops_2019"].clip(lower=1)

    # Filter to the 141 ranked markets (from data/derived/analysis/rank_arr.json)
    rk = pd.read_json(os.path.join(REPO, "data/derived/analysis/rank_arr.json"), dtype={"c": str})
    m141 = t[t["com"].isin(set(rk["c"]))].copy()

    # Composite strictly pre-2019 score (z(room_pit2019_vintage) + z(past_surv_pre2019) + z(past_growth_16_19))
    z = lambda s: (s - s.mean()) / s.std()
    m141["composite_strict_pre2019"] = (
        z(m141["room_pit2019_vintage"]) + z(m141["past_surv_pre2019"]) + z(m141["past_growth_16_19"])
    ) / 3.0

    strategies = {
        "room_pit2019_vintage": eval_ranking(m141, "room_pit2019_vintage"),
        "room_pit2019_no_census23": eval_ranking(m141, "room_pit2019_no_census23"),
        "room_leaky_2026fit_baseline": eval_ranking(m141, "room_leaky_2026fit"),
        "naive_neg_density_2019": eval_ranking(m141, "naive_neg_density_2019"),
        "past_surv_pre2019_only": eval_ranking(m141, "past_surv_pre2019"),
        "composite_strict_pre2019": eval_ranking(m141, "composite_strict_pre2019"),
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
    with open(OUT_JSON, "w") as f:
        json.dump(out, f, indent=2)

    # Per-market strictly pre-2019 "room" (log expected/actual 2019 shop density), used by
    # analysis/rank_v2.py so the page's ranking backtest has ZERO post-2019 covariates.
    m141[["com", "room_pit2019_vintage", "room_pit2019_slow_demo", "room_pit2019_no_census23", "room_leaky_2026fit"]].to_parquet(
        os.path.join(REPO, "data/derived/analysis/room_pit2019.parquet"), index=False
    )

    print(f"Density LODO R2 (2,198 towns): 2019+slow_demo={r2_a}, 2019+no_census23={r2_b}, 2026_ref={r2_26}")
    print("\n=== STRICTLY PRE-2019 HAIR BACKTEST (141 markets, 2019->2024 net growth & 2019-21 econ survival) ===")
    for k, v in strategies.items():
        print(
            f"  {k:30s} | Growth top25={v['top25_net_growth_19_24_pct']:5.1f}% vs bot25={v['bot25_net_growth_19_24_pct']:5.1f}% "
            f"(+{v['spread_net_growth_pp']:4.1f}pp, rho={v['spearman_net_growth']:+.3f} CI={v['spearman_net_growth_dep_boot95']}) | "
            f"Surv3 top25={v['top25_surv3_econ_pct']:5.1f}% vs bot25={v['bot25_surv3_econ_pct']:5.1f}% "
            f"({v['spread_surv3_econ_pp']:+4.1f}pp, rho={v['spearman_surv3_econ']:+.3f})"
        )


if __name__ == "__main__":
    main()
