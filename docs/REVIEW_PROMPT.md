# Full review and improvement brief: France small-business location model

You are reviewing and improving a repository that builds location models for small businesses in France. It powers feasibility reports for 100horizon clients. Three studies exist: hairdressers/barbershops (NAF 96.02A), beauty salons (96.02B) and driving schools (85.53Z). Your job is to go through **everything**: data, code, models, validation, rankings, reports and the interactive model labs. Find what is wrong, weak or missing, then make it better, with evidence for every claim.

**Scope is the whole programme, not one study.** Give hair, beauty and driving equal attention, plus everything shared between them: the common base table, the hair survival task (`TASK_survival.md`), the `analysis/` scripts, the three report sites and labs, and the social posts in `social/posts/`. Where a fix applies to one study, check whether the same flaw exists in the other two and fix it everywhere. The end goal is one method that is correct, reproducible and reusable for the next business type.

Work like a sceptical senior data scientist and a careful engineer. Assume nothing is right until you have reproduced it. A good result is a short list of high-impact, verified improvements, not a long list of opinions.

---

## 0. Ground rules (non-negotiable)

Read these files first, in this order: `CLAUDE.md`, `README.md`, `HISTORY.md`, `FINDINGS.md`, `TASK_survival.md`, `data/raw/driving/README.md`, `data/raw/beauty/BPE_README.md`, `data/raw/insee_beauty/README.md`.

1. **Judge models out of sample.** The standard is leave-one-département-out (LODO, ~96 groups on `dep_code`). Never report in-sample R² as the score. Any new validation scheme must be at least as strict.
2. **No look-ahead in backtests.** Features used to forecast growth from year *o* must be knowable at *o*. Flag every place where this is violated.
3. **Paris, Lyon and Marseille are modelled by arrondissement** (751xx, 6938x, 132xx). Never double-count arrondissements and parent cities (75056, 69123, 13055).
4. **Use the most recent and complete public data,** and note the vintage of every source. Current vintages: SIRENE stock of 1 May 2026, census 2023, Filosofi 2023, BPE 2025, URSSAF latest year, the driving-school register downloaded 8 Dec 2026.
5. **Geography is 2025 communes.** Example: Pierrefitte-sur-Seine (93059) merged into Saint-Denis (93066) on 1 Jan 2025.
6. **Publish aggregates only.** No personal names of sole traders anywhere in outputs, sites or commits.
7. **Client-facing material must not name any AI provider or model** (no product or company names of AI vendors in `site*/`, social posts or reports).
8. **All data is committed in `data/`** (raw, collected, derived). Re-runs must not need downloads. Keep every file under 100 MB (split parquet if needed). Never delete or overwrite original raw data; write new versions alongside.
9. **Work on a new git branch.** Never push to `main`. Commit in small, explained steps.
10. **Rebuild sites only through their export scripts.** Never hand-edit generated `index.html`/`data.json`/`lab.json`. The scripts are `driving/export_page.py`, `driving/export_lab.py`, `beauty/export_page.py`, `beauty/export_lab.py`, and `pipeline/export_sim.py` for hair.
11. **Report outcomes faithfully.** If a change makes a metric worse, say so and revert or justify it.

Environment: Python 3 with pandas, pyarrow, numpy, scipy, scikit-learn 1.9, statsmodels 0.15. Node with Playwright for screenshots. Serve a site with `python3 -m http.server` from its folder. Live deployments (static, Vercel):
- hair: https://barbershops-france.vercel.app
- beauty: https://beauty-salons-france.vercel.app
- driving: https://driving-schools-france.vercel.app

---

## 1. Map the system before judging it

Produce `docs/review/ARCHITECTURE.md` with:
- A diagram (Mermaid) of each study's pipeline: raw files → scripts → derived files → site files, with the run order.
- For every script: inputs, outputs, runtime, and whether it currently runs from a clean checkout. Actually run them.
- Which scripts are dead or superseded. Examples to check:
  - `analysis/edit_page*.py`, `rank_final2/3/5.py`, `analysis_v2.py`
  - `pipeline/build_v1.py`, `shot*.py`
  - hair scripts that still contain absolute `/home/claude/...` paths (see the README path mapping)
- Duplicated logic across studies. Known cases:
  - `beauty/common.py` vs `driving/dcommon.py`
  - `site_beauty/lab.js` vs `site_driving/lab.js`, which is a fork
  - `beauty/backtest.py` vs `driving/backtest.py`
  - the three `export_page.py` scripts

