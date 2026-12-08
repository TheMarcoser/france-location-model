# How this was built: decisions, fixes and dead ends

Everything below happened while building the report (Nov–Dec 2026). Read it before changing the pipeline.

## Data decisions
- **Most recent data everywhere:**
  - BPE 2025, SIRENE stock 1 May 2026 (Hugging Face mirror Data-Gouv-ML, because static.data.gouv.fr was blocked)
  - census 2023, Filosofi 2023, Iris 2022 (latest at Iris level), URSSAF 2025, rents 2023
- **Arrondissements:** BPE lists Paris, Lyon and Marseille both as whole cities and by arrondissement.
  - City totals exclude arrondissement codes: 751xx, 6938x, 132xx except 13200. The first total was inflated to 100,559 before this fix; the true total is 95,049.
  - The commune model uses the 45 arrondissements instead of the 3 cities.
- **Population growth:** measured 2019→2022 on today's boundaries. Évry-Courcouronnes (merged 2019) otherwise showed a false +3.4%/yr.
- **Students per resident:** missing for Paris, Lyon, Marseille and Antibes (source coding issue), treated as missing.
- **Men's vs women's salons:** no official field, so classification uses business names only (regex in analysis/gender.py). Personal names are never used or published.
- **Closure date:** SIRENE `dateDebut` of the last period when `etatAdministratifEtablissement == 'F'`.
- **Salon vs home:** NAF25 96.21G = salon, 96.21H = home/mobile. Craft-register codes 9602AA / 9602AB are also used.

## Model evolution
1. **99-city regression**, 5 variables: R² 0.66, in sample only, so flattering.
2. **Commune-level Poisson** on 34,770 places, plus a towns-of-5,000+ linear model on log density, scored out of sample by leaving out one département at a time:
   - all 29 variables: 49%
   - final 15 variables: 51% (LASSO confirmed the selection)
3. **Robustness checks:**
   - Poisson and negative binomial: about 50%
   - gradient boosting: 45%
   - adding neighbouring towns' density (spatial lag): 53%
   - in-sample ceiling with département dummies: about 58%
   - residual Moran's I = 0.094, significant
   - age-share VIF up to 17
4. **Bresnahan–Reiss** entry thresholds on 877 isolated markets.
5. **Ranking versions:** v1 (Étude Locale 1-year), v2 (SIRENE 5-year), v3 (combined, old model), v4 (full commune model), v5 (slim model, current).

## Findings that changed on review
- "Retiree-heavy" and "rents among the highest" claims were removed (unsupported).
- Age: positive on its own, but in the full model every age group is compared with adults aged 25–64.
- The high street (small shops, cafés) is the strongest predictor. It is correlation, not cause.
- The model's "room" (expected minus actual salons) does NOT predict later openings or survival (|r| ≤ 0.2). This is why the next step is a survival model (TASK_survival.md).

## Environment notes (the cloud workspace where this was built)
- Blocked there: static.data.gouv.fr, recherche-entreprises.
- Reachable: insee.fr (after allowlisting), Hugging Face, GitHub, PyPI and npm.
- Scripts still use absolute paths from that workspace. See the path map in README.md.

## Brand constraint (100horizon)
- Client-facing material never names specific AI providers.
- Fonts: DM Sans. Colours: #15161a background, #cdab4f gold, #f3ecdc cream, #e2cfa3 champagne.

## Driving schools (NAF 85.53Z), Dec 2026
- New pipeline in `driving/` (see `data/raw/driving/README.md` for the run order). Site in `site_driving/` (static: index.html + lab.json; deployed on Vercel at driving-schools-france.vercel.app).
- Targets: SIRENE all / companies / sole traders, BPE 2025 A304, official register of approved schools (with first-attempt candidates and pass rates).
- Model tournament (`model_tournament.csv`): 9 models × 5 variable sets × 5 targets, leave-one-département-out. Density is weakly predictable in small towns (integer counts), ~50% in towns of 50k+ and at city level. Blend OLS+GB / random forest win for density; ridge wins for growth.
- Ranking uses the growth forecast of all establishments; markets with <10 establishments are not ranked (backtest rho rises from 0.58 to 0.62–0.67 without them).
- Candidates per school uses the median school (one very large school inflated the Paris 13e mean).
- Pierrefitte-sur-Seine merged into Saint-Denis on 1 Jan 2025: mapped 93059 -> 93066. The beauty panel does not remap it (14 driving / few beauty businesses; minor).
