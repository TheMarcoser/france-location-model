"""Validate SIRENE competing-risks exit classification against official BODACC court announcements
for Beauty salons (96.02B) and Driving schools (85.53Z).

Mirrors `survival/validate_bodacc.py` (Hair 96.02A):
Queries the public DILA BODACC API (bodacc-datadila.opendatasoft.com) for stratified random
samples of RCS-registered companies (`is_company == 1`) across all 4 exit categories:
  0 = censored / still active at 2025-11-01
  1 = clean economic closure
  2 = relocation / move
  3 = same-address handover

Privacy safeguard: requests ONLY non-personal fields (registre, familleavis, dateparution,
jugement, listeetablissements) and writes aggregate counts/rates/medians only.

Usage:
  python3 -u tools/validate_bodacc_all.py
"""

from __future__ import annotations

import json
import os
import re
import time
import urllib.parse
import urllib.request

import numpy as np
import pandas as pd

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API_BASE = "https://bodacc-datadila.opendatasoft.com/api/explore/v2.1/catalog/datasets/annonces-commerciales/records"

PRICE_RE = re.compile(r"(\d[\d\s\.,]{2,15})\s*(?:EUR|euros?)", re.IGNORECASE)


def parse_price(txt: str | None) -> float | None:
    if not txt:
        return None
    m = PRICE_RE.search(txt)
    if not m:
        return None
    raw = m.group(1).strip().replace(" ", "")
    if "," in raw and "." in raw:
        if raw.rfind(",") > raw.rfind("."):
            raw = raw.replace(".", "").replace(",", ".")
        else:
            raw = raw.replace(",", "")
    elif "," in raw:
        parts = raw.split(",")
        if len(parts[-1]) == 2:
            raw = "".join(parts[:-1]) + "." + parts[-1]
        else:
            raw = raw.replace(",", "")
    elif "." in raw:
        parts = raw.split(".")
        if len(parts[-1]) == 3:
            raw = "".join(parts)
    try:
        val = float(raw)
        return val if 1000.0 <= val <= 5_000_000.0 else None
    except ValueError:
        return None


def fetch_batch(sirens: list[str]) -> list[dict]:
    in_list = ",".join(f"'{s}'" for s in sirens)
    where = f"registre in ({in_list}) and familleavis in ('collective','vente','radiation')"
    params = urllib.parse.urlencode({
        "select": "registre,familleavis,dateparution,jugement,listeetablissements",
        "where": where,
        "limit": 100,
    })
    url = f"{API_BASE}?{params}"
    all_rows = []
    offset = 0
    while True:
        req = urllib.request.Request(f"{url}&offset={offset}", headers={"User-Agent": "100horizon-research/1.0"})
        with urllib.request.urlopen(req, timeout=25) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        rows = data.get("results", [])
        all_rows.extend(rows)
        if len(rows) < 100 or offset >= 900:
            break
        offset += 100
    return all_rows


