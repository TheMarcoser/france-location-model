# Archived Legacy Scripts

These 29 scripts were superseded during the v2 econometric overhaul and Round 2 audit (Dec 2026). They are preserved here for historical traceability only and are **not** executed by any active pipeline.

Before moving these files, the live Hair report (`site/index.html` and `site/data.json`) was verified to reproduce byte-for-byte from pre-patch commit `b7721f8` using the active pipeline order documented in `HISTORY.md`:

```bash
python3 analysis/rank_arr_fix.py
python3 analysis/rank_v2.py
python3 analysis/update_site_v2.py
python3 analysis/edit_v2_plain.py
```

Note: `data/derived/analysis/rank_final4.json` remains in place because `beauty/` and `driving/` read it for the 99-city universe definition.

## Replacement Map

| Archived Script | Former Role | Replaced By |
|---|---|---|
| `legacy/analysis/edit_page.py` | Early HTML report patcher (v1) | `analysis/update_site_v2.py` + `analysis/edit_v2_plain.py` |
| `legacy/analysis/edit_page2.py` | Early HTML report patcher (v2) | `analysis/update_site_v2.py` + `analysis/edit_v2_plain.py` |
| `legacy/analysis/edit_page4.py` | Early HTML report patcher (v4) | `analysis/update_site_v2.py` + `analysis/edit_v2_plain.py` |
| `legacy/analysis/edit_page5.py` | Early HTML report patcher (v5) | `analysis/update_site_v2.py` + `analysis/edit_v2_plain.py` |
| `legacy/analysis/edit_page6.py` | Early HTML report patcher (v6) | `analysis/update_site_v2.py` + `analysis/edit_v2_plain.py` |
| `legacy/analysis/edit_page7.py` | Early HTML report patcher (v7) | `analysis/update_site_v2.py` + `analysis/edit_v2_plain.py` |
| `legacy/analysis/edit_arr.py` | Arrondissement HTML patcher (NAF25-leaked rank) | `analysis/edit_v2_plain.py` |
| `legacy/analysis/redesign.py` | One-off layout redesign patcher | `analysis/edit_v2_plain.py` |
| `legacy/pipeline/edit_page3.py` | Early HTML report patcher (v3) | `analysis/update_site_v2.py` + `analysis/edit_v2_plain.py` |
| `legacy/analysis/rank.py` | Initial 99-city ranking (v1) | `analysis/rank_arr_fix.py` + `analysis/rank_v2.py` |
| `legacy/analysis/rank5.py` | Early 5-factor ranking | `analysis/rank_arr_fix.py` + `analysis/rank_v2.py` |
| `legacy/analysis/final_rank.py` | Early combined ranking | `analysis/rank_arr_fix.py` + `analysis/rank_v2.py` |
| `legacy/analysis/rank_final2.py` | City ranking v2 (SIRENE 5-year) | `analysis/rank_arr_fix.py` + `analysis/rank_v2.py` |
| `legacy/analysis/rank_final3.py` | City ranking v3 (old model) | `analysis/rank_arr_fix.py` + `analysis/rank_v2.py` |
| `legacy/analysis/rank_final4.py` | City ranking v4 (full commune model) | `analysis/rank_arr_fix.py` + `analysis/rank_v2.py` |
| `legacy/analysis/rank_final5.py` | City ranking v5 (slim model, pre-arrondissement) | `analysis/rank_arr_fix.py` + `analysis/rank_v2.py` |
| `legacy/analysis/rank_arr.py` | 141-market ranking using NAF25-first shop filter (had survivorship leak) | `analysis/rank_arr_fix.py` (consistent shop definition) |
| `legacy/pipeline/rank_final3.py` | Duplicate copy of `rank_final3.py` | `analysis/rank_arr_fix.py` + `analysis/rank_v2.py` |
| `legacy/pipeline/rank_final4.py` | Duplicate copy of `rank_final4.py` | `analysis/rank_arr_fix.py` + `analysis/rank_v2.py` |
| `legacy/analysis/gender.py` | NAF25-based salon/home & men/women classifier (had NAF25 & employer leaks) | `survival/build_cohort.py` (Craft Register `9602AA`/`9602AB` + business-name regex) |
| `legacy/pipeline/gender.py` | Duplicate copy of `gender.py` | `survival/build_cohort.py` |
| `legacy/analysis/sirene_flows.py` | Legacy SIRENE flow/employer script (had end-of-life employer leak) | `survival/build_cohort.py` + `analysis/rank_arr_fix.py` |
| `legacy/analysis/surv_pool.py` | Legacy pooled survival script without competing-risks split | `survival/build_cohort.py` + `survival/train_models.py` |
| `legacy/analysis/analyze.py` | First-phase exploratory summary | `pipeline/model_v2.py` + `survival/train_models.py` |
| `legacy/analysis/analyze2.py` | First-phase exploratory summary v2 | `pipeline/model_v2.py` + `survival/train_models.py` |
| `legacy/analysis/analysis_v2.py` | First-phase city regression summary | `pipeline/model_v2.py` |
| `legacy/pipeline/build_v1.py` | First-draft commune table builder (pre-arrondissement fix) | `pipeline/build2.py` |
| `legacy/pipeline/shot.py` | Cloud-workspace screenshot helper | Local browser / Vercel preview |
| `legacy/pipeline/shot2.py` | Cloud-workspace screenshot helper v2 | Local browser / Vercel preview |
