# Mission 5 — Uncertainty That Clients Can Read (Département-Clustered Bootstrap)

Completed on **2026-12-09** via [`tools/rank_bootstrap.py`](file:///home/antigravity/TheMarcoser/france-location-model/tools/rank_bootstrap.py) → `data/derived/rank_bootstrap.json`.

## Method

Across all three rankings (Hair 141 markets, Beauty 141 markets, Driving 132 markets) and the Driving 30-market shortlist, we run **B = 200 département-clustered bootstrap replicates** (`seed = 42`):
1. Sample French départements with replacement (preserving within-département spatial correlation).
2. **Re-fit the entire pipeline inside every replicate**:
   - **Hair:** re-fit the 15-variable log-density OLS on the bootstrapped towns (`pop >= 5,000`), recompute expected density & `gap_pct`, recompute Empirical Bayes shrinkage priors (`NS` and closure/growth means) & z-score moments, and apply the exact `rank_arr_fix.py` ranking rule (fixed 3,000 Dirichlet weight matrix, `seed = 99`).
   - **Beauty:** re-fit all 5 growth-forecast variants (4 OLS + 1 `HistGradientBoostingRegressor`), aggregate cities & PLM arrondissements identically to `beauty/final_rank.py`, and re-rank all 141 markets.
   - **Driving + Shortlist:** re-fit all 5 growth-forecast variants (`RidgeCV`, `OLS`, `Ridge+GB`), re-rank all 132 markets (`a_2026 >= 10`), AND re-run the exact 3-check shortlist (`worst <= 40`, `cps >= bootstrapped median`, `pass1 < bootstrapped median`).
3. Extract each market's **80% rank interval** (`10th` to `90th` percentile) and count how many of today's top 10 stay in the top 20 in at least 80% of replicates.

### Why this is kept separate from existing intervals on the sites
- **Hair `Weight range` (`rank_p10–rank_p90`):** holds the data fixed and asks *"how much does the rank move if an investor cares more or less about room, survival, income, or youth?"*
- **Beauty / Driving `5 variants` (`best–worst`):** holds the data fixed and compares five model specifications / time windows.
- **`80% range` / `Data range` (département bootstrap, NEW):** holds the ranking rule fixed and asks *"how much does the rank move if the model and shrinkage are re-estimated on different regions of France?"*

---

## Headline Stability Results (`B = 200` département resamples)

| Study / Output | Markets | Today's Top 10 Staying Top 20 (≥80% of resamples) | Median 80% Interval Width (Top 30) | Key Client Takeaway |
|---|---:|---:|---:|---|
| **Hair ranking** (`site/`) | 141 | **10 / 10** | `8.0` ranks | Regional sampling moves ranks ~3× less than investor weight choices (`Weight range` width ~25 ranks). `Paris 15e (#1–2)` and `Rennes (#1–2)` are locked at the top. |
| **Beauty ranking** (`site_beauty/`) | 141 | **10 / 10** | `13.5` ranks | Top growth leaders (`Aubervilliers #1–3`, `Champigny-sur-Marne #1–3`, `Pantin #3–7`, `Lyon 7e #2–9`, `Saint-Denis #3–8`) are robust to regional resampling. |
| **Driving forecast ranking** (`site_driving/`) | 132 | **10 / 10** | `16.0` ranks | Raw forecast top 10 are all stable (`Marseille 3e #1–3`, `Aubervilliers #1–4`, `Créteil #4–8`, `Nanterre #3–11`). |
| **Driving shortlist** (`site_driving/`, 3 binary checks) | 30 | **6 / 10** | — | **Important client warning:** Top 3 Recommended (`Marseille 3e #1–2`, `Ivry-sur-Seine #2–4`, `Sarcelles #2–14`) stay Recommended in `84–95%` of resamples, whereas **`#4 Argenteuil`** (`#3–31`, forecast `#13–45`, Recommended `67.5%`) and Conditional `#8–10` (`Saint-Denis`, `Maisons-Alfort`, `Lyon 9e`) sit near binary pass/fail cutoffs. |

---

## Top-10 Detail Tables

### Hair (141 markets)

| Pub # | Place | Weight Range (3,000 weightings) | Data Range (80%, dep boot) | In Top 20 (%) |
|---:|---|---:|---:|---:|
| 1 | Paris 15e | 1–14 | **1–2** | 100.0% |
| 2 | Rennes | 1–16 | **1–2** | 100.0% |
| 3 | Clamart | 1–29 | **3–8** | 100.0% |
| 4 | Villejuif | 2–28 | **3–6** | 100.0% |
| 5 | Paris 12e | 2–29 | **3–6** | 100.0% |
| 6 | Cergy | 2–30 | **4–9** | 100.0% |
| 7 | Villeneuve-d'Ascq | 5–29 | **7–12** | 100.0% |
| 8 | Strasbourg | 3–35 | **7–14** | 99.5% |
| 9 | Versailles | 6–31 | **7–14** | 100.0% |
| 10 | Paris 13e | 11–25 | **6–13** | 100.0% |

### Beauty (141 markets)

| Pub # | Place | 80% Range (dep boot) | In Top 20 (%) |
|---:|---|---:|---:|
| 1 | Aubervilliers | **1–3** | 100.0% |
| 2 | Champigny-sur-Marne | **1–3** | 100.0% |
| 3 | Pantin | **3–7** | 100.0% |
| 4 | Lyon 7e | **2–9** | 100.0% |
| 5 | Saint-Denis | **3–8** | 100.0% |
| 6 | Le Blanc-Mesnil | **5–12** | 99.0% |
| 7 | Lyon 4e | **5–16** | 96.0% |
| 8 | Roubaix | **5–12** | 99.5% |
| 9 | Marseille 3e | **6–19** | 92.0% |
| 10 | Lyon 5e | **3–15** | 97.0% |

### Driving Shortlist (Top 10 of 30)

| Shortlist # | Place | Published Tier | Forecast 80% Range | Shortlist 80% Range | Shortlist Top 20 (%) | Stays Recommended (%) |
|---:|---|---|---:|---:|---:|---:|
| 1 | Marseille 3e | Recommended | 1–3 | **1–2** | 100.0% | 91.0% |
| 2 | Ivry-sur-Seine | Recommended | 4–19 | **2–4** | 96.5% | 94.5% |
| 3 | Sarcelles | Recommended | 4–19 | **2–14** | 94.0% | 84.0% |
| 4 | Argenteuil | Recommended | 13–45 | **3–30+** | **73.5%** | **67.5%** |
| 5 | Paris 13e | Conditional | 5–19 | **5–15** | 93.0% | 0.0% |
| 6 | Vitry-sur-Seine | Conditional | 6–18 | **6–13** | 95.0% | 1.5% |
| 7 | Versailles | Conditional | 2–24 | **5–26** | 80.5% | 0.0% |
| 8 | Saint-Denis | Conditional | 9–43 | **7–30+** | **75.0%** | 0.0% |
| 9 | Maisons-Alfort | Conditional | 10–34 | **8–30+** | **67.0%** | 0.5% |
| 10 | Lyon 9e | Conditional | 11–36 | **9–30+** | **51.5%** | 0.0% |