def validate_study(study: str, coh_path: str, out_path: str, sample_per_group: int = 200) -> dict:
    coh = pd.read_parquet(coh_path)
    comp = coh[coh["is_company"] == 1].copy()
    rng = np.random.default_rng(42)

    samples = []
    for et in [0, 1, 2, 3]:
        sub = comp[comp["exit_type"] == et].drop_duplicates("siren")
        k = min(sample_per_group, len(sub))
        if k == 0:
            continue
        take = sub.iloc[rng.choice(len(sub), size=k, replace=False)]
        samples.append(take[["siret", "siren", "exit_type", "cre", "clo", "duration_years"]])
    samp = pd.concat(samples, ignore_index=True)
    sirens = samp["siren"].unique().tolist()
    print(f"\n[{study}] Querying BODACC for {len(sirens)} sampled RCS companies across 4 exit types...")

    by_siren: dict[str, list[dict]] = {s: [] for s in sirens}
    t0 = time.time()
    batch_size = 40
    n_errors = 0
    for i in range(0, len(sirens), batch_size):
        chunk = sirens[i : i + batch_size]
        rows = []
        for attempt in range(2):
            try:
                rows = fetch_batch(chunk)
                break
            except Exception as e:
                if attempt == 1:
                    print(f"  [{study}] Batch {i} error: {e}")
                    n_errors += 1
                else:
                    time.sleep(1.0)
        chunk_set = set(chunk)
        for r in rows:
            regs = r.get("registre") or []
            matched = [x.replace(" ", "") for x in regs if x.replace(" ", "") in chunk_set]
            fam = r.get("familleavis", "")
            dt = r.get("dateparution")
            jug = (r.get("jugement") or "").lower()
            etab_txt = r.get("listeetablissements") or ""
            price = parse_price(etab_txt) if fam == "vente" else None
            ev = {
                "fam": fam,
                "dt": dt,
                "liq": ("liquidation" in jug) if fam == "collective" else False,
                "price": price,
            }
            for s in matched:
                by_siren[s].append(ev)
        if (i // batch_size + 1) % 5 == 0:
            print(f"  [{study}] Fetched {min(i + batch_size, len(sirens))}/{len(sirens)} ({time.time() - t0:.1f}s)")

    exit_liq, exit_coll, exit_vente, entry_vente, exit_rad, exit_prices = [], [], [], [], [], []
    for _, r in samp.iterrows():
        evs = by_siren[r["siren"]]
        cre = r["cre"]
        clo = r["clo"]
        has_clo = pd.notna(clo)
        x_liq = x_coll = x_ven = en_ven = x_rad = False
        prices = []
        for ev in evs:
            d = pd.to_datetime(ev["dt"], errors="coerce")
            if pd.isna(d):
                continue
            fam = ev["fam"]
            if fam == "vente" and (cre - pd.Timedelta(days=90) <= d <= cre + pd.Timedelta(days=365)):
                en_ven = True
            in_exit = (
                (clo - pd.Timedelta(days=180) <= d <= clo + pd.Timedelta(days=540))
                if has_clo
                else (d >= cre + pd.Timedelta(days=365))
            )
            if in_exit:
                if fam == "collective":
                    x_coll = True
                    if ev["liq"]:
                        x_liq = True
                elif fam == "vente":
                    if not (has_clo and (d - cre).days < 180):
                        x_ven = True
                        if ev["price"] is not None:
                            prices.append(ev["price"])
                elif fam == "radiation":
                    x_rad = True
        exit_liq.append(x_liq)
        exit_coll.append(x_coll)
        exit_vente.append(x_ven)
        entry_vente.append(en_ven)
        exit_rad.append(x_rad)
        exit_prices.append(float(np.median(prices)) if prices else np.nan)

    samp["bodacc_exit_coll"] = exit_coll
    samp["bodacc_exit_liq"] = exit_liq
    samp["bodacc_exit_vente"] = exit_vente
    samp["bodacc_entry_vente"] = entry_vente
    samp["bodacc_exit_rad"] = exit_rad
    samp["exit_sale_price"] = exit_prices

    labels = {0: "0_censored_alive", 1: "1_clean_closure", 2: "2_move", 3: "3_same_address_handover"}
    tab = samp.groupby("exit_type").agg(
        n=("siren", "size"),
        pct_exit_collective=("bodacc_exit_coll", lambda s: round(float(s.mean() * 100), 1)),
        pct_exit_liquidation=("bodacc_exit_liq", lambda s: round(float(s.mean() * 100), 1)),
        pct_exit_vente=("bodacc_exit_vente", lambda s: round(float(s.mean() * 100), 1)),
        pct_exit_radiation=("bodacc_exit_rad", lambda s: round(float(s.mean() * 100), 1)),
        pct_entry_vente=("bodacc_entry_vente", lambda s: round(float(s.mean() * 100), 1)),
        n_exit_prices=("exit_sale_price", lambda s: int(s.notna().sum())),
        median_exit_price_eur=("exit_sale_price", lambda s: round(float(s.median()), 0) if s.notna().any() else None),
    ).reset_index()
    tab["label"] = tab["exit_type"].map(labels)

    print(f"\n=== DATE-ALIGNED BODACC VALIDATION: {study} (RCS companies) ===")
    print(
        tab[[
            "label", "n", "pct_exit_collective", "pct_exit_liquidation",
            "pct_exit_vente", "pct_exit_radiation", "pct_entry_vente",
            "n_exit_prices", "median_exit_price_eur",
        ]].to_string(index=False)
    )

    out = {
        "study": study,
        "n_sirens_queried": int(len(sirens)),
        "n_batch_errors": int(n_errors),
        "by_exit_type": tab.to_dict("records"),
        "note": f"Stratified random sample of incorporated RCS companies (is_company=1) in {study}. Matched on SIREN in official DILA BODACC annonces-commerciales.",
    }
    with open(out_path, "w") as f:
        json.dump(out, f, indent=2)
    print(f"Saved {out_path} in {time.time() - t0:.1f}s")
    return out


def main() -> None:
    validate_study(
        "Beauty (96.02B)",
        os.path.join(REPO, "data/derived/beauty/cohort_competing_risks.parquet"),
        os.path.join(REPO, "data/derived/beauty/bodacc_validation.json"),
        sample_per_group=200,
    )
    validate_study(
        "Driving (85.53Z)",
        os.path.join(REPO, "data/derived/driving/cohort_competing_risks.parquet"),
        os.path.join(REPO, "data/derived/driving/bodacc_validation.json"),
        sample_per_group=200,
    )


if __name__ == "__main__":
    main()
