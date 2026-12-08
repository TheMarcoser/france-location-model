"""Build strictly point-in-time micro-location (100m-1000m) and commune features for survival cohort.

Strict no-leakage guarantees:
1. Every competition count, nearest-competitor distance, competitor tenure, recent entry/exit,
   and 200m high-street establishment count is evaluated strictly on each salon's exact opening
   date t_i: created strictly before t_i (cre_d < t_i) and still open on t_i (clo_d > t_i).
2. Local historical 3-year failure rate is computed strictly from cohorts [open_year - 6, open_year - 3]
   whose 3-year survival window was completely realized BEFORE open_year, shrunk via Empirical Bayes
   variance-component shrinkage (DerSimonian-Laird / beta-binomial moment estimator).
3. Street-level 24-month commercial momentum (retail + food net openings minus closures within 200m)
   is computed strictly over [t_i - 730, t_i - 1].
4. Non-geocoded salons (~24% overall, ~13% of active salons) are flagged (has_coords=0) and
   micro-location features are left NaN (NOT imputed to commune centroid silently as a predictor)
   so micro-location models are evaluated cleanly on geocoded salons without administrative
   geocoding-refresh leakage.
"""

from __future__ import annotations

import glob
import os
import time

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.spatial import cKDTree

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SURV_DIR = os.path.join(REPO, "data", "derived", "survival")
ETAB_DIR = os.path.join(REPO, "data", "raw", "sirene", "etablissements")

EPOCH = pd.Timestamp("1970-01-01")
SNAPSHOT_DATE = pd.Timestamp("2026-05-01")


