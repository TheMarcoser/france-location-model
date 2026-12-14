"""Build strictly vintage-matched historical INSEE + SIRENE covariates (2016, 2019, 2022)
harmonised to COG 2025 commune geography (preserving all 45 Paris/Lyon/Marseille arrondissements).

Two-stage reproducible design:
  Stage 1 (optional raw extraction, runs if `/tmp/insee_dl` exists and raw extracts are absent):
      Extracts compact commune/ARM tables (<5 MB each) from official INSEE archives into
      `data/raw/insee_hist/`:
        - `cog_mvt_commune_2025.csv`             (INSEE COG 2025 commune merger history)
        - `rp2016_commune_arm_extract.parquet`   (INSEE RP 2016 IRIS pop + emp-pop + carac-emp)
        - `rp2019_commune_arm_extract.parquet`   (INSEE RP 2019 IRIS pop + emp-pop + carac-emp)
        - `filosofi_2016_2018_2019_commune_arm.parquet` (INSEE Filosofi 2016, 2018, 2019)

  Stage 2 (always runs from committed files in a clean clone, no xlrd/network needed):
      1. Harmonises pre-2025 commune codes forward to COG 2025 via `cog_mvt_commune_2025.csv`
         (summing counts, population-weighting medians, never merging PLM arrondissements).
      2. Pulls `sh_nocar` and `sh_sec` for 2012 (<=2016) and 2017 (<=2019, <=2022) directly
         from `data/raw/insee/rp2023_logement.parquet` (already COG 2025 with 45 PLM ARMs).
      3. Builds strictly point-in-time SIRENE establishment counts (<2016-01-01, <2019-01-01,
         <2022-01-01) for equipment covariates (`physio`, `derm`, `clothes`, `hyper`, `ltour`,
         `lycees`, `higher`, `stations`, `apprent`, `ftravail`) from `data/raw/sirene/etablissements/`.
      4. Recomputes spatial/geographic variables (`cadres_10`, `ld_pole50k`, `is_top10`) strictly
         from 2016 and 2019 populations and cadres.
      5. Saves:
           - `data/derived/insee_hist_features.parquet` (index = COG 2025 `com`, columns `v2016_*`,
             `v2019_*`, `v2022_*`)
           - `data/derived/insee_hist_meta.json` (exact vintage date `<= YYYY-01-01`, source,
             PLM coverage, missingness, and correlation vs 2023/2025 counterparts)

Usage:
    python3 tools/build_historical_insee.py
"""

from __future__ import annotations

import glob
import json
import os
import zipfile
from typing import Dict

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR = os.path.join(REPO, "data/raw/insee_hist")
DL_DIR = "/tmp/insee_dl"
OUT_PARQUET = os.path.join(REPO, "data/derived/insee_hist_features.parquet")
OUT_META = os.path.join(REPO, "data/derived/insee_hist_meta.json")

PLM_PARENTS = {"75056", "69123", "13055"}

IRIS_COLS_SUFFIX = [
    "POP", "POP0014", "POP0019", "POP2539", "POP4054", "POP5564",
    "POP6579", "POP80P", "POP65P", "F2064", "H2064", "POP_IMM",
]
IRIS_CS_SUFFIX = ["POP15P", "POP15P_CS3"]


def _is_plm_arm(code: str) -> bool:
    return (
        len(code) == 5
        and (code.startswith("751") or code.startswith("6938") or code.startswith("132"))
        and code != "13200"
    )


def _extract_xls_sheet_to_df(zip_path: str, member: str, sheet_name: str, header_row: int = 5) -> pd.DataFrame:
    import xlrd

    with zipfile.ZipFile(zip_path) as zf:
        wb = xlrd.open_workbook(file_contents=zf.read(member), on_demand=True)
        sh = wb.sheet_by_name(sheet_name)
        headers = [str(sh.cell_value(header_row, j)).strip() for j in range(sh.ncols)]
        rows = [sh.row_values(r) for r in range(header_row + 1, sh.nrows)]
        wb.release_resources()
    return pd.DataFrame(rows, columns=headers)


