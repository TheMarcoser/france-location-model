"""Round 3 Mission 2 — Paired Old (2023-25 controls) vs New (strictly vintage-matched <= cut-off)
backtest comparison across all three studies (Hair, Beauty, Driving), with département-clustered
bootstrap 95% confidence intervals on every difference (new - old).

Outputs:
  - `data/derived/vintage_backtest_comparison.json`
"""

from __future__ import annotations

import json
import os
import sys
import warnings

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy.stats import spearmanr
from sklearn.linear_model import RidgeCV
from sklearn.model_selection import LeaveOneGroupOut
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore")

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_JSON = os.path.join(REPO, "data/derived/vintage_backtest_comparison.json")


def dep_boot_diff(
    deps: np.ndarray,
    metric_fn,
    n_boot: int = 500,
    seed: int = 2026,
) -> dict:
    """Compute paired (old, new, diff) and département-clustered bootstrap 95% CI on (new - old)."""
    old0, new0 = metric_fn(np.arange(len(deps)))
    diff0 = float(new0 - old0)
    rng = np.random.default_rng(seed)
    uniq = np.unique(deps)
    by_dep = {g: np.where(deps == g)[0] for g in uniq}
    diffs = []
    for _ in range(n_boot):
        chosen = rng.choice(uniq, size=len(uniq), replace=True)
        idx = np.concatenate([by_dep[g] for g in chosen])
        o_b, n_b = metric_fn(idx)
        if np.isfinite(o_b) and np.isfinite(n_b):
            diffs.append(float(n_b - o_b))
    lo, hi = np.percentile(diffs, [2.5, 97.5])
    return {
        "old_2023_controls": round(float(old0), 4),
        "new_vintage_matched": round(float(new0), 4),
        "diff_new_minus_old": round(diff0, 4),
        "dep_boot_95ci": [round(float(lo), 4), round(float(hi), 4)],
        "ci_excludes_zero": bool(lo > 0 or hi < 0),
    }


def r2_score(y: np.ndarray, p: np.ndarray) -> float:
    return float(1.0 - np.sum((y - p) ** 2) / np.sum((y - y.mean()) ** 2))


def lodo_ols(X: pd.DataFrame, y: np.ndarray, G: np.ndarray) -> np.ndarray:
    Xm = sm.add_constant(X.astype(float), has_constant="add")
    pr = np.zeros(len(y))
    for tr, te in LeaveOneGroupOut().split(Xm, y, G):
        pr[te] = sm.OLS(y[tr], Xm.iloc[tr]).fit().predict(Xm.iloc[te])
    return pr


def lodo_ridge(X: pd.DataFrame, y: np.ndarray, G: np.ndarray) -> np.ndarray:
    Xv = X.astype(float).values
    pr = np.zeros(len(y))
    for g in np.unique(G):
        te = G == g
        s = StandardScaler().fit(Xv[~te])
        pr[te] = RidgeCV(alphas=np.logspace(-2, 3, 20)).fit(s.transform(Xv[~te]), y[~te]).predict(s.transform(Xv[te]))
    return pr