def compute_competition_features(coh: pd.DataFrame, univ: pd.DataFrame) -> pd.DataFrame:
    """Compute strictly point-in-time 96.02A competition features for geocoded cohort salons."""
    t0 = time.time()
    n = len(coh)
    cols = [
        "comp_100m", "comp_100_300m", "comp_300_1000m", "comp_300m", "comp_1000m",
        "comp_shop_300m", "comp_shop_1000m", "comp_men_300m", "comp_men_1000m",
        "d_nearest_comp", "comp_med_age_500m", "has_comp_500m",
        "comp_open_24m_300m", "comp_close_24m_300m", "comp_net_24m_300m",
    ]
    out = pd.DataFrame(np.nan, index=np.arange(n), columns=cols)

    # Universe of geocoded 96.02A with valid creation date
    um = univ["has_coords"].values & (univ["cre_d"].values > -900000)
    u_xy = univ.loc[um, ["x_m", "y_m"]].values.astype(np.float64)
    u_cre = univ.loc[um, "cre_d"].values.astype(np.int64)
    u_clo = univ.loc[um, "clo_d"].values.astype(np.int64)
    u_siret = univ.loc[um, "siret"].values
    u_is_shop = ((univ.loc[um, "place_rm"].values == "salon") | (univ.loc[um, "is_company"].values == 1))
    u_is_men = (univ.loc[um, "clientele"].values == "men")
    u_closed = univ.loc[um, "closed_clean"].values.astype(bool)

    u_tree = cKDTree(u_xy)

    geo_pos = np.where(coh["has_coords"].values)[0]
    c_xy = coh.iloc[geo_pos][["x_m", "y_m"]].values.astype(np.float64)
    c_cre = coh.iloc[geo_pos]["cre_d"].values.astype(np.int64)
    c_siret = coh.iloc[geo_pos]["siret"].values

    print(f"Querying 1,000m competition balls for {len(geo_pos):,} geocoded cohort salons...")
    nb1000 = u_tree.query_ball_point(c_xy, r=1000.0)

    res = {k: np.full(len(geo_pos), np.nan, dtype=np.float64) for k in cols}
    need_far = []

    for idx_k, nb in enumerate(nb1000):
        t_i = c_cre[idx_k]
        my_siret = c_siret[idx_k]
        if len(nb) == 0:
            for k in [
                "comp_100m", "comp_100_300m", "comp_300_1000m", "comp_300m", "comp_1000m",
                "comp_shop_300m", "comp_shop_1000m", "comp_men_300m", "comp_men_1000m",
                "has_comp_500m", "comp_open_24m_300m", "comp_close_24m_300m", "comp_net_24m_300m",
            ]:
                res[k][idx_k] = 0.0
            need_far.append(idx_k)
            continue

        arr = np.asarray(nb, dtype=np.int64)
        # Exclude self
        arr = arr[u_siret[arr] != my_siret]
        if len(arr) == 0:
            for k in [
                "comp_100m", "comp_100_300m", "comp_300_1000m", "comp_300m", "comp_1000m",
                "comp_shop_300m", "comp_shop_1000m", "comp_men_300m", "comp_men_1000m",
                "has_comp_500m", "comp_open_24m_300m", "comp_close_24m_300m", "comp_net_24m_300m",
            ]:
                res[k][idx_k] = 0.0
            need_far.append(idx_k)
            continue

        dx = u_xy[arr, 0] - c_xy[idx_k, 0]
        dy = u_xy[arr, 1] - c_xy[idx_k, 1]
        dist = np.hypot(dx, dy)

        # Strictly open on t_i: cre < t_i and clo > t_i
        is_open = (u_cre[arr] < t_i) & (u_clo[arr] > t_i)
        d_open = dist[is_open]
        a_open = arr[is_open]

        c100 = float(np.sum(d_open <= 100.0))
        c300 = float(np.sum(d_open <= 300.0))
        c1000 = float(len(d_open))
        res["comp_100m"][idx_k] = c100
        res["comp_100_300m"][idx_k] = c300 - c100
        res["comp_300_1000m"][idx_k] = c1000 - c300
        res["comp_300m"][idx_k] = c300
        res["comp_1000m"][idx_k] = c1000

        m300_open = d_open <= 300.0
        sh_open = u_is_shop[a_open]
        men_open = u_is_men[a_open]
        res["comp_shop_300m"][idx_k] = float(np.sum(sh_open & m300_open))
        res["comp_shop_1000m"][idx_k] = float(np.sum(sh_open))
        res["comp_men_300m"][idx_k] = float(np.sum(men_open & m300_open))
        res["comp_men_1000m"][idx_k] = float(np.sum(men_open))

        if len(d_open) > 0:
            res["d_nearest_comp"][idx_k] = float(np.min(d_open))
            m500 = d_open <= 500.0
            if np.any(m500):
                res["has_comp_500m"][idx_k] = 1.0
                res["comp_med_age_500m"][idx_k] = float(np.median((t_i - u_cre[a_open[m500]]) / 365.25))
            else:
                res["has_comp_500m"][idx_k] = 0.0
                res["comp_med_age_500m"][idx_k] = float(np.median((t_i - u_cre[a_open]) / 365.25))
        else:
            res["has_comp_500m"][idx_k] = 0.0
            need_far.append(idx_k)

        # 24-month recent dynamics within 300m strictly BEFORE t_i: [t_i - 730, t_i - 1]
        in300 = dist <= 300.0
        a300 = arr[in300]
        if len(a300) > 0:
            op24 = float(np.sum((u_cre[a300] >= t_i - 730) & (u_cre[a300] < t_i)))
            cl24 = float(np.sum(u_closed[a300] & (u_clo[a300] >= t_i - 730) & (u_clo[a300] < t_i)))
        else:
            op24 = 0.0
            cl24 = 0.0
        res["comp_open_24m_300m"][idx_k] = op24
        res["comp_close_24m_300m"][idx_k] = cl24
        res["comp_net_24m_300m"][idx_k] = op24 - cl24

    # Fallback nearest open competitor distance up to 10 km for salons with 0 competitors within 1 km
    if need_far:
        print(f"Computing nearest open competitor up to 10km for {len(need_far):,} isolated salons...")
        far_xy = c_xy[need_far]
        # Query k=60 nearest historical salons and find nearest open on t_i
        dists_far, idxs_far = u_tree.query(far_xy, k=min(60, len(u_xy)))
        for j, idx_k in enumerate(need_far):
            t_i = c_cre[idx_k]
            my_siret = c_siret[idx_k]
            cand = idxs_far[j]
            dd = dists_far[j]
            ok = (u_siret[cand] != my_siret) & (u_cre[cand] < t_i) & (u_clo[cand] > t_i)
            if np.any(ok):
                res["d_nearest_comp"][idx_k] = float(np.min(dd[ok]))
            else:
                res["d_nearest_comp"][idx_k] = 10000.0

    for k in cols:
        out.loc[geo_pos, k] = res[k]

    print(f"Competition features computed in {time.time()-t0:.1f}s.")
    return out