Key layout:
- **Hair:** `pipeline/` (sirene_cov → build2 → feats → addinsee/addmore → model → towns → rank_final4), `analysis/`, `site/`. The hair site has its own simulator (`pipeline/export_sim.py`, `site/sim.json`).
- **Beauty:** `beauty/`, run in this order:
  - `panel` → `build_census_feats` → `model_v0` → `model_v1` → `backtest` → `robust` → `survival_micro` → `rank_cities` → `city_quality` → `candidates` → `final_rank` → `shortlist` → `export_lab` → `export_page`
  - outputs in `data/derived/beauty/`, site in `site_beauty/` (template.html + lab.js + lab.json)
- **Driving:** `driving/`, run in this order:
  - `panel` → `register` → `build_feats` → `models` → `backtest` → `noise` → `survival` → `rank` → `shortlist` → `export_lab` → `export_page`
  - outputs in `data/derived/driving/`, site in `site_driving/`
- **Shared base table:** `data/derived/model/model_data.pkl` (built by the hair pipeline), reused by beauty and driving through `beauty/common.py`.

---

## 2. Data audit (do this before touching models)

Create `docs/review/DATA_AUDIT.md`. For each source, verify and quantify.

**SIRENE panel logic** (`beauty/panel.py`, `driving/panel.py`):
- Point-in-time stocks are rebuilt from `dateCreationEtablissement`, with closure date = `dateDebut` when `etatAdministratifEtablissement=='F'`. Check this against the SIRENE documentation.
  - Do closed establishments that reopened, or that changed activity code, get mis-counted? An establishment that switched from 85.53Z to another NAF is counted by its *current* code only. Estimate the size of this survivorship/reclassification bias using `activitePrincipaleNAF25Etablissement` and any historical fields available.
- Year-end (31 Dec) closure spikes are mostly administrative deregistrations of inactive micro-businesses. Quantify how much they move growth and survival figures. Test treating them as closed at their last plausible activity date instead.
- Late registration of closures: quantify how the closure count of the last 6–12 months is understated, and whether 2026 stocks are inflated as a result.

**Commune codes:**
- Find every code in SIRENE, BPE and the register that is not in the 2025 census list, and map historical merges properly. Use the INSEE commune history file or `data/raw/other/communes2025.parquet`.
- `beauty/panel.py` does **not** remap 93059 → 93066. Fix this generically, not with hard-coded cases.

**Driving register** (`data/raw/driving/auto-ecoles.csv`, `driving/register.py`):
- Matching by postcode + name: verify the 566 unmatched rows (mostly overseas departments, plus Monaco) and spot-check 50 random matches.
- `B_nombre_1pra` is "NC" for ~28% of schools, and these are imputed with the département median.
  - Is NC random? Compare it with label, age and size.
  - Test alternatives: imputation from SIRENE size class (`trancheEffectifsEtablissement`) or from other licence counts.
- Candidates are counted at the school's address, not where learners live.
- Which period do the pass rates and candidate counts cover? Find it in the nomenclature PDF on the data.gouv page or on the source site, and record it.
- Pass rates for small schools are noisy. Implement empirical-Bayes (beta-binomial) shrinkage before using them anywhere.
- One school in Paris 13e has 3,812 candidates. Identify multi-site schools and chains registered at one address and handle them.

**Census and BPE features:**
- Check every variable for missing values, implausible values (e.g. `sh1519` has a negative minimum) and how arrondissements are handled.
  - Some housing variables (`rp2023_logement.parquet`) have no ARM rows. How were arrondissement values filled in `model_data.pkl`?
  - `students per resident` is missing for Paris, Lyon, Marseille and Antibes (see HISTORY).
- **Vintage consistency:** census 2023 and BPE 2025 are used as *static* features in backtests starting in 2016/2019. Quantify the look-ahead. A practical test: re-run the backtests with census 2016/2019 vintages where they can be obtained (INSEE publishes them), or with only slow-moving variables, and compare the scores.
- **Spatial lag features** (`nb_*` in `driving/dcommon.py`): fixed 15 km radius, Lambert x/y in km, communes of all sizes.
  - Check the coordinate units.
  - Check the arrondissement coordinates.
  - Check edge effects at borders and coasts.

**Duplicates and domiciliation addresses:** about 400 beauty businesses sit at shared domiciliation addresses (e.g. Paris 8e). Build a generic detector (more than N establishments of unrelated activities at one address) and apply it to every study.

Each finding gets: the evidence (code, numbers), the impact on headline metrics (re-run them), and a fix.

