"""Beauty Salons (NAF 96.02B) pipeline built on the shared `locmodel` engine.

Rebuilds:
- `data/derived/beauty/backtest.json` & `backtest_towns.parquet` (strictly <= origin vintage-matched)
- `data/derived/beauty/robust.json`
- `data/derived/beauty/survival_micro.json` (strictly <= origin vintage-matched, competing-risks)
- `data/derived/beauty/rank_cities.json`, `rank_meta.json`, `rank_arrondissements.csv`, `rank_units.json`
- `data/derived/beauty/shortlist.json`
- `site_beauty/lab.json`
- `site_beauty/data.json` & `site_beauty/index.html`
"""

from __future__ import annotations

import glob
import json
import os
import warnings

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy.spatial import cKDTree
from scipy.stats import spearmanr
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import LeaveOneGroupOut

from locmodel import REPO_ROOT
from locmodel.features import FeatureStore, load_commune_base
from locmodel.geo import assert_no_plm_double_count, is_plm_arrondissement, plm_arrondissement_name
from locmodel.panel import classify_competing_risks
from locmodel.validate import lodo_predict, quintile_growth_pct, r2_score

warnings.filterwarnings("ignore")


def _lodo_wls(y: np.ndarray, X: pd.DataFrame, groups: np.ndarray, weights: np.ndarray | None = None) -> np.ndarray:
    Xm = sm.add_constant(X.astype(float), has_constant="add")
    pr = np.zeros(len(y))
    for tr, te in LeaveOneGroupOut().split(Xm, y, groups):
        w_tr = 1.0 if weights is None else weights[tr]
        pr[te] = sm.WLS(y[tr], Xm.iloc[tr], weights=w_tr).fit().predict(Xm.iloc[te])
    return pr


