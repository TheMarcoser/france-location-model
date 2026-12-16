"""Driving Schools (NAF 85.53Z) pipeline built on the shared `locmodel` engine.

Rebuilds:
- `data/derived/driving/survival.json`
- `data/derived/driving/backtest.json` (strictly <= origin vintage-matched)
- `data/derived/driving/rank_units.json`, `rank_small.json`, `rank_meta.json`
- `data/derived/driving/shortlist.json`, `shortlist_meta.json`
- `site_driving/lab.json`
- `site_driving/data.json` & `site_driving/index.html`
"""

from __future__ import annotations

import json
import os
import warnings

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy.spatial import cKDTree
from scipy.stats import spearmanr
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.preprocessing import StandardScaler

from locmodel import REPO_ROOT
from locmodel.features import FeatureStore, load_commune_base
from locmodel.geo import (
    assert_no_plm_double_count,
    compute_neighbor_log_density,
    is_plm_arrondissement,
    plm_arrondissement_name,
    spatial_neighbor_indices,
)
from locmodel.models import annualise_growth_pct, fit_predict_hgb, fit_predict_ols, fit_predict_ridge, make_estimator
from locmodel.rank import assign_shortlist_tiers, rank_from_variants
from locmodel.validate import lodo_predict, quintile_growth_pct, r2_score

warnings.filterwarnings("ignore")

LAB_LABELS = {
    "lpop": "Residents",
    "sh014": "Children under 15",
    "sh1524": "Aged 15–24",
    "sh65": "Aged 65+",
    "sh_imm": "Immigrant residents",
    "sh_nocar": "Households without a car",
    "sh_sec": "Second homes",
    "ljpr": "Jobs per resident",
    "ltour": "Tourist lodgings",
    "ld_pole50k": "Distance to a city of 50k+",
    "is_top10": "Biggest town within 10 km",
    "cadres_10": "Managers within 10 km",
    "sh1519": "Aged 15–19",
    "unemp": "Unemployment rate",
    "students15": "Students (of residents 15+)",
    "lycees": "Sixth-form colleges per 1,000",
    "higher": "Higher-education sites per 1,000",
    "stations": "Railway stations per 1,000",
    "transit": "Commute by public transport",
    "lmed": "Median income",
    "apprent": "Apprentice training centres per 1,000",
    "ftravail": "Job centre (France Travail) in town",
    "ld": "Driving schools per 1,000 at start",
    "mom": "Momentum (previous 3 years)",
    "nb": "Driving schools per 1,000 in towns within 15 km",
    "ret": "Shops per 1,000",
    "food": "Cafés and restaurants per 1,000",
    "nb_pop": "Population within 15 km",
}


