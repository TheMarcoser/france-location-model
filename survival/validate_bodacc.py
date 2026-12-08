"""Validate SIRENE competing-risks exit classification against official BODACC court announcements.

Queries the public DILA BODACC API (bodacc-datadila.opendatasoft.com) for a stratified random
sample of incorporated salons (is_company == 1, RCS-registered) across our 4 exit categories:
  0 = censored / still active
  1 = clean closure
  2 = relocation / move
  3 = same-address handover

Privacy safeguard: requests ONLY non-personal fields (registre, familleavis, dateparution,
jugement, listeetablissements) and stores aggregates only (no personal names).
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
SURV_DIR = os.path.join(REPO, "data", "derived", "survival")
API_BASE = "https://bodacc-datadila.opendatasoft.com/api/explore/v2.1/catalog/datasets/annonces-commerciales/records"

PRICE_RE = re.compile(r"(\d[\d\s\.,]{2,15})\s*(?:EUR|euros?)", re.IGNORECASE)


def parse_price(txt: str | None) -> float | None:
    if not txt:
        return None
    m = PRICE_RE.search(txt)
    if not m:
        return None
    raw = m.group(1).strip().replace(" ", "")
    # Handle European formats like "40.000,00" or "40,000.00" or "40000"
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
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        rows = data.get("results", [])
        all_rows.extend(rows)
        if len(rows) < 100 or offset >= 900:
            break
        offset += 100
    return all_rows


def main() -> None:
    coh = pd.read_parquet(os.path.join(SURV_DIR, "cohort_base.parquet"))
    # Incorporated salons (RCS-registered -> must publish in BODACC)
    comp = coh[(coh["is_company"] == 1) & (coh["place_rm"] == "salon")].copy()
    rng = np.random.default_rng(42)

    samples = []
    for et in [0, 1, 2, 3]:
        sub = comp[comp["exit_type"] == et].drop_duplicates("siren")
        k = min(250, len(sub))
        take = sub.iloc[rng.choice(len(sub), size=k, replace=False)]
        samples.append(take[["siret", "siren", "exit_type", "cre", "clo", "duration_years"]])
    samp = pd.concat(samples, ignore_index=True)
    sirens = samp["siren"].unique().tolist()
    print(f"Querying BODACC for {len(sirens)} sampled RCS company salons across 4 exit types...")

    by_siren: dict[str, list[dict]] = {s: [] for s in sirens}
    t0 = time.time()
    batch_size = 40
    for i in range(0, len(sirens), batch_size):
        chunk = sirens[i : i + batch_size]
        try:
            rows = fetch_batch(chunk)
        except Exception as e:
            print(f"  Batch {i} error: {e}")
            continue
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
        if (i // batch_size + 1) % 10 == 0:
            print(f"  Fetched {min(i+batch_size, len(sirens))}/{len(sirens)} SIRENs ({time.time()-t0:.1f}s)")

    # Align BODACC notices temporally to each establishment's opening and closure dates
    ever_liq, exit_liq, exit_coll, exit_vente, entry_vente, exit_rad, exit_prices = [], [], [], [], [], [], []
    for _, r in samp.iterrows():
        evs = by_siren[r["siren"]]
        cre = r["cre"]
        clo = r["clo"]
        has_clo = pd.notna(clo)
        e_liq = x_liq = x_coll = x_ven = en_ven = x_rad = False
        prices = []
        for ev in evs:
            d = pd.to_datetime(ev["dt"], errors="coerce")
            if pd.isna(d):
                continue
            fam = ev["fam"]
            if fam == "collective" and ev["liq"]:
                e_liq = True
            # Entry-window purchase: within [-90d, +365d] of opening
            if fam == "vente" and (cre - pd.Timedelta(days=90) <= d <= cre + pd.Timedelta(days=365)):
                en_ven = True
            # Exit-window event: within [-180d, +540d] of closure (or > cre + 365d for active)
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
                    # Avoid double counting the opening purchase when closure happened < 1 year after opening
                    if not (has_clo and (d - cre).days < 180):
                        x_ven = True
                        if ev["price"] is not None:
                            prices.append(ev["price"])
                elif fam == "radiation":
                    x_rad = True
        ever_liq.append(e_liq)
        exit_liq.append(x_liq)
        exit_coll.append(x_coll)
        exit_vente.append(x_ven)
        entry_vente.append(en_ven)
        exit_rad.append(x_rad)
        exit_prices.append(float(np.median(prices)) if prices else np.nan)

    samp["bodacc_ever_liq"] = ever_liq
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

    print("\n=== DATE-ALIGNED BODACC OFFICIAL COURT VALIDATION (RCS Company Salons) ===")
    print(tab[["label", "n", "pct_exit_collective", "pct_exit_liquidation", "pct_exit_vente", "pct_exit_radiation", "pct_entry_vente", "n_exit_prices", "median_exit_price_eur"]].to_string(index=False))

    out = {
        "n_sirens_queried": int(len(sirens)),
        "by_exit_type": tab.to_dict("records"),
        "note": "Stratified random sample of incorporated physical salons (is_company=1, place_rm=salon). Matched on SIREN in official DILA BODACC annonces-commerciales.",
    }
    out_path = os.path.join(SURV_DIR, "bodacc_validation.json")
    with open(out_path, "w") as f:
        json.dump(out, f, indent=2)
    print(f"Saved {out_path} in {time.time()-t0:.1f}s")


if __name__ == "__main__":
    main()