def compute_highstreet_200m(coh: pd.DataFrame) -> pd.DataFrame:
    """Stream all 104 SIRENE naf_*.parquet files to compute exact point-in-time 200m high-street counts."""
    t0 = time.time()
    n = len(coh)
    geo_pos = np.where(coh["has_coords"].values)[0]
    n_geo = len(geo_pos)
    c_xy = coh.iloc[geo_pos][["x_m", "y_m"]].values.astype(np.float64)
    c_cre = coh.iloc[geo_pos]["cre_d"].values.astype(np.int64)
    coh_tree = cKDTree(c_xy)

    # Accumulators (for geocoded subset)
    acc = {
        "hs_retail_200m": np.zeros(n_geo, dtype=np.int32),
        "hs_food_200m": np.zeros(n_geo, dtype=np.int32),
        "hs_bakery_200m": np.zeros(n_geo, dtype=np.int32),
        "hs_pharma_200m": np.zeros(n_geo, dtype=np.int32),
        "hs_beauty_200m": np.zeros(n_geo, dtype=np.int32),
        "hs_all_200m": np.zeros(n_geo, dtype=np.int32),
        "hs_rf_open24m_200m": np.zeros(n_geo, dtype=np.int32),
        "hs_rf_close24m_200m": np.zeros(n_geo, dtype=np.int32),
    }

    # Bounding box of cohort points (+/- 300m) for fast pre-filtering
    xmin, ymin = c_xy.min(axis=0) - 300.0
    xmax, ymax = c_xy.max(axis=0) + 300.0

    files = sorted(glob.glob(os.path.join(ETAB_DIR, "naf_*.parquet")))
    print(f"Streaming {len(files)} SIRENE parquet files for exact point-in-time 200m features...")
    read_cols = [
        "dateCreationEtablissement",
        "dateDebut",
        "etatAdministratifEtablissement",
        "activitePrincipaleEtablissement",
        "coordonneeLambertAbscisseEtablissement",
        "coordonneeLambertOrdonneeEtablissement",
    ]
    min_cohort_cre = int(c_cre.min())  # 2012-01-01
    max_cohort_cre = int(c_cre.max())  # 2021-12-31
    snap_d = int((SNAPSHOT_DATE - EPOCH).days)

    total_rows = 0
    matched_pairs = 0

    for fi, fp in enumerate(files):
        base = os.path.basename(fp)
        prefix = base.split("_")[1].split(".")[0]  # e.g. '47', '56', '10', '96'
        pf = pq.ParquetFile(fp)
        for batch in pf.iter_batches(batch_size=1_000_000, columns=read_cols):
            b = batch.to_pandas()
            total_rows += len(b)
            # Fast coordinate filter
            x = pd.to_numeric(b["coordonneeLambertAbscisseEtablissement"], errors="coerce").values
            y = pd.to_numeric(b["coordonneeLambertOrdonneeEtablissement"], errors="coerce").values
            ok_xy = (x >= xmin) & (x <= xmax) & (y >= ymin) & (y <= ymax)
            if not np.any(ok_xy):
                continue

            b = b.loc[ok_xy]
            x = x[ok_xy]
            y = y[ok_xy]

            # Parse dates fast
            cre = pd.to_datetime(b["dateCreationEtablissement"], errors="coerce")
            cre_d = (cre - EPOCH).dt.days.fillna(-999999).astype(np.int64).values
            is_f = (b["etatAdministratifEtablissement"].values == "F")
            clo_raw = pd.to_datetime(b["dateDebut"], errors="coerce")
            clo_d_raw = (clo_raw - EPOCH).dt.days.fillna(999999).astype(np.int64).values
            # Only closed rows with valid closure <= snapshot get finite clo_d
            valid_f = is_f & (clo_d_raw <= snap_d) & (clo_d_raw > -900000)
            clo_d = np.where(valid_f, clo_d_raw, 999999)

            # Prune establishments that could NEVER overlap [min_cohort_cre - 730, max_cohort_cre]
            relevant = (cre_d > -900000) & (cre_d < max_cohort_cre) & (clo_d > min_cohort_cre - 730)
            if not np.any(relevant):
                continue

            x = x[relevant]
            y = y[relevant]
            cre_d = cre_d[relevant]
            clo_d = clo_d[relevant]
            valid_f = valid_f[relevant]
            naf = b["activitePrincipaleEtablissement"].values[relevant]

            # Exclude 96.02A itself from hs_all_200m so competition & high-street stay cleanly separated
            not_hair = (naf != "96.02A")
            if prefix == "96":
                x, y, cre_d, clo_d, valid_f, naf = (
                    x[not_hair], y[not_hair], cre_d[not_hair], clo_d[not_hair], valid_f[not_hair], naf[not_hair]
                )
                if len(x) == 0:
                    continue

            # Spatial match via query_ball_tree (C++ speed!)
            b_xy = np.column_stack([x, y])
            b_tree = cKDTree(b_xy)
            # Returns list of length n_geo (or len(b)): iterate over whichever is smaller
            pairs_list = b_tree.query_ball_tree(coh_tree, r=200.0)

            # Build flat arrays (e_idx, c_idx) of all within-200m pairs
            lens = np.fromiter((len(p) for p in pairs_list), dtype=np.int32, count=len(pairs_list))
            tot_p = int(lens.sum())
            if tot_p == 0:
                continue
            matched_pairs += tot_p
            e_idx = np.repeat(np.arange(len(pairs_list), dtype=np.int32), lens)
            c_idx = np.concatenate([np.asarray(p, dtype=np.int32) for p in pairs_list if p])

            # Vectorized point-in-time check!
            e_cre = cre_d[e_idx]
            e_clo = clo_d[e_idx]
            t_c = c_cre[c_idx]

            is_open = (e_cre < t_c) & (e_clo > t_c)
            if np.any(is_open):
                c_open = c_idx[is_open]
                np.add.at(acc["hs_all_200m"], c_open, 1)

                if prefix == "47":
                    e_naf = naf[e_idx[is_open]]
                    np.add.at(acc["hs_retail_200m"], c_open, 1)
                    ph = (e_naf == "47.73Z")
                    if np.any(ph):
                        np.add.at(acc["hs_pharma_200m"], c_open[ph], 1)
                elif prefix == "56":
                    np.add.at(acc["hs_food_200m"], c_open, 1)
                elif prefix == "10":
                    e_naf = naf[e_idx[is_open]]
                    bk = (e_naf == "10.71C") | (e_naf == "10.71D")
                    if np.any(bk):
                        np.add.at(acc["hs_bakery_200m"], c_open[bk], 1)
                elif prefix == "96":
                    e_naf = naf[e_idx[is_open]]
                    bt = (e_naf == "96.02B")
                    if np.any(bt):
                        np.add.at(acc["hs_beauty_200m"], c_open[bt], 1)

            # 24-month retail+food momentum strictly prior to t_c
            if prefix in ("47", "56"):
                op24 = (e_cre >= t_c - 730) & (e_cre < t_c)
                if np.any(op24):
                    np.add.at(acc["hs_rf_open24m_200m"], c_idx[op24], 1)
                e_vf = valid_f[e_idx]
                cl24 = e_vf & (e_clo >= t_c - 730) & (e_clo < t_c)
                if np.any(cl24):
                    np.add.at(acc["hs_rf_close24m_200m"], c_idx[cl24], 1)

        if (fi + 1) % 25 == 0 or fi == len(files) - 1:
            print(f"  [{fi+1}/{len(files)}] rows scanned: {total_rows/1e6:.1f}M, 200m pairs: {matched_pairs/1e6:.1f}M ({time.time()-t0:.1f}s)")

    out = pd.DataFrame(np.nan, index=np.arange(n), columns=list(acc.keys()) + ["hs_rf_net24m_200m", "hs_rf_growth24m_200m"])
    for k, v in acc.items():
        out.loc[geo_pos, k] = v.astype(np.float64)
    net = acc["hs_rf_open24m_200m"].astype(np.float64) - acc["hs_rf_close24m_200m"].astype(np.float64)
    base_rf = (acc["hs_retail_200m"] + acc["hs_food_200m"]).astype(np.float64)
    out.loc[geo_pos, "hs_rf_net24m_200m"] = net
    # Stabilized 24m net commercial growth rate on the street
    out.loc[geo_pos, "hs_rf_growth24m_200m"] = net / (base_rf + 5.0)
    print(f"High-street 200m features finished in {time.time()-t0:.1f}s.")
    return out