def compare_hair(hist: pd.DataFrame) -> dict:
    sys.path.insert(0, REPO)
    from locmodel.studies.hair import (
        _eb_shrink_proportion as eb_shrink_proportion,
        _eb_shrink_rate as eb_shrink_rate,
        _z_clip as z_clip,
    )

    md = pd.read_pickle(os.path.join(REPO, "data/derived/model/model_data.pkl"))
    md["com"] = md["com"].astype(str)
    md["sh65_79"] = md["sh65"] - md["sh80"]
    pan = pd.read_parquet(os.path.join(REPO, "data/derived/beauty/panel.parquet"))[["ret_2019", "food_2019"]]
    md = md.join(pan, on="com").join(hist, on="com")
    for c in ("ret_2019", "food_2019"):
        md[c] = md[c].fillna(0)

    u = pd.read_parquet(os.path.join(REPO, "data/derived/survival/universe_9602A.parquet"))
    ph = u[(u["is_company"] == 1) | (u["place_rm"] == "salon")].copy()
    ph["com"] = ph["codeCommuneEtablissement"].astype(str)
    ph["closed"] = ph["clo"].notna()
    for tag, dt in [("2014", "2014-01-01"), ("2019", "2019-01-01"), ("2024", "2024-01-01")]:
        t0 = pd.Timestamp(dt)
        st = ph[(ph["cre"] < t0) & (~ph["closed"] | (ph["clo"] >= t0))].groupby("com").size()
        md[f"shops_{tag}"] = md["com"].map(st).fillna(0).astype(int)

    t = md[md["pop"] >= 5000].copy().reset_index(drop=True)
    t["v2019_sh65_79"] = t["v2019_sh65"] - t["v2019_sh80"]

    # Old (2023 census + 2019 SIRENE)
    t["lret19_old"] = np.log1p(1000.0 * t["ret_2019"] / t["pop"])
    t["lfood19_old"] = np.log1p(1000.0 * t["food_2019"] / t["pop"])
    t["y19_old"] = np.log((t["shops_2019"] + 0.5) / t["pop"] * 1000.0)
    feats_old = ["lret19_old", "lfood19_old", "sh014", "sh1524", "sh65_79", "sh80", "sh_imm",
                 "sh_nocar", "sh_sec", "ljpr", "ltour", "ld_pole50k", "is_top10", "cadres_10", "lpop"]

    # New (strictly pre-2019 vintage v2019_* + 2019 SIRENE)
    pop19 = t["v2019_pop"].clip(lower=1.0)
    t["lret19_new"] = np.log1p(1000.0 * t["ret_2019"] / pop19)
    t["lfood19_new"] = np.log1p(1000.0 * t["food_2019"] / pop19)
    t["y19_new"] = np.log((t["shops_2019"] + 0.5) / pop19 * 1000.0)
    feats_new = ["lret19_new", "lfood19_new", "v2019_sh014", "v2019_sh1524", "v2019_sh65_79", "v2019_sh80",
                 "v2019_sh_imm", "v2019_sh_nocar", "v2019_sh_sec", "v2019_ljpr", "v2019_ltour",
                 "v2019_ld_pole50k", "v2019_is_top10", "v2019_cadres_10", "v2019_lpop"]

    for c in set(feats_old + feats_new):
        t[c] = t[c].astype(float).fillna(t[c].astype(float).median())

    G = t["dep_code"].astype(str).values
    p_old = lodo_ols(t[feats_old], t["y19_old"].values, G)
    p_new = lodo_ols(t[feats_new], t["y19_new"].values, G)
    t["room_old"] = p_old - t["y19_old"].values
    t["room_new"] = p_new - t["y19_new"].values

    res = {}
    res["density_2019_lodo_r2_2198towns"] = dep_boot_diff(
        G,
        lambda idx: (
            r2_score(t["y19_old"].values[idx], p_old[idx]),
            r2_score(t["y19_new"].values[idx], p_new[idx]),
        ),
    )

    # 141-market ranking backtest (matching analysis/rank_v2.py)
    rk_arr = pd.read_json(os.path.join(REPO, "data/derived/analysis/rank_arr.json"), dtype={"c": str})
    units = rk_arr["c"].tolist()
    coh = pd.read_parquet(os.path.join(REPO, "data/derived/survival/cohort.parquet"))
    ph_c = coh[(coh["is_company"] == 1) | (coh["place_rm"] == "salon")].copy()
    ph_c["com"] = ph_c["com"].astype(str)

    T14, T19, T24 = pd.Timestamp("2014-01-01"), pd.Timestamp("2019-01-01"), pd.Timestamp("2024-01-01")
    g_u = ph[ph["com"].isin(units)].groupby("com")
    g_c = ph_c[ph_c["com"].isin(units)].groupby("com")
    rows = []
    for c in units:
        gu = g_u.get_group(c) if c in g_u.groups else ph.iloc[:0]
        gc = g_c.get_group(c) if c in g_c.groups else ph_c.iloc[:0]
        st14 = int(((gu["cre"] < T14) & (~gu["closed_clean"] | (gu["clo"] >= T14))).sum())
        st19 = int(((gu["cre"] < T19) & (~gu["closed_clean"] | (gu["clo"] >= T19))).sum())
        st24 = int(((gu["cre"] < T24) & (~gu["closed_clean"] | (gu["clo"] >= T24))).sum())
        op_pre = int(((gu["cre"] >= T14) & (gu["cre"] < T19)).sum())
        cl_pre = int((gu["closed_clean"] & (gu["clo"] >= T14) & (gu["clo"] < T19)).sum())
        men19 = int(((gu["clientele"] == "men") & (gu["cre"] < T19) & (~gu["closed_clean"] | (gu["clo"] >= T19))).sum())
        c_pre = gc[gc["open_year"] <= 2015]
        c_post = gc[gc["open_year"] >= 2019]
        ex_pre = c_pre[c_pre["event_any"] == 1]
        rows.append({
            "c": c, "st14": st14, "st19": st19, "st24": st24, "op_pre": op_pre, "cl_pre": cl_pre, "men19": men19,
            "n_pre": len(c_pre), "k_pre_econ": int(c_pre["surv_3y_econ"].sum()), "k_pre_strict": int(c_pre["surv_3y_strict"].sum()),
            "n_ex_pre": len(ex_pre), "k_hand_pre": int((ex_pre["exit_type"] == 3).sum()),
            "n_post": len(c_post), "k_post_econ": int(c_post["surv_3y_econ"].sum()),
        })
    bt = pd.DataFrame(rows).set_index("c")
    t_idx = t.set_index("com").reindex(units)
    bt["dep"] = t_idx["dep_code"].astype(str)
    bt["pre_surv_eb"], _, _ = eb_shrink_proportion(bt["k_pre_econ"], bt["n_pre"])
    bt["pre_surv_strict_eb"], _, _ = eb_shrink_proportion(bt["k_pre_strict"], bt["n_pre"])
    bt["pre_close5_eb"], _, _ = eb_shrink_rate(bt["cl_pre"], bt["st14"].clip(lower=1))
    bt["pre_net5_eb"], _, _ = eb_shrink_rate(bt["op_pre"] - bt["cl_pre"], bt["st14"].clip(lower=1))
    bt["pre_hand_eb"], _, _ = eb_shrink_proportion(bt["k_hand_pre"], bt["n_ex_pre"])

    for tag, pop_s, inc_s, y_s, rm_s in [
        ("old", t_idx["pop"], t_idx["med"] / 1000.0, (t_idx["sh1524"] + t_idx["sh2539"]) * 100.0, t_idx["room_old"]),
        ("new", t_idx["v2019_pop"], t_idx["v2019_med"] / 1000.0, (t_idx["v2019_sh1524"] + t_idx["v2019_sh2539"]) * 100.0, t_idx["room_new"]),
    ]:
        gap = (np.exp(rm_s) - 1.0) * 100.0
        men_y = bt["men19"] / (pop_s * y_s / 100.0) * 1e4
        bt[f"v1_{tag}"] = (
            0.25 * (0.6 * z_clip(gap, 1, 2.0) + 0.4 * z_clip(men_y, -1, 2.0))
            + 0.25 * (0.5 * z_clip(bt["pre_surv_strict_eb"], 1, 2.0) + 0.5 * z_clip(bt["pre_close5_eb"], -1, 2.0))
            + 0.20 * z_clip(np.log(inc_s), 1, 2.0)
            + 0.15 * z_clip(y_s, 1, 2.0)
            + 0.05 * z_clip(bt["pre_net5_eb"], 1, 2.0)
        )
        viab = 0.50 * z_clip(bt["pre_surv_eb"], 1) + 0.30 * z_clip(bt["pre_close5_eb"], -1) + 0.20 * z_clip(bt["pre_hand_eb"], 1)
        dem = 0.45 * z_clip(bt["pre_net5_eb"], 1) + 0.25 * z_clip(np.log(inc_s), 1) + 0.15 * z_clip(y_s, 1)
        head = 0.6 * z_clip(gap, 1) + 0.4 * z_clip(men_y, -1)
        bt[f"v2_{tag}"] = 0.50 * viab + 0.35 * dem + 0.15 * head
        bt[f"room_{tag}"] = z_clip(gap, 1)

    bt["post_surv"] = bt["k_post_econ"] / bt["n_post"].clip(lower=1)
    bt["post_g"] = (bt["st24"] - bt["st19"]) / bt["st19"].clip(lower=1) * 100.0
    bt_reset = bt.reset_index(drop=True)
    G141 = bt_reset["dep"].values

    def spread_top_bot(df_sub: pd.DataFrame, col: str) -> float:
        s = df_sub.sort_values(col, ascending=False)
        k = max(1, int(round(len(s) * 25 / 141)))
        t25, b25 = s.head(k), s.tail(k)
        return float((t25["k_post_econ"].sum() / max(t25["n_post"].sum(), 1) - b25["k_post_econ"].sum() / max(b25["n_post"].sum(), 1)) * 100.0)

    for strat in ("v1", "v2", "room"):
        res[f"rank141_{strat}_surv3_spread_pp"] = dep_boot_diff(
            G141,
            lambda idx, s=strat: (
                spread_top_bot(bt_reset.iloc[idx], f"{s}_old"),
                spread_top_bot(bt_reset.iloc[idx], f"{s}_new"),
            ),
        )
        res[f"rank141_{strat}_spearman_surv3"] = dep_boot_diff(
            G141,
            lambda idx, s=strat: (
                float(spearmanr(bt_reset.iloc[idx].loc[lambda d: d["n_post"] >= 10, f"{s}_old"], bt_reset.iloc[idx].loc[lambda d: d["n_post"] >= 10, "post_surv"]).correlation),
                float(spearmanr(bt_reset.iloc[idx].loc[lambda d: d["n_post"] >= 10, f"{s}_new"], bt_reset.iloc[idx].loc[lambda d: d["n_post"] >= 10, "post_surv"]).correlation),
            ),
        )
        res[f"rank141_{strat}_spearman_growth"] = dep_boot_diff(
            G141,
            lambda idx, s=strat: (
                float(spearmanr(bt_reset.iloc[idx][f"{s}_old"], bt_reset.iloc[idx]["post_g"]).correlation),
                float(spearmanr(bt_reset.iloc[idx][f"{s}_new"], bt_reset.iloc[idx]["post_g"]).correlation),
            ),
        )
    return res


