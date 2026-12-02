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
