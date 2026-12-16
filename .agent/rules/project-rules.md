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
- Work on your own branch made from `main` (the integrated state of all three studies). Never push to `main`, which deploys all three live sites, or to `claude/dreamy-hamilton-a7fm50`. Merge your work into `staging` and open a pull request to `main`; a person merges it after an audit.
- Every sentence on a page that says how a number was made must be true of the code that made it (see `docs/review/CLAIMS.md`).
- Every finding must be traced to every output it affects (rankings, shortlists, pages, city texts, social posts) and those outputs regenerated.
- Read HISTORY.md for past decisions. The round 1 brief is `docs/REVIEW_PROMPT.md`; round 2 is `docs/ANTIGRAVITY_ROUND2.md`; round 3 is `docs/ANTIGRAVITY_ROUND3.md`; the current brief is `docs/ANTIGRAVITY_ROUND4.md`.
- Never claim a result reproduces unless you rebuilt it in a fresh environment from `requirements.lock` (once it exists).
- When a sentence describes data timing, say whether it means the date the figure describes or the date it was published.
