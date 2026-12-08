# Task: predict whether a new hair salon survives (version 1, then 2)

Read `CLAUDE.md`, `README.md`, `HISTORY.md` and `FINDINGS.md` first. Work in this repo. Put new code in `survival/` and outputs in `data/derived/survival/`.

## Goal
For a new hair salon at a given address, predict the chance it is still open (or was sold) 3 and 5 years after opening. Then find which factors raise or lower that chance. This replaces "salon density" as the main question: the density model's "room" did not predict survival (|r| ≤ 0.2).

## Version 1: only data already in the repo

### 1. Build the cohort
- Source: `data/raw/sirene/etablissements/naf_96.parquet`. Keep `activitePrincipaleEtablissement == '96.02A'` (also check `activitePrincipaleNAF25Etablissement` in 96.21G/96.21H).
- Entry: `dateCreationEtablissement` between 2012-01-01 and 2021-12-31, mainland France.
- Exit: closed if `etatAdministratifEtablissement == 'F'`. The closure date is `dateDebut` (start of the closed period). Censor at 2026-05-01. Treat the last 6 months as unreliable, because closures are registered late.
- **Moves:** a closed establishment whose `siren` (first 9 digits of `siret`) opens another 96.02A establishment within 90 days is a move, not a failure. Keep it as a separate exit and run a check where it counts as survival.
- **Type flags:**
  - salon vs home/mobile: NAF25 96.21G/H, or craft-register codes 9602AA/9602AB (see `analysis/gender.py`)
  - men's salon by name (regex in `analysis/gender.py`)
  - chain: same sign at 5 or more sites
  - employer at start
  - legal form, sole trader vs company (`categorieJuridiqueUniteLegale` from `data/raw/sirene/unites_legales/`)
  - founder sex (`sexeUniteLegale`, sole traders only)
  - opening year
- Expect about 55,000 openings. Report counts by year and type before modelling.

### 2. Point-in-time features (the situation on the opening date, never today's)
Use Lambert-93 coordinates. About 10% have none: fall back to the town centre and add a flag.
- **Competition:** among other 96.02A establishments open on the opening date (created before it and not closed before it):
  - count within 100, 300 and 1,000 m
  - median age of those competitors
  - number opened within 300 m in the previous 24 months
  - nearest competitor distance
- **High street within 200 m, open on the opening date, from the other `naf_XX` files:**
  - retail (47.*)
  - cafés and restaurants (56.*)
  - bakeries (10.71C/D)
  - pharmacies (47.73Z)
  - beauty (96.02B)
  - total active establishments
- **Town context:** join the commune features from `data/derived/model/feats3.pkl`: the 15 final-model variables plus BPE density and the slim model's expected vs actual salons. Also add:
  - town population growth
  - the town's share of salons opened in the previous 5 years that closed within 3 years (the local failure rate, computed only from cohorts before the opening year)

### 3. Models
- **Headline:** discrete-time hazard (logit on salon-years) or Cox proportional hazards, with competing risks: failure vs move. Also fit a binary logit for "survived 3 years", as the simplest benchmark.
- **Separate models** for shops and home hairdressers. Home businesses close for personal reasons, so they will be noisy.
- **Non-linear check:** gradient-boosted survival (e.g. scikit-survival) only after the linear model.

### 4. Validation (the point of the exercise)
- **Temporal split:** train on openings 2012–2018, test on 2019–2021. Compare against the 2020 COVID year.
- **Report:**
  - C-index
  - calibration: predicted vs actual 3-year survival by decile
  - lift: actual 3-year survival of the top 10% vs bottom 10% of predicted locations in the test set
- **Baselines to beat:** (a) the national survival rate by type and year; (b) the town average.
  - If location features add less than about 2 points of C-index over the baselines, say so plainly. The answer then is that location data doesn't predict survival.
- **Effects table:** odds or hazard ratio per typical gap (25th→75th percentile), 95% interval and p-value, with cluster-robust standard errors by commune.

### 5. Outputs
- `data/derived/survival/cohort.parquet`, plus the model results as JSON.
- `survival/REPORT.md`: method, validation numbers, effects and limits, in plain language (same style as FINDINGS.md).
- A new section in `site/index.html`: "Will a new salon last here?", with the validation and the effects. If validation is good, add an address-level predicted 3-year survival to the simulator.

## Version 2: add data (only after version 1 is validated)
1. **BODACC** (official legal announcements; free; DILA API at bodacc-datadila.opendatasoft.com, dataset "annonces-commerciales"):
   - separate court-ordered liquidations and receiverships (real failure) from business sales (success, with sale price)
   - match on SIREN
   - redo the outcome as: failure / sold / moved / still open
2. **DVF geolocated** (files.data.gouv.fr/geo-dvf/latest/): median price per m² of "local industriel, commercial ou assimilé" sales within 300 m in the 3 years before opening. This is a proxy for rent and footfall.
3. **INSEE Iris data** (Filosofi income and census by Iris) and the **200 m grid** (Filosofi carroyé): who lives around the address.
4. **Transport stops:** national GTFS feeds from transport.data.gouv.fr. Distance to the nearest metro, tram or train stop and the number of stops within 300 m.
5. **INPI published accounts:** revenue and profit for limited companies only. Use it as a secondary "success" outcome on that subset.

Re-run the same validation and report the gain from each new source separately.

## Rules
- Never use information from after the opening date as a feature (no leakage). Check this explicitly.
- Publish aggregates only. Never publish sole traders' names.
- Client-facing text never names specific AI providers.
- Say what the model can't see: the founder's skill, prices, the premises, reviews.
- Commit after each step with a clear message. Store large outputs as parquet under 100 MB per file.

## Side task: split Toulouse (and other big cities) into neighbourhoods
Toulouse has no arrondissements. Options:
- (a) IRIS level, using the INSEE BPE geolocated file (equipment with IRIS codes), census and Filosofi by IRIS, and IRIS contours. About 2,000 residents per IRIS: too noisy for salon counts alone, so group IRIS into larger areas.
- (b) The city's 6 sectors / 20 quartiers, if an official IRIS→quartier table can be found.
Then add those areas to rank_arr.py like the Paris, Lyon and Marseille arrondissements.