---

## 3. Modelling review and improvement

### 3.1 Reproduce the current numbers first

Reproduce these exactly (±0.01) before changing anything:
- **Driving, density tournament** (`data/derived/driving/model_tournament.csv`):
  - best register density, LODO R² 0.345 (blend OLS+GB, feature set F3)
  - SIRENE all, 0.196 (random forest, F4)
  - by town size: 0.14 (5–10k) → 0.50 (50k+)
  - 99 cities: about 0.52
- **Driving, growth backtest** (`backtest.json`, `site_driving/data.json` → `val`):
  - ridge 2019→May 2026: rank correlation 0.67 on markets with 10+ establishments
  - top vs bottom fifth: +67% vs +3%
- **Driving, survival AUC:** about 0.61–0.64. Companies survive 84% vs sole traders 63%.
- **Beauty:** density LODO 0.426 (SIRENE 2026); growth 2019→23 R² 0.313 (naive 0.212).
- **Hair:** whatever FINDINGS.md reports. Verify it.

### 3.2 Validation critique

- **Variable selection inside the validation loop.** Beauty `model_v1.py` kept variables if they raised OOS R² by ≥0.3 points, using the same folds that report the final score. That is selection bias. Implement nested LODO (selection inside each outer fold) and report the honest score.
- **Hyperparameters** for GBM/RF were hand-set. Tune them in a nested way, or show the scores are insensitive to them.
- **Spatial leakage:** neighbouring départements share markets. Test buffered blocking, e.g. exclude adjacent départements from training when predicting a fold, and report how much the scores drop.
- **R² on log((n+0.5)/pop):** small counts make this metric noisy and depend on the +0.5 offset. Add count-appropriate metrics:
  - Poisson/NB deviance and pseudo-R²
  - rank metrics for the decision-relevant markets
  - calibration of predicted counts
  - Report by town size.
- **The noise ceiling failed** (`driving/noise.py`): counts are *under*-dispersed relative to Poisson, because a needs-based service spreads evenly. Model this properly, e.g. with COM-Poisson or a binomial-thinning view, and give an honest "maximum achievable" R² by size band.
- **Uncertainty:** bootstrap by département to put confidence intervals on every headline metric and on every rank in the rankings.

### 3.3 Better models: try them, keep only what beats the baseline out of sample

- **Hierarchical / mixed models:** département or region random intercepts (statsmodels MixedLM, or a Bayesian model), predicting new départements through the higher level.
- **Spatial econometrics:**
  - SAR/SEM models
  - geographically weighted regression for drivers that vary by region
  - spatial lag with distance-decay weights instead of a hard 15 km radius
- **Catchment and gravity models:** Huff / gravity accessibility from residences (IRIS level, `data/raw/insee/iris_struct_pop_2022.csv`) to existing businesses. This matters most for driving schools, whose customers are 15–25 year-olds travelling from home or school, and for arrondissements, where single-unit R² is low.
- **Count models done right:**
  - negative binomial with estimated dispersion
  - zero-inflated or hurdle models for small towns
  - GBM with a Poisson loss (`HistGradientBoostingRegressor(loss='poisson')`) on counts with an exposure offset
- **Monotonic constraints** in GBM where theory is clear (e.g. population).
- **Stacking** with a LODO-safe meta-learner instead of fixed 50/50 blends.
- **Growth models:**
  - dynamic panel structure (several start years stacked, with year effects)
  - partial pooling across periods
  - Check whether pooling the 2016→19, 2019→23 and 2022→26 windows improves forward forecasts.
  - A proper forward test: train on 2016→2019, forecast 2019→2023, never using later data.
- **Survival:**
  - discrete-time hazard or Cox models with time-varying local competition
  - competing risks (move vs closure: see `TASK_survival.md`)
  - calibration plots
  - SHAP for drivers
  - Check whether driving-school pass rate (shrunken) or quality label predicts survival. Note: the register is a current snapshot, so only survivors appear; design around this.
- **Interpretability:** SHAP or permutation importance computed out of fold, compared with the coefficient tables shown on the sites.

For every model you add, report a before/after table (towns, 141 markets, 99 cities, by size band, with CIs) in `docs/review/MODEL_RESULTS.md`. Keep the winner only if its improvement is outside the bootstrap noise.

### 3.4 Missing variables worth testing

Each must be the latest vintage, documented, committed under `data/raw/`, and tested one at a time inside nested LODO.

