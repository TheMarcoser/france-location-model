# Archived Legacy Scripts

These scripts were superseded during the v2 econometric overhaul, Round 2 audit, and Round 3 Mission 4 consolidation into the shared [`locmodel/`](../locmodel/) engine. They are preserved here for historical traceability only and are **not** executed by any active pipeline.

## Active Rebuild Commands (Round 3 Mission 4+)

All three studies now rebuild from YAML configs (`configs/{driving,beauty,hair}.yaml`) through a single shared engine:

```bash
python3 -m locmodel build driving && python3 -m locmodel verify driving
python3 -m locmodel build beauty  && python3 -m locmodel verify beauty
python3 -m locmodel build hair    && python3 -m locmodel verify hair
# Or all three at once:
python3 -m locmodel build all && python3 -m locmodel verify all
```

---

## Round 3 Mission 4 Archive (Superseded by `locmodel/`)

- `legacy/driving/`: superseded `driving/*.py` scripts (`dcommon.py`, `backtest.py`, `survival.py`, `rank.py`, `shortlist.py`, `export_lab.py`, `export_page.py`), replaced by `locmodel/studies/driving.py` + `configs/driving.yaml`. Upstream raw-data extraction scripts (`driving/panel.py`, `driving/register.py`, `driving/build_feats.py`, `driving/models.py`, `driving/noise.py`) remain in `driving/`.
- `legacy/beauty/`: superseded `beauty/*.py` scripts (`common.py`, `backtest.py`, `robust.py`, `survival_micro.py`, `rank_cities.py`, `final_rank.py`, `shortlist.py`, `export_lab.py`, `export_page.py`), replaced by `locmodel/studies/beauty.py` + `configs/beauty.yaml`. Upstream raw-data extraction scripts (`beauty/panel.py`, `beauty/build_census_feats.py`, `beauty/model_v0.py`, `beauty/model_v1.py`, `beauty/candidates.py`, `beauty/city_quality.py`) remain in `beauty/`.
- `legacy/hair/`: superseded Hair ranking/backtest/export scripts (`rank_arr_fix.py`, `backtest_hair_pre2019.py`, `rank_v2.py`, `update_site_v2.py`, `edit_v2_plain.py`, `export_bootstrap_hair.py`), replaced by `locmodel/studies/hair.py` + `configs/hair.yaml`. Upstream data, survival, and CLI address-scorer scripts (`pipeline/`, `survival/`, `analysis/beauty_extract.py`, `analysis/social.py`, etc.) remain in place.

---

## Round 2 Archive (29 v1 Scripts)

Before moving these 29 v1 files, the live Hair report (`site/index.html` and `site/data.json`) was verified to reproduce byte-for-byte from pre-patch commit `b7721f8`. Note: `data/derived/analysis/rank_final4.json` remains in place because Beauty and Driving read it for the 99-city universe definition.

| Archived Script | Former Role | Replaced By |
|---|---|---|
| `legacy/analysis/edit_page.py` | Early HTML report patcher (v1) | `locmodel/studies/hair.py` |
| `legacy/analysis/edit_page2.py` | Early HTML report patcher (v2) | `locmodel/studies/hair.py` |
| `legacy/analysis/edit_page4.py` | Early HTML report patcher (v4) | `locmodel/studies/hair.py` |
| `legacy/analysis/edit_page5.py` | Early HTML report patcher (v5) | `locmodel/studies/hair.py` |
| `legacy/analysis/edit_page6.py` | Early HTML report patcher (v6) | `locmodel/studies/hair.py` |
| `legacy/analysis/edit_page7.py` | Early HTML report patcher (v7) | `locmodel/studies/hair.py` |
| `legacy/analysis/edit_arr.py` | Arrondissement HTML patcher (NAF25-leaked rank) | `locmodel/studies/hair.py` |
| `legacy/analysis/redesign.py` | One-off layout redesign patcher | `locmodel/studies/hair.py` |
| `legacy/pipeline/edit_page3.py` | Early HTML report patcher (v3) | `locmodel/studies/hair.py` |
| `legacy/analysis/rank.py` | Initial 99-city ranking (v1) | `locmodel/studies/hair.py` |
| `legacy/analysis/rank5.py` | Early 5-factor ranking | `locmodel/studies/hair.py` |
| `legacy/analysis/final_rank.py` | Early combined ranking | `locmodel/studies/hair.py` |
| `legacy/analysis/rank_final2.py` | City ranking v2 (SIRENE 5-year) | `locmodel/studies/hair.py` |
| `legacy/analysis/rank_final3.py` | City ranking v3 (old model) | `locmodel/studies/hair.py` |
| `legacy/analysis/rank_final4.py` | City ranking v4 (full commune model) | `locmodel/studies/hair.py` |
| `legacy/analysis/rank_final5.py` | City ranking v5 (slim model, pre-arrondissement) | `locmodel/studies/hair.py` |
| `legacy/analysis/rank_arr.py` | 141-market ranking using NAF25-first shop filter (had survivorship leak) | `locmodel/studies/hair.py` |
| `legacy/pipeline/rank_final3.py` | Duplicate copy of `rank_final3.py` | `locmodel/studies/hair.py` |
| `legacy/pipeline/rank_final4.py` | Duplicate copy of `rank_final4.py` | `locmodel/studies/hair.py` |
| `legacy/analysis/gender.py` | NAF25-based salon/home & men/women classifier (had NAF25 & employer leaks) | `survival/build_cohort.py` (Craft Register `9602AA`/`9602AB` + business-name regex) |
| `legacy/pipeline/gender.py` | Duplicate copy of `gender.py` | `survival/build_cohort.py` |
| `legacy/analysis/sirene_flows.py` | Legacy SIRENE flow/employer script (had end-of-life employer leak) | `survival/build_cohort.py` + `locmodel/studies/hair.py` |
| `legacy/analysis/surv_pool.py` | Legacy pooled survival script without competing-risks split | `survival/build_cohort.py` + `survival/train_models.py` |
| `legacy/analysis/analyze.py` | First-phase exploratory summary | `pipeline/model_v2.py` + `survival/train_models.py` |
| `legacy/analysis/analyze2.py` | First-phase exploratory summary v2 | `pipeline/model_v2.py` + `survival/train_models.py` |
| `legacy/analysis/analysis_v2.py` | First-phase city regression summary | `pipeline/model_v2.py` |
| `legacy/pipeline/build_v1.py` | First-draft commune table builder (pre-arrondissement fix) | `pipeline/build2.py` |
| `legacy/pipeline/shot.py` | Cloud-workspace screenshot helper | Local browser / Vercel preview |
| `legacy/pipeline/shot2.py` | Cloud-workspace screenshot helper v2 | Local browser / Vercel preview |
