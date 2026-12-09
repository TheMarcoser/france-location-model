"""Automated page-number & source-of-truth verifier across all three sites (Mission 3 Gate).

Executed automatically on every PR and push to `staging` via `.github/workflows/checks.yml`.
Exits non-zero if ANY client-facing number in `site/data.json`, `site_beauty/data.json`,
`site_driving/data.json`, their HTML builds, their `lab.json` files, or `social/posts/legendes.md`
disagrees with its underlying derived source file.

Usage:
  python3 tools/check_page_numbers.py
"""

from __future__ import annotations

import json
import math
import os
import re
import sys

import numpy as np
import pandas as pd

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLM_PARENTS = {"75056", "69123", "13055"}
BANNED_AI_RE = re.compile(r"gemini|openai|chatgpt|anthropic|claude|antigravity|gpt-[0-9]", re.IGNORECASE)


class Checker:
    def __init__(self) -> None:
        self.passed = 0
        self.errors: list[str] = []

    def eq(self, label: str, actual, expected, tol: float | None = None) -> None:
        if tol is not None:
            if actual is None or expected is None:
                if actual != expected:
                    self.errors.append(f"[MISMATCH] {label}: page={actual!r} != src={expected!r}")
                else:
                    self.passed += 1
                return
            a, e = float(actual), float(expected)
            if math.isnan(a) and math.isnan(e):
                self.passed += 1
                return
            if abs(a - e) > tol:
                self.errors.append(f"[MISMATCH] {label}: page={a} != src={e} (tol={tol})")
            else:
                self.passed += 1
        else:
            if actual != expected:
                self.errors.append(f"[MISMATCH] {label}: page={actual!r} != src={expected!r}")
            else:
                self.passed += 1

    def ok(self, label: str, cond: bool, detail: str = "") -> None:
        if not cond:
            self.errors.append(f"[FAIL] {label}" + (f": {detail}" if detail else ""))
        else:
            self.passed += 1