def compare_beauty(hist: pd.DataFrame) -> dict:
    sys.path.insert(0, REPO)
    from locmodel.features import BEAUTY_STATIC, load_commune_base

    _, t = load_commune_base()
    t = t.join(hist, on="com").reset_index(drop=True)
    G = t["dep_code"].astype(str).values
    STATIC = BEAUTY_STATIC

    def prep_vintage(yr: str):
        pop_v = t[f"v{yr}_pop"].clip(lower=1.0)
        L = lambda s: np.log1p(1000.0 * s / pop_v)
        X = pd.DataFrame({k: t[f"v{yr}_{k}"] for k in STATIC}, index=t.index)
        X["ret"] = L(t[f"ret_{yr}"])
        X["food"] = L(t[f"food_{yr}"])
        ld = np.log((t[f"b_{yr}"] + 0.5) / pop_v * 1000.0)
        for c in X.columns:
            X[c] = X[c].astype(float).fillna(X[c].astype(float).median())
        return X, ld

    X19_old = t[STATIC].assign(ret=t["ret2019"], food=t["food2019"])
    ld19_old = t["ld_b2019"].values
    X19_new, ld19_new_s = prep_vintage("2019")
    ld19_new = ld19_new_s.values

    X16_old = t[STATIC].assign(ret=t["ret2016"], food=t["food2016"])
    ld16_old = t["ld_b2016"].values
    X16_new, ld16_new_s = prep_vintage("2016")
    ld16_new = ld16_new_s.values

    res = {}
    # 1. 2019 density LODO R2
    p_d_old = lodo_ols(X19_old, ld19_old, G)
    p_d_new = lodo_ols(X19_new, ld19_new, G)
    res["density_2019_lodo_r2"] = dep_boot_diff(
        G, lambda idx: (r2_score(ld19_old[idx], p_d_old[idx]), r2_score(ld19_new[idx], p_d_new[idx]))
    )

    # 2. Growth 2019->2023 (full forecast & + model gap)
    g1923 = np.log((t["b_2023"] + 0.5) / (t["b_2019"] + 0.5)).values
    mom19 = np.log((t["b_2019"] + 0.5) / (t["b_2016"] + 0.5)).values
    p_g_old = lodo_ols(X19_old.assign(ld=ld19_old, mom=mom19), g1923, G)
    p_g_new = lodo_ols(X19_new.assign(ld=ld19_new, mom=mom19), g1923, G)
    res["growth_2019_2023_full_lodo_r2"] = dep_boot_diff(
        G, lambda idx: (r2_score(g1923[idx], p_g_old[idx]), r2_score(g1923[idx], p_g_new[idx]))
    )

    gap_old = p_d_old - ld19_old
    gap_new = p_d_new - ld19_new
    p_gap_old = lodo_ols(pd.DataFrame({"ld": ld19_old, "mom": mom19, "gap": gap_old}), g1923, G)
    p_gap_new = lodo_ols(pd.DataFrame({"ld": ld19_new, "mom": mom19, "gap": gap_new}), g1923, G)
    res["growth_2019_2023_gap_lodo_r2"] = dep_boot_diff(
        G, lambda idx: (r2_score(g1923[idx], p_gap_old[idx]), r2_score(g1923[idx], p_gap_new[idx]))
    )

    # 3. Growth 2016->2019 (full forecast, 2,198 towns)
    g1619 = np.log((t["b_2019"] + 0.5) / (t["b_2016"] + 0.5)).values
    p_16_old = lodo_ols(X16_old.assign(ld=ld16_old), g1619, G)
    p_16_new = lodo_ols(X16_new.assign(ld=ld16_new), g1619, G)
    res["growth_2016_2019_full_lodo_r2"] = dep_boot_diff(
        G, lambda idx: (r2_score(g1619[idx], p_16_old[idx]), r2_score(g1619[idx], p_16_new[idx]))
    )

    # 4. Growth 2019->2026 on towns >= 20,000
    m20 = t["pop"].values >= 20000
    g1926 = np.log((t["b_2026"] + 0.5) / (t["b_2019"] + 0.5)).values
    p_26_old = lodo_ols(X19_old.loc[m20].assign(ld=ld19_old[m20], mom=mom19[m20]), g1926[m20], G[m20])
    p_26_new = lodo_ols(X19_new.loc[m20].assign(ld=ld19_new[m20], mom=mom19[m20]), g1926[m20], G[m20])
    res["growth_2019_2026_towns20k_lodo_r2"] = dep_boot_diff(
        G[m20], lambda idx: (r2_score(g1926[m20][idx], p_26_old[idx]), r2_score(g1926[m20][idx], p_26_new[idx]))
    )

    # 5. 99-city backtest 2019->2023 Spearman rho (matching beauty/rank_cities.py)
    hr = pd.read_json(os.path.join(REPO, "data/derived/analysis/rank_final4.json"), dtype={"c": str}).set_index("c")
    ldh19_old = t["ld_h2019"].values
    ldh19_new = np.log((t["h_2019"] + 0.5) / t["v2019_pop"].clip(lower=1.0) * 1000.0).values
    pr99_old = lodo_ols(X19_old.assign(ld=ld19_old, mom=mom19, ldh=ldh19_old), g1923, G)
    pr99_new = lodo_ols(X19_new.assign(ld=ld19_new, mom=mom19, ldh=ldh19_new), g1923, G)
    t_tmp = t[["parent", "dep_code", "b_2019", "b_2023"]].copy()
    t_tmp["city"] = t_tmp["parent"].astype(str)
    t_tmp["w"] = t_tmp["b_2019"] + 0.5
    t_tmp["po"] = pr99_old * t_tmp["w"]
    t_tmp["pn"] = pr99_new * t_tmp["w"]
    gc = t_tmp.groupby("city").agg(po=("po", "sum"), pn=("pn", "sum"), w=("w", "sum"), b19=("b_2019", "sum"), b23=("b_2023", "sum"), dep=("dep_code", "first"))
    gc = gc.loc[gc.index.intersection(hr.index)].copy()
    gc["po"] /= gc["w"]
    gc["pn"] /= gc["w"]
    gc["act"] = np.log((gc["b23"] + 0.5) / (gc["b19"] + 0.5))
    res["cities99_2019_2023_spearman"] = dep_boot_diff(
        gc["dep"].astype(str).values,
        lambda idx: (
            float(spearmanr(gc["po"].values[idx], gc["act"].values[idx]).correlation),
            float(spearmanr(gc["pn"].values[idx], gc["act"].values[idx]).correlation),
        ),
    )

    # 6. Town-level 3y economic survival Spearman vs model gap
    surv3 = t["bs3_econ_2019_2021"] / t["bo_2019_2021"].replace(0, np.nan)
    ok = (surv3.notna() & (t["bo_2019_2021"] >= 5)).values
    res["surv3_2019_2021_spearman_gap"] = dep_boot_diff(
        G[ok],
        lambda idx: (
            float(spearmanr(gap_old[ok][idx], surv3.values[ok][idx]).correlation),
            float(spearmanr(gap_new[ok][idx], surv3.values[ok][idx]).correlation),
        ),
    )
    return res