def stage1_extract_raw() -> None:
    """Extract compact official INSEE tables into `data/raw/insee_hist/` if `/tmp/insee_dl` exists."""
    os.makedirs(RAW_DIR, exist_ok=True)
    p_mvt = os.path.join(RAW_DIR, "cog_mvt_commune_2025.csv")
    p_rp16 = os.path.join(RAW_DIR, "rp2016_commune_arm_extract.parquet")
    p_rp19 = os.path.join(RAW_DIR, "rp2019_commune_arm_extract.parquet")
    p_filo = os.path.join(RAW_DIR, "filosofi_2016_2018_2019_commune_arm.parquet")

    if all(os.path.exists(p) for p in (p_mvt, p_rp16, p_rp19, p_filo)):
        print("Stage 1: all raw extracts already present in data/raw/insee_hist/.")
        return

    if not os.path.isdir(DL_DIR):
        raise FileNotFoundError(
            f"Missing raw extracts in {RAW_DIR} and no download directory at {DL_DIR}."
        )

    # 1. COG 2025 movement table
    with zipfile.ZipFile(os.path.join(DL_DIR, "cog2025.zip")) as zf:
        with open(p_mvt, "wb") as f:
            f.write(zf.read("v_mvt_commune_2025.csv"))
    print(f"Stage 1: wrote {p_mvt}")

    # 2. RP 2016 (IRIS pop aggregated to COM/ARM + emp_pop + carac_emp)
    df16_iris = _extract_xls_sheet_to_df(
        os.path.join(DL_DIR, "rp2016_iris_pop.zip"), "base-ic-evol-struct-pop-2016.xls", "IRIS", 5
    )
    df16_iris["COM"] = df16_iris["COM"].astype(str).str.strip()
    num16 = [f"P16_{s}" for s in IRIS_COLS_SUFFIX] + [f"C16_{s}" for s in IRIS_CS_SUFFIX]
    for c in num16:
        df16_iris[c] = pd.to_numeric(df16_iris[c], errors="coerce").fillna(0.0)
    rp16 = df16_iris.groupby("COM", as_index=True)[num16].sum()

    with zipfile.ZipFile(os.path.join(DL_DIR, "rp2016_emp_pop.zip")) as zf:
        ep16 = pd.read_csv(
            zf.open("base-cc-emploi-pop-active-2016.CSV"),
            sep=";",
            dtype={"CODGEO": str},
            usecols=[
                "CODGEO", "P16_POP1564", "P16_ACT1564", "P16_ACTOCC1564", "P16_CHOM1564",
                "P16_ETUD1564", "P16_EMPLT", "P16_EMPLT_SALTP", "P16_EMPLT_NSALTP",
            ],
        ).set_index("CODGEO")
    with zipfile.ZipFile(os.path.join(DL_DIR, "rp2016_carac_emp.zip")) as zf:
        ce16 = pd.read_csv(
            zf.open("base-cc-carac-emploi-2016.CSV"),
            sep=";",
            dtype={"CODGEO": str},
            usecols=["CODGEO", "P16_ACTOCC15P", "P16_ACTOCC15P_COMMUN", "P16_ACTOCC15P_TP"],
        ).set_index("CODGEO")
    rp16 = rp16.join(ep16, how="outer").join(ce16, how="outer")
    rp16 = rp16[~rp16.index.isin(PLM_PARENTS)].copy()
    rp16.index.name = "com_raw"
    rp16.to_parquet(p_rp16)
    print(f"Stage 1: wrote {p_rp16} ({rp16.shape})")

    # 3. RP 2019 (IRIS pop aggregated to COM/ARM + emp_pop + carac_emp)
    num19 = [f"P19_{s}" for s in IRIS_COLS_SUFFIX] + [f"C19_{s}" for s in IRIS_CS_SUFFIX]
    with zipfile.ZipFile(os.path.join(DL_DIR, "rp2019_iris_pop.zip")) as zf:
        df19_iris = pd.read_csv(
            zf.open("base-ic-evol-struct-pop-2019.CSV"),
            sep=";",
            dtype={"COM": str},
            usecols=["COM"] + num19,
        )
    for c in num19:
        df19_iris[c] = pd.to_numeric(df19_iris[c], errors="coerce").fillna(0.0)
    rp19 = df19_iris.groupby("COM", as_index=True)[num19].sum()

    with zipfile.ZipFile(os.path.join(DL_DIR, "rp2019_emp_pop.zip")) as zf:
        ep19 = pd.read_csv(
            zf.open("base-cc-emploi-pop-active-2019.CSV"),
            sep=";",
            dtype={"CODGEO": str},
            usecols=[
                "CODGEO", "P19_POP1564", "P19_ACT1564", "P19_ACTOCC1564", "P19_CHOMEUR1564",
                "P19_ETUD1564", "P19_EMPLT", "P19_EMPLT_SALTP", "P19_EMPLT_NSALTP",
            ],
        ).set_index("CODGEO")
    with zipfile.ZipFile(os.path.join(DL_DIR, "rp2019_carac_emp.zip")) as zf:
        ce19 = pd.read_csv(
            zf.open("base-cc-caract_emp-2019.CSV"),
            sep=";",
            dtype={"CODGEO": str},
            usecols=["CODGEO", "P19_ACTOCC15P", "P19_ACTOCC15P_COMMUN", "P19_ACTOCC15P_TP"],
        ).set_index("CODGEO")
    rp19 = rp19.join(ep19, how="outer").join(ce19, how="outer")
    rp19 = rp19[~rp19.index.isin(PLM_PARENTS)].copy()
    rp19.index.name = "com_raw"
    rp19.to_parquet(p_rp19)
    print(f"Stage 1: wrote {p_rp19} ({rp19.shape})")

    # 4. Filosofi 2016, 2018, 2019
    f16_raw = _extract_xls_sheet_to_df(
        os.path.join(DL_DIR, "filosofi2016.zip"), "FILO2016_DISP_COM.xls", "ENSEMBLE", 5
    )[["CODGEO", "NBPERS16", "Q216"]].copy()
    f16_raw["CODGEO"] = f16_raw["CODGEO"].astype(str).str.strip()
    f16_raw["med16"] = pd.to_numeric(f16_raw["Q216"], errors="coerce")
    f16_raw["w16"] = pd.to_numeric(f16_raw["NBPERS16"], errors="coerce")
    f16 = f16_raw.set_index("CODGEO")[["med16", "w16"]]

    with zipfile.ZipFile(os.path.join(DL_DIR, "filosofi2018.zip")) as zf:
        f18_raw = pd.read_csv(
            zf.open("cc_filosofi_2018_COM-geo2021.CSV"),
            sep=";",
            dtype={"CODGEO": str},
            usecols=["CODGEO", "NBMENFISC18", "MED18"],
        )
    f18_raw["med18"] = pd.to_numeric(f18_raw["MED18"], errors="coerce")
    f18_raw["w18"] = pd.to_numeric(f18_raw["NBMENFISC18"], errors="coerce")
    f18 = f18_raw.set_index("CODGEO")[["med18", "w18"]]

    with zipfile.ZipFile(os.path.join(DL_DIR, "filosofi2019.zip")) as zf:
        f19_raw = pd.read_csv(
            zf.open("FILO2019_DISP_COM.csv"),
            sep=";",
            dtype={"CODGEO": str},
            usecols=["CODGEO", "NBPERS19", "Q219"],
        )
    f19_raw["med19"] = pd.to_numeric(f19_raw["Q219"], errors="coerce")
    f19_raw["w19"] = pd.to_numeric(f19_raw["NBPERS19"], errors="coerce")
    f19 = f19_raw.set_index("CODGEO")[["med19", "w19"]]

    filo = f16.join(f18, how="outer").join(f19, how="outer")
    filo = filo[~filo.index.isin(PLM_PARENTS)].copy()
    filo.index.name = "com_raw"
    filo.to_parquet(p_filo)
    print(f"Stage 1: wrote {p_filo} ({filo.shape})")


