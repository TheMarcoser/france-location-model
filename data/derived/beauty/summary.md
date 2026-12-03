# Beauty institutes (NAF 96.02B): SIRENE extract summary

Source: SIRENE establishment and legal-unit stock, 1 May 2026. Mainland France only (9,539 overseas records excluded). Script: `analysis/beauty_extract.py`.

## Key numbers
- Active 96.02B: 113,972 (96.02A: 110,271). Closed records: 152,151. Communes with at least one: 16,596.
- Employer (current flag): 14,075 (12%).
- Shop 20,275 / home 22,644 / unknown 71,053 (62%). See caveat 1.
- Segments by sign (active): nails 11,611; spa/massage 2,234; lashes/brows 1,620; makeup 532; hair removal/laser 366; aesthetic/medical 77; tanning 20; other named 37,316; no sign 60,076 (53%).
- Openings by year: 2010 12,244; 2019 13,516; 2021 17,236; 2022 19,339; 2023 19,605; 2024 22,156; 2025 23,455.
- Last 12 months to 1 May 2026: 22,366 opened, 11,918 closed (closures are registered late, so the net figure is optimistic).
- Chains (same normalised sign at 5+ active sites): 569 signs, 6,104 sites. Largest clear brands: Body Minute 277, Esthetic Center 99, Qipao 96, Un Temps Pour Soi 64, Dépil Tech 50.

## Survival, 2012–2021 cohorts
| Group | 96.02B 3y | 96.02A 3y | 96.02B 5y | 96.02A 5y |
|---|---|---|---|---|
| All | 58.5% | 72.7% | 43.1% | 60.5% |
| Moves counted as survival (upper bound) | 70.9% | 81.5% | 59.6% | 72.7% |
| Sole trader | 54.9% | 65.4% | 39.0% | 51.7% |
| Company | 76.7% | 85.4% | 63.8% | 75.9% |
| Employer (current flag) | 79.5% | 85.4% | 67.3% | 76.4% |
| Non-employer | 56.0% | 67.5% | 40.2% | 54.0% |

- Beauty 3-year survival by cohort: 46% (2012) to 64% (2021).
- Shop vs home (3y, register code known): shop 70.3%, home 58.0% (hair: 85.2% vs 72.8%).
- Segments (3y): hair removal 74.7%, spa/massage 64.6%, lashes/brows 63.5%, nails 56.0%.

## Method
- Closure date = `dateDebut` when `etat == 'F'`; censored at 1 May 2026.
- Move = closed establishment whose SIREN opened another same-NAF site within 90 days (27% of closures; inflated by multi-site firms).
- Sole trader = `categorieJuridiqueUniteLegale == 1000`.

## Caveats
1. Shop vs home is unreliable: NAF25 puts all beauty under 96.22Y; the only split is the craft-register subcode (9602BA shop / 9602BB home, assumed by analogy with hair), present for 44% of records and almost absent after 2022.
2. The employer flag is the current one, not at opening.
3. 33% of active beauty sites have no coordinates (hair: about 10%).
4. Segments are regex matches on sign names; 53% have no sign.
5. Chains are by sign, not legal entity; generic signs are flagged in the CSV.
6. Survival rates are descriptive (no controls).
