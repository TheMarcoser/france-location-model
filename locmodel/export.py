"""Study build dispatcher and NUMBERS.md ledger verifier (`locmodel.export`)."""

from __future__ import annotations

import json
import os
import sys

from locmodel import REPO_ROOT
from locmodel.config import load_config


def build_study(study: str, *, fast: bool = False) -> dict:
    cfg = load_config(study)
    if study == "driving":
        from locmodel.studies.driving import build_driving

        return build_driving(cfg, run_full_backtest=not fast)
    if study == "beauty":
        from locmodel.studies.beauty import build_beauty

        return build_beauty(cfg)
    if study == "hair":
        from locmodel.studies.hair import build_hair

        return build_hair(cfg)
    raise ValueError(f"No builder registered for study {study!r}")


def verify_study_ledger(study: str, tol: float = 0.005) -> tuple[bool, list[str]]:
    """Verify a study's built outputs reproduce `docs/review/NUMBERS.md` within ±tol (default ±0.005)."""
    cfg = load_config(study)
    targets: dict[str, float] = cfg.get("ledger_targets", {})
    actual: dict[str, float] = {}

    if study == "driving":
        pg = json.load(open(os.path.join(REPO_ROOT, cfg["paths"]["data_json"]), encoding="utf-8"))
        val = {r["k"]: r["rho"] for r in pg["val"]}
        bt = {(r["target"], r["period"], r["model"]): r["r2"] for r in pg["bt"]}
        auc = {r["set"]: r["auc_logit"] for r in pg["surv"]["auc"]}
        actual = {
            "growth_2019_2026_rho_10plus": val["2019 → May 2026"],
            "growth_2019_2023_rho_10plus": val["2019 → 2023"],
            "growth_2022_2026_rho_10plus": val["2022 → May 2026"],
            "growth_2016_2019_rho_10plus": val["2016 → 2019"],
            "growth_2019_2026_ridge_r2": bt[("a", "2019-2026", "Ridge full")],
            "surv_auc_type_logit": auc["Type only (sole trader vs company)"],
            "surv_auc_town_logit": auc["+ town"],
            "surv_auc_1km_logit": auc["+ town + competitors within 1 km"],
            "surv_company_econ": pg["facts"]["surv_c"],
            "surv_sole_econ": pg["facts"]["surv_s"],
        }
    elif study == "beauty":
        pg = json.load(open(os.path.join(REPO_ROOT, cfg["paths"]["data_json"]), encoding="utf-8"))
        bt = json.load(open(os.path.join(REPO_ROOT, cfg["paths"]["derived_dir"], "backtest.json"), encoding="utf-8"))
        rm = json.load(open(os.path.join(REPO_ROOT, cfg["paths"]["derived_dir"], "rank_meta.json"), encoding="utf-8"))
        sm = json.load(open(os.path.join(REPO_ROOT, cfg["paths"]["derived_dir"], "survival_micro.json"), encoding="utf-8"))
        actual = {
            "density_2019_r2": bt["density_model_2019_r2_lodo"],
            "density_2026_r2": bt["density_model_2026_r2_lodo"],
            "growth_2019_2023_full_r2": bt["outcomes"]["growth"]["r2: + all town covariates directly"],
            "growth_2019_2023_naive_r2": bt["outcomes"]["growth"]["r2: naive: low density (national mean reversion)"],
            "city99_backtest_rho": rm["backtest_99_spearman"],
            "surv_auc_type_logit": sm["business type only"]["auc_logit"],
            "surv_auc_town_logit": sm["+ town features"]["auc_logit"],
            "surv_auc_micro_logit": sm["+ micro-location"]["auc_logit"],
            "n_units": float(pg["n_units"]),
            "n_recommended": float(sum(1 for r in pg["short"] if r["tier"] == "Recommended")),
        }
    elif study == "hair":
        pg = json.load(open(os.path.join(REPO_ROOT, cfg["paths"]["data_json"]), encoding="utf-8"))
        hbt = json.load(open(os.path.join(REPO_ROOT, "data/derived/analysis/backtest_hair_pre2019.json"), encoding="utf-8"))
        bt = pg["v2"]["backtest"]
        actual = {
            "density_2019_lodo_r2": hbt["meta"]["density_lodo_r2_2019_vintage"],
            "our_ranking_top25_surv_pct": bt["legacy_v1_pre2019"]["top25_surv3_econ_pct"],
            "our_ranking_bot25_surv_pct": bt["legacy_v1_pre2019"]["bot25_surv3_econ_pct"],
            "our_ranking_spread_pp": bt["legacy_v1_pre2019"]["spread_surv3_econ_pp"],
            "our_ranking_rho": bt["legacy_v1_pre2019"]["spearman_surv3_econ"]["rho"],
            "room_only_spread_pp": bt["density_room_only_pre2019"]["spread_surv3_econ_pp"],
            "room_only_growth_rho": bt["density_room_only_pre2019"]["spearman_net_growth"]["rho"],
            "shops_2021": float(pg["sirene"]["shops2021"]),
            "shops_2026": float(pg["sirene"]["shops_consistent"]),
        }
    else:
        raise ValueError(f"Unknown study {study!r}")

    msgs = []
    ok = True
    for key, exp in targets.items():
        got = float(actual[key])
        diff = abs(got - float(exp))
        status = "OK" if diff <= tol else "FAIL"
        if status == "FAIL":
            ok = False
        msgs.append(f"[{status}] {study}.{key}: got={got} expected={exp} (diff={diff:.4f}, tol={tol})")

    # Also invoke tools/check_page_numbers.py
    sys.path.insert(0, os.path.join(REPO_ROOT, "tools"))
    import check_page_numbers as cpn  # noqa: E402

    rc = cpn.main()
    if rc != 0:
        ok = False
        msgs.append("[FAIL] tools/check_page_numbers.py returned non-zero")
    else:
        msgs.append("[OK] tools/check_page_numbers.py passed")
    return ok, msgs
