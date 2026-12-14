"""Round 3 Mission 6 — Independent Validation of Sole-Trader Moves & Handovers (UNVERIFIED item 4).

Cross-validates our SIRENE competing-risks rules (`tools/competing_risks.py` & `survival/build_cohort.py`)
for SOLE TRADERS (`categorieJuridique == 1000`) AND COMPANIES across all three studies
(Hair 96.02A, Beauty 96.02B, Driving 85.53Z) against:
  1. Official INSEE `StockEtablissementLiensSuccession` (01 Dec 2026, Licence Ouverte 2.0),
     which records declared `transfertSiege` (head-office / premises moves) and
     `continuiteEconomique` (predecessor->successor business handovers) across ALL legal forms,
     including sole traders (`EI` / micro-entrepreneurs).
  2. Live DILA BODACC open API (`bodacc-datadila.opendatasoft.com`) on a stratified sample of
     sole traders (non-personal fields only) to quantify BODACC sole-trader coverage vs companies.

Privacy: writes ONLY aggregate counts, rates, and sensitivity bounds (zero SIRENs/SIRETs/names).

Usage:
  python3 tools/validate_sole_traders_m6.py
"""

from __future__ import annotations

import glob
import json
import os
import sys
import urllib.parse
import urllib.request
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "tools"))
from competing_risks import classify_competing_risks  # noqa: E402

LIENS_PATH = os.path.join(REPO, "data/raw/sirene/liens_succession_3naf.parquet")
OUT_JSON = os.path.join(REPO, "data/derived/sole_trader_validation_m6.json")
BODACC_API = "https://bodacc-datadila.opendatasoft.com/api/explore/v2.1/catalog/datasets/annonces-commerciales/records"

EXIT_LABELS = {
    0: "0_censored_alive",
    1: "1_clean_closure",
    2: "2_move",
    3: "3_same_address_handover",
}


def _load_legal_forms(sirens: set[str]) -> pd.Series:
    ul_files = sorted(glob.glob(os.path.join(REPO, "data/raw/sirene/unites_legales/*.parquet")))
    parts = []
    for fn in ul_files:
        u = pd.read_parquet(fn, columns=["siren", "categorieJuridiqueUniteLegale"])
        u = u[u["siren"].astype(str).isin(sirens)]
        if len(u):
            parts.append(u)
    ul = pd.concat(parts, ignore_index=True).drop_duplicates("siren").set_index("siren")
    return ul["categorieJuridiqueUniteLegale"]