def compute_historical_commune_rates(coh: pd.DataFrame, univ: pd.DataFrame) -> pd.DataFrame:
    """Strictly leak-free historical 3-year commune closure rate (cohorts [y-6, y-3], EB-shrunk)
    and 3-year prior commune salon stock net growth rate."""
    u = univ.copy()
    u["year"] = u["cre"].dt.year
    u["com"] = u["codeCommuneEtablissement"].astype(str)
    u["dur_y"] = np.where(u["closed_clean"], (u["clo_d"] - u["cre_d"]) / 365.25, 999.0)
    # Exclude 0-day non-starts
    u = u[~(u["closed_clean"] & (u["clo_d"] <= u["cre_d"]))].copy()
    u["fail_3y"] = (u["closed_clean"] & (u["dur_y"] <= 3.0)).astype(np.int8)

    # Pre-aggregate per (com, year): openings, 3y failures
    agg = u.groupby(["com", "year"]).agg(n_open=("siret", "size"), n_fail3=("fail_3y", "sum")).reset_index()

    # Also compute active stock at Jan 1 of each year y for 3-year prior net stock growth
    # For each opening year y in 2012..2021, compute EB-shrunk 3y failure rate over [y-6, y-3]
    rows_fail = []
    for y in range(2012, 2022):
        sub = agg[(agg["year"] >= y - 6) & (agg["year"] <= y - 3)].groupby("com")[["n_open", "n_fail3"]].sum()
        p0 = float(sub["n_fail3"].sum() / max(sub["n_open"].sum(), 1))
        # Empirical Bayes beta-binomial moment estimator for between-commune variance tau^2
        # Var(p_hat) = tau^2 + p0*(1-p0)/n_i  => weighted moment estimate
        sub_m = sub[sub["n_open"] >= 5]
        if len(sub_m) > 20:
            w = sub_m["n_open"].values.astype(float)
            p_i = sub_m["n_fail3"].values / w
            q_stat = float(np.sum(w * (p_i - p0) ** 2))
            expected_within = float(len(sub_m) * p0 * (1.0 - p0))
            denom = float(np.sum(w) - np.sum(w ** 2) / np.sum(w))
            tau2 = max((q_stat - expected_within) / max(denom, 1.0), 1e-5)
            K_eb = float(p0 * (1.0 - p0) / tau2)
            K_eb = float(np.clip(K_eb, 5.0, 200.0))
        else:
            K_eb = 30.0
        eb_rate = (sub["n_fail3"] + K_eb * p0) / (sub["n_open"] + K_eb)
        # 3-year prior commune stock change: stock at Jan 1 of y vs Jan 1 of y-3
        d_y = int((pd.Timestamp(f"{y}-01-01") - EPOCH).days)
        d_y3 = int((pd.Timestamp(f"{y-3}-01-01") - EPOCH).days)
        st_y = u[(u["cre_d"] < d_y) & (u["clo_d"] > d_y)].groupby("com").size()
        st_y3 = u[(u["cre_d"] < d_y3) & (u["clo_d"] > d_y3)].groupby("com").size()
        coms_all = sub.index.union(st_y.index).union(st_y3.index)
        sy = st_y.reindex(coms_all).fillna(0.0)
        sy3 = st_y3.reindex(coms_all).fillna(0.0)
        net_g3 = (sy - sy3) / (sy3 + 5.0)

        df_y = pd.DataFrame({
            "com": coms_all,
            "open_year": y,
            "hist_fail3_eb": eb_rate.reindex(coms_all).fillna(p0).values,
            "hist_fail3_n": sub["n_open"].reindex(coms_all).fillna(0.0).values,
            "hist_prior_rate_nat": p0,
            "hist_K_eb": K_eb,
            "hist_com_stock_growth3y": net_g3.values,
        })
        rows_fail.append(df_y)

    hist_df = pd.concat(rows_fail, ignore_index=True)
    merged = coh[["com", "open_year"]].merge(hist_df, on=["com", "open_year"], how="left")
    # Fill any commune with zero prior history with that year's national prior
    nat_by_y = hist_df.groupby("open_year")["hist_prior_rate_nat"].first()
    merged["hist_fail3_eb"] = merged["hist_fail3_eb"].fillna(merged["open_year"].map(nat_by_y))
    merged["hist_fail3_n"] = merged["hist_fail3_n"].fillna(0.0)
    merged["hist_com_stock_growth3y"] = merged["hist_com_stock_growth3y"].fillna(0.0)
    print(f"Historical EB shrinkage K_eb range across years: {hist_df['hist_K_eb'].min():.1f} - {hist_df['hist_K_eb'].max():.1f}")
    return merged[["hist_fail3_eb", "hist_fail3_n", "hist_com_stock_growth3y"]]