def build_cog_crosswalk(valid_codes: set[str]) -> Dict[str, str]:
    """Build transitive forward crosswalk from historical commune codes (>=2010) to COG 2025."""
    mvt = pd.read_csv(os.path.join(RAW_DIR, "cog_mvt_commune_2025.csv"), dtype=str)
    # Keep commune-to-commune fusions/absorptions/transfers where code changed
    mvt = mvt[
        (mvt["TYPECOM_AV"] == "COM")
        & (mvt["TYPECOM_AP"] == "COM")
        & (mvt["COM_AV"] != mvt["COM_AP"])
        & (mvt["DATE_EFF"] >= "2010-01-01")
    ].sort_values("DATE_EFF")
    step: Dict[str, str] = {}
    for av, ap in zip(mvt["COM_AV"], mvt["COM_AP"]):
        if not _is_plm_arm(av) and av not in PLM_PARENTS:
            step[av] = ap

    # Transitive closure (up to 6 hops, stop if code is already active in COG 2025)
    resolved: Dict[str, str] = {}
    for av in list(step.keys()):
        cur = av
        seen = {cur}
        for _ in range(6):
            if cur in valid_codes:
                break
            nxt = step.get(cur)
            if not nxt or nxt in seen:
                break
            cur = nxt
            seen.add(cur)
        resolved[av] = cur
    return resolved