def _load_study_cohort(study: str) -> pd.DataFrame:
    if study == "hair":
        coh = pd.read_parquet(
            os.path.join(REPO, "data/derived/survival/cohort.parquet"),
            columns=["siret", "is_company", "exit_type", "surv_3y_strict", "surv_3y_econ", "open_year"],
        )
        coh["siret"] = coh["siret"].astype(str)
        coh["is_company"] = coh["is_company"].astype(int)
        coh["exit_type"] = coh["exit_type"].astype(int)
        return coh

    if study == "beauty":
        e = pd.read_parquet(
            os.path.join(REPO, "data/raw/sirene/etablissements/naf_96.parquet"),
            columns=[
                "siret", "codeCommuneEtablissement", "dateCreationEtablissement",
                "etatAdministratifEtablissement", "dateDebut", "activitePrincipaleEtablissement",
                "coordonneeLambertAbscisseEtablissement", "coordonneeLambertOrdonneeEtablissement",
                "numeroVoieEtablissement", "libelleVoieEtablissement",
            ],
        )
        e = e[e.activitePrincipaleEtablissement == "96.02B"].copy()
        e["cre"] = pd.to_datetime(e.dateCreationEtablissement, errors="coerce")
        e["clo"] = pd.to_datetime(e.dateDebut, errors="coerce").where(e.etatAdministratifEtablissement == "F")
        e["com"] = e.codeCommuneEtablissement.fillna("")
        e = e[e.cre.notna() & ~e.com.str.startswith(("97", "98"))].reset_index(drop=True)
        mask = ((e.cre >= "2012-01-01") & (e.cre < "2022-01-01") & ~(e.clo.notna() & (e.clo <= e.cre))).values
        coh = classify_competing_risks(e, cohort_mask=mask)
        ul = _load_legal_forms(set(coh["siret"].astype(str).str[:9]))
        coh["is_company"] = (coh["siret"].astype(str).str[:9].map(ul) != 1000).astype(int)
        coh["open_year"] = coh["cre"].dt.year
        return coh[["siret", "is_company", "exit_type", "surv_3y_strict", "surv_3y_econ", "open_year"]]

    if study == "driving":
        e = pd.read_parquet(
            os.path.join(REPO, "data/raw/sirene/etablissements/naf_85.parquet"),
            columns=[
                "siret", "codeCommuneEtablissement", "dateCreationEtablissement",
                "etatAdministratifEtablissement", "dateDebut", "activitePrincipaleEtablissement",
                "coordonneeLambertAbscisseEtablissement", "coordonneeLambertOrdonneeEtablissement",
                "numeroVoieEtablissement", "libelleVoieEtablissement",
            ],
        )
        e = e[e.activitePrincipaleEtablissement == "85.53Z"].copy()
        e["cre"] = pd.to_datetime(e.dateCreationEtablissement, errors="coerce")
        e["clo"] = pd.to_datetime(e.dateDebut, errors="coerce").where(e.etatAdministratifEtablissement == "F")
        e["com"] = e.codeCommuneEtablissement.fillna("")
        e = e[e.cre.notna() & ~e.com.str.startswith(("97", "98"))].reset_index(drop=True)
        mask = ((e.cre >= "2013-01-01") & (e.cre < "2023-01-01") & ~(e.clo.notna() & (e.clo <= e.cre))).values
        coh = classify_competing_risks(e, cohort_mask=mask)
        ul = _load_legal_forms(set(coh["siret"].astype(str).str[:9]))
        coh["is_company"] = (coh["siret"].astype(str).str[:9].map(ul) != 1000).astype(int)
        coh["open_year"] = coh["cre"].dt.year
        return coh[["siret", "is_company", "exit_type", "surv_3y_strict", "surv_3y_econ", "open_year"]]

    raise ValueError(study)