**Driving:**
- exam-centre locations and capacity (DDT/DREAL open data exists for some départements; national list from the Ministry of the Interior if available)
- waiting time between test attempts by département (official figures from parliamentary answers or prefecture reports)
- school-age cohorts by single year (INSEE)
- lycée enrolments (Ministry of Education open data, by establishment)
- apprenticeship contracts
- car-ownership change
- public-transport supply (GTFS stops on transport.data.gouv.fr, already an allowed host)
- online-platform instructor share by département

**Beauty and hair:**
- footfall proxies (shops within 300 m, from SIRENE)
- commercial vacancy
- rents by IRIS
- new housing deliveries (Sitadel)
- Grand Paris Express station openings as dated events
- student housing
- tourism nights

**All studies:**
- population growth 2017→2023 (census evolution files)
- QPV (priority neighbourhood) shares
- local business-creation climate (all-sector SIRENE creations per capita)

### 3.5 Rankings and shortlists

- Rankings average 5 forecast variants. Test whether a single well-validated model with bootstrap rank intervals is more honest. Show each market's 80% rank interval.
- Check the shortlist thresholds:
  - beauty: income ≥ €20k, catalysts from field notes
  - driving: candidates per median school and pass rate vs market medians
  - These are business judgements. Run a sensitivity analysis: how many shortlisted places survive ±20% threshold changes?
- **Driving:** markets with fewer than 10 establishments are excluded. Check this cutoff, and try a shrinkage forecast instead of exclusion.
- **Hair:** `rank_final4.py` uses 6 factors with 3,000 random weightings. Check whether that ranking would have predicted 2019→2023 outcomes, the same backtest as beauty and driving. If it fails, propose a validated replacement.
- **Ranking units:** check that the 141 markets are consistent across studies, then the 99 cities plus 45 arrondissements. The market set is defined from `data/derived/analysis/rank_final4.json`.

---

## 4. Code-quality refactor

Goal: one business-agnostic package that runs any NAF code from a config file. The README already claims the pipeline is reusable; make that true.

- Create `locmodel/`, a Python package, with these modules:
  - `sirene` (panel builder, any NAF list, legal-form split, cohorts)
  - `geo` (commune history mapping, PLM handling, spatial lags)
  - `features` (census/BPE/Filosofi loaders with vintages)
  - `validate` (LODO, nested LODO, buffered blocking, bootstrap)
  - `models` (registry of the tournament models)
  - `backtest`, `survival`, `rank`
  - `export` (data.json + lab.json builders)
- Add a YAML config per study (`configs/hair.yaml`, `beauty.yaml`, `driving.yaml`) listing:
  - NAF codes, BPE codes and extra sources
  - targets and feature sets
  - shortlist checks
- Add one command per study, e.g. `python -m locmodel run configs/driving.yaml`, which reproduces every derived file and the site.
- Keep the old scripts until the new pipeline reproduces their outputs, then move them to `legacy/` with a note.
- Add tests (pytest):
  - panel stock identities: stock(t2) = stock(t1) + openings − closures
  - no double counting of PLM
  - LODO folds never contain the test département
  - lab.json columns match what lab.js reads
  - deterministic seeds
- Add data-validation checks (e.g. pandera or plain asserts) on every derived table.
- Add a Makefile or task runner. Pin versions in `requirements.txt`.
- Remove absolute paths. Fix the hair pipeline so it runs from a clean clone.

---

## 5. Reports and model labs (front end)

Sites: `site/` (hair), `site_beauty/`, `site_driving/`. They are static, and the labs refit OLS/ridge with LODO in the browser from `lab.json`.

**Consistency checks:**
- Every number on each page must trace to a derived file. Write a script that extracts the numbers from `data.json` and checks them against the derived outputs.
- The lab's default scores must equal Python:
  - driving density, register OLS F3: 31%
  - driving growth 2019→26: about 20%, ρ 0.67
  - beauty density: 43%
  - beauty growth 2019→23: 31%
  - Add an automated Playwright test that asserts these.

**Merge the two forks** (`site_beauty/lab.js`, `site_driving/lab.js`) into one configurable lab module plus per-study config. Then bring the hair site's simulator up to the same lab standard.

**Lab features to add:**
- choice of model (OLS / ridge / Poisson-loss approximation) and validation scheme
- bootstrap intervals on the scores
- partial-dependence view for a chosen variable
- prediction intervals in the simulator from conformal residuals (by size band) instead of a single global standard deviation
- a "compare two towns" mode
- a map view of residuals (geo files exist in `data/raw/geo/` and `site/geo.json`)