def check_hair(ck: Checker) -> None:
    site = json.load(open(os.path.join(REPO, "site/data.json"), encoding="utf-8"))

    # 1. Ranking matches data/derived/analysis/rank_arr.json (141 markets, zero PLM double-count)
    src_rank = pd.read_json(os.path.join(REPO, "data/derived/analysis/rank_arr.json"), dtype={"c": str})
    page_rank = site["rank"]
    ck.eq("hair.rank.len", len(page_rank), len(src_rank))
    ck.ok("hair.rank.no_plm_parents", {str(r["c"]) for r in page_rank}.isdisjoint(PLM_PARENTS))
    for i in range(min(len(page_rank), len(src_rank))):
        pr = page_rank[i]
        sr = src_rank.iloc[i]
        ck.eq(f"hair.rank[{i}].c", str(pr["c"]), str(sr["c"]))
        ck.eq(f"hair.rank[{i}].robust_rank", int(pr["robust_rank"]), int(sr["robust_rank"]))
        ck.eq(f"hair.rank[{i}].bpe", int(pr["bpe"]), int(sr["bpe"]))
        ck.eq(f"hair.rank[{i}].shops", int(pr["shops"]), int(sr["shops"]))
        ck.eq(f"hair.rank[{i}].ssurv", pr["ssurv"], sr["ssurv"], tol=1e-4)

    # Top-10 cities all have profiles
    top10_names = [r["ville"] for r in page_rank[:10]]
    ck.eq("hair.cities.matches_top10", set(site["cities"].keys()), set(top10_names))

    # 2. National shop stock & stock identity from universe_9602A.parquet
    u = pd.read_parquet(os.path.join(REPO, "data/derived/survival/universe_9602A.parquet"))
    u["closed"] = u["clo"].notna()
    ph = u[(u["is_company"] == 1) | (u["place_rm"] == "salon")]
    S, Y5 = pd.Timestamp("2026-05-01"), pd.Timestamp("2021-05-01")
    s21 = int(((ph["cre"] < Y5) & (~ph["closed"] | (ph["clo"] >= Y5))).sum())
    s26 = int(((ph["cre"] < S) & ~ph["closed"]).sum())
    op5 = int(((ph["cre"] >= Y5) & (ph["cre"] < S)).sum())
    cl5 = int((ph["closed"] & (ph["clo"] >= Y5) & (ph["clo"] < S)).sum())
    sn = site["sirene"]
    ck.eq("hair.sirene.shops2021", sn["shops2021"], s21)
    ck.eq("hair.sirene.shops_consistent", sn["shops_consistent"], s26)
    ck.eq("hair.sirene.shops_open5", sn["shops_open5"], op5)
    ck.eq("hair.sirene.shops_close5", sn["shops_close5"], cl5)
    ck.eq("hair.sirene.stock_identity", s21 + op5 - cl5, s26)

    # 3. 3-year economic survival by type from survival/cohort.parquet
    c = pd.read_parquet(
        os.path.join(REPO, "data/derived/survival/cohort.parquet"),
        columns=["open_year", "surv_3y_econ", "is_company", "place_rm", "clientele"],
    )
    k = c[c["open_year"] >= 2019]
    pct = lambda g: round(float(g["surv_3y_econ"].mean()) * 100.0, 1)
    expected_surv = {
        "all": pct(k),
        "shop": pct(k[(k["is_company"] == 1) | (k["place_rm"] == "salon")]),
        "home": pct(k[(k["is_company"] == 0) & (k["place_rm"] == "home")]),
        "men": pct(k[k["clientele"] == "men"]),
        "company": pct(k[k["is_company"] == 1]),
        "sole": pct(k[k["is_company"] == 0]),
    }
    for gk, gv in expected_surv.items():
        ck.eq(f"hair.sirene.surv.{gk}", sn["surv"][gk], gv, tol=0.05)

    # 4. v2 spatial metrics match data/derived/model/model_v2_results.json
    m2 = json.load(open(os.path.join(REPO, "data/derived/model/model_v2_results.json"), encoding="utf-8"))
    sv2 = site["v2"]["spatial_v2"]
    bpe_m2 = m2["dvs"]["bpe"]
    ck.eq("hair.v2.bpe_lodo_ols", sv2["bpe_lodo_ols"], bpe_m2["ols_cv_summary"]["lodo_dep_96fold"], tol=0.001)
    ck.eq("hair.v2.bpe_lodo_krig", sv2["bpe_lodo_krig"], bpe_m2["multilevel_and_kriging"]["universal_kriging"]["oos_lodo"], tol=0.001)
    ck.eq("hair.v2.bpe_wf5_krig", sv2["bpe_wf5_krig"], bpe_m2["multilevel_and_kriging"]["universal_kriging"]["oos_wf5"], tol=0.001)

    # 5. v2 backtest matches data/derived/analysis/rank_v2.json
    rv2 = json.load(open(os.path.join(REPO, "data/derived/analysis/rank_v2.json"), encoding="utf-8"))
    bt_src = rv2["historical_backtest"]["strategies"]
    bt_pg = site["v2"]["backtest"]
    for key in ("legacy_v1_pre2019", "upgraded_v2_pre2019", "density_room_only_pre2019"):
        ck.eq(f"hair.v2.backtest.{key}.spread", bt_pg[key]["spread_surv3_econ_pp"], bt_src[key]["spread_surv3_econ_pp"], tol=0.01)
        ck.eq(f"hair.v2.backtest.{key}.rho", bt_pg[key]["spearman_surv3_econ"]["rho"], bt_src[key]["spearman_surv3_econ"]["rho"], tol=0.001)

    # 6. v2 survival ablation matches data/derived/survival/survival_results.json
    sr_v2 = json.load(open(os.path.join(REPO, "data/derived/survival/survival_results.json"), encoding="utf-8"))
    rm_ab = sr_v2["segments"]["rm_salons"]["ablation_3y_econ"]
    ab_order = [
        "B1_hist_commune_only", "L1_commune_only", "L2b_street_with_reprise",
        "L3_all_location_no_firm", "F0_firm_only", "F4_full_linear", "F5_full_lgbm",
    ]
    for row_pg, mk in zip(site["v2"]["survival_ablation"], ab_order):
        ck.eq(f"hair.v2.ablation.{mk}", row_pg["rm_auc"], rm_ab[mk]["auc"], tol=0.0005)

    # 7. Social post headline figures match site/data.json
    leg = open(os.path.join(REPO, "social/posts/legendes.md"), encoding="utf-8").read()
    ck.ok("social.legendes.95049", f"{site['tot']['s']:,}".replace(",", " ") in leg, "95 049 missing")
    ck.ok("social.legendes.719", str(site["tot"]["rps"]) in leg, "719 missing")
    o12 = sum(v.get("o", 0) for v in site["villes"])
    c12 = sum(v.get("f", 0) for v in site["villes"])
    ck.ok("social.legendes.open12", f"{o12:,}".replace(",", " ") in leg, f"{o12} missing")
    ck.ok("social.legendes.close12", f"{c12:,}".replace(",", " ") in leg, f"{c12} missing")
    med_fr = int(site["fonds"][0]["prix_median_eur"])
    ck.ok("social.legendes.fonds45k", f"{med_fr:,}".replace(",", " ") in leg, f"{med_fr} missing")


