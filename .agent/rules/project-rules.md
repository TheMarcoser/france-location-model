# Workspace rules (agent IDEs)

These rules repeat CLAUDE.md so any coding agent opening this repo follows them.

- Goal: a reusable location model for small businesses in France (100horizon feasibility reports).
  - Studies: hairdressers 96.02A (`pipeline/`, `analysis/`, `site/`), beauty 96.02B (`beauty/`, `site_beauty/`), driving schools 85.53Z (`driving/`, `site_driving/`).
- Always use the most recent and complete public data, and note the vintage of every source.
- Paris, Lyon and Marseille are modelled by arrondissement. Never double count arrondissements and parent cities.
- Judge models out of sample (leave-one-département-out), never by in-sample R².
- Publish aggregates only: no personal names of sole traders.
- Client-facing material (sites, social posts, reports) must not name any AI provider.
- All data is committed in `data/`. Keep every file under 100 MB. Never delete raw data.
- Rebuild sites only through their export scripts. Never hand-edit generated files.
- Work on your own branch made from `claude/dreamy-hamilton-a7fm50` (the current integrated state). Do not push to `main` or `claude/dreamy-hamilton-a7fm50`, which deploy the live sites.
- Every finding must be traced to every output it affects (rankings, shortlists, pages, city texts, social posts) and those outputs regenerated.
- Read HISTORY.md for past decisions. The round 1 brief is `docs/REVIEW_PROMPT.md`; the current brief is `docs/ANTIGRAVITY_ROUND2.md`.