def _eval_liens(coh: pd.DataFrame, liens_pred: pd.DataFrame) -> dict:
    """Evaluate agreement between competing-risks exit_type and official INSEE LiensSuccession."""
    df = coh.copy()
    df["siret"] = df["siret"].astype(str)
    df = df.merge(liens_pred, left_on="siret", right_on="pred_siret", how="left")
    for col in ("has_lien", "lien_same_siren", "lien_transfert", "lien_diff_siren", "lien_diff_cont"):
        df[col] = df[col].fillna(False).astype(bool)

    out = {}
    for form_name, form_val in (("sole_trader", 0), ("company", 1)):
        sub = df[df["is_company"] == form_val]
        by_cat = {}
        for et, lab in EXIT_LABELS.items():
            g = sub[sub["exit_type"] == et]
            n = int(len(g))
            if n == 0:
                continue
            by_cat[lab] = {
                "n": n,
                "any_lien_pct": round(float(g["has_lien"].mean() * 100.0), 2),
                "same_siren_lien_pct": round(float(g["lien_same_siren"].mean() * 100.0), 2),
                "transfert_siege_pct": round(float(g["lien_transfert"].mean() * 100.0), 2),
                "diff_siren_lien_pct": round(float(g["lien_diff_siren"].mean() * 100.0), 2),
                "diff_siren_continuite_pct": round(float(g["lien_diff_cont"].mean() * 100.0), 2),
            }

        # Reverse recall: among closed units WITH an official INSEE succession link, how did our rules classify them?
        closed = sub[sub["exit_type"] > 0]
        off_move = closed[closed["lien_same_siren"]]
        off_hand = closed[closed["lien_diff_siren"]]
        off_hand_cont = closed[closed["lien_diff_cont"]]

        # Sensitivity on 3y economic survival if official INSEE LiensSuccession also exempts missed moves/handovers
        # (and conversely if ONLY official LiensSuccession moves/handovers are exempted)
        s3_strict = float(sub["surv_3y_strict"].mean() * 100.0)
        s3_econ = float(sub["surv_3y_econ"].mean() * 100.0)
        # Union: our rules OR official INSEE succession link
        s3_union = float(((sub["surv_3y_econ"] == 1) | sub["has_lien"]).mean() * 100.0)
        # Official LiensSuccession ONLY (ignoring our address/timing heuristics)
        s3_liens_only = float(((sub["surv_3y_strict"] == 1) | sub["has_lien"]).mean() * 100.0)

        out[form_name] = {
            "n_total": int(len(sub)),
            "n_closed": int(len(closed)),
            "by_exit_type": by_cat,
            "recall_of_official_insee_links": {
                "official_same_siren_moves_n": int(len(off_move)),
                "caught_as_move_pct": round(float((off_move["exit_type"] == 2).mean() * 100.0), 1) if len(off_move) else None,
                "caught_as_move_or_handover_pct": round(float(off_move["exit_type"].isin([2, 3]).mean() * 100.0), 1) if len(off_move) else None,
                "official_diff_siren_links_n": int(len(off_hand)),
                "diff_siren_caught_as_handover_pct": round(float((off_hand["exit_type"] == 3).mean() * 100.0), 1) if len(off_hand) else None,
                "official_diff_siren_continuite_n": int(len(off_hand_cont)),
                "continuite_caught_as_handover_pct": round(float((off_hand_cont["exit_type"] == 3).mean() * 100.0), 1) if len(off_hand_cont) else None,
            },
            "surv_3y_sensitivity_pct": {
                "strict_siret": round(s3_strict, 2),
                "current_econ_rules": round(s3_econ, 2),
                "official_liens_only": round(s3_liens_only, 2),
                "union_rules_or_liens": round(s3_union, 2),
                "delta_union_minus_current_pp": round(s3_union - s3_econ, 2),
            },
        }
    return out


def _sample_bodacc_sole_traders(coh_map: dict[str, pd.DataFrame]) -> dict:
    """Check BODACC coverage on a stratified sample of sole traders (non-personal fields only)."""
    rng = np.random.default_rng(42)
    res = {}
    for study, coh in coh_map.items():
        sole = coh[coh["is_company"] == 0].copy()
        sole["siren"] = sole["siret"].astype(str).str[:9]
        sample_rows = []
        for et in (1, 2, 3):
            g = sole[sole["exit_type"] == et].drop_duplicates("siren")
            k = min(40, len(g))
            if k > 0:
                idx = rng.choice(len(g), size=k, replace=False)
                sample_rows.append(g.iloc[idx][["siren", "exit_type"]])
        samp = pd.concat(sample_rows, ignore_index=True)
        sirens = samp["siren"].unique().tolist()
        hits = {}
        for i in range(0, len(sirens), 40):
            batch = sirens[i : i + 40]
            in_list = ",".join(f"'{s}'" for s in batch)
            params = urllib.parse.urlencode({
                "select": "registre,familleavis",
                "where": f"registre in ({in_list})",
                "limit": 100,
            })
            url = f"{BODACC_API}?{params}"
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "100horizon-research/1.0"})
                with urllib.request.urlopen(req, timeout=20) as resp:
                    rows = json.loads(resp.read().decode("utf-8")).get("results", [])
                for r in rows:
                    regs = r.get("registre") or []
                    if isinstance(regs, str):
                        regs = [regs]
                    for rg in regs:
                        s9 = "".join(ch for ch in str(rg) if ch.isdigit())[:9]
                        if len(s9) == 9:
                            hits.setdefault(s9, set()).add(str(r.get("familleavis", "")))
            except Exception:
                pass
        by_et = {}
        for et in (1, 2, 3):
            g = samp[samp["exit_type"] == et]
            n = int(len(g))
            any_b = sum(1 for s in g["siren"] if s in hits)
            vente = sum(1 for s in g["siren"] if "vente" in hits.get(s, set()))
            coll = sum(1 for s in g["siren"] if "collective" in hits.get(s, set()))
            rad = sum(1 for s in g["siren"] if "radiation" in hits.get(s, set()))
            by_et[EXIT_LABELS[et]] = {
                "n_sampled": n,
                "any_bodacc_pct": round(any_b / max(n, 1) * 100.0, 1),
                "vente_pct": round(vente / max(n, 1) * 100.0, 1),
                "collective_pct": round(coll / max(n, 1) * 100.0, 1),
                "radiation_pct": round(rad / max(n, 1) * 100.0, 1),
            }
        res[study] = by_et
    return res