def map_code(series: pd.Series, xwalk: Dict[str, str]) -> pd.Series:
    return series.astype(str).map(lambda c: xwalk.get(c, c))


def build_rp_features(rp_raw: pd.DataFrame, yy: str, xwalk: Dict[str, str], target_index: pd.Index) -> pd.DataFrame:
    """Harmonise raw RP commune/ARM counts to COG 2025 and compute model ratios."""
    df = rp_raw.copy()
    df["com"] = map_code(df.index.to_series(), xwalk).values
    df = df[~df["com"].isin(PLM_PARENTS)]
    g = df.groupby("com").sum(min_count=1).reindex(target_index)

    pop = g[f"P{yy}_POP"].clip(lower=1.0)
    p0014 = g[f"P{yy}_POP0014"]
    p0019 = g[f"P{yy}_POP0019"]
    p2539 = g[f"P{yy}_POP2539"]
    p4054 = g[f"P{yy}_POP4054"]
    p5564 = g[f"P{yy}_POP5564"]
    p6579 = g[f"P{yy}_POP6579"]
    p80p = g[f"P{yy}_POP80P"]
    p65p = g[f"P{yy}_POP65P"]
    # Exact 15-24 = total - 0-14 - 25-39 - 40-54 - 55-64 - 65-79 - 80+
    p1524 = (pop - p0014 - p2539 - p4054 - p5564 - p6579 - p80p).clip(lower=0.0)
    p1519 = (p0019 - p0014).clip(lower=0.0)
    f2064 = g[f"P{yy}_F2064"]
    h2064 = g[f"P{yy}_H2064"]
    pop15p = (pop - p0014).clip(lower=1.0)
    chom_col = f"P{yy}_CHOM1564" if f"P{yy}_CHOM1564" in g.columns else f"P{yy}_CHOMEUR1564"

    out = pd.DataFrame(index=target_index)
    out["pop"] = g[f"P{yy}_POP"]
    out["lpop"] = np.log(pop)
    out["sh014"] = p0014 / pop
    out["sh1519"] = p1519 / pop
    out["sh1524"] = p1524 / pop
    out["sh2539"] = p2539 / pop
    out["sh65"] = p65p / pop
    out["sh80"] = p80p / pop
    out["sh_imm"] = g[f"P{yy}_POP_IMM"] / pop
    out["women"] = f2064 / (f2064 + h2064).replace(0, np.nan)
    out["cadres"] = g[f"C{yy}_POP15P_CS3"] / g[f"C{yy}_POP15P"].replace(0, np.nan)
    out["ljpr"] = np.log((g[f"P{yy}_EMPLT"].clip(lower=0.0) + 1.0) / pop)
    out["unemp"] = g[chom_col] / g[f"P{yy}_ACT1564"].replace(0, np.nan)
    out["students15"] = g[f"P{yy}_ETUD1564"] / pop15p
    out["transit"] = g[f"P{yy}_ACTOCC15P_COMMUN"] / g[f"P{yy}_ACTOCC15P"].replace(0, np.nan)
    out["parttime"] = (g[f"P{yy}_EMPLT_SALTP"] + g[f"P{yy}_EMPLT_NSALTP"]) / g[f"P{yy}_EMPLT"].replace(0, np.nan)
    return out


