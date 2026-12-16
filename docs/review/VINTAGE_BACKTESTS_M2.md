# Round 3 Mission 2 — Vintage-Matched Historical Backtests (`docs/review/VINTAGE_BACKTESTS_M2.md`)

**Date:** 2026-12-14  
**Scope:** Replace all 2023–2025 census, Filosofi, and BPE covariates used in the historical backtests of all three studies (Hair `96.02A`, Beauty `96.02B`, Driving `85.53Z`) with strictly pre-cut-off historical INSEE vintages (`<= cut-off`), harmonised to COG 2025 commune geography with all 45 Paris, Lyon, and Marseille arrondissements preserved separately.

---

## 1. Historical Sources & COG 2025 Harmonisation

Built reproducibly by [`tools/build_historical_insee.py`](../../tools/build_historical_insee.py) from compact raw extracts stored in `data/raw/insee_hist/` (`17 MB` total, all registered in [`data/raw/SOURCES.md`](../../data/raw/SOURCES.md) §5):

| Backtest Cut-off | Demographics, Age, Sex, Jobs, Unemployment, Students, Commuting, Part-Time | Housing (`sh_nocar`, `sh_sec`) | Median Income (`med`, `lmed`) | Equipment & High-Street Facilities |
|---|---|---|---|---|
| **1 Jan 2016** (`2016→19`, `2016–18` surv train) | INSEE RP **2016** (`1 Jan 2016` ref., IRIS pop + emp-pop + carac-emp; 45 PLM ARMs) | INSEE RP Logement **2012** (COG 2025, 45 PLM ARMs) | INSEE Filosofi **2016** (45 PLM ARMs) | SIRENE point-in-time **`< 2016-01-01`** |
| **1 Jan 2019** (`2019→23`, `2019→24`, `2019→26`, `2019–21` surv test) | INSEE RP **2019** (`1 Jan 2019` ref., IRIS pop + emp-pop + carac-emp; 45 PLM ARMs) | INSEE RP Logement **2017** (COG 2025, 45 PLM ARMs) | INSEE Filosofi **2018** (strictly `< 2019-01-01`, 45 PLM ARMs) | SIRENE point-in-time **`< 2019-01-01`** |
| **1 Jan 2022** (`2022→26` Driving) | INSEE RP **2019** (`<= 2022`, 45 PLM ARMs) | INSEE RP Logement **2017** (`<= 2022`) | INSEE Filosofi **2019** (`<= 2022`, 45 PLM ARMs) | SIRENE point-in-time **`< 2022-01-01`** |

- **COG 2025 harmonisation:** Transitive crosswalk from `v_mvt_commune_2025.csv` (1,860 historical commune mergers/absorptions since 2010, including Pierrefitte-sur-Seine `93059 -> 93066`). Counts are summed across merged communes; median incomes are weighted by fiscal households/persons.
- **PLM arrondissements:** `45/45` arrondissements present with **zero missing values** across all 30 historical covariates and **zero parent-city double-counting** (`75056`, `69123`, `13055` excluded).
- **Equipment counts (BPE replacement):** INSEE no longer hosts standalone commune-level BPE 2018/2019 archives (the Melodi `DS_BPE_EVOLUTION` dataset is supra-communal only). To guarantee strict zero look-ahead (`< cut-off`), all 10 equipment covariates (`physio`, `derm`, `clothes`, `hyper`, `ltour`, `lycees`, `higher`, `stations`, `apprent`, `ftravail`) are reconstructed point-in-time from the full SIRENE establishment stock (`data/raw/sirene/etablissements/`), including exact France Travail SIREN `130005481` (`r = 0.951` vs BPE 2025), tourist lodgings `55.10Z/20Z/30Z` (`r = 0.991`), clothing shops `47.71Z` (`r = 0.979`), hypermarkets `47.11F` (`r = 0.918`), and physiotherapists `86.90E` (`r = 0.881`).
- **Spatial & geographic covariates:** `cadres_10`, `ld_pole50k` (distance to nearest *other* 50k+ town), `is_top10`, and Driving's 15 km neighbour densities (`nb_a_*`, `nb_c_*`) are all recomputed using cut-off populations (`r = 0.982–0.996` vs 2023).