def load_table(cfg: dict, minpop: int | None = None) -> pd.DataFrame:
    """Assemble the driving-school commune table (with 15 km spatial lags & PLM arrondissements)."""
    if minpop is None:
        minpop = int(cfg["min_population"])
    dd = os.path.join(REPO_ROOT, cfg["paths"]["derived_dir"])
    base_cols = list(cfg["features"]["base"])
    new_cols = list(cfg["features"]["sector"])

    _, t = load_commune_base(0)
    assert_no_plm_double_count(t["com"].astype(str), context="driving.load_table")

    p_df = pd.read_parquet(os.path.join(dd, "panel.parquet"))
    bpe = pd.read_csv(os.path.join(REPO_ROOT, "data/raw/driving/bpe2025_driving_commune.csv"), dtype={"com": str}).set_index("com")
    f_df = pd.read_csv(os.path.join(REPO_ROOT, "data/raw/driving/census2023_driving_feats.csv"), dtype={"com": str}).set_index("com")
    s_df = pd.read_parquet(os.path.join(dd, "register_schools.parquet"))
    s_df = s_df[(s_df.online == 0) & s_df.com.notna()].copy()
    med = s_df.groupby("dep").b_n1.median()
    s_df["cand"] = s_df.b_n1.fillna(s_df.dep.map(med)).where(s_df.b_flag == 1, 0)
    g = s_df.groupby("com")
    reg = pd.DataFrame({
        "reg": g.size(),
        "cand": g.cand.sum(),
        "cand_rep": g.b_n1.sum(),
        "n_rep": g.b_n1.count(),
        "reg_label": g.label.sum(),
        "cand_med": g.b_n1.median(),
        "pass1": (s_df.b_rate1 * s_df.b_n1).groupby(s_df.com).sum() / s_df[s_df.b_rate1.notna()].groupby("com").b_n1.sum(),
    })

    t = t.drop(columns=[k for k in t.columns if k.startswith(("b_", "h_", "bo_", "bs3_", "bc_"))])
    t = (
        t.join(p_df, on="com")
        .join(bpe.add_prefix("bpe_"), on="com")
        .join(f_df[["unemp", "students15", "sh1519"]], on="com")
        .join(reg, on="com")
    ).copy()

    xy = t[["x", "y"]].astype(float).fillna(0.0).values
    nb = spatial_neighbor_indices(xy, 15.0)
    popv = t["pop"].fillna(0.0).values
    for k in (
        "a_2026", "c_2026", "s_2026", "a_2019", "a_2016", "a_2022", "a_2025",
        "c_2016", "c_2019", "c_2022", "c_2025", "bpe_driving_school", "reg", "cand",
    ):
        nb_ld, nb_lpop = compute_neighbor_log_density(t[k].fillna(0.0).values, popv, nb)
        t["nb_" + k] = nb_ld
    t["nb_pop"] = nb_lpop

    t = t[t["pop"] >= minpop].copy()
    plm = is_plm_arrondissement(t["com"])
    t["name"] = [plm_arrondissement_name(c, str(nm)) for c, nm in zip(t["com"], t["nom_standard"])]
    cities = set(pd.read_json(os.path.join(REPO_ROOT, "data/derived/analysis/rank_final4.json"), dtype={"c": str}).c)
    t["unit"] = (plm | t["com"].isin(cities)).astype(int)
    t["city99"] = t["parent"].astype(str).where(t["parent"].astype(str).isin(cities), "")

    for k in list(p_df.columns) + ["reg", "cand", "cand_rep", "n_rep", "reg_label"] + [f"bpe_{c}" for c in bpe.columns]:
        t[k] = t[k].fillna(0)
    t["bpe"] = t["bpe_driving_school"]

    log1p_rate = lambda s: np.log1p(1000.0 * s / t["pop"])
    t["lycees"] = log1p_rate(t.bpe_lycee_gen + t.bpe_lycee_pro + t.bpe_lycee_agri + t.bpe_sep)
    t["higher"] = log1p_rate(
        t.bpe_ufr + t.bpe_iut + t.bpe_engineering + t.bpe_private_higher
        + t.bpe_other_higher + t.bpe_sts_cpge + t.bpe_postbac_other
    )
    t["stations"] = log1p_rate(t.bpe_station_nat + t.bpe_station_reg + t.bpe_station_loc)
    t["apprent"] = log1p_rate(t.bpe_apprentice_cfa)
    t["ftravail"] = (t.bpe_france_travail > 0).astype(float)
    t["colleges"] = log1p_rate(t.bpe_college)
    for y in ("2016", "2019", "2022", "2025", "2026"):
        t[f"ret{y}"] = log1p_rate(t[f"ret_{y}"])
        t[f"food{y}"] = log1p_rate(t[f"food_{y}"])
    for k in base_cols + new_cols + [
        "pov", "cadres", "ouvriers", "sh_appt", "movers", "lrent",
        "colleges", "sh2539", "women", "physio", "hyper", "parttime", "sh80",
    ]:
        t[k] = t[k].astype(float).fillna(t[k].astype(float).median())
    return t