**Performance and quality:**
- `lab.json` is about 1 MB: consider a columnar format, gzip/brotli, and lazy loading.
- Accessibility: keyboard use of the tabs, contrast, `aria` on charts, colour-blind-safe residual colours.
- Mobile layout at 375 px, using screenshots.
- Dark mode (the CSS uses `light-dark()`).

**Content:**
- Add a French version, since clients are French (i18n with a language toggle).
- Keep the brand: ink #15161a, gold #cdab4f, cream #f3ecdc, champagne #e2cfa3, DM Sans.
- Every chart must state its source and vintage.
- No AI provider names.
- Check claims: each sentence on the pages that states a result must match the current data. List mismatches.

**Deployment:** the three Vercel projects are static, with root dirs `site`, `site_beauty` and `site_driving`. Beauty and driving currently deploy production from branch `claude/dreamy-hamilton-a7fm50`. Do not push to that branch or to `main`, and do not change production deployments. Work on your own branch so pushes only create preview builds, and list the URLs.

---

## 5b. Study-specific checklists

Run each list fully. Don't stop at the study you happen to start with.

**Hair (96.02A, barbershops/hairdressers): the oldest and least tidy study.**
- `pipeline/` scripts carry absolute paths. Make them run from a clean clone.
- `analysis/` holds many superseded scripts (`edit_page*.py`, `rank*.py`, `analyze*.py`). Decide which ones produce the live `site/` and archive the rest.
- **Ranking:** `rank_final4.py` combines 6 factors with 3,000 random weightings, and it has never been backtested. Backtest it as in §3.5.
- **Survival task:** check `TASK_survival.md` (v1/v2, moves vs closures) against what was built (`analysis/surv_pool.py`). Finish it or report its status.
- **Other analyses:** check `gender.py`, `city_types.py`, `build_income.py` and `insights.py` for leakage and for claims on the site.
- **Simulator** (`site/sim.json`): validate its prediction intervals out of sample.
- **Social posts** (`social/posts/`, `analysis/social.py`, `legendes.md`):
  - every number must match current data
  - no AI provider names
  - no sole-trader names

**Beauty (96.02B):**
- `beauty/panel.py` lacks the 2025 commune-merge remap.
- `model_v1.py` has the selection bias described in §3.2.
- The shortlist relies on field notes (`candidates.py`, `final_rank.py`). Re-check each catalyst claim for a date and source.
- Check the domiciliation-address cleaning.
- Check `survival_micro.py`.
- Check `robust.py` (what it claims to show).

**Driving (85.53Z):**
- the register (NC imputation, shrinkage, multi-site schools)
- the `nb_*` 15 km lags
- the noise ceiling
- the exclusion of markets with fewer than 10 establishments
- shortlist thresholds
- whether exam-slot shortages by département can be added as a variable

**Cross-study:**
- A single shared `model_data.pkl` feeds all three studies. Check it once and document its columns and vintages.
- The same validation code must be used everywhere.
- Each site must show its sources and vintages the same way.

## 6. New studies (only after sections 2–5)

Propose, but don't build, the next three businesses where this method works best. For each, say:
- which NAF codes and which official registers or counts exist (like the driving register)
- what demand variable is observable
- which validation is possible

Candidates to assess include bakeries (10.71C), pharmacies (regulated entry, so test whether the model recovers the quota rule), physiotherapists, opticians, gyms (93.13Z), florists and veterinarians.

---

## 7. Deliverables and format

Put these in `docs/review/`:
1. `SUMMARY.md`: the 10 most important findings and improvements, ranked by impact on client decisions. Each gets:
   - one paragraph
   - the evidence (file:line, command, numbers)
   - status: fixed / proposed / rejected after testing
2. `ARCHITECTURE.md`, `DATA_AUDIT.md`, `MODEL_RESULTS.md` (before/after tables with CIs), `FRONTEND.md`.
3. Code changes on a new branch, in small commits, each message saying what changed and the metric effect.
4. A short "what changed for clients" note per study: did any recommended place move tier? Why?
5. A list of everything you could not verify, and what data or access would settle it.

**Priorities if time is short:**
1. Look-ahead and selection-bias fixes, with honest re-scored metrics.
2. Data correctness: commune mapping, closures, register imputation and shrinkage.
3. Uncertainty intervals on ranks and scores.
4. The best new model family per study.
5. Refactor and tests.
6. Front-end merge and i18n.

Be specific, run everything you claim, show numbers, and prefer one verified improvement over ten untested ideas.