def check_beauty(ck: Checker) -> None:
    d_dir = os.path.join(REPO, "data/derived/beauty")
    raw_json = open(os.path.join(REPO, "site_beauty/data.json"), encoding="utf-8").read()
    page = json.loads(raw_json)
    html = open(os.path.join(REPO, "site_beauty/index.html"), encoding="utf-8").read()

    # 1. HTML embeds exact data.json
    ck.ok("beauty.html.embeds_data_json", raw_json in html, "site_beauty/index.html is stale relative to site_beauty/data.json")

    # 2. Flows & last12
    f = json.load(open(os.path.join(d_dir, "flows.json"), encoding="utf-8"))
    ck.eq("beauty.last12", page["last12"], f["last_12_months"])
    ck.eq("beauty.flows.len", len(page["flows"]), len(f["by_year"]))

    # 3. Survival table (economic survival, zero employer leak, apples-to-apples Hair comparison)
    cr = json.load(open(os.path.join(d_dir, "competing_risks.json"), encoding="utf-8"))["groups"]
    hc = pd.read_parquet(
        os.path.join(REPO, "data/derived/survival/cohort.parquet"),
        columns=["place_rm", "is_company", "elig_5y", "surv_3y_econ", "surv_5y_econ"],
    )
    h_masks = {
        "all": hc.index == hc.index,
        "shop": hc["place_rm"] == "salon",
        "home": hc["place_rm"] == "home",
        "company": hc["is_company"] == 1,
        "sole_trader": hc["is_company"] == 0,
    }
    expected_keys = ["all", "shop", "home", "company", "sole_trader"]
    ck.eq("beauty.surv.row_count", len(page["surv"]), len(expected_keys))
    ck.ok("beauty.surv.no_employer_leak", all("employer" not in r["g"].lower() and "staff" not in r["g"].lower() for r in page["surv"]))
    for row, key in zip(page["surv"], expected_keys):
        ck.eq(f"beauty.surv.{key}.b3", row["b3"], cr[key]["surv_3y_econ_pct"], tol=0.05)
        ck.eq(f"beauty.surv.{key}.b5", row["b5"], cr[key]["surv_5y_econ_pct"], tol=0.05)
        ck.eq(f"beauty.surv.{key}.n", row["n"], cr[key]["n"])
        hm = hc[h_masks[key]]
        hm5 = hm[hm["elig_5y"] == 1]
        ck.eq(f"beauty.surv.{key}.a3", row["a3"], round(float(hm["surv_3y_econ"].mean() * 100), 1), tol=0.05)
        ck.eq(f"beauty.surv.{key}.a5", row["a5"], round(float(hm5["surv_5y_econ"].mean() * 100), 1), tol=0.05)

    # 4. Models (v0, v1), backtest, survival_micro
    v0 = json.load(open(os.path.join(d_dir, "model_v0.json"), encoding="utf-8"))
    v1 = json.load(open(os.path.join(d_dir, "model_v1.json"), encoding="utf-8"))
    bt = json.load(open(os.path.join(d_dir, "backtest.json"), encoding="utf-8"))
    sm = json.load(open(os.path.join(d_dir, "survival_micro.json"), encoding="utf-8"))
    ck.eq("beauty.r2.pop", page["r2"][0]["s"], v0["pop only"]["r2_oos"], tol=1e-4)
    ck.eq("beauty.r2.full", page["r2"][2]["s"], v1["sirene"]["r2_full"], tol=1e-4)
    ck.eq("beauty.base.full_growth", page["base"][3]["v"], bt["outcomes"]["growth"]["r2: + all town covariates directly"], tol=1e-4)
    ck.eq("beauty.micro.n_train", page["micro"]["n_train"], sm["n_train"])
    ck.eq("beauty.micro.n_test", page["micro"]["n_test"], sm["n_test"])
    for k in ("business type only", "+ town features", "+ micro-location"):
        ck.eq(f"beauty.micro.auc.{k}", page["micro"]["auc"][k], sm[k]["auc_logit"], tol=1e-4)
        ck.eq(f"beauty.micro.auc_gb.{k}", page["micro"]["auc_gb"][k], sm[k]["auc_boosting"], tol=1e-4)
    ck.eq("beauty.micro.town_deciles", page["micro"]["town_deciles"], bt["outcomes"]["surv3"]["deciles_gap_low_to_high"])
    ck.eq("beauty.micro.dose", page["micro"]["dose"], sm["surv3_by_beauty_within_300m"])

    # 5. Ranking & shortlist
    ru = pd.read_json(os.path.join(d_dir, "rank_units.json"), dtype={"unit": str})
    sh = pd.read_json(os.path.join(d_dir, "shortlist.json"), dtype={"unit": str})
    ck.eq("beauty.n_units", page["n_units"], len(ru))
    ck.ok("beauty.units.no_plm_parents", set(ru["unit"].astype(str)).isdisjoint(PLM_PARENTS))
    for i in range(min(30, len(page["units"]))):
        ck.eq(f"beauty.units[{i}].ville", page["units"][i]["ville"], ru.iloc[i]["ville"])
        ck.eq(f"beauty.units[{i}].forecast_pct", page["units"][i]["forecast_pct"], round(float(ru.iloc[i]["forecast_pct"]), 1), tol=0.05)
    ck.eq("beauty.short.len", len(page["short"]), len(sh))
    for i in range(len(page["short"])):
        ck.eq(f"beauty.short[{i}].ville", page["short"][i]["ville"], sh.iloc[i]["ville"])
        ck.eq(f"beauty.short[{i}].tier", page["short"][i]["tier"], sh.iloc[i]["tier"])
        ck.eq(f"beauty.short[{i}].surv", page["short"][i]["surv"], round(float(sh.iloc[i]["surv"]), 1), tol=0.05)

    # 6. lab.json columns match site_beauty/lab.js
    lab = json.load(open(os.path.join(REPO, "site_beauty/lab.json"), encoding="utf-8"))
    cols = set(lab["cols"])
    required_beauty_lab = {
        "name", "com", "dep_code", "city99", "unit", "pop",
        "lpop", "sh014", "sh1524", "sh65", "sh80", "women", "sh_imm", "sh_nocar", "sh_sec",
        "ljpr", "ltour", "ld_pole50k", "is_top10", "cadres_10", "physio", "hyper", "clothes",
        "transit", "derm", "parttime", "lmed", "pov", "cadres", "ouvriers", "sh_appt", "movers",
        "lrent", "gyms", "perfume", "daytime", "wemp",
        "ret2016", "ret2019", "ret2022", "ret2025", "ret2026",
        "food2016", "food2019", "food2022", "food2025", "food2026",
        "b_2016", "b_2019", "b_2022", "b_2023", "b_2025", "b_2026",
        "h_2016", "h_2019", "h_2022", "h_2025", "h_2026", "bpe", "hair_bpe",
    }
    missing = sorted(required_beauty_lab - cols)
    ck.ok("beauty.lab.columns_complete", not missing, f"missing: {missing}")
    ck.eq("beauty.lab.row_count", len(lab["rows"]), 2198)