def run_survival(cfg: dict, store: FeatureStore) -> dict:
    """Strictly vintage-matched business-level 3-year economic survival (2013-18 train -> 2019-22 test)."""
    dd = os.path.join(REPO_ROOT, cfg["paths"]["derived_dir"])
    scfg = cfg["backtests"]["survival"]
    town_cols = list(cfg["features"]["survival_town"])
    tr_v = int(scfg["train_vintage"])
    te_v = int(scfg["test_vintage"])
    # Enforce strict vintage guard on every survival covariate!
    store.assert_vintage_columns([f"v{tr_v}_{c}" for c in town_cols] + [f"v{tr_v}_pop"], tr_v)
    store.assert_vintage_columns([f"v{te_v}_{c}" for c in town_cols] + [f"v{te_v}_pop"], te_v)

    u = pd.read_parquet(os.path.join(dd, "sirene_units.parquet"))
    u["x"] = pd.to_numeric(u.coordonneeLambertAbscisseEtablissement, errors="coerce")
    u["yy"] = pd.to_numeric(u.coordonneeLambertOrdonneeEtablissement, errors="coerce")
    g = u[u.x.notna()].reset_index(drop=True)
    tree = cKDTree(g[["x", "yy"]].values)

    y0, y1 = scfg["open_years"]
    k_all = u[(u.y >= y0) & (u.y <= y1) & ~(u.cl.notna() & (u.cl <= u.cr))].copy()
    form_econ = k_all.groupby("sole").s3_econ.agg(["mean", "size"]).reset_index().values.tolist()
    form_strict = k_all.groupby("sole").s3.agg(["mean", "size"]).reset_index().values.tolist()

    k = k_all[k_all.x.notna()].copy()
    by_com = {c: grp[["cr", "cl"]] for c, grp in u.groupby("com")}

    def town_stock_pit(r):
        h = by_com.get(r.com)
        if h is None:
            return 0
        return int(((h.cr < r.cr) & (h.cl.isna() | (h.cl >= r.cr))).sum())

    def comp_pit(r, rad: float):
        idx = tree.query_ball_point([r.x, r.yy], rad)
        h = g.iloc[idx]
        return int(((h.cr < r.cr) & (h.cl.isna() | (h.cl >= r.cr))).sum())

    k["a_pit"] = [town_stock_pit(r) for r in k.itertuples()]
    k["comp1k"] = [comp_pit(r, 1000.0) for r in k.itertuples()]

    hist = store.hist_features
    tr_end = int(scfg["train_end"])
    is_tr = (k.y <= tr_end).values
    for col in town_cols:
        k[col] = np.where(is_tr, k["com"].map(hist[f"v{tr_v}_{col}"]), k["com"].map(hist[f"v{te_v}_{col}"]))
    pop_pit = np.where(is_tr, k["com"].map(hist[f"v{tr_v}_pop"]), k["com"].map(hist[f"v{te_v}_pop"]))
    k = k[pd.notna(pop_pit) & (pop_pit > 0)].copy()
    pop_pit2 = np.where((k.y <= tr_end).values, k["com"].map(hist[f"v{tr_v}_pop"]), k["com"].map(hist[f"v{te_v}_pop"]))
    k["ld_town"] = np.log((k.a_pit + 0.5) / pop_pit2 * 1000.0)

    tr = k.y <= tr_end
    te = k.y >= int(scfg["test_start"])
    sets = {
        "Type only (sole trader vs company)": ["sole"],
        "+ town": ["sole"] + town_cols + ["ld_town"],
        "+ town + competitors within 1 km": ["sole"] + town_cols + ["ld_town", "comp1k"],
    }

    def eval_target(ycol: str) -> list[dict]:
        rows = []
        for nm, cols in sets.items():
            Xtr, Xte = k.loc[tr, cols].copy(), k.loc[te, cols].copy()
            med = Xtr.median()
            Xtr, Xte = Xtr.fillna(med), Xte.fillna(med)
            sc = StandardScaler().fit(Xtr)
            lg = LogisticRegression(max_iter=2000).fit(sc.transform(Xtr), k[ycol][tr])
            a1 = roc_auc_score(k[ycol][te], lg.predict_proba(sc.transform(Xte))[:, 1])
            gb = HistGradientBoostingClassifier(max_iter=200, learning_rate=0.05, max_leaf_nodes=15, random_state=0).fit(Xtr, k[ycol][tr])
            a2 = roc_auc_score(k[ycol][te], gb.predict_proba(Xte)[:, 1])
            rows.append({"set": nm, "auc_logit": round(float(a1), 3), "auc_gb": round(float(a2), 3)})
        return rows

    k["cb"] = pd.cut(k.comp1k, [-1, 0, 2, 5, 10, 1e9], labels=["0", "1–2", "3–5", "6–10", "11+"])
    dose = k.groupby("cb", observed=False).s3_econ.agg(["mean", "size"]).reset_index().values.tolist()
    dose_strict = k.groupby("cb", observed=False).s3.agg(["mean", "size"]).reset_index().values.tolist()
    form_geo_econ = k.groupby("sole").s3_econ.agg(["mean", "size"]).reset_index().values.tolist()

    out = {
        "auc": eval_target("s3_econ"),
        "auc_strict": eval_target("s3"),
        "dose": [[str(a), round(float(b), 3), int(c)] for a, b, c in dose],
        "dose_strict": [[str(a), round(float(b), 3), int(c)] for a, b, c in dose_strict],
        "form": [[int(a), round(float(b), 3), int(c)] for a, b, c in form_econ],
        "form_strict": [[int(a), round(float(b), 3), int(c)] for a, b, c in form_strict],
        "form_geocoded_econ": [[int(a), round(float(b), 3), int(c)] for a, b, c in form_geo_econ],
        "by_year": {int(a): b for a, b in k_all.groupby("y").s3_econ.mean().round(3).to_dict().items()},
        "by_year_strict": {int(a): b for a, b in k_all.groupby("y").s3.mean().round(3).to_dict().items()},
        "n": int(len(k)),
        "n_all": int(len(k_all)),
        "definition": "economic (moves and same-address handovers excluded)",
    }
    json.dump(out, open(os.path.join(dd, "survival.json"), "w"), indent=1)
    return out


