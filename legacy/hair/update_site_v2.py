"""Export v2 survival, BODACC, spatial/NB2 econometrics, Bresnahan-Reiss v2, and backtested
ranking + sub-city sector summaries into site/data.json (preserving all existing keys)."""

from __future__ import annotations

import json
import os

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE_DATA = os.path.join(REPO, "site", "data.json")


def main() -> None:
    d = json.load(open(SITE_DATA))
    surv = json.load(open(os.path.join(REPO, "data/derived/survival/survival_results.json")))
    csum = json.load(open(os.path.join(REPO, "data/derived/survival/cohort_summary.json")))
    bod = json.load(open(os.path.join(REPO, "data/derived/survival/bodacc_validation.json")))
    m2 = json.load(open(os.path.join(REPO, "data/derived/model/model_v2_results.json")))
    br2 = json.load(open(os.path.join(REPO, "data/derived/model/br_v2_results.json")))
    rk2 = json.load(open(os.path.join(REPO, "data/derived/analysis/rank_v2.json")))

    rm = surv["segments"]["rm_salons"]
    co = surv["segments"]["companies_shops"]
    hm = surv["segments"]["rm_home"]
    mb = surv["segments"]["men_barbers"]

    # Build compact client-ready v2 summary block (aggregates only, zero personal data)
    v2 = {
        "cohort": {
            "n_total": csum["n_cohort"],
            "censor_date": csum["censor_date"],
            "exits": csum["exit_type_counts"],
            "bodacc": bod["by_exit_type"],
        },
        "survival_ablation": [
            {
                "label": "Historical commune failure rate",
                "rm_auc": rm["ablation_3y_econ"]["B1_hist_commune_only"]["auc"],
                "co_auc": co["ablation_3y_econ"]["B1_hist_commune_only"]["auc"],
                "home_auc": hm["ablation_3y_econ"]["B1_hist_commune_only"]["auc"],
                "rm_lift": rm["ablation_3y_econ"]["B1_hist_commune_only"]["lift_pp"],
            },
            {
                "label": "Commune macro features only",
                "rm_auc": rm["ablation_3y_econ"]["L1_commune_only"]["auc"],
                "co_auc": co["ablation_3y_econ"]["L1_commune_only"]["auc"],
                "home_auc": hm["ablation_3y_econ"]["L1_commune_only"]["auc"],
                "rm_lift": rm["ablation_3y_econ"]["L1_commune_only"]["lift_pp"],
            },
            {
                "label": "Street micro-location only (200 m–1 km)",
                "rm_auc": rm["ablation_3y_econ"]["L2b_street_with_reprise"]["auc"],
                "co_auc": co["ablation_3y_econ"]["L2b_street_with_reprise"]["auc"],
                "home_auc": hm["ablation_3y_econ"]["L2b_street_with_reprise"]["auc"],
                "rm_lift": rm["ablation_3y_econ"]["L2b_street_with_reprise"]["lift_pp"],
            },
            {
                "label": "All address location (no firm structure)",
                "rm_auc": rm["ablation_3y_econ"]["L3_all_location_no_firm"]["auc"],
                "co_auc": co["ablation_3y_econ"]["L3_all_location_no_firm"]["auc"],
                "home_auc": hm["ablation_3y_econ"]["L3_all_location_no_firm"]["auc"],
                "rm_lift": rm["ablation_3y_econ"]["L3_all_location_no_firm"]["lift_pp"],
            },
            {
                "label": "Firm structure at founding only",
                "rm_auc": rm["ablation_3y_econ"]["F0_firm_only"]["auc"],
                "co_auc": co["ablation_3y_econ"]["F0_firm_only"]["auc"],
                "home_auc": hm["ablation_3y_econ"]["F0_firm_only"]["auc"],
                "rm_lift": rm["ablation_3y_econ"]["F0_firm_only"]["lift_pp"],
            },
            {
                "label": "Full linear model (Firm + Street + Commune)",
                "rm_auc": rm["ablation_3y_econ"]["F4_full_linear"]["auc"],
                "co_auc": co["ablation_3y_econ"]["F4_full_linear"]["auc"],
                "home_auc": hm["ablation_3y_econ"]["F4_full_linear"]["auc"],
                "rm_lift": rm["ablation_3y_econ"]["F4_full_linear"]["lift_pp"],
            },
            {
                "label": "Full gradient boosting (LightGBM)",
                "rm_auc": rm["ablation_3y_econ"]["F5_full_lgbm"]["auc"],
                "co_auc": co["ablation_3y_econ"]["F5_full_lgbm"]["auc"],
                "home_auc": hm["ablation_3y_econ"]["F5_full_lgbm"]["auc"],
                "rm_lift": rm["ablation_3y_econ"]["F5_full_lgbm"]["lift_pp"],
            },
        ],
        "rm_calibration": rm["ablation_3y_econ"]["F4_full_linear"]["calibration"],
        "rm_by_year": rm["ablation_3y_econ"]["F4_full_linear"]["by_test_year"],
        "rm_competing_auc": rm["competing_risks"]["oos_3y_cif_auc"],
        "survival_drivers": [
            {"name": "SARL / EURL (vs sole trader)", "seg": "Physical salons", "or": 3.16, "pp": "+5.6 pp", "p": "< 0.001"},
            {"name": "SAS / SASU (vs sole trader)", "seg": "Physical salons", "or": 3.20, "pp": "+5.6 pp", "p": "< 0.001"},
            {"name": "Commercial sign on storefront", "seg": "Companies", "or": 1.48, "pp": "+1.4 pp", "p": "< 0.001"},
            {"name": "Dominant town within 10 km", "seg": "Physical salons", "or": 1.50, "pp": "+1.9 pp", "p": "< 0.001"},
            {"name": "Retail shops within 200 m (25th→75th)", "seg": "Companies", "or": 1.67, "pp": "+1.9 pp", "p": "0.017"},
            {"name": "Managers within 10 km (25th→75th)", "seg": "Companies", "or": 1.50, "pp": "+1.5 pp", "p": "0.021"},
            {"name": "Premises takeover (reprise)", "seg": "Physical salons", "or": 1.20, "pp": "+0.9 pp", "p": "0.049"},
            {"name": "Bakeries within 200 m (25th→75th)", "seg": "Men's barbers", "or": 2.80, "pp": "+7.1 pp", "p": "0.010"},
            {"name": "Salon competitors 100–300 m (25th→75th)", "seg": "Physical salons", "or": 0.57, "pp": "−2.7 pp", "p": "0.019"},
            {"name": "Larger city population (25th→75th)", "seg": "Physical salons", "or": 0.62, "pp": "−2.2 pp", "p": "0.002"},
            {"name": "Secondary branch (vs standalone)", "seg": "Companies", "or": 0.44, "pp": "−3.0 pp", "p": "< 0.001"},
            {"name": "Density-model 'room' residual", "seg": "All salons", "or": 1.00, "pp": "0.0 pp", "p": "n.s. (r=0.00)"},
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
            "isolated_lambda1": 0.146,
            "isolated_s1": 452,
            "isolated_s2": 866,
            "isolated_s5": 848,
            "isolated_s5_s1": "1.87 (95% CI 1.19–3.57)",
            "suburban_per_shop": "1,120–1,275 (λ₁ = 0.00)",
            "barber_s1": 7477,
            "barber_s1_men2064": 1899,
            "barber_s2_per": 8364,
            "barber_s3_per": 10638,
        },
        "backtest": rk2["historical_backtest"]["strategies"],
        "toulouse_sectors": [s for s in rk2["subcity_sectors_31"] if s["city"] == "Toulouse"],
        "top15_v2": rk2["ranking_141"][:15],
        "top10_non_paris_v2": [x for x in rk2["ranking_141"] if not str(x["c"]).startswith("751")][:10],
    }

    d["v2"] = v2
    with open(SITE_DATA, "w") as f:
        json.dump(d, f, separators=(",", ":"), ensure_ascii=False)
    print(f"Updated {SITE_DATA} ({os.path.getsize(SITE_DATA)/1e6:.2f} MB) with v2 survival, BODACC, spatial, BR v2, backtest, and Toulouse sectors.")


if __name__ == "__main__":
    main()