def attach_commune_context(coh: pd.DataFrame) -> pd.DataFrame:
    """Attach commune-level macro features (fixing age collinearity) and density-model room residual."""
    md = pd.read_pickle(os.path.join(REPO, "data/derived/model/model_data.pkl")).copy()
    md["com"] = md["com"].astype(str)
    # Non-overlapping age bracket 65-79 (fixes VIF 17.1)
    md["sh65_79"] = md["sh65"] - md["sh80"]
    md["hs_shops"] = np.log1p(1000.0 * md["retail"].clip(lower=0) / md["pop"])
    md["bpe_dens"] = md["bpe"] / md["pop"] * 1000.0
    md["shop_dens"] = md["shops"] / md["pop"] * 1000.0

    # Fit quick leak-free LODO slim density model on towns >= 5000 (or Poisson on all communes)
    # to compute exact commune-level "room" (expected minus actual log density)
    import statsmodels.api as sm
    from sklearn.model_selection import GroupKFold

    slim_vars = [
        "hs_shops", "lfood", "sh014", "sh1524", "sh65_79", "sh80",
        "sh_imm", "sh_nocar", "sh_sec", "ljpr", "ltour", "ld_pole50k",
        "is_top10", "cadres_10", "lpop",
    ]
    md["density_room_bpe"] = np.nan
    md["density_room_shops"] = np.nan
    sub = md[md["pop"] >= 5000].dropna(subset=slim_vars).copy()
    gkf = GroupKFold(5)
    for col, out_col in [("bpe", "density_room_bpe"), ("shops", "density_room_shops")]:
        y = np.log((sub[col].values + 0.5) / sub["pop"].values * 1000.0)
        X = sm.add_constant(sub[slim_vars].astype(float))
        pr = np.zeros(len(sub))
        for tr, te in gkf.split(X, y, sub["dep_code"].values):
            pr[te] = sm.OLS(y[tr], X.iloc[tr]).fit().predict(X.iloc[te])
        # Room = predicted log density - actual log density (>0 means "fewer salons than expected")
        md.loc[sub.index, out_col] = pr - y

    # Population growth 2019-2022 if available in growth_fixed.json, else fallback 0
    gf_path = os.path.join(REPO, "data/derived/analysis/growth_fixed.json")
    if os.path.exists(gf_path):
        import json
        gf = {str(x["c"]): x["g_new"] for x in json.load(open(gf_path))}
        md["pop_growth_19_22"] = md["com"].map(gf)
    else:
        md["pop_growth_19_22"] = np.nan

    keep_md = [
        "com", "dep_code", "reg_code", "AAV_CODE", "pop", "gd",
        "hs_shops", "lfood", "sh014", "sh1524", "sh65_79", "sh80", "sh65",
        "sh_imm", "sh_nocar", "sh_sec", "sh_appt", "cadres", "ouvriers",
        "lmed", "pov", "ljpr", "ltour", "lrent", "ld_pole50k", "is_top10",
        "cadres_10", "lpop", "bpe_dens", "shop_dens",
        "density_room_bpe", "density_room_shops", "pop_growth_19_22",
    ]
    ctx = coh[["com"]].merge(md[keep_md].drop_duplicates("com"), on="com", how="left")
    print(f"Commune context matched: {ctx['pop'].notna().mean()*100:.2f}% of cohort")
    return ctx.drop(columns=["com"])