def run_backtest(cfg: dict, t: pd.DataFrame, store: FeatureStore) -> dict:
    """2019 -> 2023 strictly vintage-matched LODO backtest on towns >= 5,000."""
    dd = os.path.join(REPO_ROOT, cfg["paths"]["derived_dir"])
    static = list(cfg["features"]["static"])
    v19 = store.beauty_vintage_frame(t, 2019, static)
    groups = t.dep_code.values

    out: dict = {"vintage_cutoff": "2019-01-01", "max_covariate_year": 2019}
    x19 = v19[static].assign(ret=v19.ret2019, food=v19.food2019)
    y19 = v19.ld_b2019.values
    p19 = _lodo_wls(y19, x19, groups)
    t = t.copy()
    t["gap19"] = p19 - y19
    out["density_model_2019_r2_lodo"] = round(r2_score(y19, p19), 3)

    x26 = t[static].assign(ret=t.ret2026, food=t.food2026)
    y26 = t.ld_b2026.values
    p26 = _lodo_wls(y26, x26, groups)
    out["density_model_2026_r2_lodo"] = round(r2_score(y26, p26), 3)

    t["ld_b2019_v"] = v19.ld_b2019
    t["ret2019_v"] = v19.ret2019
    t["food2019_v"] = v19.food2019
    for k in static:
        t[f"v19_{k}"] = v19[k]
    static_v19 = [f"v19_{k}" for k in static]

    t["open_rate"] = np.log((t.bo_2019_2021 + 0.5) / v19["pop_v"] * 1000.0)
    t["surv3_strict"] = t.bs3_2019_2021 / t.bo_2019_2021.replace(0, np.nan)
    t["surv3"] = t.bs3_econ_2019_2021 / t.bo_2019_2021.replace(0, np.nan)
    t["growth"] = np.log((t.b_2023 + 0.5) / (t.b_2019 + 0.5))
    t["mom"] = np.log((t.b_2019 + 0.5) / (t.b_2016 + 0.5))
    t["past_surv"] = (t.bs3_econ_2013_2015 + 0.730 * 10.0) / (t.bo_2013_2015 + 10.0)
    t["hair_gap"] = v19.ld_h2019 - v19.ld_b2019

    ok = t.surv3.notna() & (t.bo_2019_2021 >= 5)
    res = {}
    for yv in ("open_rate", "surv3", "growth"):
        m = ok if yv == "surv3" else np.ones(len(t), bool)
        d = t[m]
        y = d[yv].values
        w = d.bo_2019_2021.values if yv == "surv3" else None
        row: dict = {"n": int(m.sum())}
        row["spearman_gap"] = round(float(spearmanr(d.gap19, y).correlation), 3)
        row["spearman_neg_density"] = round(float(spearmanr(-d.ld_b2019_v, y).correlation), 3)
        specs = {
            "naive: low density (national mean reversion)": ["ld_b2019_v"],
            "naive + momentum 2016-19": ["ld_b2019_v", "mom"],
            "+ model gap": ["ld_b2019_v", "mom", "gap19"],
            "+ all town covariates directly": ["ld_b2019_v", "mom"] + static_v19 + ["ret2019_v", "food2019_v"],
            "+ past local survival": ["ld_b2019_v", "mom"] + static_v19 + ["ret2019_v", "food2019_v", "past_surv"],
        }
        for k, cols in specs.items():
            p = _lodo_wls(y, d[cols], d.dep_code.values, weights=w)
            row["r2: " + k] = round(r2_score(y, p, w), 3)
        q = pd.qcut(d.gap19, 10, labels=False, duplicates="drop")
        agg = lambda s: (np.average(s[yv], weights=s.bo_2019_2021) if yv == "surv3" else s[yv].mean())
        row["deciles_gap_low_to_high"] = [round(float(agg(d[q == i])), 3) for i in range(10)]
        res[yv] = row
    out["outcomes"] = res

    with open(os.path.join(dd, "backtest.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1, default=float)
    t[
        ["com", "dep_code", "pop", "b_2019", "b_2023", "gap19", "open_rate", "surv3", "growth", "mom", "past_surv"]
    ].to_parquet(os.path.join(dd, "backtest_towns.parquet"))
    return out


def run_robust(cfg: dict, t: pd.DataFrame, store: FeatureStore) -> dict:
    """Multi-origin & size-slice robustness checks (strictly <= origin vintage-matched)."""
    dd = os.path.join(REPO_ROOT, cfg["paths"]["derived_dir"])
    static = list(cfg["features"]["static"])
    v_cache = {yr: store.beauty_vintage_frame(t, int(yr), static) for yr in ("2016", "2019")}

    def _oos(df: pd.DataFrame, y: np.ndarray, cols: list[str]) -> np.ndarray:
        return lodo_predict(df[cols].astype(float), y, df.dep_code.values, estimator="ols")

    out = {}
    for per in cfg["backtests"]["robust_periods"]:
        o0, o1, o2 = per["origin"], per["end"], per["prev"]
        vv = v_cache[o0].copy()
        vv["dep_code"] = t.dep_code
        vv["pop"] = vv["pop_v"]
        vv["g"] = np.log((t[f"b_{o1}"] + 0.5) / (t[f"b_{o0}"] + 0.5))
        vv["mom"] = np.log((t[f"b_{o0}"] + 0.5) / (t[f"b_{o2}"] + 0.5)) if o2 else 0.0
        vv["gap"] = _oos(vv, vv[f"ld_b{o0}"].values, static + [f"ret{o0}", f"food{o0}"]) - vv[f"ld_b{o0}"]

        for minpop in (5000, 20000):
            d = vv[t["pop"] >= minpop].copy()
            y = d.g.values
            specs = {
                "naive density": [f"ld_b{o0}"],
                "naive + momentum": [f"ld_b{o0}"] + (["mom"] if o2 else []),
                "+ model gap": [f"ld_b{o0}", "gap"] + (["mom"] if o2 else []),
                "full forecast": [f"ld_b{o0}"] + (["mom"] if o2 else []) + static + [f"ret{o0}", f"food{o0}"],
            }
            row: dict = {"n": int(len(d)), "vintage_cutoff": f"{o0}-01-01", "max_covariate_year": int(o0)}
            for k, cols in specs.items():
                p = _oos(d, y, cols)
                row[k] = round(r2_score(y, p), 3)
                if k == "full forecast":
                    row["full: actual growth by predicted quintile %"] = quintile_growth_pct(p, y)
                    row["full: spearman"] = round(float(spearmanr(p, y).correlation), 3)
            out[f"{o0}->{o1} towns {minpop}+"] = row

    with open(os.path.join(dd, "robust.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    return out


def run_survival_micro(cfg: dict, store: FeatureStore) -> dict:
    """Business-level 3-year economic survival (2016-18 train -> 2019-21 test, strictly vintage-matched)."""
    dd = os.path.join(REPO_ROOT, cfg["paths"]["derived_dir"])
    static = list(cfg["features"]["static"])
    scfg = cfg["backtests"]["survival"]
    tr_v = int(scfg["train_vintage"])
    te_v = int(scfg["test_vintage"])

    e_path = os.path.join(REPO_ROOT, "data/raw/sirene/etablissements/naf_96.parquet")
    d = pd.read_parquet(
        e_path,
        columns=[
            "siret", "codeCommuneEtablissement", "dateCreationEtablissement",
            "etatAdministratifEtablissement", "dateDebut", "activitePrincipaleEtablissement",
            "activitePrincipaleRegistreMetiersEtablissement",
            "coordonneeLambertAbscisseEtablissement", "coordonneeLambertOrdonneeEtablissement",
            "enseigne1Etablissement", "denominationUsuelleEtablissement",
            "numeroVoieEtablissement", "libelleVoieEtablissement",
        ],
    )
    d = d[d.activitePrincipaleEtablissement.isin(["96.02A", "96.02B"])].copy()
    d["cr"] = pd.to_datetime(d.dateCreationEtablissement, errors="coerce")
    d["cl"] = pd.to_datetime(d.dateDebut, errors="coerce").where(d.etatAdministratifEtablissement == "F")
    d["x"] = pd.to_numeric(d.coordonneeLambertAbscisseEtablissement, errors="coerce")
    d["y"] = pd.to_numeric(d.coordonneeLambertOrdonneeEtablissement, errors="coerce")
    d["com"] = d.codeCommuneEtablissement.fillna("")
    d = d[d.cr.notna() & ~d.com.str.startswith(("97", "98"))]
    d["hasxy"] = (d.x > 100000) & (d.y > 6000000)

    b_df = d[d.activitePrincipaleEtablissement == "96.02B"].reset_index(drop=True)
    h_df = d[d.activitePrincipaleEtablissement == "96.02A"]

    coh_mask = (
        (b_df.cr >= scfg["open_start"])
        & (b_df.cr < scfg["open_end"])
        & ~(b_df.cl.notna() & (b_df.cl <= b_df.cr))
    ).values
    coh = classify_competing_risks(b_df, cohort_mask=coh_mask)
    coh["cr"] = coh["cre"]
    coh["cl"] = coh["clo"]
    coh["x"] = coh["x_m"]
    coh["y"] = coh["y_m"]
    coh["com"] = coh["codeCommuneEtablissement"].fillna("")
    coh["hasxy"] = coh["has_coords"]
    coh["s3"] = coh["surv_3y_strict"].astype(int)
    coh["s3_econ"] = coh["surv_3y_econ"].astype(int)
    coh["year"] = coh.cr.dt.year

    rm = coh.activitePrincipaleRegistreMetiersEtablissement.fillna("")
    coh["shop"] = (rm == "9602BA").astype(int)
    coh["home"] = (rm == "9602BB").astype(int)
    e1 = coh.enseigne1Etablissement.fillna("").astype(str).replace("[ND]", "")
    d1 = coh.denominationUsuelleEtablissement.fillna("").astype(str).replace("[ND]", "")
    nm = (e1 + " " + d1).str.lower()
    coh["named"] = (nm.str.strip() != "").astype(int)
    coh["nails"] = nm.str.contains("ongle|nail|manucure").astype(int)

    sirens = set(coh.siret.str[:9].unique())
    ul_files = sorted(glob.glob(os.path.join(REPO_ROOT, "data/raw/sirene/unites_legales/*.parquet")))
    ul = pd.concat(
        [u[u.siren.isin(sirens)] for u in (pd.read_parquet(f, columns=["siren", "categorieJuridiqueUniteLegale"]) for f in ul_files)]
    )
    ul = ul.drop_duplicates("siren").set_index("siren").categorieJuridiqueUniteLegale
    coh["sole"] = (coh.siret.str[:9].map(ul) == 1000).astype(int)

    def _near(pool: pd.DataFrame, year: int, pts: np.ndarray, rad: float) -> np.ndarray:
        t0 = pd.Timestamp(f"{year}-01-01")
        a = pool[pool.hasxy & (pool.cr < t0) & (pool.cl.isna() | (pool.cl >= t0))]
        tr_k = cKDTree(a[["x", "y"]].values)
        return np.array([len(z) for z in tr_k.query_ball_point(pts, rad)])

    for col in ("b300", "b1k", "h300"):
        coh[col] = np.nan
    for yr in range(2016, 2022):
        m = (coh.year == yr) & coh.hasxy
        pts = coh.loc[m, ["x", "y"]].values
        coh.loc[m, "b300"] = _near(b_df, yr, pts, 300.0)
        coh.loc[m, "b1k"] = _near(b_df, yr, pts, 1000.0)
        coh.loc[m, "h300"] = _near(h_df, yr, pts, 300.0)

    _, t0 = load_commune_base(minpop=0)
    v16 = store.beauty_vintage_frame(t0, tr_v, static).set_index(t0["com"].values)
    v19 = store.beauty_vintage_frame(t0, te_v, static).set_index(t0["com"].values)
    tr_end = int(scfg["train_end"])
    is_tr_yr = (coh.year <= tr_end).values
    for k in static:
        coh[k] = np.where(is_tr_yr, coh["com"].map(v16[k]), coh["com"].map(v19[k]))
    coh["ld_b_pit"] = np.where(is_tr_yr, coh["com"].map(v16[f"ld_b{tr_v}"]), coh["com"].map(v19[f"ld_b{te_v}"]))
    coh["ret_pit"] = np.where(is_tr_yr, coh["com"].map(v16[f"ret{tr_v}"]), coh["com"].map(v19[f"ret{te_v}"]))
    coh["food_pit"] = np.where(is_tr_yr, coh["com"].map(v16[f"food{tr_v}"]), coh["com"].map(v19[f"food{te_v}"]))
    for k in ("b300", "b1k", "h300"):
        coh[k + "_l"] = np.log1p(coh[k].fillna(0))

    base = ["shop", "home", "sole", "named", "nails"]
    town = static + ["ld_b_pit", "ret_pit", "food_pit"]
    micro = ["b300_l", "b1k_l", "h300_l"]
    coh = coh[coh.hasxy].copy()
    tr = coh[coh.year <= tr_end].copy()
    te = coh[coh.year >= int(scfg["test_start"])].copy()
    med = tr[town].median()
    tr[town] = tr[town].fillna(med)
    te[town] = te[town].fillna(med)

    out: dict = {
        "n_train": int(len(tr)),
        "n_test": int(len(te)),
        "surv3_train": round(float(tr.s3_econ.mean()), 3),
        "surv3_test": round(float(te.s3_econ.mean()), 3),
        "surv3_train_strict": round(float(tr.s3.mean()), 3),
        "surv3_test_strict": round(float(te.s3.mean()), 3),
        "vintage_train": f"<={tr_v}",
        "vintage_test": f"<={te_v}",
        "definition": "economic (moves and same-address handovers excluded)",
        "strict_comparison": {},
    }
    for nm_, cols in (
        ("business type only", base),
        ("+ town features", base + town),
        ("+ micro-location", base + town + micro),
        ("micro-location only", micro),
    ):
        xtr = (tr[cols] - tr[cols].mean()) / tr[cols].std().replace(0, 1)
        xte = (te[cols] - tr[cols].mean()) / tr[cols].std().replace(0, 1)
        lr = LogisticRegression(max_iter=3000, C=1.0).fit(xtr, tr.s3_econ)
        a = roc_auc_score(te.s3_econ, lr.predict_proba(xte)[:, 1])
        gb = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, max_leaf_nodes=31, random_state=0).fit(tr[cols], tr.s3_econ)
        g = roc_auc_score(te.s3_econ, gb.predict_proba(te[cols])[:, 1])
        out[nm_] = {"auc_logit": round(float(a), 3), "auc_boosting": round(float(g), 3)}
        if nm_ == "+ micro-location":
            out["logit_coefs_per_sd"] = dict(zip(cols, [round(float(v), 3) for v in lr.coef_[0]]))
            p = lr.predict_proba(xte)[:, 1]
            q = pd.qcut(p, 10, labels=False)
            out["test_surv_by_pred_decile"] = [round(float(te.s3_econ.values[q == i].mean()), 3) for i in range(10)]
        lr_s = LogisticRegression(max_iter=3000, C=1.0).fit(xtr, tr.s3)
        a_s = roc_auc_score(te.s3, lr_s.predict_proba(xte)[:, 1])
        gb_s = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, max_leaf_nodes=31, random_state=0).fit(tr[cols], tr.s3)
        g_s = roc_auc_score(te.s3, gb_s.predict_proba(te[cols])[:, 1])
        out["strict_comparison"][nm_] = {"auc_logit": round(float(a_s), 3), "auc_boosting": round(float(g_s), 3)}

    s = coh[coh.hasxy].copy()
    s["bin"] = pd.cut(s.b300, [-1, 0, 2, 5, 10, 1e9], labels=["0", "1-2", "3-5", "6-10", "11+"])
    out["surv3_by_beauty_within_300m"] = s.groupby("bin", observed=False).s3_econ.agg(["mean", "size"]).round(3).reset_index().astype(str).values.tolist()
    out["surv3_by_beauty_within_300m_strict"] = s.groupby("bin", observed=False).s3.agg(["mean", "size"]).round(3).reset_index().astype(str).values.tolist()

    with open(os.path.join(dd, "survival_micro.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1, default=float)
    return out


def run_ranking_and_shortlist(cfg: dict, t: pd.DataFrame, store: FeatureStore) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Build the 5-variant growth forecast ranking (99 cities + 141 units) and 3-check shortlist."""
    dd = os.path.join(REPO_ROOT, cfg["paths"]["derived_dir"])
    static = list(cfg["features"]["static"])
    t = t.copy()

    def _feats(o: str, prev: str) -> pd.DataFrame:
        return pd.DataFrame(
            {
                "ld": t[f"ld_b{o}"],
                "mom": np.log((t[f"b_{o}"] + 0.5) / (t[f"b_{prev}"] + 0.5)),
                "ret": t[f"ret{o}"],
                "food": t[f"food{o}"],
                "ldh": t[f"ld_h{o}"],
                **{k: t[k] for k in static},
            },
            index=t.index,
        )

    f19 = _feats("2019", "2016")
    f25 = _feats("2025", "2022")
    f16 = _feats("2016", "2016")
    f16["mom"] = 0.0
    g4 = np.log((t.b_2023 + 0.5) / (t.b_2019 + 0.5)).values
    g3_16 = np.log((t.b_2019 + 0.5) / (t.b_2016 + 0.5)).values
    g7 = np.log((t.b_2026 + 0.5) / (t.b_2019 + 0.5)).values

    preds = {
        "OLS, all variables (2019->23)": sm.OLS(g4, sm.add_constant(f19)).fit().predict(sm.add_constant(f25)),
        "OLS, density + momentum + high street (2019->23)": sm.OLS(
            g4, sm.add_constant(f19[["ld", "mom", "ret", "food", "lpop"]])
        ).fit().predict(sm.add_constant(f25[["ld", "mom", "ret", "food", "lpop"]])),
        "Boosted trees, all variables (2019->23)": HistGradientBoostingRegressor(
            max_iter=300, learning_rate=0.04, max_leaf_nodes=15, min_samples_leaf=40, random_state=1
        ).fit(f19, g4).predict(f25),
        "OLS, earlier period (2016->19), rescaled": sm.OLS(
            g3_16, sm.add_constant(f16.drop(columns="mom"))
        ).fit().predict(sm.add_constant(f25.drop(columns="mom"))),
        "OLS, long horizon (2019->26)": sm.OLS(g7, sm.add_constant(f19)).fit().predict(sm.add_constant(f25)),
    }

    # Strictly <=2019 vintage-matched OOS check on the 99 cities
    v19 = store.beauty_vintage_frame(t, 2019, static)
    f19_bt = pd.DataFrame(
        {
            "ld": v19["ld_b2019"],
            "mom": np.log((t["b_2019"] + 0.5) / (t["b_2016"] + 0.5)),
            "ret": v19["ret2019"],
            "food": v19["food2019"],
            "ldh": v19["ld_h2019"],
            **{k: v19[k] for k in static},
        },
        index=t.index,
    )
    pr = lodo_predict(f19_bt, g4, t.dep_code.values, estimator="ols")
    t["bt_pred"] = pr
    t["bt_actual"] = g4
    for k, v in preds.items():
        t["f_" + k] = v
    t["city"] = t.parent.astype(str)

    hr = pd.read_json(os.path.join(REPO_ROOT, "data/derived/analysis/rank_final4.json"), dtype={"c": str}).set_index("c")
    cities = hr.index
    w = t.b_2025 + 0.5
    agg = {
        "pop": ("pop", "sum"),
        "b26": ("b_2026", "sum"),
        "b25": ("b_2025", "sum"),
        "b22": ("b_2022", "sum"),
        "b19": ("b_2019", "sum"),
        "b_2023": ("b_2023", "sum"),
        "b_2026": ("b_2026", "sum"),
        "h26": ("h_2026", "sum"),
        "bpe": ("A507_beauty_institut_beaute_onglerie", "sum"),
        "o2325": ("bo_2023_2025", "sum"),
        "c2125": ("bc_2021_2025", "sum"),
        "o1921": ("bo_2019_2021", "sum"),
        "s1921": ("bs3_econ_2019_2021", "sum"),
        "s1921_strict": ("bs3_2019_2021", "sum"),
    }
    g_df = t.groupby("city").agg(**agg)
    for k in preds:
        g_df["f_" + k] = t.assign(z=t["f_" + k] * w, w=w).groupby("city").apply(lambda s: s.z.sum() / s.w.sum())
    g_df["bt_pred"] = t.assign(z=t.bt_pred * (t.b_2019 + 0.5), w=t.b_2019 + 0.5).groupby("city").apply(
        lambda s: s.z.sum() / s.w.sum()
    )
    g_df["bt_actual"] = np.log((t.groupby("city").b_2023.sum() + 0.5) / (g_df.b19 + 0.5))
    g_df["women_2064"] = (t.women * t["pop"]).groupby(t.city).sum()
    g_df["wmed"] = (t.med * t["pop"]).groupby(t.city).sum() / g_df["pop"]
    g_df = g_df.loc[g_df.index.intersection(cities)].copy()
    g_df["ville"] = hr.ville.reindex(g_df.index)
    g_df["dep"] = hr.dep.reindex(g_df.index)
    g_df["g_pop"] = hr.g.reindex(g_df.index)
    g_df["hair_rank"] = hr.robust_rank.reindex(g_df.index)

    k_cols = ["f_" + k for k in preds]
    r_mat = g_df[k_cols].rank(ascending=False)
    g_df["mean_rank_raw"] = r_mat.mean(1)
    g_df["rank_best"] = r_mat.min(1).astype(int)
    g_df["rank_worst"] = r_mat.max(1).astype(int)
    g_df["forecast_growth_pct"] = (np.expm1(g_df[k_cols].mean(1)) * 100.0).round(1)
    g_df["per10k"] = (g_df.b26 / g_df["pop"] * 1e4).round(1)
    g_df["per10k_women"] = (g_df.b26 / g_df.women_2064 * 1e4).round(1)
    g_df["surv3_1921"] = (g_df.s1921 / g_df.o1921 * 100.0).round(1)
    g_df["open_rate"] = (g_df.o2325 / g_df.b25 * 100.0 / 3.0).round(1)
    g_df = g_df.sort_values("mean_rank_raw")
    g_df["rank"] = np.arange(1, len(g_df) + 1)

    sp = float(spearmanr(g_df.bt_pred, g_df.bt_actual).correlation)
    qa = quintile_growth_pct(g_df.bt_pred.values, g_df.bt_actual.values)
    g_df.reset_index().to_json(os.path.join(dd, "rank_cities.json"), orient="records", force_ascii=False)
    rank_meta = {"backtest_99_spearman": round(sp, 3), "backtest_99_quintiles": qa, "variants": list(preds)}
    with open(os.path.join(dd, "rank_meta.json"), "w", encoding="utf-8") as f:
        json.dump(rank_meta, f, indent=1)

    # Arrondissements export + 141 ranking units (96 non-PLM cities + 45 PLM arrondissements)
    plm = is_plm_arrondissement(t["com"])
    a_df = t[plm].copy()
    a_df["fg"] = np.expm1(a_df[k_cols].mean(1)) * 100.0
    a_df[["com", "pop", "b_2026", "fg"]].assign(per10k=lambda x: x.b_2026 / x["pop"] * 1e4).sort_values(
        "fg", ascending=False
    ).to_csv(os.path.join(dd, "rank_arrondissements.csv"), index=False)

    a_df["unit"] = a_df.com
    a_df["ville"] = [plm_arrondissement_name(c) for c in a_df.com]
    a_df["dep"] = a_df.dep_code
    a_df["b26"] = a_df.b_2026
    a_df["b19"] = a_df.b_2019
    a_df["o2325"] = a_df.bo_2023_2025
    a_df["o1921"] = a_df.bo_2019_2021
    a_df["s1921"] = a_df.bs3_econ_2019_2021
    a_df["wmed"] = a_df.med
    a_df["bpe"] = a_df.A507_beauty_institut_beaute_onglerie

    c_df = g_df[~g_df.index.isin(["75056", "69123", "13055"])].copy()
    c_df["unit"] = c_df.index
    cols = ["unit", "ville", "dep", "pop", "b26", "b19", "b_2023", "b_2026", "o2325", "o1921", "s1921", "wmed", "bpe"] + k_cols
    u_df = pd.concat([c_df.reset_index(drop=True)[cols], a_df[cols]], ignore_index=True)
    assert_no_plm_double_count(u_df["unit"].astype(str), context="beauty.rank_units")
    rk = u_df[k_cols].rank(ascending=False)
    u_df["mean_rank"] = rk.mean(1)
    u_df["best"] = rk.min(1).astype(int)
    u_df["worst"] = rk.max(1).astype(int)
    u_df["forecast_pct"] = np.expm1(u_df[k_cols].mean(1)) * 100.0
    u_df["per10k"] = u_df.b26 / u_df["pop"] * 1e4
    u_df["surv"] = u_df.s1921 / u_df.o1921 * 100.0
    u_df["growth_19_26"] = (u_df.b26 / u_df.b19 - 1.0) * 100.0
    u_df["g2326"] = (u_df.b_2026 / u_df.b_2023.clip(lower=1) - 1.0) * 100.0
    u_df = u_df.sort_values("mean_rank").reset_index(drop=True)
    u_df["rank"] = u_df.index + 1
    u_df.drop(columns=k_cols).to_json(os.path.join(dd, "rank_units.json"), orient="records", force_ascii=False)

    # 3-check shortlist from configs/beauty.yaml
    rcfg = cfg["ranking"]
    catalysts = rcfg["shortlist_catalysts"]
    s_df = u_df[u_df.ville.isin(catalysts)].copy()
    s_df["c_stable"] = s_df.worst <= int(rcfg["stable_worst_rank_max"])
    s_df["c_income"] = s_df.wmed >= float(rcfg["min_median_income"])
    s_df["c_catalyst"] = s_df.ville.map(lambda v: bool(catalysts[v]["catalyst"]))
    s_df["field_note"] = s_df.ville.map(lambda v: str(catalysts[v]["note"]))
    s_df["file"] = s_df.ville.map(lambda v: str(catalysts[v]["file"]))
    s_df["checks"] = s_df[["c_stable", "c_income", "c_catalyst"]].sum(1)
    watch_thr = float(rcfg["slow_growth_watch_pct"])
    s_df["watch"] = s_df.apply(
        lambda r: f"Recent growth slow (+{r.g2326:.0f}% 2023–26 vs +33% nationally)" if r.g2326 < watch_thr else "",
        axis=1,
    )
    s_df = s_df.sort_values(["checks", "rank"], ascending=[False, True]).reset_index(drop=True)
    s_df["final"] = s_df.index + 1
    s_df["tier"] = s_df.checks.map({3: "Recommended", 2: "Conditional", 1: "Downgraded", 0: "Downgraded"})
    s_df.drop(columns=k_cols).to_json(os.path.join(dd, "shortlist.json"), orient="records", force_ascii=False)
    return u_df, s_df, rank_meta


def export_lab(cfg: dict, c: pd.DataFrame, t: pd.DataFrame, store: FeatureStore) -> None:
    """Export `site_beauty/lab.json` with strictly vintage-matched 2016/2019 covariates."""
    static = list(cfg["features"]["static"])
    lab_vars = list(cfg["features"]["lab_vars"])
    t = t.copy()
    v16 = store.beauty_vintage_frame(t, 2016, static)
    v19 = store.beauty_vintage_frame(t, 2019, static)

    log1p_rate = lambda s: np.log1p(1000.0 * s.fillna(0) / t["pop"])
    t["gyms"] = log1p_rate(t.F120_salles_remise_en_forme)
    t["perfume"] = log1p_rate(t.B310_parfumerie_cosmetique)
    t["daytime"] = t["daytime population ratio (log)"].fillna(t["daytime population ratio (log)"].median())
    t["wemp"] = t["women employed (of non-retired 15+)"].fillna(t["women employed (of non-retired 15+)"].median())
    plm = is_plm_arrondissement(t["com"])
    t["name"] = [plm_arrondissement_name(cm, str(nm)) for cm, nm in zip(t["com"], t["nom_standard"])]

    hr = pd.read_json(os.path.join(REPO_ROOT, "data/derived/analysis/rank_final4.json"), dtype={"c": str})
    cities = set(hr.c)
    t["unit"] = (plm | t.com.isin(cities)).astype(int)
    t["city99"] = t.parent.astype(str).where(t.parent.astype(str).isin(cities), "")
    for v in lab_vars:
        t[v] = t[v].astype(float).fillna(t[v].median())

    vh = []
    for yr, vv in (("2016", v16), ("2019", v19)):
        t[f"v{yr}_pop"] = vv["pop_v"]
        t[f"v{yr}_ret"] = vv[f"ret{yr}"]
        t[f"v{yr}_food"] = vv[f"food{yr}"]
        vh.extend([f"v{yr}_pop", f"v{yr}_ret", f"v{yr}_food"])
        for k in static:
            t[f"v{yr}_{k}"] = vv[k]
            vh.append(f"v{yr}_{k}")

    y_cols = ["ret2016", "ret2019", "ret2022", "ret2025", "ret2026", "food2016", "food2019", "food2022", "food2025", "food2026"]
    n_cols = ["b_2016", "b_2019", "b_2022", "b_2023", "b_2025", "b_2026", "h_2016", "h_2019", "h_2022", "h_2025", "h_2026"]
    t["bpe"] = t.A507_beauty_institut_beaute_onglerie.fillna(0)
    t["hair_bpe"] = c.set_index("com").bpe.reindex(t.com).values

    cols = ["name", "com", "dep_code", "city99", "unit", "pop"] + lab_vars + vh + y_cols + n_cols + ["bpe", "hair_bpe"]
    int_cols = set(n_cols) | {"pop", "v2016_pop", "v2019_pop", "bpe", "hair_bpe", "unit", "is_top10", "v2016_is_top10", "v2019_is_top10"}
    str_cols = {"name", "com", "dep_code", "city99"}

    rows = []
    for _, r in t.sort_values("pop", ascending=False).iterrows():
        row = []
        for k in cols:
            v = r[k]
            if k in str_cols:
                row.append(str(v))
            elif k in int_cols:
                row.append(int(round(float(v))))
            else:
                row.append(round(float(v), 4))
        rows.append(row)

    out_path = os.path.join(REPO_ROOT, cfg["paths"]["lab_json"])
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump({"cols": cols, "rows": rows, "city_names": dict(zip(hr.c, hr.ville))}, f, separators=(",", ":"), ensure_ascii=False)


def export_page(cfg: dict) -> dict:
    """Assemble `site_beauty/data.json` and render `site_beauty/index.html` from `template.html`."""
    dd = os.path.join(REPO_ROOT, cfg["paths"]["derived_dir"])
    f_j = json.load(open(os.path.join(dd, "flows.json"), encoding="utf-8"))
    s_j = json.load(open(os.path.join(dd, "survival.json"), encoding="utf-8"))
    g_j = json.load(open(os.path.join(dd, "beauty_segments.json"), encoding="utf-8"))
    v0 = json.load(open(os.path.join(dd, "model_v0.json"), encoding="utf-8"))
    v1 = json.load(open(os.path.join(dd, "model_v1.json"), encoding="utf-8"))
    cr_b = json.load(open(os.path.join(dd, "competing_risks.json"), encoding="utf-8"))["groups"]

    yrs = sorted(f_j["by_year"])
    flows = [
        {"y": int(y), "o": f_j["by_year"][y]["open_total"], "c": f_j["by_year"][y]["close_total"], "h": f_j["comparison_96_02A_totals"][y]["open_total"]}
        for y in yrs
    ]
    hc = pd.read_parquet(
        os.path.join(REPO_ROOT, "data/derived/survival/cohort.parquet"),
        columns=["place_rm", "is_company", "elig_5y", "surv_3y_econ", "surv_5y_econ"],
    )
    h_masks = {
        "all": hc.index == hc.index,
        "shop": hc.place_rm == "salon",
        "home": hc.place_rm == "home",
        "company": hc.is_company == 1,
        "sole_trader": hc.is_company == 0,
    }
    grp = [("all", "All new businesses"), ("shop", "With a shop"), ("home", "Home or mobile"), ("company", "Company"), ("sole_trader", "Sole trader")]
    surv = []
    for k, lab in grp:
        hm = hc[h_masks[k]]
        hm5 = hm[hm.elig_5y == 1]
        surv.append({
            "g": lab,
            "b3": cr_b[k]["surv_3y_econ_pct"],
            "a3": round(float(hm.surv_3y_econ.mean() * 100.0), 1),
            "b5": cr_b[k]["surv_5y_econ_pct"],
            "a5": round(float(hm5.surv_5y_econ.mean() * 100.0), 1),
            "b3_strict": cr_b[k]["surv_3y_strict_pct"],
            "b5_strict": cr_b[k]["surv_5y_strict_pct"],
            "n": cr_b[k]["n"],
        })

    segl = {
        "nails": "Nail bars",
        "spa_massage": "Spa and massage",
        "lashes_brows": "Lashes and brows",
        "makeup": "Make-up",
        "hair_removal_laser": "Hair removal and laser",
        "aesthetic_medical": "Aesthetic medicine",
        "tanning": "Tanning",
    }
    b_surv = s_j["results"]["96.02B"]
    segs = [{"s": l, "n": g_j[k]["active"], "s3": b_surv["3y"]["segment"].get(k, {}).get("share_active")} for k, l in segl.items()]

    lab_map = {
        "hs_shops": "Small shops per resident", "lfood": "Cafés and restaurants per resident",
        "sh014": "Children under 15", "sh1524": "Aged 15–24", "sh65": "Aged 65+", "sh80": "Aged 80+",
        "sh_imm": "Immigrant share", "sh_nocar": "Households without a car", "sh_sec": "Second homes",
        "ljpr": "Jobs per resident", "ltour": "Tourist accommodation", "ld_pole50k": "Distance to a city of 50k+",
        "is_top10": "Biggest town within 10 km", "cadres_10": "Managers within 10 km", "lpop": "Town population",
        "physiotherapists": "Physiotherapists per resident", "women share of adults 20-64": "Women among adults 20–64",
        "fewer men 20-64 (old proxy)": "Share of residents not men aged 20–64 (old proxy)",
        "hypermarket present": "Hypermarket in town", "clothes shops": "Clothes shops per resident",
        "commute by public transport": "Commute by public transport", "dermatologists": "Dermatologists per resident",
        "part-time share of local jobs": "Part-time share of local jobs",
    }
    newv = {
        "physiotherapists", "women share of adults 20-64", "hypermarket present",
        "clothes shops", "commute by public transport", "dermatologists", "part-time share of local jobs",
    }
    eff = [{"v": lab_map[k], "e": e, "t": tv, "new": k in newv} for k, (e, tv) in v1["sirene"]["effects_full"].items()]
    eff.sort(key=lambda z: -abs(z["e"]))

    cl = {
        "physiotherapists": "Physiotherapists per resident", "women share of adults 20-64": "Women among adults 20–64",
        "fewer men 20-64 (old proxy)": "Share of residents not men aged 20–64 (old proxy)",
        "hypermarket present": "Hypermarket in town", "clothes shops": "Clothes shops per resident",
        "commute by public transport": "Commute by public transport", "dermatologists": "Dermatologists per resident",
        "part-time share of local jobs": "Part-time share of local jobs", "flats": "Flats share",
        "cadres": "Managers share", "women share of local jobs": "Women share of local jobs",
        "gyms": "Gyms per resident", "perfume shops": "Perfume and cosmetics shops",
        "income (median)": "Median income", "daytime population ratio (log)": "Daytime population ratio",
        "in-commuters per resident (log)": "In-commuters per resident", "commute on foot": "Commute on foot",
        "jewellers": "Jewellers per resident", "women at home": "Women at home",
        "women employed (of non-retired 15+)": "Women in work",
    }
    src = {
        "physiotherapists": "BPE 2025", "dermatologists": "BPE 2025", "hypermarket present": "BPE 2025",
        "clothes shops": "BPE 2025", "gyms": "BPE 2025", "perfume shops": "BPE 2025", "jewellers": "BPE 2025",
        "income (median)": "Filosofi 2023", "flats": "Census 2023", "cadres": "Census 2023",
        "women share of adults 20-64": "Census 2023", "fewer men 20-64 (old proxy)": "Census 2023",
    }
    bp = {r["var"]: r for r in v1["bpe"]["candidates"]}
    cand = [
        {"v": cl[r["var"]], "src": src.get(r["var"], "Census 2023 (new)"), "g": r["gain_pts"], "gb": bp[r["var"]]["gain_pts"], "e": r["effect_iqr_pct"], "t": r["t"], "keep": r["var"] in v1["sirene"]["kept"]}
        for r in v1["sirene"]["candidates"]
    ]
    r2_list = [
        {"k": "Town population only", "s": v0["pop only"]["r2_oos"]},
        {"k": "Hairdresser model, unchanged", "s": v1["sirene"]["r2_base_slim"], "b": v1["bpe"]["r2_base_slim"]},
        {"k": "+ 7 new beauty variables", "s": v1["sirene"]["r2_full"], "b": v1["bpe"]["r2_full"]},
        {"k": "+ hairdresser density", "s": v1["sirene"]["r2_full_plus_hair_density"], "b": v1["bpe"]["r2_full_plus_hair_density"]},
    ]
    bpe_total = int(
        pd.read_csv(os.path.join(REPO_ROOT, "data/raw/beauty/bpe2025_totals.csv")).set_index("TYPEQU").loc["A507", "n_equipements"]
    )

    bt = json.load(open(os.path.join(dd, "backtest.json"), encoding="utf-8"))
    rb = json.load(open(os.path.join(dd, "robust.json"), encoding="utf-8"))
    sm_ = json.load(open(os.path.join(dd, "survival_micro.json"), encoding="utf-8"))
    meta = json.load(open(os.path.join(dd, "rank_meta.json"), encoding="utf-8"))

    val = [
        {"k": "2016 → 2019", "sub": "towns of 5,000+", "q": rb["2016->2019 towns 5000+"]["full: actual growth by predicted quintile %"]},
        {"k": "2019 → 2023", "sub": "towns of 5,000+", "q": rb["2019->2023 towns 5000+"]["full: actual growth by predicted quintile %"]},
        {"k": "2019 → 2023", "sub": "the 99 largest cities", "q": meta["backtest_99_quintiles"]},
        {"k": "2019 → 2026", "sub": "towns of 20,000+", "q": rb["2019->2026 towns 20000+"]["full: actual growth by predicted quintile %"]},
    ]
    g_bt = bt["outcomes"]["growth"]
    base = [
        {"k": "Low density only (catch-up to the national average)", "v": g_bt["r2: naive: low density (national mean reversion)"]},
        {"k": "+ recent momentum", "v": g_bt["r2: naive + momentum 2016-19"]},
        {"k": "+ model room (expected minus actual)", "v": g_bt["r2: + model gap"]},
        {"k": "Full forecast (all town variables)", "v": g_bt["r2: + all town covariates directly"]},
    ]
    micro = {
        "auc": {k: sm_[k]["auc_logit"] for k in ("business type only", "+ town features", "+ micro-location")},
        "auc_gb": {k: sm_[k]["auc_boosting"] for k in ("business type only", "+ town features", "+ micro-location")},
        "town_deciles": bt["outcomes"]["surv3"]["deciles_gap_low_to_high"],
        "dose": sm_["surv3_by_beauty_within_300m"],
        "n_test": sm_["n_test"],
        "n_train": sm_["n_train"],
    }

    u_df = pd.read_json(os.path.join(dd, "rank_units.json"), dtype={"unit": str})
    rb_boot = json.load(open(os.path.join(REPO_ROOT, cfg["paths"]["bootstrap_json"]), encoding="utf-8"))["beauty"]
    b_by_id = rb_boot["by_id"]
    b_by_nm = rb_boot["by_name"]
    u_df["b10"] = u_df["unit"].map(lambda x: b_by_id[x]["boot_p10"])
    u_df["b90"] = u_df["unit"].map(lambda x: b_by_id[x]["boot_p90"])
    units = u_df.head(30)[["rank", "ville", "dep", "pop", "b26", "per10k", "forecast_pct", "best", "worst", "b10", "b90", "wmed", "g2326"]].round(1).to_dict("records")

    arr = {}
    for city, pref in (("Paris", "751"), ("Lyon", "6938"), ("Marseille", "132")):
        a = u_df[u_df.unit.str.startswith(pref) & (u_df.unit.str.len() == 5)].sort_values("rank").head(4)
        arr[city] = a[["ville", "rank", "forecast_pct", "per10k", "wmed"]].round(1).to_dict("records")

    s_df = pd.read_json(os.path.join(dd, "shortlist.json"))
    s_df["b10"] = s_df["ville"].map(lambda x: b_by_nm[x]["boot_p10"])
    s_df["b90"] = s_df["ville"].map(lambda x: b_by_nm[x]["boot_p90"])
    short = s_df[
        ["final", "tier", "ville", "dep", "rank", "worst", "b10", "b90", "forecast_pct", "per10k", "b26", "wmed", "c_stable", "c_income", "c_catalyst", "field_note", "watch", "surv"]
    ].round(1).to_dict("records")

    out = {
        "flows": flows,
        "last12": f_j["last_12_months"],
        "surv": surv,
        "segs": segs,
        "eff": eff,
        "cand": cand,
        "r2": r2_list,
        "n_towns": v1["n_towns"],
        "bpe_total": bpe_total,
        "corr": v1["corr_targets_log_density"],
        "val": val,
        "base": base,
        "micro": micro,
        "units": units,
        "arr": arr,
        "short": short,
        "boot": {
            "n_boot": 200,
            "top10_in_top20": rb_boot["n_top10_stay_top20_in_80pct"],
            "med_width_top30": rb_boot["median_80pct_width_top30"],
        },
        "n_units": int(len(u_df)),
        "allrank": dict(zip(u_df.ville, u_df["rank"].astype(int))),
    }

    os.makedirs(os.path.join(REPO_ROOT, cfg["paths"]["site_dir"]), exist_ok=True)
    with open(os.path.join(REPO_ROOT, cfg["paths"]["data_json"]), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False)
    tpl = open(os.path.join(REPO_ROOT, cfg["paths"]["template_html"]), encoding="utf-8").read()
    with open(os.path.join(REPO_ROOT, cfg["paths"]["index_html"]), "w", encoding="utf-8") as f:
        f.write(tpl.replace("__DATA__", json.dumps(out, ensure_ascii=False)))
    return out


def build_beauty(cfg: dict) -> dict:
    """Full end-to-end rebuild of the Beauty Salons study via `locmodel`."""
    store = FeatureStore()
    c, t = load_commune_base(minpop=int(cfg["min_population"]))
    print("[beauty] 1/5 backtest (strictly <=2019 vintage-matched)...")
    bt = run_backtest(cfg, t, store)
    print("[beauty] 2/5 robustness checks (2016->19, 2019->23, 2019->26)...")
    rb = run_robust(cfg, t, store)
    print("[beauty] 3/5 business survival (2016-18 train -> 2019-21 test)...")
    sm_ = run_survival_micro(cfg, store)
    print("[beauty] 4/5 5-variant ranking & 3-check shortlist...")
    u_df, s_df, rank_meta = run_ranking_and_shortlist(cfg, t, store)
    print("[beauty] 5/5 exporting lab.json, data.json & index.html...")
    export_lab(cfg, c, t, store)
    page = export_page(cfg)
    print(
        f"[beauty] done: n_units={len(u_df)}, n_short={len(s_df)}, "
        f"recommended={int((s_df.tier == 'Recommended').sum())}, "
        f"r2_2019_23={bt['outcomes']['growth']['r2: + all town covariates directly']}"
    )
    return {
        "study": "beauty",
        "n_units": int(len(u_df)),
        "n_shortlist": int(len(s_df)),
        "n_recommended": int((s_df.tier == "Recommended").sum()),
        "r2_2019_23": bt["outcomes"]["growth"]["r2: + all town covariates directly"],
    }
