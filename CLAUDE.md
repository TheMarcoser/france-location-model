# Project notes for Claude Code

- Goal: reusable location model for small businesses in France (100horizon feasibility reports). Hairdressers (NAF 96.02A) are the first case.
- Always use the most recent and complete public data (census 2023, Filosofi 2023, BPE 2025, SIRENE latest stock, URSSAF latest year). Note the vintage of every source.
- Paris, Lyon and Marseille are modelled by arrondissement; never double count arrondissements and parent cities.
- Judge models out of sample (leave-one-département-out), not by in-sample R².
- Publish aggregates only: no personal names of sole traders.
- In anything client-facing, don't name specific AI providers.
- All data is committed in data/ (raw, collected, derived). No download is needed to re-run. Keep every file under 100 MB (split parquet if needed).
- Scripts in pipeline/ run in the order given in README.md; old absolute paths need the mapping in README.md.
- Read HISTORY.md for past decisions and fixes. The current task is TASK_survival.md.
- The report is site/ (static: index.html + data.json + geo.json + sim.json), deployed on Vercel.
