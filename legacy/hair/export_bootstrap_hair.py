"""Idempotently export Hair's département-clustered bootstrap 80% rank intervals into site/data.json and site/index.html.

Keeps Hair's existing `rank_p10`–`rank_p90` (3,000 random weightings on fixed data) explicitly separate
from `boot_p10`–`boot_p90` (200 département-resampled refits of the full model, shrinkage, and scores).

Run from the repo root after `analysis/edit_v2_plain.py`:
  python3 analysis/export_bootstrap_hair.py
"""

from __future__ import annotations

import json
import os

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE_DATA = os.path.join(REPO, "site/data.json")
SITE_HTML = os.path.join(REPO, "site/index.html")
BOOT_JSON = os.path.join(REPO, "data/derived/rank_bootstrap.json")


def main() -> None:
    boot = json.load(open(BOOT_JSON, encoding="utf-8"))["hair"]
    by_id = boot["by_id"]

    d = json.load(open(SITE_DATA, encoding="utf-8"))
    for row in d["rank"]:
        cid = str(row["c"])
        b = by_id[cid]
        row["boot_p10"] = int(b["boot_p10"])
        row["boot_p90"] = int(b["boot_p90"])
        row["boot_top20_pct"] = float(b["top20_pct"])

    d.setdefault("v2", {})["rank_bootstrap"] = {
        "n_boot": 200,
        "n_top10_stay_top20_in_80pct": int(boot["n_top10_stay_top20_in_80pct"]),
        "median_80pct_width_top30": float(boot["median_80pct_width_top30"]),
    }

    with open(SITE_DATA, "w", encoding="utf-8") as f:
        json.dump(d, f, separators=(",", ":"), ensure_ascii=False)

    html = open(SITE_HTML, encoding="utf-8").read()

    # 1. Plain-English paragraph distinguishing Weight range vs Model range (unified wording across all 3 sites)
    new_p = (
        "Weights are a judgement call, so we re-ran the ranking with 3,000 random sets of weights "
        "(<b>Weight range (80%)</b>: depends on weights — where a town lands 8 times out of 10 as priorities shift). "
        "Separately, to measure uncertainty in the estimated model, we re-fitted the entire model and shrinkage on 200 resamples of French départements "
        "(<b>Model range (80%)</b>: depends on which départements trained the model — not uncertainty in each town's own counts; all "
        f"{boot['n_top10_stay_top20_in_80pct']} of today's top 10 stay in the top 20 in at least 8 out of 10 resamples). "
        "Weight choices move ranks roughly three times more than regional training-sample variation does."
    )
    for old_p in (
        (
            "Weights are a judgement call, so we re-ran the ranking with 3,000 random sets of weights. "
            "The order below is each town's average position across all of them, with the range it lands in 8 times out of 10."
        ),
        (
            "Weights are a judgement call, so we re-ran the ranking with 3,000 random sets of weights "
            "(<b>Weight range</b>: where a town lands 8 times out of 10 as priorities shift). "
            "Separately, to test sampling uncertainty, we re-fitted the entire model and shrinkage on 200 resamples of French départements "
            "(<b>Data range</b>: 80% rank interval; all "
            f"{boot['n_top10_stay_top20_in_80pct']} of today's top 10 stay in the top 20 in at least 8 out of 10 resamples). "
            "Weight choices move ranks roughly three times more than regional sampling does."
        ),
    ):
        if old_p in html:
            html = html.replace(old_p, new_p, 1)

    # 2. City-profile detail table row: unified Weight range / Model range labels
    new_kv = (
        "row('Weight range (80%, depends on weights)','#'+x.rank_p10+'–'+x.rank_p90)+"
        "row('Model range (80%, depends on training départements)','#'+x.boot_p10+'–'+x.boot_p90)"
    )
    for old_kv in (
        "row('Rank range (8 in 10 weightings)','#'+x.rank_p10+'–'+x.rank_p90)",
        (
            "row('Weight range (8 in 10 weightings)','#'+x.rank_p10+'–'+x.rank_p90)+"
            "row('Data range (80%, resampled départements)','#'+x.boot_p10+'–'+x.boot_p90)"
        ),
    ):
        if old_kv in html:
            html = html.replace(old_kv, new_kv, 1)

    # 3. Full ranking table (#rankT): show Weight range (80%) and Model range (80%) columns
    old_rrow = (
        "'</td><td class=\"n\">'+x.rank_p10+'–'+x.rank_p90+'</td><td class=\"n\">'+f1(x.dens)"
    )
    new_rrow = (
        "'</td><td class=\"n\">'+x.rank_p10+'–'+x.rank_p90+"
        "'</td><td class=\"n\">'+x.boot_p10+'–'+x.boot_p90+'</td><td class=\"n\">'+f1(x.dens)"
    )
    if old_rrow in html:
        html = html.replace(old_rrow, new_rrow, 1)

    new_thead = (
        "<thead><tr><th class=\"n\">#</th><th>City</th><th class=\"n\">Weight range (80%)</th>"
        "<th class=\"n\">Model range (80%)</th><th class=\"n\">Salons /10k actual / expected</th>"
    )
    for old_thead in (
        "<thead><tr><th class=\"n\">#</th><th>City</th><th class=\"n\">Range</th><th class=\"n\">Salons /10k actual / expected</th>",
        "<thead><tr><th class=\"n\">#</th><th>City</th><th class=\"n\">Weight range</th><th class=\"n\">Data range (80%)</th><th class=\"n\">Salons /10k actual / expected</th>",
    ):
        if old_thead in html:
            html = html.replace(old_thead, new_thead, 1)

    html = html.replace('<td colspan="10" class="mute small">…</td>', '<td colspan="11" class="mute small">…</td>', 1)

    # 4. Mission 1 Claims Register fixes (all verified against backing scripts)
    claim_fixes = [
        # L140: stale "next step is a survival model" (already built in Section 13)
        (
            "and why the next step is a survival model.",
            "and why Section 13 models survival directly.",
        ),
        # L159: rates are shrunk toward national / 141-market average, not a model prediction
        (
            "Rates from a town with only 30 salons are noisy, so each one is pulled toward the national or predicted value, more strongly when the town is small.",
            "Rates from a town with only 30 salons are noisy, so each one is pulled toward the national or 141-market average, more strongly when the town is small.",
        ),
        # L213: 51% = 5-fold GroupKFold by département; 50% = 96-fold leave-one-département-out
        (
            "each département is hidden in turn, the model is fitted on the others, then it predicts the hidden one",
            "each département or group of départements is hidden in turn, the model is fitted on the others, then it predicts the hidden ones (51% in 5-fold département splits, 50% leaving one département out at a time)",
        ),
        # L260: clarify 54% is Universal Kriging of training-département spatial residuals (never hidden towns' salons)
        (
            "A clean version, using neighbouring towns' people, jobs and high streets instead, reaches 54% (below).",
            "A clean spatial check (Universal Kriging of training-département residuals only, never looking at hidden towns' salons) reaches 54% (below).",
        ),
        # L303: false claim that immigrant share was not tested (2022 IRIS immigrant share IS in the model)
        (
            "<li><b>Origin and nationality.</b> Barbershop demand is strong in some communities, so the share of immigrant residents would likely matter. INSEE publishes it for 2023, but only as file downloads we could not reach here.</li>",
            "<li><b>Origin and nationality.</b> We include the 2022 IRIS immigrant share in the commune model, but finer country-of-origin or street-level breakdowns are not available in the public commune files.</li>",
        ),
        # L319: growth uses 2019 and 2022 legal populations (harmonised), not 2016 and 2022
        (
            "<b>Population growth:</b> legal populations 2016 and 2022 from successive commune references.",
            "<b>Population growth:</b> legal populations 2019 and 2022 on current commune boundaries.",
        ),
        # L321: false legacy shrinkage & R² description (actual code: rank_arr_fix.py uses K=30 national surv, K=150 141-market mean, 15-var model)
        (
            "<li><b>Ranking method:</b> six standardised factors capped at ±2, closure rates shrunk toward a model prediction with weight salons/(salons+60), log income, 3,000 Dirichlet weightings for robustness; growth computed on 2019 and 2022 legal populations on current boundaries. Density model R² 0.66 across 95 cities with student data.</li>",
            "<li><b>Ranking method:</b> six standardised factors capped at ±2; 3-year economic survival shrunk toward the national rate with weight cohort/(cohort+30); 5-year and 12-month closure and net-growth rates shrunk toward the 141-market mean with weight shops/(shops+150); log income; 3,000 Dirichlet weightings for weight sensitivity (<b>Weight range</b>) and 200 département-resampled refits for model-estimation uncertainty (<b>Model range</b>); population growth on 2019 and 2022 legal populations on current boundaries. Room comes from the 15-variable commune density model (50% LODO / 51% 5-fold OOS R² on 2,198 towns; 83% OOS on the 141 markets).</li>",
        ),
        # Mission 2: Hair backtest now uses strictly pre-2019 vintage INSEE RP 2019, Logement 2017, Filosofi 2018 & SIRENE < 2019-01-01
        (
            'We rebuilt each ranking with only what was known on 1 January 2019, including a "room" model refitted on 2019 salon counts (income and age come from 2023 figures, which change slowly),',
            'We rebuilt each ranking with only what was known on 1 January 2019 — 2019 salon and high-street counts, 2019 census demographics, 2017 housing shares and 2018 Filosofi income — including a "room" model refitted strictly on 2019 data,',
        ),
    ]
    for old_s, new_s in claim_fixes:
        if old_s in html:
            html = html.replace(old_s, new_s, 1)

    with open(SITE_HTML, "w", encoding="utf-8") as f:
        f.write(html)
    print(
        f"Exported Hair bootstrap intervals & Mission 1 claim fixes to site/data.json & site/index.html "
        f"(top10->top20 >=80%: {boot['n_top10_stay_top20_in_80pct']}/10)."
    )


if __name__ == "__main__":
    main()