def build_logement_features(target_index: pd.Index) -> Dict[str, pd.DataFrame]:
    """Extract 2012 (<=2016) and 2017 (<=2019, <=2022) sh_nocar & sh_sec from rp2023_logement.parquet."""
    log = pd.read_parquet(os.path.join(REPO, "data/raw/insee/rp2023_logement.parquet"))
    base = log[
        (log["GEO_OBJECT"].isin(["COM", "ARM"]))
        & (log["RP_MEASURE"] == "DWELLINGS")
        & (log["L_STAY"] == "_T")
        & (log["TDW"] == "_T")
        & (log["NRG_SRC"] == "_T")
        & (log["CARPARK"] == "_T")
        & (log["NOR"] == "_T")
        & (log["TSH"] == "_T")
        & (log["BUILD_END"] == "_T")
    ]
    res = {}
    for yr in (2012, 2017):
        d = base[base["TIME_PERIOD"] == pd.Timestamp(f"{yr}-01-01").date()]
        s_tot = d[(d["OCS"] == "_T") & (d["CARS"] == "_T")].set_index("GEO")["OBS_VALUE"]
        s_sec = d[(d["OCS"] == "DW_SEC_DW_OCC") & (d["CARS"] == "_T")].set_index("GEO")["OBS_VALUE"]
        s_mn = d[(d["OCS"] == "DW_MAIN") & (d["CARS"] == "_T")].set_index("GEO")["OBS_VALUE"]
        s_c0 = d[(d["OCS"] == "DW_MAIN") & (d["CARS"] == "C0")].set_index("GEO")["OBS_VALUE"]
        df = pd.DataFrame(index=target_index)
        df["sh_sec"] = (s_sec / s_tot.replace(0, np.nan)).reindex(target_index)
        df["sh_nocar"] = (s_c0 / s_mn.replace(0, np.nan)).reindex(target_index)
        res[str(yr)] = df
    return res


def build_filosofi_features(
    filo_raw: pd.DataFrame, xwalk: Dict[str, str], target_index: pd.Index
) -> Dict[str, pd.Series]:
    """Population/household-weighted COG 2025 median disposable income for 2016, 2018, 2019."""
    df = filo_raw.copy()
    df["com"] = map_code(df.index.to_series(), xwalk).values
    df = df[~df["com"].isin(PLM_PARENTS)]
    out = {}
    for yr in ("16", "18", "19"):
        sub = df[["com", f"med{yr}", f"w{yr}"]].dropna(subset=[f"med{yr}"]).copy()
        sub["w"] = sub[f"w{yr}"].fillna(1.0).clip(lower=1.0)
        sub["wm"] = sub[f"med{yr}"] * sub["w"]
        g = sub.groupby("com")[["wm", "w"]].sum()
        med = (g["wm"] / g["w"]).reindex(target_index)
        out[f"20{yr}"] = med
    return out


def build_spatial_geo(
    xy: np.ndarray, pop_vec: np.ndarray, cadres_vec: np.ndarray, target_index: pd.Index
) -> pd.DataFrame:
    """Recompute cadres_10, ld_pole50k, is_top10 strictly from cut-off population & cadres."""
    tree = cKDTree(xy)
    # 1. cadres_10: population-weighted cadres share within 10 km (units in km, matching model_data.pkl)
    nb10 = tree.query_ball_point(xy, 10.0)
    p = np.nan_to_num(pop_vec, nan=0.0)
    c_ok = np.where(np.isnan(cadres_vec), 0.0, cadres_vec)
    p_ok = np.where(np.isnan(cadres_vec), 0.0, p)
    cad10 = np.empty(len(p), dtype=float)
    is_top10 = np.zeros(len(p), dtype=float)
    for i, idxs in enumerate(nb10):
        idx_arr = np.asarray(idxs, dtype=int)
        denom = p_ok[idx_arr].sum()
        cad10[i] = (p_ok[idx_arr] * c_ok[idx_arr]).sum() / denom if denom > 0 else np.nan
        is_top10[i] = 1.0 if p[i] >= p[idx_arr].max() else 0.0

    # 2. ld_pole50k: log(distance_km + 1) to nearest OTHER commune/ARM with pop >= 50,000 at cut-off
    poles_idx = np.where(p >= 50000)[0]
    pole_tree = cKDTree(xy[poles_idx])
    d2, idx2 = pole_tree.query(xy, k=2)
    d50 = np.where(poles_idx[idx2[:, 0]] == np.arange(len(p)), d2[:, 1], d2[:, 0])
    return pd.DataFrame(
        {"cadres_10": cad10, "ld_pole50k": np.log(d50 + 1.0), "is_top10": is_top10},
        index=target_index,
    )