def check_driving(ck: Checker) -> None:
    d_dir = os.path.join(REPO, "data/derived/driving")
    raw_json = open(os.path.join(REPO, "site_driving/data.json"), encoding="utf-8").read()
    page = json.loads(raw_json)
    html = open(os.path.join(REPO, "site_driving/index.html"), encoding="utf-8").read()

    # 1. HTML embeds exact data.json
    ck.ok("driving.html.embeds_data_json", raw_json in html, "site_driving/index.html is stale relative to site_driving/data.json")

    # 2. Facts match register_schools.parquet, panel.parquet, survival.json
    S = pd.read_parquet(os.path.join(d_dir, "register_schools.parquet"))
    P = pd.read_parquet(os.path.join(d_dir, "panel.parquet"))
    sv = json.load(open(os.path.join(d_dir, "survival.json"), encoding="utf-8"))
    F = page["facts"]
    ck.eq("driving.facts.reg", F["reg"], int(len(S)))
    ck.eq("driving.facts.reg_online", F["reg_online"], int(S["online"].sum()))
    ck.eq("driving.facts.cand", F["cand"], int(S["b_n1"].sum()))
    pass_exp = round(float((S["b_rate1"] * S["b_n1"]).sum() / S["b_n1"][S["b_rate1"].notna()].sum() * 100), 1)
    ck.eq("driving.facts.pass", F["pass"], pass_exp, tol=0.05)
    ck.eq("driving.facts.a26", F["a26"], int(P["a_2026"].sum()))
    ck.eq("driving.facts.c26", F["c26"], int(P["c_2026"].sum()))
    ck.eq("driving.facts.s26", F["s26"], int(P["s_2026"].sum()))
    ck.eq("driving.facts.surv_c", F["surv_c"], sv["form"][0][1], tol=1e-4)
    ck.eq("driving.facts.surv_s", F["surv_s"], sv["form"][1][1], tol=1e-4)

    # 3. Survival matches survival.json & no register cps look-ahead row
    ck.eq("driving.surv.auc", page["surv"]["auc"], sv["auc"])
    ck.eq("driving.surv.form", page["surv"]["form"], sv["form"])
    ck.eq("driving.surv.dose", page["surv"]["dose"], sv["dose"])
    ck.eq("driving.surv.n", page["surv"]["n"], sv["n"])
    ck.ok("driving.surv.no_register_cps_leak", all("register" not in r["set"].lower() for r in page["surv"]["auc"]))

    # 4. Flows, tournament, backtest
    fl = json.load(open(os.path.join(d_dir, "flows.json"), encoding="utf-8"))
    ck.eq("driving.flows", page["flows"], fl)
    tour = pd.read_csv(os.path.join(d_dir, "model_tournament.csv"))
    ck.eq("driving.tour.len", len(page["tour"]), len(tour))
    bt = json.load(open(os.path.join(d_dir, "backtest.json"), encoding="utf-8"))
    ck.eq("driving.bt.len", len(page["bt"]), len(bt))

    # 5. Ranking & shortlist
    ru = pd.read_json(os.path.join(d_dir, "rank_units.json"), dtype={"com": str})
    sh = pd.read_json(os.path.join(d_dir, "shortlist.json"), dtype={"com": str})
    sm = json.load(open(os.path.join(d_dir, "shortlist_meta.json"), encoding="utf-8"))
    ck.eq("driving.n_units", page["n_units"], len(ru))
    ck.ok("driving.units.no_plm_parents", set(ru["com"].astype(str)).isdisjoint(PLM_PARENTS))
    ck.eq("driving.short_meta", page["short_meta"], sm)
    for i in range(min(30, len(page["units"]))):
        ck.eq(f"driving.units[{i}].name", page["units"][i]["name"], ru.iloc[i]["name"])
        ck.eq(f"driving.units[{i}].forecast_pct", page["units"][i]["forecast_pct"], float(ru.iloc[i]["forecast_pct"]), tol=1e-3)
    for i in range(len(page["short"])):
        ck.eq(f"driving.short[{i}].name", page["short"][i]["name"], sh.iloc[i]["name"])
        ck.eq(f"driving.short[{i}].tier", page["short"][i]["tier"], sh.iloc[i]["tier"])

    # 6. lab.json columns match site_driving/lab.js
    lab = json.load(open(os.path.join(REPO, "site_driving/lab.json"), encoding="utf-8"))
    cols = set(lab["cols"])
    required_driving_lab = {
        "name", "com", "dep_code", "city99", "unit", "pop",
        "lpop", "sh014", "sh1524", "sh65", "sh_imm", "sh_nocar", "sh_sec", "ljpr", "ltour",
        "ld_pole50k", "is_top10", "cadres_10", "sh1519", "unemp", "students15", "lycees",
        "higher", "stations", "transit", "lmed", "apprent", "ftravail", "nb_pop",
        "nb_reg", "nb_a_2026", "nb_c_2026", "nb_bpe_driving_school", "nb_cand",
        "a_2016", "a_2019", "a_2022", "a_2023", "a_2025", "a_2026",
        "c_2016", "c_2019", "c_2022", "c_2023", "c_2025", "c_2026",
        "reg", "bpe", "cand",
    }
    missing = sorted(required_driving_lab - cols)
    ck.ok("driving.lab.columns_complete", not missing, f"missing: {missing}")
    ck.eq("driving.lab.row_count", len(lab["rows"]), 2198)


