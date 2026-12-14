# Client-Visible Changes Ledger (Round 2: Missions 0–3)

**Date:** 2026-12-09  
**Branch:** `review/round2` → `staging`  
**Automated verification:** [`tools/check_page_numbers.py`](file:///home/antigravity/TheMarcoser/france-location-model/tools/check_page_numbers.py) (1,055 checks passing across all three sites)

This document lists **every client-visible change** made across the three studies, organized by study, page section, and place, plus every hand-written text and social post audited for follow-through.

---

## 1. Beauty Salons (`site_beauty/index.html`, `site_beauty/data.json`, `site_beauty/lab.json`)

### 1.1 Claims That Changed Meaning (High Client Impact)

1. **Headline survival narrative reversed from "Fewer than 6 in 10 last 3 years" → "About 3 in 4 last 3 years — over 8 in 10 with a shop" (`#market`):**
   - **Before:** Displayed raw SIRENE establishment-ID survival (`58.5%` at 3y / `43.1%` at 5y overall; `70.3%` / `56.5%` with a shop), counting residential moves of home-based estheticians (`28.9%` of closures) and same-address handovers (`4.1%` overall, `16.9%` of companies) as business failures.
   - **After (BODACC-verified, `n = 794` RCS companies):** Economic survival excluding moves and same-address handovers (`56.5%` of company handovers backed by official court-published business sales, `4.9×` clean closures; moves have `4.0%` court liquidation vs `19.0%` for clean closures):
     - **All new beauty businesses:** 3y `58.5% → 73.0%` (+14.5 pp); 5y `43.1% → 62.6%` (+19.5 pp).
     - **With a shop (`9602BA`):** 3y `70.3% → 83.5%` (+13.2 pp); 5y `56.5% → 75.6%` (+19.1 pp).
     - **Home or mobile (`9602BB`):** 3y `58.0% → 73.8%` (+15.8 pp); 5y `40.5% → 62.5%` (+22.0 pp).
     - **Company:** 3y `76.7% → 87.6%` (+10.9 pp); 5y `63.8% → 79.7%` (+15.9 pp).
     - **Sole trader:** 3y `54.9% → 70.1%` (+15.2 pp); 5y `39.0% → 59.1%` (+20.1 pp).
   - **Transparency:** Footnote explicitly reports the raw address-ID survival (`60%` at 3y) alongside the economic definition.

2. **Removed leaked "Employer" (`79.5%`) vs "No staff" (`56.0%`) survival rows (`#market` → `surv` table):**
   - `caractereEmployeurEtablissement` is an end-of-life SIRENE snapshot (immortal-time leak: businesses that last longer have time to hire). Both rows were removed via [`beauty/export_page.py`](file:///home/antigravity/TheMarcoser/france-location-model/beauty/export_page.py).

3. **Fixed NAF25 leak and upgraded Hair comparison columns (`a3`, `a5`) to apples-to-apples economic survival (`#market` → `surv` table):**
   - **Before:** `analysis/beauty_extract.py` still used NAF25 (`96.21G`/`96.21H`, populated for 100% of open vs 5.7% of closed units) for the `96.02A` Hair comparison bars, inflating Hair home raw 5y survival by `+12.0 pp` (`61.2%` vs clean RM `49.2%`).
   - **After (M1 RM-only + M2 economic survival):** Hair comparison bars now match Hair's own site methodology (`2012–2021` economic survival, RM-only): All `84.0%`/`76.5%`, With a shop `92.9%`/`87.5%`, Home `78.5%`/`68.9%`, Company `93.1%`/`87.8%`, Sole trader `78.8%`/`70.1%`.

4. **Business-level survival prediction (`#survival` → `micro`):**
   - Fixed 2019 stock look-ahead on 2016–18 train (`ld_b2019` spurious reverse-causal coef `+0.478 → +0.035`), stripped `[ND]` masks, fit medians on train only, seeded HGB (`random_state=0`), and switched to economic survival (`s3_econ`).
   - **AUCs (logit / GB):** Business type only `0.571/0.576 → 0.600/0.597`; `+ town features` `0.573/0.572 → 0.601/0.597`; `+ micro-location` `0.571/0.572 → 0.601/0.597`.
   - **300 m clustering dose-response:** `65% → 76%` (`0` to `11+` within 300 m) updated to **`79% → 89%`** (still strongly monotonic `+10.3 pp`). Bar width scale fixed to 100% max so `89%` does not overflow.
   - **Town-level survival deciles by model room:** `68%, 64%, ..., 64%` updated to **`82%, 78%, ..., 76%`** (still flat, `ρ = −0.031`).

### 1.2 Places & Rankings Changes (Beauty)

- **Top-10 membership:** **ZERO places entered or left the top 10.** Exact same 10 markets: Aubervilliers, Champigny-sur-Marne, Pantin, Lyon 7e, Saint-Denis, Le Blanc-Mesnil, Lyon 4e, Roubaix, Marseille 3e, Lyon 5e.
- **Within-top-10 reordering (clean-clone reproducibility fix in `beauty/final_rank.py`):**
  - Pantin `#4 → #3` and Lyon 7e `#3 → #4` (`forecast_pct`: Pantin `56.5% → 56.7%`, Lyon 7e `59.8% → 59.4%`).
  - Roubaix `#9 → #8`, Marseille 3e `#10 → #9`, Lyon 5e `#8 → #10` (`forecast_pct`: Roubaix `54.5% → 54.3%`, Marseille 3e `52.2% → 52.3%`, Lyon 5e `57.4% → 57.1%`).
  - **Cause:** Fixing `beauty/final_rank.py` to compute `g2326` reproducibly and re-running the 5-variant ensemble (1/5 tree variant `HistGradientBoostingRegressor` shifted ~0.3–0.4% in forecast growth).
- **Shortlist (20 field-checked places & tiers):** **ZERO tier changes and ZERO order changes.** The 6 Recommended places remain identical: **Champigny-sur-Marne, Lyon 7e, Saint-Nazaire, Aulnay-sous-Bois, Clichy, Créteil**. Each place's context `surv` metric rose by `+3` to `+16 pp` under economic survival (e.g., Champigny-sur-Marne `52.6% → 63.2%`, Lyon 7e `48.5% → 57.6%`, Saint-Nazaire `69.6% → 82.1%`).
- **Hand-written field notes (`beauty/shortlist.py`):** Audited all 20 field notes — none contained hard-coded survival or ranking numbers that became stale.
- **`site_beauty/lab.json`:** Regenerated via `beauty/export_lab.py` and verified all 58 required columns match `site_beauty/lab.js`.

---

## 2. Driving Schools (`site_driving/index.html`, `site_driving/data.json`, `site_driving/lab.json`)

### 2.1 Claims That Changed Meaning (High Client Impact)

1. **Headline KPI & legal-form survival (`facts.surv_c`, `facts.surv_s`, `surv.form`):**
   - **Before:** **`88% vs 66%`** (`87.8%` companies vs `65.5%` sole traders), which suffered from TWO opposing errors: (a) BAN geocoding selection bias (it filtered `k[k.x.notna()]` BEFORE computing `form`, inflating raw company survival from `84.7% → 87.8%`), and (b) counting moves (`24.3%` of closures) and same-address handovers (`7.6%` overall, `9.8%` of companies) as failures.
   - **After (unfiltered all mainland openings `n = 18,631`, economic survival, BODACC-verified `n = 783` RCS companies):** **`92% vs 76%`** (`91.7%` companies vs `75.6%` sole traders; unfiltered raw SIRET `84.7%` vs `64.9%`). Official BODACC court records confirm `55.5%` of company handovers are published business sales (`6.5×` clean closures) while moves show only `4.5%` liquidations (`6.9×` lower than clean closures).
   - **Visual fix:** Bar track scale fixed from `/0.9` to `/1.0` so `92%` renders cleanly inside the track.

2. **Business-level survival AUC table (`#survival` → `surv.auc`):**
   - Removed the 4th row **`+ candidates per school (register)`** (`0.636` logit / `0.626` GB) — `register_schools.parquet` is a Dec 2026 survivor snapshot (look-ahead leak).
   - Replaced 2019 stock look-ahead (`a_2019`) on 2013–18 train with exact day-level point-in-time town stock (`a_pit`), fit median imputation strictly on train, and evaluated economic survival (`s3_econ`):
     - `Type only`: `0.634/0.634 → 0.655/0.655`
     - `+ town`: `0.634/0.622 → 0.666/0.645`
     - `+ town + competitors within 1 km`: `0.635/0.623 → 0.665/0.646`
   - **Prose refined (`#survival`):** Updated from *"Being a company rather than a sole trader is the only signal. Neither the town nor nearby competitors add anything"* to *"Being a company rather than a sole trader is almost the whole signal: town features add at most a sliver (+0.01 in regression, worse in trees), and nearby competitors add nothing."*

3. **1 km competitor dose-response (`#survival` → `surv.dose`):**
   - Economic 3y survival by schools within 1 km shifted upward cleanly: `0`: `74.5% → 84.5%`; `1–2`: `79.5% → 88.5%`; `3–5`: `77.9% → 86.9%`; `6–10`: `77.9% → 87.3%`; `11+`: `80.0% → 88.0%`. Core takeaway ("isolated openings survive least often") unchanged.

### 2.2 Places & Rankings Changes (Driving)

- **Top 30 markets & Shortlist:** **ZERO places moved in or out**, and **ZERO tier changes.** Net stock growth forecasts (`ρ = 0.67`) and register density models (`R² = 0.345`) are unchanged.
- **`site_driving/lab.json`:** Regenerated via `driving/export_lab.py` and verified all required columns match `site_driving/lab.js`.

---

## 3. Hairdressers & Barbershops (`site/index.html`, `site/data.json`, `social/posts/legendes.md`)

- **Ranking, national stock (`67,205 → 68,386`), survival bars, and `v2` metrics:** Audited in Missions 0–3 — **ZERO stale numbers or leaks remaining.** (Commit `9583090` had already applied the NAF25 fix, consistent shop definition, and competing-risks split to Hair.)
- **Defensive hygiene fix:** Stripped `"[ND]"` token from `has_enseigne` in [`survival/build_cohort.py`](file:///home/antigravity/TheMarcoser/france-location-model/survival/build_cohort.py#L150-L152) (zero impact on geocoded cohort where `[ND]` rate is `0.00%`).
- **10 Hand-Written City Profiles (`site/data.json → cities`):** Audited line-by-line against `site/data.json → rank` (`Paris 15e`, `Rennes`, `Clamart`, `Villejuif`, `Paris 12e`, `Cergy`, `Villeneuve-d'Ascq`, `Strasbourg`, `Versailles`, `Paris 13e`) — every population, BPE salon count, expected count, gap %, 5-year shop growth, 3-year survival, 12-month closure rate, men's salon count, and median income matches `site/data.json → rank` (within integer rounding), and small-sample cohorts (`Clamart` `n=7`, `Villejuif` `n=4`) already carry explicit small-sample warnings.
- **Social Posts (`social/posts/legendes.md`):** Audited every headline number (`95 049` salons, `1 salon pour 719 habitants`, `1 965 ouvertures, 1 449 fermetures`, `45 000 €` median resale, `30 000 €` Sarthe/Oise, `62 000 €` Val-de-Marne, `2 684` residents/salon in Grigny) — all verified against `site/data.json` and now guarded by [`tools/check_page_numbers.py`](file:///home/antigravity/TheMarcoser/france-location-model/tools/check_page_numbers.py).

---

## 4. Mission 5 — Département-Bootstrap 80% Rank Intervals (All Three Sites)

Added through each site's export pipeline (`analysis/export_bootstrap_hair.py`, `beauty/export_page.py`, `driving/export_page.py`) from [`tools/rank_bootstrap.py`](file:///home/antigravity/TheMarcoser/france-location-model/tools/rank_bootstrap.py) (`B = 200` département resamples, full model + shrinkage + score refit) and verified by `tools/check_page_numbers.py`:

- **Hair (`site/index.html`, `site/data.json`):** Added separate **`Data range (80%)`** column (`boot_p10–boot_p90`) next to **`Weight range`** (`rank_p10–rank_p90`, 3,000 random weightings) in `#rankT` and in all 10 `#top10` city profile tables, with plain-English prose distinguishing priority-weight uncertainty from regional-sampling uncertainty (**10 of 10** top-10 stay in the top 20 in ≥80% of resamples).
- **Beauty (`site_beauty/index.html`, `site_beauty/data.json`):** Added separate **`80% range`** column (`b10–b90`) next to **`5 variants`** (`best–worst`) in `#ranking`, reporting **10 of 10** top-10 staying in the top 20 in ≥80% of resamples.
- **Driving (`site_driving/index.html`, `site_driving/data.json`):** Added **`80% range`** column (`b10–b90`) next to **`5 variants`** in `#ranking`, AND added per-city **`80% shortlist #b10–b90`** intervals to every row in `#short`, explicitly disclosing that while **10 of 10** raw forecast leaders stay in the top 20 in ≥80% of resamples, **6 of 10** shortlist leaders stay in the shortlist top 20 because binary pass/fail cutoffs shift borderline places (notably `#4 Argenteuil`, `#3–30+`, Recommended in `67.5%` of resamples vs `84–95%` for `#1 Marseille 3e`, `#2 Ivry-sur-Seine`, `#3 Sarcelles`).

---

## 5. Round 3 Mission 1 — Claims Register Fixes & Unified Interval Labels (2026-12-14)

All methodology, vintage, survival-definition, and interval sentences across all three sites were audited against their backing scripts in [`docs/review/CLAIMS.md`](CLAIMS.md) and enforced by [`tests/test_claims.py`](../../tests/test_claims.py). Every sentence change below was applied through its export script (`analysis/export_bootstrap_hair.py`, `beauty/export_page.py`, `driving/export_page.py`). No headline numbers or rankings changed.

### 5.1 Unified, Honest Interval Labels (All Three Sites)
- **Hair (`site/index.html`):** Renamed `"Weight range"` → **`Weight range (80%)`** (*depends on weights — where a town lands 8 times out of 10 as priorities shift*) and `"Data range (80%)"` → **`Model range (80%)`** (*depends on which départements trained the model — not uncertainty in each town's own counts*), both in `#ranking` (`#rankT`) and in all 10 `#top10` city profile tables.
- **Beauty (`site_beauty/index.html`):** Renamed `"5 variants"` → **`Model variants`** (*depends on model choice — best and worst rank across the five forecast variants*) and `"80% range"` → **`Model range (80%)`** (*depends on which départements trained the model — uncertainty in the estimated model, not each town's own counts*) in `#ranking`.
- **Driving (`site_driving/index.html`):** Renamed `"5 variants"` → **`Model variants`**, `"80% range"` → **`Model range (80%)`** in `#ranking`, and `"80% shortlist"` → **`Shortlist range (80%)`** in `#short`, using identical plain-English definitions.

### 5.2 False / Stale / Incomplete Methodology Sentences Fixed
- **Hair (`site/index.html`, via `analysis/export_bootstrap_hair.py`):**
  - `#top10`: Replaced stale *"and why the next step is a survival model"* with *"and why Section 13 models survival directly."*
  - `#ranking`: Replaced *"pulled toward the national or predicted value"* with *"pulled toward the national or 141-market average"* (matching `analysis/rank_arr_fix.py`).
  - `#model`: Clarified *"51% in 5-fold département splits, 50% leaving one département out at a time"* (reconciling `pipeline/towns.py` `0.508` with `pipeline/model_v2.py` `0.504`).
  - `#review`: Clarified 54% spatial check is *"Universal Kriging of training-département residuals only, never looking at hidden towns' salons"* (matching `pipeline/model_v2.py`).
  - `#limits`: Fixed false claim that immigrant share could not be downloaded — replaced with *"We include the 2022 IRIS immigrant share in the commune model, but finer country-of-origin or street-level breakdowns are not available in the public commune files."*
  - `#sources`: Fixed stale `"legal populations 2016 and 2022"` → `"legal populations 2019 and 2022 on current commune boundaries"`, and replaced false legacy `"closure rates shrunk toward a model prediction with weight salons/(salons+60) ... Density model R² 0.66 across 95 cities"` with the exact `rank_arr_fix.py` shrinkage weights (`K=30` national survival, `K=150` 141-market mean) and 15-variable density model (`50%` LODO / `51%` 5-fold, `83%` on 141 markets).
- **Beauty (`site_beauty/index.html`, via `site_beauty/template.html` + `beauty/export_page.py`):**
  - `#lab` & `#test`: Replaced unqualified *"using only data available at the start"* / *"uses only data from the start of the period"* with *"uses start-of-period business and high-street counts paired with slow-moving 2023–2025 census and equipment controls (see Limits)"* (aligned with `#limits` until Mission 2 replaces them with pre-2019 vintages).
  - `#survival`: Added explicit **"economic survival (moves and same-address handovers excluded)"** to both the town-room deciles caption and the 300 m clustering chart caption.
- **Driving (`site_driving/index.html`, via `site_driving/template.html` + `driving/export_page.py`):**
  - `#lab` & `#test`: Replaced unqualified *"using only data available at the start"* / *"uses only data from the start of the period"* with *"uses start-of-period business and high-street counts paired with slow-moving 2023–2025 census and equipment controls (see Limits)"* (aligned with `#limits` until Mission 2 replaces them with pre-2019 vintages).
  - `#survival`: Added explicit **"(moves and same-address handovers excluded)"** to the 1 km competitor dose-response caption.

---

## 6. Round 3 Mission 2 — Strictly Vintage-Matched Historical Backtests (2026-12-14)

Replaced all 2023–2025 census, Filosofi, and BPE covariates used in every historical backtest, business-level survival time-split, and browser `#lab` growth backtest across all three studies with official historical INSEE vintages (`RP 2016/2019`, `RP Logement 2012/2017`, `Filosofi 2016/2018/2019`, harmonised to COG 2025 with 45/45 PLM arrondissements) and strictly point-in-time SIRENE equipment counts (`< cut-off`). Full paired département-bootstrap comparisons are in [`docs/review/VINTAGE_BACKTESTS_M2.md`](VINTAGE_BACKTESTS_M2.md). **Zero top-10 rankings or shortlist tiers changed.**

- **Hair (`site/index.html`, `site/data.json`, rebuilt via `analysis/backtest_hair_pre2019.py` → `analysis/rank_v2.py` → `analysis/update_site_v2.py` → `analysis/export_bootstrap_hair.py`):**
  - `#survival` backtest table (`#svBt`):
    - **Our ranking:** `94.2% vs 88.0% (+6.2 pts, ρ = 0.24)` → **`94.0% vs 88.2% (+5.8 pts, ρ = 0.25, p = 0.0056)`** (headline `94% against 88%` unchanged; difference `−0.37 pp` n.s.).
    - **Alternative weighted to survival:** **`93.2% vs 87.5% (+5.7 pts, ρ = 0.22)`** (unchanged).
    - **`"Room"` only:** `92.4% vs 89.9% (+2.5 pts, growth ρ = +0.10)` → **`90.8% vs 90.6% (+0.3 pts, growth ρ = +0.04, n.s.)`** — removing 2023 population/census look-ahead collapses `"Room"`-only lift to zero.
  - `#survival` prose: Replaced *"(income and age come from 2023 figures, which change slowly)"* with *"— 2019 salon and high-street counts, 2019 census demographics, 2017 housing shares and 2018 Filosofi income — including a 'room' model refitted strictly on 2019 data"*.
- **Beauty (`site_beauty/index.html`, `site_beauty/data.json`, `site_beauty/lab.json`, rebuilt via `beauty/backtest.py`, `beauty/robust.py`, `beauty/rank_cities.py`, `beauty/survival_micro.py`, `beauty/export_lab.py`, `beauty/export_page.py`):**
  - `#test` growth backtest (`2019→2023` towns 5k+): naive low density `21.2% → 20.3%`, `+model gap` `26.1% → 25.3%`, **full forecast `31.3% → 30.0%`** (`−1.3 pts`, 95% CI excludes zero); prose updated `"from 21% to 31%"` → **`"from 20% to 30%"`**. 99-city Spearman ρ improved slightly (`0.570 → 0.579`).
  - `#survival` micro-level AUC (`2016–18` train `v2016` → `2019–21` test `v2019`): type only `0.600`, `+town` `0.601 → 0.600` (`+0.000` location lift), `+micro` `0.601 → 0.600` (GB `0.594`).
  - `#lab`, `#test`, `#sources`, `#limits`: Updated to state that all backtests (including the browser `#lab`) now use strictly pre-cut-off historical vintages, while live 2026 rankings remain on consistent 2023–2025 BPE/census scales.
- **Driving (`site_driving/index.html`, `site_driving/data.json`, `site_driving/lab.json`, rebuilt via `driving/backtest.py`, `driving/survival.py`, `driving/export_lab.py`, `driving/export_page.py`):**
  - `#test` growth backtest across all 4 periods (`2016→19`, `2019→23`, `2019→26`, `2022→26`): headline `2019→May 2026` markets 10+ Spearman ρ unchanged at **`0.67`** (all-towns Ridge R² `0.189 → 0.196`); `2019→2023` `0.62 → 0.61`; `2022→2026` `0.52 → 0.54`; `2016→2019` `0.40 → 0.37` (none significantly different).
  - `#survival` micro-level AUC (`2013–18` train `v2016` → `2019–22` test `v2019`): type only `0.655`, `+town` `0.666 → 0.663` (GB `0.645 → 0.656`), `+1 km` `0.665 → 0.663` (GB `0.646 → 0.652`); prose tightened `"worse in trees"` → `"flat or worse in trees"`.
  - `#lab`, `#test`, `#sources`, `#limits`: Updated identically to Beauty for strictly pre-cut-off historical vintages.

---

## 7. Round 3 Mission 3 — Live Catalyst, City-Profile & Source Verification (`2026-12-14`)

Full 60-item live audit in [`docs/review/CATALYSTS.md`](CATALYSTS.md) (checked live on `2026-12-14` against official public sources first).

- **Beauty Shortlist Tier Changes (2 cities moved tiers via `beauty/shortlist.py` → `beauty/export_page.py`):**
  - **Aulnay-sous-Bois (`Recommended #4` → `Conditional #11`):** Official Société des Grands Projets calendar (`grandparisexpress.fr/gpe-avance`, Nov 2026) moved Line 16 Phase 2 (`Parc du Blanc-Mesnil ↔ Noisy-Champs`, including `Aulnay–Val Francilia`) from `2027–28` to **`2029`** (outside the `2026–2028` catalyst window), and ZAC Savigny was only created/conceded in late 2025–Dec 2026. `c_catalyst` flipped `True → False` (`checks` `3 → 2`). Beauty now has **5 Recommended** cities (`Champigny-sur-Marne`, `Lyon 7e`, `Saint-Nazaire`, `Clichy`, `Créteil`).
  - **Le Blanc-Mesnil (`Downgraded #15` → `Conditional #8`):** Official SGP calendar (`grandparisexpress.fr/gpe-avance` & `/ligne-16`, Nov 2026) confirmed Line 16 Phase 1 terminates at **`Parc du Blanc-Mesnil` in `2028`** (inside the `2026–2028` window), alongside ZAC Centre-Ville renewal through 2028. `c_catalyst` flipped `False → True` (`checks` `1 → 2`); remains `Conditional` because median income (`€19,630`) is below the `€20,000` spending-power threshold.
  - **Lyon 7e (stays `Recommended #2`):** Official SYTRAL page (`sytral-mobilites.fr`) updated Tramway T10 opening from `"late 2026"` to **`Summer 2027`** (`Été 2027`, still inside `2026–2028`); `field_extra.json` updated.
  - **Drancy, Marseille 3e, Saint-Nazaire, Colombes, Évry-Courcouronnes, Nantes:** Field notes updated with exact live official timetables (no tier changes).
  - **Interactive `#lab` chips (`site_beauty/template.html`):** Swapped `'Aulnay-sous-Bois'` → `'Clichy'` in default quick-search chips.
- **Hair City Profiles (`analysis/edit_v2_plain.py` → `analysis/export_bootstrap_hair.py`):**
  - **Dead/unreachable URLs replaced:** Villejuif dead HTTP 404 PDF → `villejuif.fr/presse/les-grands-projets-2025`; Villeneuve-d'Ascq unreachable paywall (`lejournaldesentreprises.com`) → official Nhood/MEL consortium Novéa Parc release (`2026–2031`).
  - **AI press aggregator / commercial broker / 403 URLs upgraded to official public sources:** Cergy `info.fr` (`rédacteur IA`) → `13commeune.fr` (Cergy-Pontoise agglomeration); Rennes `rennesimmo9.com` (×2) → `territoires-rennes.fr` & `ici.rennes.fr`; Clamart `bagneux92.fr` → `grandparisexpress.fr/gpe-avance`; Villejuif `actu-juridique.fr` & 403 IDFM → `villejuif.fr/.../campus-grand-parc` (updated to The Hive Oct 2025 delivery / Mar 2026 innovation centre opening) & `grandparisexpress.fr/gpe-avance`; Versailles 403 SNCF 2019 PDF → `versailles.fr` Line 18 page (`2030`); Paris 13e 403 IDFM EN → `mairie13.paris.fr` (Tzen 5 works Nov 2026–Mar 2027, opening late 2027); Strasbourg Rosa-Luxemburg footbridge updated with confirmed `early 2027` opening date.
- **Driving Test-Wait Box (`site_driving/template.html` → `driving/export_page.py`):**
  - **Factual error fixed:** Replaced `"The 2026 budget plans 150 more inspectors."` with `"The government opened 80 inspector exam posts in 2026 (after 108 in 2025), short of the 150+ inspectors unions and driving schools called for."` (verified against National Assembly `17-15785QE` June 2026, `17-13908QE` Mar 2026, and Senate `qSEQ260207507` government answer May 2026 — `150` was the SNICA-FO union / rejected amendment demand). Added Senate Q&A citation and labelled Ouest-France MCETV explicitly as `(press)`.

---

## 8. Round 3 Mission 4 — Shared `locmodel/` Engine & YAML Configs (`2026-12-14`)

Consolidated Driving, Beauty, and Hair into a single shared Python engine (`locmodel/`) configured by `configs/{driving,beauty,hair}.yaml` (`python3 -m locmodel build all && python3 -m locmodel verify all`), with hard `VintageLeakError` and PLM double-count guards tested in `tests/test_locmodel.py`, and archived superseded per-study scripts in `legacy/{driving,beauty,hair}/`.

- **Hair (`site/data.json`, `site/index.html`):** Byte-for-byte identical rebuild (`diff = 0.0000` on all 9 ledger targets). **Zero client-facing changes.**
- **Beauty (`site_beauty/data.json`, `site_beauty/index.html`, `site_beauty/lab.json`):** Byte-for-byte identical rebuild (`diff = 0.0000` on all 10 ledger targets). **Zero client-facing changes.**
- **Driving (`site_driving/data.json`, `site_driving/index.html`, `site_driving/lab.json`):** Reproduces all 10 ledger targets with `diff = 0.0000`. Re-running the 5-variant growth ensemble (which had last been run at commit `c82f3f0`) under current `scikit-learn` `HistGradientBoostingRegressor` shifted the tree variant by `~0.15%`, causing a minor within-top-10 tie-break swap (`Marseille 11e` `#6 → #9`, `25.2% → 25.0%`; `Ivry-sur-Seine` `#7 → #6`, `Issy-les-Moulineaux` `#8 → #7`, `Paris 13e` `#9 → #8`). **Zero top-10 membership changes and zero shortlist tier or order changes** (`Recommended #1–#4` remain `Marseille 3e`, `Ivry-sur-Seine`, `Sarcelles`, `Argenteuil`).