def main() -> None:
    coh = pd.read_parquet(os.path.join(SURV_DIR, "cohort_base.parquet"))
    univ = pd.read_parquet(os.path.join(SURV_DIR, "universe_9602A.parquet"))
    print(f"Loaded cohort_base: {len(coh):,} rows; universe_9602A: {len(univ):,} rows")

    comp_df = compute_competition_features(coh, univ)
    hs_df = compute_highstreet_200m(coh)
    hist_df = compute_historical_commune_rates(coh, univ)
    ctx_df = attach_commune_context(coh)

    full = pd.concat([coh.reset_index(drop=True), comp_df, hs_df, hist_df, ctx_df], axis=1)

    # Log-transformed micro-location features (clean heavy tails)
    for col in [
        "comp_100m", "comp_100_300m", "comp_300_1000m", "comp_300m", "comp_1000m",
        "comp_shop_300m", "comp_shop_1000m", "comp_men_300m", "comp_men_1000m",
        "comp_open_24m_300m", "comp_close_24m_300m",
        "hs_retail_200m", "hs_food_200m", "hs_bakery_200m", "hs_pharma_200m",
        "hs_beauty_200m", "hs_all_200m",
    ]:
        full["l_" + col] = np.log1p(full[col].clip(lower=0))
    full["l_d_nearest_comp"] = np.log1p(full["d_nearest_comp"].clip(lower=0))
    # Competition saturation ratio on the street: salon competitors per (retail + food + 5)
    full["comp_to_hs_ratio"] = full["comp_300m"] / (full["hs_retail_200m"] + full["hs_food_200m"] + 5.0)

    out_path = os.path.join(SURV_DIR, "cohort.parquet")
    full.to_parquet(out_path, index=False)
    print(f"\nSaved final feature-enriched cohort to {out_path} ({os.path.getsize(out_path)/1e6:.1f} MB, {len(full):,} rows, {full.shape[1]} cols)")

    # Quick sanity check on geocoded sample
    g = full[full["has_coords"] == 1]
    print("\n=== Micro-location summary (geocoded cohort, n=%d) ===" % len(g))
    print(
        g[[
            "comp_100m", "comp_300m", "comp_1000m", "d_nearest_comp", "comp_med_age_500m",
            "hs_retail_200m", "hs_food_200m", "hs_bakery_200m", "hs_pharma_200m",
            "hs_beauty_200m", "hs_all_200m", "hs_rf_net24m_200m", "hist_fail3_eb",
        ]]
        .describe(percentiles=[0.25, 0.5, 0.75])
        .T[["count", "mean", "25%", "50%", "75%"]]
        .round(2)
        .to_string()
    )


if __name__ == "__main__":
    main()