def run_backtest(cfg: dict, t_all: pd.DataFrame, t: pd.DataFrame, store: FeatureStore) -> list[dict]:
    """Strictly vintage-matched 4-period LODO growth backtest (targets a_ and c_)."""
    dd = os.path.join(REPO_ROOT, cfg["paths"]["derived_dir"])
    feats_all = list(cfg["features"]["base"]) + list(cfg["features"]["sector"])
    groups = t.dep_code.values
    u_mask = t.unit.values == 1
    v_cache = {
        (tg, p["origin"]): store.driving_vintage_frame(t_all, t, int(p["origin"]), tg, feats_all)
        for tg in ("a", "c")
        for p in cfg["backtests"]["periods"]
    }

    def make_X(tg: str, o: str, prev: str | None, mode: str) -> pd.DataFrame:
        vf = v_cache[(tg, o)]
        X = pd.DataFrame({"ld": vf["ld"]})
        if mode == "naive":
            return X
        if prev:
            X["mom"] = np.log((t[f"{tg}_{o}"] + 0.5) / (t[f"{tg}_{prev}"] + 0.5))
        if mode == "momentum":
            return X
        X["nb"] = vf["nb"]
        X["ret"] = vf["ret"]
        X["food"] = vf["food"]
        for k in feats_all:
            X[k] = vf[k]
        return X

    out = []
    for tg in ("a", "c"):
        for per in cfg["backtests"]["periods"]:
            o, e, prev = per["origin"], per["end"], per["prev"]
            y = np.log((t[f"{tg}_{e}"] + 0.5) / (t[f"{tg}_{o}"] + 0.5)).values
            preds = {"Naive: start density": lodo_predict(make_X(tg, o, prev, "naive"), y, groups, fit_predict_ols)}
            if prev:
                preds["Start density + momentum"] = lodo_predict(make_X(tg, o, prev, "momentum"), y, groups, fit_predict_ols)
            Xf = make_X(tg, o, prev, "full")
            preds["OLS full"] = lodo_predict(Xf, y, groups, fit_predict_ols)
            preds["Ridge full"] = lodo_predict(Xf, y, groups, fit_predict_ridge)
            preds["Gradient boosting"] = lodo_predict(Xf, y, groups, fit_predict_hgb)
            preds["Blend ridge+GB"] = 0.5 * (preds["Ridge full"] + preds["Gradient boosting"])
            for m_name, pr in preds.items():
                out.append({
                    "target": tg,
                    "period": f"{o}-{e}",
                    "max_covariate_year": int(o),
                    "model": m_name,
                    "r2": round(r2_score(y, pr), 3),
                    "rho141": round(float(spearmanr(pr[u_mask], y[u_mask]).correlation), 3),
                    "q_towns": quintile_growth_pct(pr, y),
                    "q_141": quintile_growth_pct(pr[u_mask], y[u_mask]),
                })
    pd.DataFrame(out).to_json(os.path.join(dd, "backtest.json"), orient="records", indent=1)
    return out