---

## 2. Old (2023–25 Controls) vs New (Strictly Vintage-Matched) — Paired Département Bootstrap

Computed by [`tools/compare_vintage_backtests.py`](../../tools/compare_vintage_backtests.py) (`B = 500` paired département-clustered bootstrap resamples; full JSON in `data/derived/vintage_backtest_comparison.json`). An asterisk (`*`) marks differences whose 95% CI excludes zero.

### 2.1 Hairdressers & Barbershops (`96.02A`)

| Metric | Old (2023 Controls) | New (Strictly `<= 2019`) | Diff (`New − Old`) | Dep. Boot 95% CI | Sig? | Verdict |
|---|---:|---:|---:|---|---|---|
| 2019 density LODO R² (`2,198 towns 5k+`) | `0.5651` | **`0.5476`** | `−0.0175` | `[−0.0252, −0.0101]` | `*` | Small real drop (−1.8 pts) once 2023 pop/census look-ahead is removed |
| **Our ranking** (`legacy_v1_pre2019`): 3y econ surv spread (Top 25 vs Bot 25) | `+6.20 pp` (`94.2% vs 88.0%`) | **`+5.83 pp`** (`94.0% vs 88.2%`) | `−0.37 pp` | `[−1.32, +1.39]` | — | **Holds completely** (`94% vs 88%`; `ρ = +0.247`, `p = 0.0056`) |
| **Our ranking**: Spearman ρ vs 3y econ survival (`141 markets`) | `+0.2436` | **`+0.2474`** | `+0.0038` | `[−0.0174, +0.0398]` | — | **Holds** (slightly stronger) |
| **Alternative weighted to survival** (`upgraded_v2_pre2019`): surv spread | `+5.66 pp` (`93.2% vs 87.5%`) | **`+5.66 pp`** (`93.2% vs 87.5%`) | `0.00 pp` | `[−1.32, +0.69]` | — | **Identical** (`93% vs 88%`; `ρ = +0.222`, `p = 0.0133`) |
| **"Room" only** (`density_room_only_pre2019`): 3y econ surv spread | `+2.45 pp` (`92.4% vs 89.9%`) | **`+0.26 pp`** (`90.8% vs 90.6%`) | `−2.19 pp` | `[−4.37, +1.35]` | — | **Collapses to zero** once 2023 pop/census look-ahead is removed |
| **"Room" only**: Spearman ρ vs 2019→24 net growth (`141 markets`) | `+0.0975` | **`+0.0443`** | `−0.0531` | `[−0.0977, −0.0097]` | `*` | **Significantly weaker** — confirms "room" alone has zero predictive signal |

### 2.2 Beauty Salons (`96.02B`)

| Metric | Old (2023–25 Controls) | New (Strictly `<= origin`) | Diff (`New − Old`) | Dep. Boot 95% CI | Sig? | Verdict |
|---|---:|---:|---:|---|---|---|
| 2019 density LODO R² (`2,198 towns 5k+`) | `0.3469` | **`0.3588`** | `+0.0118` | `[−0.0080, +0.0284]` | — | Slightly higher with matching 2019 census & population |
| **Growth `2019→2023` Full Forecast LODO R² (`2,198 towns`)** | `0.3134` | **`0.3002`** | `−0.0132` | `[−0.0227, −0.0033]` | `*` | **Statistically significant −1.3 pt drop** (`31% → 30%`, still beats naive `21%` by +9 pts) |
| Growth `2019→2023` `+ model gap` LODO R² (`2,198 towns`) | `0.2614` | **`0.2527`** | `−0.0088` | `[−0.0167, −0.0024]` | `*` | Small −0.9 pt drop (`26% → 25%`) |
| Growth `2016→2019` Full Forecast LODO R² (`2,198 towns`) | `0.1422` | **`0.1385`** | `−0.0037` | `[−0.0141, +0.0072]` | — | **Holds** (no significant change) |
| Growth `2019→2026` Full Forecast LODO R² (`towns 20k+`) | `0.4353` | **`0.4248`** | `−0.0106` | `[−0.0405, +0.0241]` | — | **Holds** (no significant change) |
| **99-city backtest `2019→2023` Spearman ρ** | `0.5696` | **`0.5794`** | `+0.0098` | `[−0.0295, +0.0535]` | — | **Holds completely** (slightly stronger) |
| Town-level 3y econ survival Spearman ρ vs model gap | `−0.0310` | **`−0.0280`** | `+0.0030` | `[−0.0101, +0.0175]` | — | **Unchanged** (zero survival signal from room) |