def build_sirene_pit_equipment(xwalk: Dict[str, str], target_index: pd.Index) -> Dict[str, pd.DataFrame]:
    """Build strictly point-in-time (<T0) SIRENE counts for all 10 equipment variables at 2016, 2019, 2022."""
    E = os.path.join(REPO, "data/raw/sirene/etablissements")
    dates = {"2016": pd.Timestamp("2016-01-01"), "2019": pd.Timestamp("2019-01-01"), "2022": pd.Timestamp("2022-01-01")}
    counts: Dict[str, Dict[str, pd.Series]] = {y: {} for y in dates}

    def scan(pattern: str, specs: list[tuple[str, callable]], need_siret: bool = False):
        cols = [
            "codeCommuneEtablissement", "dateCreationEtablissement",
            "etatAdministratifEtablissement", "dateDebut", "activitePrincipaleEtablissement",
        ]
        if need_siret:
            cols.append("siret")
        dfs = []
        for f in sorted(glob.glob(os.path.join(E, pattern))):
            dfs.append(pd.read_parquet(f, columns=cols))
        d = pd.concat(dfs, ignore_index=True)
        d["cr"] = pd.to_datetime(d["dateCreationEtablissement"], errors="coerce")
        d["cl"] = pd.to_datetime(d["dateDebut"], errors="coerce").where(
            d["etatAdministratifEtablissement"] == "F"
        )
        d = d[d["cr"].notna()].copy()
        d["com"] = map_code(d["codeCommuneEtablissement"].fillna(""), xwalk)
        for name, cond_fn in specs:
            sub = d[cond_fn(d)]
            for yr, t0 in dates.items():
                act = sub[(sub["cr"] < t0) & (sub["cl"].isna() | (sub["cl"] >= t0))]
                counts[yr][name] = act["com"].value_counts().reindex(target_index).fillna(0.0)

    scan("naf_86*.parquet", [
        ("physio_cnt", lambda d: d["activitePrincipaleEtablissement"] == "86.90E"),
        ("derm_cnt", lambda d: d["activitePrincipaleEtablissement"] == "86.22C"),
    ])
    scan("naf_47*.parquet", [
        ("clothes_cnt", lambda d: d["activitePrincipaleEtablissement"] == "47.71Z"),
        ("hyper_cnt", lambda d: d["activitePrincipaleEtablissement"] == "47.11F"),
    ])
    scan("naf_55*.parquet", [
        ("tour_cnt", lambda d: d["activitePrincipaleEtablissement"].isin(["55.10Z", "55.20Z", "55.30Z"])),
    ])
    scan("naf_85*.parquet", [
        ("lycees_cnt", lambda d: d["activitePrincipaleEtablissement"].isin(["85.31Z", "85.32Z"])),
        ("higher_cnt", lambda d: d["activitePrincipaleEtablissement"].isin(["85.41Z", "85.42Z"])),
        ("apprent_cnt", lambda d: d["activitePrincipaleEtablissement"].isin(["85.32Z", "85.59A"])),
    ])
    scan("naf_49*.parquet", [
        ("stations_cnt", lambda d: d["activitePrincipaleEtablissement"] == "49.10Z"),
    ])
    # France Travail / Pôle emploi official SIREN = 130005481 (corr=0.951 with BPE 2025 A122!)
    scan("naf_84*.parquet", [
        ("ftravail_cnt", lambda d: d["siret"].str.startswith("130005481")),
    ], need_siret=True)

    return {yr: pd.DataFrame(counts[yr], index=target_index) for yr in dates}