def run_rank_and_shortlist(cfg: dict, t: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Build 5-variant live 2026 forecast ranking (132 markets) and 3-check shortlist (top 30)."""
    dd = os.path.join(REPO_ROOT, cfg["paths"]["derived_dir"])
    base_cols = list(cfg["features"]["base"])
    new_cols = list(cfg["features"]["sector"])
    pop = t["pop"].values
    groups = t.dep_code.values

    def build_X(o: str, prev: str) -> pd.DataFrame:
        d = pd.DataFrame({
            "ld": np.log((t[f"a_{o}"] + 0.5) / pop * 1000.0),
            "mom": np.log((t[f"a_{o}"] + 0.5) / (t[f"a_{prev}"] + 0.5)),
            "nb": t[f"nb_a_{o}"],
            "ret": t[f"ret{o}" if o != "2023" else "ret2022"],
            "food": t[f"food{o}" if o != "2023" else "food2022"],
        })
        for k in base_cols + new_cols:
            d[k] = t[k]
        return d

    now_X = build_X("2026", "2023").values
    min_est = int(cfg["ranking"]["min_establishments"])
    u_mask = (t.unit.values == 1) & (t.a_2026.values >= min_est)
    f_map = {}
    for var in cfg["ranking"]["variants"]:
        o, e, prev = var["origin"], var["end"], var["prev"]
        y = np.log((t[f"a_{e}"] + 0.5) / (t[f"a_{o}"] + 0.5)).values
        yrs = (pd.Timestamp(f"{e}-05-01" if e == "2026" else f"{e}-01-01") - pd.Timestamp(f"{o}-01-01")).days / 365.25
        Xo = build_X(o, prev).values
        ests = [make_estimator(en) for en in var["estimators"]]
        pr = np.mean([fn(Xo, y, now_X) for fn in ests], axis=0)
        f_map[var["name"]] = annualise_growth_pct(pr, yrs, target_years=4.0)

    f_df = pd.DataFrame(f_map)
    u = t[u_mask].copy().reset_index(drop=True)
    fu = f_df[u_mask].reset_index(drop=True)
    for col in fu.columns:
        u["v_" + col] = fu[col].values
    u["forecast_pct"] = fu.mean(axis=1).values
    vcols = ["v_" + c for c in fu.columns]
    u = rank_from_variants(u, vcols, ascending=False)

    # Register density expectation (96-fold LODO blend OLS+HGB)
    rcols = base_cols + ["ret2026", "food2026"] + new_cols + ["nb_reg", "nb_pop"]
    y_reg = np.log((t.reg + 0.5) / pop * 1000.0).values
    p_reg = lodo_predict(t[rcols].values, y_reg, groups, make_estimator("blend_ols_hgb"))
    reg_exp_map = pd.Series(np.exp(p_reg) * pop / 1000.0, index=t["com"].values)
    u["reg_exp"] = u["com"].map(reg_exp_map)

    u["cps"] = u["cand_med"]
    u["cps_mean"] = u["cand"] / u["reg"].where(u["reg"] > 0)
    u["per10k_all"] = u["a_2026"] / u["pop"] * 1e4
    u["per10k_reg"] = u["reg"] / u["pop"] * 1e4
    u["g2326"] = (u["a_2026"] / u["a_2023"].clip(lower=1) - 1.0) * 100.0
    u["g1926_c"] = (u["c_2026"] / u["c_2019"].clip(lower=1) - 1.0) * 100.0
    u["wmed"] = np.exp(u["lmed"])
    u["dep"] = u["dep_code"]

    keep = [
        "rank", "name", "com", "dep", "pop", "forecast_pct", "best", "worst",
        "a_2026", "c_2026", "s_2026", "reg", "reg_exp", "cand", "cps", "cps_mean",
        "pass1", "per10k_all", "per10k_reg", "g2326", "g1926_c", "wmed", "sh1519", "sh014", "unemp",
    ] + vcols
    small = t[(t.unit == 1) & (t.a_2026 < min_est)][["name", "com", "pop", "a_2026", "reg"]]
    small.to_json(os.path.join(dd, "rank_small.json"), orient="records", force_ascii=False)
    u_out = u[keep].round(3)
    u_out.to_json(os.path.join(dd, "rank_units.json"), orient="records", force_ascii=False, indent=0)
    json.dump(
        {"variants": list(f_df.columns), "corr_between_variants": fu.corr(method="spearman").round(2).values.tolist()},
        open(os.path.join(dd, "rank_meta.json"), "w"),
    )

    # Shortlist (top 30, 3 checks)
    mc, mp = float(u_out.cps.median()), float(u_out.pass1.median())
    sl = u_out[u_out["rank"] <= int(cfg["ranking"]["shortlist_top_k"])].copy()
    sl["c_stable"] = sl["worst"] <= int(cfg["ranking"]["stable_worst_rank_max"])
    sl["c_demand"] = sl["cps"] >= mc
    sl["c_weak"] = sl["pass1"] < mp

    def _watch(r):
        w = []
        if r.wmed < 19000:
            w.append("low incomes: price-sensitive, many learners rely on public funding")
        if r.g2326 < 0:
            w.append(f"establishments fell {abs(r.g2326):.0f}% in 2023–26")
        if r.reg > r.reg_exp * 1.25:
            w.append("more approved schools than the model expects")
        return "; ".join(w)

    sl["watch"] = sl.apply(_watch, axis=1)
    sl = assign_shortlist_tiers(sl, ["c_stable", "c_demand", "c_weak"], rank_col="rank")
    json.dump({"median_cps": round(mc, 1), "median_pass": round(mp, 3)}, open(os.path.join(dd, "shortlist_meta.json"), "w"))
    sl.to_json(os.path.join(dd, "shortlist.json"), orient="records", force_ascii=False)
    return u_out, sl


def export_lab(cfg: dict, t_all: pd.DataFrame, t: pd.DataFrame, store: FeatureStore) -> None:
    """Export `site_driving/lab.json` with strictly vintage-matched 2016/2019/2022 covariates."""
    base_cols = list(cfg["features"]["base"])
    new_cols = list(cfg["features"]["sector"])
    extra = list(cfg["features"]["extra_lab"])
    v_cols = base_cols + new_cols + extra + ["nb_pop"]
    df = t.copy()
    vh = []
    for yr in ("2016", "2019", "2022"):
        vfa = store.driving_vintage_frame(t_all, df, int(yr), "a", base_cols + new_cols)
        vfc = store.driving_vintage_frame(t_all, df, int(yr), "c", base_cols + new_cols)
        df[f"v{yr}_pop"] = vfa["pop_v"]
        df[f"v{yr}_ret"] = vfa["ret"]
        df[f"v{yr}_food"] = vfa["food"]
        df[f"v{yr}_nb_a"] = vfa["nb"]
        df[f"v{yr}_nb_c"] = vfc["nb"]
        df[f"v{yr}_nb_pop"] = vfa["nb_pop"]
        vh.extend([f"v{yr}_pop", f"v{yr}_ret", f"v{yr}_food", f"v{yr}_nb_a", f"v{yr}_nb_c", f"v{yr}_nb_pop"])
        for k in base_cols + new_cols:
            df[f"v{yr}_{k}"] = vfa[k]
            vh.append(f"v{yr}_{k}")

    y_cols = [f"{k}{y}" for k in ("ret", "food") for y in ("2016", "2019", "2022", "2025", "2026")]
    nb_cols = [
        "nb_a_2016", "nb_a_2019", "nb_a_2022", "nb_a_2025", "nb_a_2026",
        "nb_c_2016", "nb_c_2019", "nb_c_2022", "nb_c_2025", "nb_c_2026",
        "nb_bpe_driving_school", "nb_reg", "nb_cand",
    ]
    n_cols = [f"{k}_{y}" for k in ("a", "c") for y in ("2016", "2019", "2022", "2023", "2025", "2026")] + ["s_2026", "bpe", "reg", "cand"]
    cols = ["name", "com", "dep_code", "city99", "unit", "pop"] + v_cols + vh + y_cols + nb_cols + n_cols
    int_cols = set(n_cols) | {
        "pop", "v2016_pop", "v2019_pop", "v2022_pop", "unit", "is_top10", "ftravail",
        "v2016_is_top10", "v2019_is_top10", "v2022_is_top10", "v2016_ftravail", "v2019_ftravail", "v2022_ftravail",
    }
    rows = []
    for _, r in df[cols].sort_values("pop", ascending=False).iterrows():
        row = []
        for k in cols:
            v = r[k]
            if k in ("name", "com", "dep_code", "city99"):
                row.append(str(v))
            elif k in int_cols:
                row.append(int(round(float(v))))
            else:
                row.append(round(float(v), 4))
        rows.append(row)
    lab_path = os.path.join(REPO_ROOT, cfg["paths"]["lab_json"])
    json.dump({"cols": cols, "rows": rows}, open(lab_path, "w"), separators=(",", ":"))


def export_page(cfg: dict, t_all: pd.DataFrame, t: pd.DataFrame, store: FeatureStore) -> None:
    """Export `site_driving/data.json` and `site_driving/index.html`."""
    dd = os.path.join(REPO_ROOT, cfg["paths"]["derived_dir"])
    base_cols = list(cfg["features"]["base"])
    new_cols = list(cfg["features"]["sector"])
    pop = t["pop"].values
    groups = t.dep_code.values
    u1 = t.unit.values == 1

    out: dict = {}
    s_reg = pd.read_parquet(os.path.join(dd, "register_schools.parquet"))
    p_df = pd.read_parquet(os.path.join(dd, "panel.parquet"))
    sv = json.load(open(os.path.join(dd, "survival.json"), encoding="utf-8"))
    out["facts"] = {
        "reg": int(len(s_reg)),
        "reg_online": int(s_reg.online.sum()),
        "cand": int(s_reg.b_n1.sum()),
        "pass": round(float((s_reg.b_rate1 * s_reg.b_n1).sum() / s_reg.b_n1[s_reg.b_rate1.notna()].sum() * 100.0), 1),
        "label": int(s_reg.label.sum()),
        "a26": int(p_df.a_2026.sum()),
        "c26": int(p_df.c_2026.sum()),
        "s26": int(p_df.s_2026.sum()),
        "s19": int(p_df.s_2019.sum()),
        "c19": int(p_df.c_2019.sum()),
        "surv_c": sv["form"][0][1],
        "surv_s": sv["form"][1][1],
        "cand_med": float(s_reg.b_n1.median()),
    }
    out["flows"] = json.load(open(os.path.join(dd, "flows.json"), encoding="utf-8"))
    out["tour"] = pd.read_csv(os.path.join(dd, "model_tournament.csv")).to_dict("records")
    out["bt"] = pd.read_json(os.path.join(dd, "backtest.json")).to_dict("records")

    v_drv = {o: store.driving_vintage_frame(t_all, t, int(o), "a", base_cols + new_cols) for o in ("2016", "2019", "2022")}

    def X_vint(o: str, prev: str | None) -> pd.DataFrame:
        vf = v_drv[o]
        d = pd.DataFrame({"ld": vf["ld"], "nb": vf["nb"], "ret": vf["ret"], "food": vf["food"]})
        if prev:
            d["mom"] = np.log((t[f"a_{o}"] + 0.5) / (t[f"a_{prev}"] + 0.5))
        for k in base_cols + new_cols:
            d[k] = vf[k]
        return d

    val = []
    for o, e, prev, lab in (
        ("2019", "2023", "2016", "2019 → 2023"),
        ("2019", "2026", "2016", "2019 → May 2026"),
        ("2022", "2026", "2019", "2022 → May 2026"),
        ("2016", "2019", None, "2016 → 2019"),
    ):
        y = np.log((t[f"a_{e}"] + 0.5) / (t[f"a_{o}"] + 0.5)).values
        pr = lodo_predict(X_vint(o, prev), y, groups, fit_predict_ridge)
        m = u1 & (t[f"a_{o}"].values >= 10)
        val.append({
            "k": lab,
            "n": int(m.sum()),
            "rho": round(float(spearmanr(pr[m], y[m]).correlation), 2),
            "q": quintile_growth_pct(pr[m], y[m]),
            "max_covariate_year": int(o),
        })
    out["val"] = val
    out["surv"] = sv

    rb_all = json.load(open(os.path.join(REPO_ROOT, cfg["paths"]["bootstrap_json"]), encoding="utf-8"))
    rb_rk, rb_sh = rb_all["driving_rank"], rb_all["driving_shortlist"]
    uj = pd.read_json(os.path.join(dd, "rank_units.json"), dtype={"com": str})
    uj["b10"] = uj["com"].map(lambda c: rb_rk["by_id"][c]["boot_p10"])
    uj["b90"] = uj["com"].map(lambda c: rb_rk["by_id"][c]["boot_p90"])
    out["units"] = uj.to_dict("records")
    out["n_units"] = int(len(uj))
    out["small"] = pd.read_json(os.path.join(dd, "rank_small.json"), dtype={"com": str}).to_dict("records")

    sj = pd.read_json(os.path.join(dd, "shortlist.json"), dtype={"com": str})
    sj["b10"] = sj["com"].map(lambda c: rb_sh["by_id"][c]["shortlist_boot_p10"])
    sj["b90"] = sj["com"].map(lambda c: rb_sh["by_id"][c]["shortlist_boot_p90"])
    sj["fb10"] = sj["com"].map(lambda c: rb_sh["by_id"][c]["forecast_boot_p10"])
    sj["fb90"] = sj["com"].map(lambda c: rb_sh["by_id"][c]["forecast_boot_p90"])
    sj["rec_pct"] = sj["com"].map(lambda c: rb_sh["by_id"][c]["recommended_3checks_pct"])
    out["short"] = sj.to_dict("records")
    out["short_meta"] = json.load(open(os.path.join(dd, "shortlist_meta.json"), encoding="utf-8"))
    out["boot"] = {
        "n_boot": 200,
        "rank_top10_in_top20": rb_rk["n_top10_stay_top20_in_80pct"],
        "short_top10_in_top20": rb_sh["n_top10_stay_top20_in_80pct"],
    }

    arr = {}
    for city, pat in (("Paris", "^751"), ("Lyon", "^6938"), ("Marseille", "^132")):
        sub = uj[uj.com.str.match(pat)].sort_values("rank")
        arr[city] = sub[["name", "rank", "forecast_pct", "per10k_all", "reg", "cps", "pass1"]].to_dict("records")
    out["arr"] = arr

    newk = set(new_cols) | {"nb", "nb_pop", "mom", "ld"}
    xg = X_vint("2019", "2016")
    yg = np.log((t.a_2026 + 0.5) / (t.a_2019 + 0.5)).values
    sc = StandardScaler().fit(xg)
    mg = sm.OLS(yg, sm.add_constant(sc.transform(xg))).fit(cov_type="HC1")
    iqr = xg.quantile(0.75) - xg.quantile(0.25)
    iqr = iqr.where(iqr > 0, xg.quantile(0.9) - xg.quantile(0.1))
    iqr[iqr == 0] = 1
    yrs = (pd.Timestamp("2026-05-01") - pd.Timestamp("2019-01-01")).days / 365.25
    eff = [
        {
            "v": LAB_LABELS.get(k, k),
            "e": round(float((np.exp(mg.params[i + 1] / sc.scale_[i] * iqr[k] * 4 / yrs) - 1) * 100), 1),
            "t": round(float(mg.tvalues[i + 1]), 1),
            "new": k in newk,
        }
        for i, k in enumerate(xg.columns)
    ]
    out["eff_g"] = sorted([e for e in eff if abs(e["t"]) >= 2], key=lambda e: -abs(e["e"]))

    dcols = base_cols + ["ret2026", "food2026"] + new_cols + ["nb_reg", "nb_pop"]
    xd = t[dcols]
    yd = np.log((t.reg + 0.5) / pop * 1000.0)
    md = sm.OLS(yd, sm.add_constant(xd)).fit(cov_type="HC1")
    qd = xd.quantile(0.75) - xd.quantile(0.25)
    qd = qd.where(qd > 0, xd.quantile(0.9) - xd.quantile(0.1))
    qd[qd == 0] = 1
    nm = lambda k: LAB_LABELS.get(k.replace("2026", "").replace("nb_reg", "nb"), k)
    out["eff_d"] = sorted(
        [
            {"v": nm(k), "e": round(float((np.exp(md.params[k] * qd[k]) - 1) * 100), 1), "t": round(float(md.tvalues[k]), 1), "new": k in new_cols or k.startswith("nb")}
            for k in dcols
            if abs(md.tvalues[k]) >= 2
        ],
        key=lambda e: -abs(e["e"]),
    )

    def blend_size(tg: str, nbk: str):
        c = base_cols + ["ret2026", "food2026"] + new_cols + [nbk, "nb_pop"]
        y = np.log((t[tg] + 0.5) / pop * 1000.0).values
        xv = t[c].values
        p = np.zeros(len(t))
        for g in np.unique(groups):
            te = groups == g
            gb = HistGradientBoostingRegressor(max_iter=300, learning_rate=0.05, max_leaf_nodes=15, min_samples_leaf=20, l2_regularization=1.0, random_state=0)
            p[te] = 0.5 * (LinearRegression().fit(xv[~te], y[~te]).predict(xv[te]) + gb.fit(xv[~te], y[~te]).predict(xv[te]))
        return y, p

    size = []
    for tg, nbk, lab in (("a_2026", "nb_a_2026", "All establishments (SIRENE)"), ("reg", "nb_reg", "Approved schools (register)")):
        y, p = blend_size(tg, nbk)
        row = {"k": lab}
        for lo, hi, bl in ((5000, 10000, "5–10k"), (10000, 20000, "10–20k"), (20000, 50000, "20–50k"), (50000, 1e9, "50k+")):
            mm = (pop >= lo) & (pop < hi)
            row[bl] = round(r2_score(y[mm], p[mm]), 3)
            row["n" + bl] = int(mm.sum())
        size.append(row)
    out["size"] = size

    data_path = os.path.join(REPO_ROOT, cfg["paths"]["data_json"])
    raw = json.dumps(
        out,
        default=lambda o: None if (isinstance(o, float) and np.isnan(o)) else (o.item() if hasattr(o, "item") else str(o)),
        separators=(",", ":"),
    ).replace("NaN", "null")
    open(data_path, "w", encoding="utf-8").write(raw)

    tpl = open(os.path.join(REPO_ROOT, cfg["paths"]["template_html"]), encoding="utf-8").read()
    lab_js = open(os.path.join(REPO_ROOT, cfg["paths"]["lab_js"]), encoding="utf-8").read()
    html = tpl.replace("__LABJS__", lab_js).replace("__DATA__", raw)
    open(os.path.join(REPO_ROOT, cfg["paths"]["index_html"]), "w", encoding="utf-8").write(html)


def build_driving(cfg: dict, *, run_full_backtest: bool = True) -> dict:
    """End-to-end Driving Schools build via `locmodel`."""
    store = FeatureStore()
    t_all = load_table(cfg, minpop=0)
    t = load_table(cfg).reset_index(drop=True)
    sv = run_survival(cfg, store)
    if run_full_backtest or not os.path.exists(os.path.join(REPO_ROOT, cfg["paths"]["derived_dir"], "backtest.json")):
        run_backtest(cfg, t_all, t, store)
    run_rank_and_shortlist(cfg, t)
    export_lab(cfg, t_all, t, store)
    export_page(cfg, t_all, t, store)
    return {"study": "driving", "n_towns": len(t), "survival_n": sv["n"]}