def check_bootstrap_intervals(ck: Checker) -> None:
    bp = os.path.join(REPO, "data/derived/rank_bootstrap.json")
    ck.ok("bootstrap.artifact_exists", os.path.exists(bp))
    if not os.path.exists(bp):
        return
    rb = json.load(open(bp, encoding="utf-8"))

    # Hair: site/data.json -> rank[*].boot_p10/boot_p90 + v2.rank_bootstrap
    hair_page = json.load(open(os.path.join(REPO, "site/data.json"), encoding="utf-8"))
    hb = rb["hair"]["by_id"]
    ck.eq(
        "hair.boot.top10_stay_top20",
        hair_page["v2"]["rank_bootstrap"]["n_top10_stay_top20_in_80pct"],
        rb["hair"]["n_top10_stay_top20_in_80pct"],
    )
    for i, r in enumerate(hair_page["rank"][:30]):
        b = hb[str(r["c"])]
        ck.eq(f"hair.rank[{i}].boot_p10", r["boot_p10"], b["boot_p10"])
        ck.eq(f"hair.rank[{i}].boot_p90", r["boot_p90"], b["boot_p90"])
        ck.ok(f"hair.rank[{i}].boot_ordered", r["boot_p10"] <= r["boot_p90"])

    # Beauty: site_beauty/data.json -> units[*].b10/b90 + boot.top10_in_top20
    beauty_page = json.load(open(os.path.join(REPO, "site_beauty/data.json"), encoding="utf-8"))
    bb = rb["beauty"]["by_name"]
    ck.eq("beauty.boot.top10_stay_top20", beauty_page["boot"]["top10_in_top20"], rb["beauty"]["n_top10_stay_top20_in_80pct"])
    for i, u in enumerate(beauty_page["units"]):
        b = bb[u["ville"]]
        ck.eq(f"beauty.units[{i}].b10", u["b10"], b["boot_p10"])
        ck.eq(f"beauty.units[{i}].b90", u["b90"], b["boot_p90"])

    # Driving: site_driving/data.json -> units[*].b10/b90 + short[*].b10/b90 + boot
    dr_page = json.load(open(os.path.join(REPO, "site_driving/data.json"), encoding="utf-8"))
    dr_rk = rb["driving_rank"]["by_id"]
    dr_sh = rb["driving_shortlist"]["by_id"]
    ck.eq("driving.boot.rank_top10_stay_top20", dr_page["boot"]["rank_top10_in_top20"], rb["driving_rank"]["n_top10_stay_top20_in_80pct"])
    ck.eq("driving.boot.short_top10_stay_top20", dr_page["boot"]["short_top10_in_top20"], rb["driving_shortlist"]["n_top10_stay_top20_in_80pct"])
    for i, u in enumerate(dr_page["units"][:30]):
        b = dr_rk[str(u["com"])]
        ck.eq(f"driving.units[{i}].b10", u["b10"], b["boot_p10"])
        ck.eq(f"driving.units[{i}].b90", u["b90"], b["boot_p90"])
    for i, s in enumerate(dr_page["short"]):
        b = dr_sh[str(s["com"])]
        ck.eq(f"driving.short[{i}].b10", s["b10"], b["shortlist_boot_p10"])
        ck.eq(f"driving.short[{i}].b90", s["b90"], b["shortlist_boot_p90"])


def check_client_text_hygiene(ck: Checker) -> None:
    for rel in ("site/index.html", "site_beauty/index.html", "site_driving/index.html", "social/posts/legendes.md"):
        txt = open(os.path.join(REPO, rel), encoding="utf-8").read()
        m = BANNED_AI_RE.search(txt)
        ck.ok(f"hygiene.no_ai_names.{rel}", m is None, f"found {m.group(0)!r}" if m else "")


def main() -> int:
    ck = Checker()
    check_hair(ck)
    check_beauty(ck)
    check_driving(ck)
    check_bootstrap_intervals(ck)
    check_client_text_hygiene(ck)

    if ck.errors:
        print(f"FAILED: {len(ck.errors)} mismatch(es), {ck.passed} checks passed:", file=sys.stderr)
        for e in ck.errors[:40]:
            print("  " + e, file=sys.stderr)
        return 1
    print(f"OK: all {ck.passed} page-number, source-of-truth, lab-column, and hygiene checks passed across Hair, Beauty, and Driving.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