def main() -> None:
    stage1_extract_raw()

    md = pd.read_pickle(os.path.join(REPO, "data/derived/model/model_data.pkl"))
    md["com"] = md["com"].astype(str)
    # Guard: no PLM parent codes in model_data
    assert not md["com"].isin(PLM_PARENTS).any(), "PLM parent code found in model_data!"
    target_index = pd.Index(md["com"].values, name="com")
    valid_codes = set(target_index)
    xy = md[["x", "y"]].astype(float).values

    xwalk = build_cog_crosswalk(valid_codes)
    print(f"COG 2025 crosswalk entries: {len(xwalk)} (Pierrefitte 93059 -> {xwalk.get('93059')})")

    rp16_raw = pd.read_parquet(os.path.join(RAW_DIR, "rp2016_commune_arm_extract.parquet"))
    rp19_raw = pd.read_parquet(os.path.join(RAW_DIR, "rp2019_commune_arm_extract.parquet"))
    filo_raw = pd.read_parquet(os.path.join(RAW_DIR, "filosofi_2016_2018_2019_commune_arm.parquet"))

    rp16 = build_rp_features(rp16_raw, "16", xwalk, target_index)
    rp19 = build_rp_features(rp19_raw, "19", xwalk, target_index)
    log_d = build_logement_features(target_index)
    filo_d = build_filosofi_features(filo_raw, xwalk, target_index)
    geo16 = build_spatial_geo(xy, rp16["pop"].values, rp16["cadres"].values, target_index)
    geo19 = build_spatial_geo(xy, rp19["pop"].values, rp19["cadres"].values, target_index)
    sir_d = build_sirene_pit_equipment(xwalk, target_index)

    # Assemble vintage blocks: EVERY variable strictly dated <= cut-off!
    # v2016 (cut-off 2016-01-01): RP 2016, Logement 2012, Filosofi 2016, SIRENE < 2016-01-01
    # v2019 (cut-off 2019-01-01): RP 2019, Logement 2017, Filosofi 2018 (<2019-01-01!), SIRENE < 2019-01-01
    # v2022 (cut-off 2022-01-01): RP 2019, Logement 2017, Filosofi 2019 (<2022-01-01!), SIRENE < 2022-01-01
    blocks = []
    meta_vars = {}
    configs = [
        ("2016", rp16, log_d["2012"], filo_d["2016"], geo16, sir_d["2016"], {
            "rp": "2016-01-01 (INSEE RP 2016)",
            "log": "2012-01-01 (INSEE RP Logement 2012)",
            "filo": "2016-12-31 (INSEE Filosofi 2016)",
            "sirene": "2016-01-01 (SIRENE PIT < 2016-01-01)",
        }),
        ("2019", rp19, log_d["2017"], filo_d["2018"], geo19, sir_d["2019"], {
            "rp": "2019-01-01 (INSEE RP 2019)",
            "log": "2017-01-01 (INSEE RP Logement 2017)",
            "filo": "2018-12-31 (INSEE Filosofi 2018, strictly pre-2019)",
            "sirene": "2019-01-01 (SIRENE PIT < 2019-01-01)",
        }),
        ("2022", rp19, log_d["2017"], filo_d["2019"], geo19, sir_d["2022"], {
            "rp": "2019-01-01 (INSEE RP 2019, <= 2022)",
            "log": "2017-01-01 (INSEE RP Logement 2017, <= 2022)",
            "filo": "2019-12-31 (INSEE Filosofi 2019, <= 2022)",
            "sirene": "2022-01-01 (SIRENE PIT < 2022-01-01)",
        }),
    ]

    for cut, rp, lg, med, geo, sir, vinfo in configs:
        df = pd.DataFrame(index=target_index)
        pop = rp["pop"].clip(lower=1.0)
        for col in rp.columns:
            df[col] = rp[col]
        df["sh_nocar"] = lg["sh_nocar"]
        df["sh_sec"] = lg["sh_sec"]
        df["med"] = med
        df["lmed"] = np.log(med.clip(lower=1000.0))
        for col in geo.columns:
            df[col] = geo[col]

        # Equipment rates per 1,000 cut-off residents (matching Beauty & Driving transforms)
        L = lambda s: np.log1p(1000.0 * s / pop)
        df["physio"] = L(sir["physio_cnt"])
        df["derm"] = L(sir["derm_cnt"])
        df["clothes"] = L(sir["clothes_cnt"])
        df["hyper"] = (sir["hyper_cnt"] > 0).astype(float)
        df["ltour"] = L(sir["tour_cnt"])
        df["lycees"] = L(sir["lycees_cnt"])
        df["higher"] = L(sir["higher_cnt"])
        df["stations"] = L(sir["stations_cnt"])
        df["apprent"] = L(sir["apprent_cnt"])
        df["ftravail"] = (sir["ftravail_cnt"] > 0).astype(float)

        # Record exact vintage date <= cut-off for every single variable
        v_map = {}
        for c in rp.columns:
            v_map[c] = {"max_year": int(vinfo["rp"][:4]), "source": vinfo["rp"]}
        for c in ("sh_nocar", "sh_sec"):
            v_map[c] = {"max_year": int(vinfo["log"][:4]), "source": vinfo["log"]}
        for c in ("med", "lmed"):
            v_map[c] = {"max_year": int(vinfo["filo"][:4]), "source": vinfo["filo"]}
        for c in ("cadres_10", "ld_pole50k", "is_top10"):
            v_map[c] = {"max_year": int(vinfo["rp"][:4]), "source": f"{vinfo['rp']} + IGN centroids"}
        for c in ("physio", "derm", "clothes", "hyper", "ltour", "lycees", "higher", "stations", "apprent", "ftravail"):
            v_map[c] = {"max_year": int(cut), "source": vinfo["sirene"]}

        for c, info in v_map.items():
            assert info["max_year"] <= int(cut), f"LOOK-AHEAD VIOLATION: v{cut}_{c} has max_year={info['max_year']}"
            meta_vars[f"v{cut}_{c}"] = {**info, "cutoff_year": int(cut)}

        blocks.append(df.add_prefix(f"v{cut}_"))

    out = pd.concat(blocks, axis=1)
    out.index.name = "com"
    assert not out.index.isin(PLM_PARENTS).any(), "PLM parent code in output!"
    plm_arms = [c for c in out.index if _is_plm_arm(c)]
    assert len(plm_arms) == 45, f"Expected 45 PLM ARMs, got {len(plm_arms)}"

    out.to_parquet(OUT_PARQUET)

    # Validate correlations & missingness on the 2,198 towns >= 5,000 vs 2023/2025 baseline
    import sys
    sys.path.insert(0, REPO)
    from locmodel.config import load_config
    from locmodel.studies.driving import load_table
    t23 = load_table(load_config("driving"), minpop=5000).set_index("com")
    h5k = out.reindex(t23.index)

    diag = {}
    compare_cols = [
        "lpop", "sh014", "sh1519", "sh1524", "sh2539", "sh65", "sh80", "sh_imm",
        "women", "cadres_10", "sh_nocar", "sh_sec", "ljpr", "unemp", "students15",
        "transit", "parttime", "lmed", "ld_pole50k", "is_top10",
        "physio", "derm", "clothes", "hyper", "ltour", "lycees", "higher", "stations", "apprent", "ftravail",
    ]
    print("\n=== HISTORICAL COVARIATE VALIDATION (2,198 towns >= 5,000 vs 2023/25 baseline) ===")
    for col in compare_cols:
        r16 = float(h5k[f"v2016_{col}"].corr(t23[col]))
        r19 = float(h5k[f"v2019_{col}"].corr(t23[col]))
        na16 = int(h5k[f"v2016_{col}"].isna().sum())
        na19 = int(h5k[f"v2019_{col}"].isna().sum())
        plm_ok16 = int(out.loc[plm_arms, f"v2016_{col}"].notna().sum())
        plm_ok19 = int(out.loc[plm_arms, f"v2019_{col}"].notna().sum())
        diag[col] = {
            "corr_v2016_vs_2023": round(r16, 4),
            "corr_v2019_vs_2023": round(r19, 4),
            "na_5k_v2016": na16,
            "na_5k_v2019": na19,
            "plm_arms_v2016": plm_ok16,
            "plm_arms_v2019": plm_ok19,
        }
        print(
            f"  {col:12s} | r(v16,23)={r16:.3f} (NA={na16:2d}, PLM={plm_ok16}/45) | "
            f"r(v19,23)={r19:.3f} (NA={na19:2d}, PLM={plm_ok19}/45)"
        )

    meta_out = {
        "n_communes_arm": int(len(out)),
        "plm_arrondissements": len(plm_arms),
        "plm_parents_excluded": sorted(PLM_PARENTS),
        "geography": "COG 2025 (harmonised via v_mvt_commune_2025.csv; Pierrefitte 93059 -> Saint-Denis 93066)",
        "variables": meta_vars,
        "validation_towns_5k": diag,
    }
    with open(OUT_META, "w", encoding="utf-8") as f:
        json.dump(meta_out, f, indent=2)
    print(f"\nSaved {OUT_PARQUET} ({out.shape}) and {OUT_META}")


if __name__ == "__main__":
    main()