def main() -> None:
    liens = pd.read_parquet(LIENS_PATH)
    liens["pred_siret"] = liens["siretEtablissementPredecesseur"].astype(str)
    liens["succ_siret"] = liens["siretEtablissementSuccesseur"].astype(str)
    liens["same_siren"] = liens["pred_siret"].str[:9] == liens["succ_siret"].str[:9]
    liens["diff_siren"] = ~liens["same_siren"]
    liens["transfert"] = liens["transfertSiege"].astype(str).str.lower() == "true"
    liens["continuite"] = liens["continuiteEconomique"].astype(str).str.lower() == "true"
    liens["diff_cont"] = liens["diff_siren"] & liens["continuite"]

    liens_pred = (
        liens.groupby("pred_siret", as_index=False)
        .agg(
            lien_same_siren=("same_siren", "any"),
            lien_transfert=("transfert", "any"),
            lien_diff_siren=("diff_siren", "any"),
            lien_diff_cont=("diff_cont", "any"),
        )
    )
    liens_pred["has_lien"] = True

    cohorts = {}
    out = {
        "source_insee": "StockEtablissementLiensSuccession (01 Dec 2026, Licence Ouverte 2.0, filtered to 96.02A/96.02B/85.53Z)",
        "n_liens_rows_3naf": int(len(liens)),
        "inpi_rne_access": {
            "registre_national_entreprises_api": "HTTP 401 Unauthorized (requires registered INPI account + OAuth Bearer token)",
            "data_inpi_api": "HTTP 403 Forbidden",
            "api_recherche_entreprises": "Open without auth, but official docs explicitly exclude predecessor/successor links and non-diffusible sole traders",
            "data_gouv_bulk_rne": "No open unauthenticated bulk RNE dataset published on data.gouv.fr",
        },
        "studies": {},
    }
    for study in ("hair", "beauty", "driving"):
        print(f"Validating {study} against INSEE LiensSuccession...", flush=True)
        coh = _load_study_cohort(study)
        cohorts[study] = coh
        st = _eval_liens(coh, liens_pred)
        out["studies"][study] = st
        s_tr = st["sole_trader"]
        print(f"  {study} SOLE TRADERS (n={s_tr['n_total']}, closed={s_tr['n_closed']}):")
        for k, v in s_tr["by_exit_type"].items():
            print(f"    {k:24s} (n={v['n']:6d}): any_lien={v['any_lien_pct']:5.1f}% | same_siren={v['same_siren_lien_pct']:5.1f}% | transfert={v['transfert_siege_pct']:5.1f}% | diff_siren={v['diff_siren_lien_pct']:5.1f}% (cont={v['diff_siren_continuite_pct']:5.1f}%)")
        print("    Recall:", s_tr["recall_of_official_insee_links"])
        print("    3y surv sensitivity:", s_tr["surv_3y_sensitivity_pct"])

    print("Sampling BODACC sole-trader coverage (n=120/study, non-personal fields only)...", flush=True)
    out["bodacc_sole_trader_sample"] = _sample_bodacc_sole_traders(cohorts)
    for study, bd in out["bodacc_sole_trader_sample"].items():
        print(f"  BODACC sole traders ({study}):", bd)

    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    print(f"Saved {OUT_JSON}")


if __name__ == "__main__":
    main()