### 2.3 Driving Schools (`85.53Z`)

| Metric | Old (2023–25 Controls) | New (Strictly `<= origin`) | Diff (`New − Old`) | Dep. Boot 95% CI | Sig? | Verdict |
|---|---:|---:|---:|---|---|---|
| `2019→2023` Ridge full LODO R² (`2,198 towns`) | `0.1161` | **`0.1164`** | `+0.0002` | `[−0.0077, +0.0078]` | — | **Identical** |
| `2019→2023` Markets 10+ Spearman ρ | `0.6174` | **`0.6066`** | `−0.0109` | `[−0.0642, +0.0325]` | — | **Holds** (`0.62 → 0.61`) |
| `2016→2019` Ridge full LODO R² (`2,198 towns`) | `0.1288` | **`0.1296`** | `+0.0009` | `[−0.0072, +0.0084]` | — | **Identical** |
| `2016→2019` Markets 10+ Spearman ρ | `0.4000` | **`0.3703`** | `−0.0297` | `[−0.0908, +0.0191]` | — | **Holds** (`0.40 → 0.37`, n.s.) |
| **`2019→2026` Ridge full LODO R² (`2,198 towns`)** | `0.1889` | **`0.1957`** | `+0.0069` | `[−0.0013, +0.0161]` | — | **Holds** (`0.189 → 0.196`) |
| **`2019→2026` Markets 10+ Spearman ρ** | `0.6716` | **`0.6717`** | `+0.0001` | `[−0.0348, +0.0297]` | — | **Identical (`0.67`)** |
| `2022→2026` Ridge full LODO R² (`2,198 towns`) | `0.1408` | **`0.1443`** | `+0.0035` | `[−0.0042, +0.0112]` | — | **Holds** (`0.141 → 0.144`) |
| `2022→2026` Markets 10+ Spearman ρ | `0.5222` | **`0.5397`** | `+0.0174` | `[−0.0201, +0.0504]` | — | **Holds** (`0.52 → 0.54`) |

---

## 3. Main Scientific Takeaways

1. **All headline backtest conclusions survive strictly vintage-matched testing:** Hair's ranking still separates 3-year economic survival by `+5.8 pts` (`94.0%` vs `88.2%`, `ρ = +0.247`, `p = 0.0056`), Beauty's growth forecast still explains `30.0%` OOS variance across towns (vs `21.2%` naive) and `ρ = 0.579` across the 99 cities, and Driving's Ridge forecast holds `ρ = 0.67` on `2019→May 2026` and `ρ = 0.61` on `2019→2023`.
2. **Quantified look-ahead bias that existed before Mission 2:** Using 2023–2025 covariates slightly flattered Beauty's `2019→2023` town growth R² by `+1.3 pts` (`31.3% → 30.0%`, 95% CI excludes zero) and inflated Hair's `"Room"`-only 2019→2024 growth correlation by `+0.053` (`+0.098 → +0.044`, 95% CI excludes zero; survival spread dropped from `+2.45 pp` to `+0.26 pp`). Removing that look-ahead makes the Hair study's central finding — that cross-sectional "room" alone does not predict survival or growth — even cleaner and stronger.
3. **Zero post-cut-off covariates remain in any backtest:** Enforced programmatically via `max_year <= cutoff_year` assertions in `beauty/common.py`, `driving/dcommon.py`, `analysis/backtest_hair_pre2019.py`, `analysis/rank_v2.py`, and CI-verified in `tests/test_claims.py`.
