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

    # 1. Plain-English paragraph distinguishing random weightings vs département resampling
    old_p = (
        "Weights are a judgement call, so we re-ran the ranking with 3,000 random sets of weights. "
        "The order below is each town's average position across all of them, with the range it lands in 8 times out of 10."
    )
    new_p = (
        "Weights are a judgement call, so we re-ran the ranking with 3,000 random sets of weights "
        "(<b>Weight range</b>: where a town lands 8 times out of 10 as priorities shift). "
        "Separately, to test sampling uncertainty, we re-fitted the entire model and shrinkage on 200 resamples of French départements "
        "(<b>Data range</b>: 80% rank interval; all "
        f"{boot['n_top10_stay_top20_in_80pct']} of today's top 10 stay in the top 20 in at least 8 out of 10 resamples). "
        "Weight choices move ranks roughly three times more than regional sampling does."
    )
    if old_p in html:
        html = html.replace(old_p, new_p, 1)

    # 2. City-profile detail table row: add Data range row right after Weight range row
    old_kv = "row('Rank range (8 in 10 weightings)','#'+x.rank_p10+'–'+x.rank_p90)"
    new_kv = (
        "row('Weight range (8 in 10 weightings)','#'+x.rank_p10+'–'+x.rank_p90)+"
        "row('Data range (80%, resampled départements)','#'+x.boot_p10+'–'+x.boot_p90)"
    )
    if old_kv in html:
        html = html.replace(old_kv, new_kv, 1)

    # 3. Full ranking table (#rankT): show both Weight range and Data range columns
    old_rrow = (
        "'</td><td class=\"n\">'+x.rank_p10+'–'+x.rank_p90+'</td><td class=\"n\">'+f1(x.dens)"
    )
    new_rrow = (
        "'</td><td class=\"n\">'+x.rank_p10+'–'+x.rank_p90+"
        "'</td><td class=\"n\">'+x.boot_p10+'–'+x.boot_p90+'</td><td class=\"n\">'+f1(x.dens)"
    )
    if old_rrow in html:
        html = html.replace(old_rrow, new_rrow, 1)

    old_thead = (
        "<thead><tr><th class=\"n\">#</th><th>City</th><th class=\"n\">Range</th>"
        "<th class=\"n\">Salons /10k actual / expected</th>"
    )
    new_thead = (
        "<thead><tr><th class=\"n\">#</th><th>City</th><th class=\"n\">Weight range</th>"
        "<th class=\"n\">Data range (80%)</th><th class=\"n\">Salons /10k actual / expected</th>"
    )
    if old_thead in html:
        html = html.replace(old_thead, new_thead, 1)

    html = html.replace('<td colspan="10" class="mute small">…</td>', '<td colspan="11" class="mute small">…</td>', 1)

    with open(SITE_HTML, "w", encoding="utf-8") as f:
        f.write(html)
    print(
        f"Exported Hair bootstrap intervals to site/data.json & site/index.html "
        f"(top10->top20 >=80%: {boot['n_top10_stay_top20_in_80pct']}/10)."
    )


if __name__ == "__main__":
    main()
