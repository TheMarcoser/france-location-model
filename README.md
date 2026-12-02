# Business location model, France (first case: hairdressers, NAF 96.02A)

Pipeline order (each script reads the previous one's output):
1. `sirene_cov.py`: counts active establishments per commune or arrondissement from the SIRENE stock (May 2026, Hugging Face mirror Data-Gouv-ML), plus salon coordinates and commune centroids.
2. `build2.py`: base table. Communes plus the PLM arrondissements; INSEE BPE 2025 counts, URSSAF 2025 jobs, rents 2023, geography.
3. `feats.py`: catchment variables (population and salons in rings 0–40 km, distances to nearest salon and to 10k/50k cities, biggest town within 10 km).
4. `addinsee.py`, `addmore.py`: census 2023 (age, sex, social class, movers), Filosofi 2023 income, housing 2023 (second homes, flats, no car), Iris 2022 foreign/immigrant shares, 10 km area averages.
5. `model.py`: Poisson count models on all places; out-of-sample check by département; fixed-effect ceiling; gradient-boosting check.
6. `towns.py`: OLS on log salons per resident for towns of 5,000+ (the decision market).
7. `rank_final4.py`: city ranking (6 factors, 3,000 random weightings).

Raw sources (download, not committed): SIRENE parquet (HF Data-Gouv-ML), INSEE census 2023 base_cc_evol_struct_pop_2023, FILOSOFI_CC 2023, DS_RP_LOGEMENT_PRINC_2023, base-ic-evol-struct-pop-2022, HF mirrors for the URSSAF commune×APE table, rents 2023, the commune list 2025 and refgeo.

To reuse for another business: change the activity code (96.02A) in `sirene_cov.py` and the dependent counts in `build2.py`; the covariates and catchment are business-agnostic.

## Repository layout
- `data/raw/sirene/etablissements/naf_XX.parquet`: the full SIRENE establishment stock (1 May 2026, all 43.3M rows, open and closed), split by the first 2 digits of the activity code (68 and 47 split into parts). Columns are slimmed to activity, dates, status, address, coordinates, signs and employer flag. Load one trade with `pd.read_parquet('data/raw/sirene/etablissements/naf_96.parquet')`.
- `data/raw/sirene/unites_legales/`: the legal-unit stock (all rows, personal first and last names dropped).
- `data/raw/insee/`: census 2023 age/sex/class by commune and arrondissement, census 2023 housing, Iris 2022 population (foreign/immigrant), Filosofi 2023 income by commune.
- `data/raw/other/`: commune list 2025 (centres, density grid), URSSAF jobs by commune×APE (latest), rents 2023, geographic reference (AAV), classified tourist accommodation.
- `data/collected/`: everything gathered in the first phase: BPE 2025 by commune, populations, demographics by département and city, SIRENE flows, Étude Locale, business sales, URSSAF, web presence, and the scripts that built them.
- `data/derived/`: hairdresser extracts and classification, commune feature tables (`feats3.pkl`, `model_data.pkl`, `towns.pkl`), model results, rankings and analysis JSON.
- `analysis/`: scripts for the city analysis, gender classification, flows, survival, rankings and social images.
- `site/`: the HTML report (index.html + data.json + geo.json). Serve it with `python3 -m http.server` from `site/`.
- `social/posts/`: social media images and captions.
- `FINDINGS.md`: results in one page.

Note: scripts were written in a cloud workspace with absolute paths (`/home/claude/...`). Map them to this repo when re-running:
- `sirene_raw` → `data/raw/sirene`
- `hf` → `data/raw/other` and `data/raw/insee`
- `barbershops` → `data/collected`
- `model` → `data/derived/model`
- `work` → `analysis` and `data/derived/analysis`