def compare_driving(hist: pd.DataFrame) -> dict:
    sys.path.insert(0, REPO)
    from locmodel.config import load_config
    from locmodel.studies.driving import load_table

    dcfg = load_config("driving")
    t = load_table(dcfg).join(hist, on="com").reset_index(drop=True)
    G = t["dep_code"].astype(str).values
    pop23 = t["pop"].values
    U = t["unit"].values == 1
    BASE, NEW = list(dcfg["features"]["base"]), list(dcfg["features"]["sector"])

    # Recompute vintage-matched 15km neighbour school densities using vintage populations on ALL communes!
    t_all = load_table(dcfg, minpop=0).join(hist, on="com").reset_index(drop=True)
    from scipy.spatial import cKDTree
    xy_all = t_all[["x", "y"]].astype(float).fillna(0).values
    nb_all = cKDTree(xy_all).query_ball_point(xy_all, 15.0)
    nb_hist = {}
    for yr in ("2016", "2019", "2022"):
        pv = t_all[f"v{yr}_pop"].fillna(0).values
        sp = np.array([pv[i].sum() for i in nb_all]) - pv
        for tg in ("a", "c"):
            v = t_all[f"{tg}_{yr}"].fillna(0).values
            sv = np.array([v[i].sum() for i in nb_all]) - v
            nb_hist[f"nb_{tg}_{yr}"] = pd.Series(
                np.log((sv + 0.5) / np.maximum(sp, 1000.0) * 1000.0), index=t_all["com"]
            ).reindex(t["com"]).values

    def make_X(tg: str, o: str, p: str | None, vintage: bool) -> pd.DataFrame:
        if not vintage:
            X = pd.DataFrame({"ld": np.log((t[f"{tg}_{o}"] + 0.5) / pop23 * 1000.0)})
            if p:
                X["mom"] = np.log((t[f"{tg}_{o}"] + 0.5) / (t[f"{tg}_{p}"] + 0.5))
            X["nb"] = t[f"nb_{tg}_{o}"]
            X["ret"] = t[f"ret{o}"]
            X["food"] = t[f"food{o}"]
            for k in BASE + NEW:
                X[k] = t[k]
        else:
            pv = t[f"v{o}_pop"].clip(lower=1.0).values
            X = pd.DataFrame({"ld": np.log((t[f"{tg}_{o}"] + 0.5) / pv * 1000.0)})
            if p:
                X["mom"] = np.log((t[f"{tg}_{o}"] + 0.5) / (t[f"{tg}_{p}"] + 0.5))
            X["nb"] = nb_hist[f"nb_{tg}_{o}"]
            X["ret"] = np.log1p(1000.0 * t[f"ret_{o}"] / pv)
            X["food"] = np.log1p(1000.0 * t[f"food_{o}"] / pv)
            for k in BASE + NEW:
                X[k] = t[f"v{o}_{k}"].astype(float)
                X[k] = X[k].fillna(X[k].median())
        return X

    res = {}
    for o, e, p in [("2019", "2023", "2016"), ("2016", "2019", None), ("2019", "2026", "2016"), ("2022", "2026", "2019")]:
        y = np.log((t[f"a_{e}"] + 0.5) / (t[f"a_{o}"] + 0.5)).values
        p_old = lodo_ridge(make_X("a", o, p, False), y, G)
        p_new = lodo_ridge(make_X("a", o, p, True), y, G)
        res[f"all_{o}_{e}_ridge_lodo_r2"] = dep_boot_diff(
            G, lambda idx: (r2_score(y[idx], p_old[idx]), r2_score(y[idx], p_new[idx]))
        )
        m10 = U & (t[f"a_{o}"].values >= 10)
        res[f"all_{o}_{e}_markets10_spearman"] = dep_boot_diff(
            G[m10],
            lambda idx: (
                float(spearmanr(p_old[m10][idx], y[m10][idx]).correlation),
                float(spearmanr(p_new[m10][idx], y[m10][idx]).correlation),
            ),
        )
    return res


def main() -> None:
    hist = pd.read_parquet(os.path.join(REPO, "data/derived/insee_hist_features.parquet"))
    out = {
        "hair": compare_hair(hist),
        "beauty": compare_beauty(hist),
        "driving": compare_driving(hist),
    }
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)

    print("=== MISSION 2: OLD (2023-25 CONTROLS) VS NEW (STRICTLY VINTAGE-MATCHED <= CUT-OFF) ===")
    for study, d in out.items():
        print(f"\n--- {study.upper()} ---")
        for k, v in d.items():
            sig = "*" if v["ci_excludes_zero"] else " "
            print(
                f"  {k:36s} | old={v['old_2023_controls']:+7.4f} -> new={v['new_vintage_matched']:+7.4f} "
                f"| diff={v['diff_new_minus_old']:+7.4f} 95%CI={v['dep_boot_95ci']} {sig}"
            )
    print(f"\nSaved {OUT_JSON}")


if __name__ == "__main__":
    main()
