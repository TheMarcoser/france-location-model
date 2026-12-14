# Round 3 brief: true claims, the right data vintages, then one shared engine

You are continuing work on location models for small businesses in France: hairdressers (96.02A), beauty salons (96.02B) and driving schools (85.53Z). The results go to paying clients as feasibility reports. A wrong number, or a true number with a false sentence about how it was made, means someone signs a lease in the wrong town. Work to the standard of a senior quantitative researcher whose results will be audited line by line. They will be: every round so far has been re-run from scratch before going live.

Read first, in this order:
1. `CLAUDE.md` and `.agent/rules/project-rules.md`
2. `HISTORY.md`, especially the last three sections
3. `docs/ANTIGRAVITY_ROUND2.md` (its hard rules still apply unless this brief changes them)
4. `docs/review/ROUND2.md`, `docs/review/UNVERIFIED.md`, `docs/review/NUMBERS.md`

---

## 1. What round 2 taught us

Round 2 was audited by re-running every test, the page checker and the main numbers by hand, then merged into `main`. All three sites are live with it.

**What was good. Keep doing it:**
- One mission at a time, each with a gate, and small commits that state the effect on a metric.
- Fixes followed through to the pages, mostly. The beauty and driving survival headlines, the leaked employer rows and the competing-risks split all reached the sites through the export scripts.
- `tools/check_page_numbers.py`: every number on the pages is now tied to a source file. Keep it green.
- An honest `UNVERIFIED.md` instead of silence.

**What was missed:**
1. **A true number under a false sentence.** You built a strictly 2019 "room" model (`analysis/backtest_hair_pre2019.py`) but did not wire it into the backtest the hair page shows. The page said "only what was known on 1 January 2019", while its room factor still came from the model fitted on 2026 counts. The page checker could not catch this: it checks numbers, not claims about method. It has been fixed (`rank_v2.py` now reads `room_pit2019.parquet`), but the gap in the process remains. Mission 1 closes it.
2. **Labels that overstate.** "Data range (80%)" on the hair site is the spread from re-fitting the models on resampled départements. That is uncertainty in the estimated model, not in each place's own data (a town's salon counts are not resampled). Say what an interval measures, in plain words.
3. **2023 covariates in "historical" backtests.** All three backtests pair 2016/2019 business counts with 2023 census and income. You flagged it in `UNVERIFIED.md`, which was right, but the data can be fetched. Mission 2 does it.

---

## 2. Hard rules (changes from round 2 in bold)

1. **Branches.**
   - **`main` is now the integrated state of all three studies, and it deploys all three live sites.** Run `git fetch`, then create `review/round3` from `origin/claude/dreamy-hamilton-a7fm50`, which is `main` plus this brief. Confirm that HEAD contains commits `d1ab501` and `dff1bf0`.
   - Work and commit on `review/round3`.
   - **Bring `staging` up to date first:** `git checkout staging && git merge --ff-only origin/main && git push origin staging`.
   - When a mission passes its gate, merge `review/round3` into `staging` and push `staging`. List the Vercel preview links.
   - At the end, open a pull request from `staging` into `main` that passes the `checks` workflow. Put the summary of `ROUND3.md` and `CLIENT_CHANGES.md` in the description.
   - **Never merge into `main` and never push to `main` or `claude/dreamy-hamilton-a7fm50`.** A person merges after an independent audit.
2. Rebuild sites only through scripts. Never hand-edit `site*/index.html`, `data.json` or `lab.json`.
3. Client-facing text:
   - plain English, no statistical jargon in the body
   - no AI provider or model names
   - no personal names of sole traders
   - brand: ink #15161a, gold #cdab4f, cream #f3ecdc, champagne #e2cfa3, DM Sans
4. Validate out of sample: leave one département out for cross-sections, train on earlier and test on later years for anything over time.
5. **No look-ahead, and no false "no look-ahead".** A feature used at date *t* must be knowable at *t*. Every sentence on a page that describes how a number was made must be true of the code that made it.
6. Paris, Lyon and Marseille are modelled by arrondissement. Never double count them with their parent communes.
7. Data files:
   - Every file stays under 100 MB. No pickles for anything new. Never delete raw data.
   - **Every new raw file goes in `data/raw/<source>/` with a line in `data/raw/SOURCES.md`: URL, publisher, vintage, download date, licence.** Create that file if it does not exist, and add the sources already used.
   - Declare every dependency in `requirements.txt` with a version.
8. "Better" means better in a fair comparison: same units, folds, outcome window and data cut-off, and a département bootstrap interval on the difference that excludes zero. Otherwise "no better", and the incumbent stays.
9. Small commits, each saying what changed and its effect on a metric. If a change makes a number worse, say so.
10. **Network use.** You may download public data (insee.fr, data.gouv.fr, BODACC, municipal sites). Record every download in `SOURCES.md`. Never send personal data or this repository's contents to any outside service.

---

## 3. Missions, in order. Finish one, pass its gate, then start the next.

### Mission 0: baseline on `main`
- Re-run the ledger in `docs/review/NUMBERS.md`, `python3 -m pytest -q tests` and `python3 tools/check_page_numbers.py` on a clean checkout of `main`.
- Add the hair backtest rows (our ranking 94.2% vs 88.0%, +6.2 pts) to the ledger.
- **Gate:** everything reproduces to ±0.005, or each difference is explained in `NUMBERS.md`.

### Mission 1: a claims register, so a sentence cannot drift from the code
- Write `docs/review/CLAIMS.md`: every sentence on the three sites (and in `social/posts/legendes.md`) that describes **how** something was computed. Examples: "only what was known on 1 January 2019", "tested on départements it never saw", "moves and handovers are not counted as failures", "smoothed towards the national value", "80% range", "geocoded openings only", vintages of each source.
- For each claim give:
  - the page and section
  - the script and line that make it true
  - a verdict: true, false, or partly true
- Fix every false or partly true claim, in the code (preferred) or the wording, through the scripts.
- Rename and explain the intervals so a client knows what each one measures. For example "Depends on weights" and "Depends on which départements trained the model". Do it on all three sites and in the same words.
- Turn every claim that can be tested into a test in `tests/test_claims.py`. Examples:
  - every backtest input has a date on or before its cut-off
  - every survival rate shown says on the page which definition it uses
  - every source vintage named on a page matches `SOURCES.md`
- **Gate:**
  - every claim is true or removed
  - `test_claims.py` runs in CI
  - `CLIENT_CHANGES.md` lists every changed sentence

### Mission 2: vintage-matched backtests (UNVERIFIED item 1)
- Download the older vintages:
  - census commune files for 2016 and 2019 (or the closest available), the same tables as the 2023 ones in `data/raw/insee/`
  - Filosofi 2016 and 2019 (or closest)
  - BPE 2018 or 2019 if published at commune level
- Harmonise everything to the commune geography in use (COG of the current files), including merged communes. Paris, Lyon and Marseille stay by arrondissement where the source allows; say where it doesn't.
- Re-run with covariates dated no later than the backtest's start:
  - `beauty/backtest.py`
  - `driving/backtest.py`
  - `analysis/backtest_hair_pre2019.py` and the hair backtest in `analysis/rank_v2.py`
- For each, report old vs new score with a département bootstrap interval on the difference.
- Propagate:
  - If a page number moves, regenerate the page and list the change.
  - If a backtest conclusion changes (for example the ranking no longer separates survival), say so plainly on the page and flag it at the top of `ROUND3.md`.
- **Gate:**
  - no backtest on any site uses a covariate dated after its cut-off
  - the claims register says so and a test checks it

### Mission 3: re-check every local catalyst and city profile live (UNVERIFIED item 2)
- For each sourced claim in:
  - the hair city profiles (`site/data.json → cities`, written by `analysis/edit_v2_plain.py`)
  - the 20 beauty field notes (`beauty/shortlist.py`)
  - the driving shortlist notes and test-wait box

  open the source and record in `docs/review/CATALYSTS.md`:
  - the claim
  - the URL
  - date checked
  - status: confirmed, date slipped (new date), cancelled, or source dead (replacement source)
- Use official sources first: the city, the intercommunality, Île-de-France Mobilités, Société des Grands Projets, SNCF, prefecture. Use press only when nothing official exists, and say so.
- Update every slipped or dead item through its script.
- Re-evaluate any beauty or driving shortlist tier that depends on a "catalyst" check, and list tier changes in `CLIENT_CHANGES.md`.
- **Gate:** every external claim on the three sites has a status dated this round.

### Mission 4: one shared engine (round 2's Mission 6, carried over)
- Create `locmodel/`:
  - **panel:** any NAF list; legal form; consistent shop definition; moves and handovers via `tools/competing_risks.py`
  - **geo:** commune history; Paris/Lyon/Marseille arrondissements; spatial lags
  - **features:** every feature carries its vintage date, and a backtest refuses any feature dated after its cut-off
  - **validate:** LODO, time splits, département bootstrap, leak audit
  - **models**, **rank**, **export**
- Add `configs/{hair,beauty,driving}.yaml` and one command per study that rebuilds its derived files and site, for example `python3 -m locmodel build beauty`.
- Migrate one study at a time: driving first (smallest), then beauty, hair last. Do not delete the old scripts until the new path reproduces `NUMBERS.md` to ±0.005 for that study. Then move the old scripts to `legacy/` with a note.
- **Gate:**
  - for each migrated study, the `locmodel` build reproduces the ledger and `check_page_numbers.py` passes
  - the README's run order is updated
  - CI runs `pytest`, the page checker and the claims tests

### Mission 5: better models, pre-registered (round 2's Mission 7, carried over)
- Before running anything, write each comparison in `docs/review/MODEL_TESTS.md`:
  - hypothesis, incumbent, challenger
  - units, folds, window and cut-off
  - metric, and what result keeps the challenger
- Candidates, in order of expected value:
  1. Catchment or gravity accessibility from IRIS residents, for Paris/Lyon/Marseille arrondissements and for driving schools.
  2. Département random effects for beauty and driving.
  3. Count models with a population exposure offset for towns under 20,000.
  4. Pooling the growth windows (2016→19, 2019→23, 2022→26 with period effects) for the forecasts.
- Report every result, including losers. Keep a challenger only under rule 8, and propagate it like any other change.
- **Gate:** `MODEL_TESTS.md` has the pre-registration, the result and the decision for each candidate.

### Mission 6 (only if time remains): sole-trader moves and handovers (UNVERIFIED item 4)
- Check whether the national business register (RNE, published by INPI) or another open source records sole traders' transfers and address changes.
- If it does, validate the SIRENE-based move/handover rules on a sample of sole traders, as BODACC did for companies.
- If it doesn't, say exactly what is missing.

---

## 4. Self-audit before every commit that changes a number or a sentence

Answer these in the commit message or in `ROUND3.md`:
1. Could any input be known only after the forecast or opening date?
2. Is any field a snapshot that differs between open and closed units?
3. Was anything selected or tuned on the same folds that report the score?
4. Are arrondissements and parent cities ever both counted?
5. Is any group under 30 units? If so, is it shrunk, and does the text say "small sample"?
6. What else uses this file? Did you regenerate it?
7. Did a client-facing number, sentence or top-10 member change? Is it in `CLIENT_CHANGES.md`?
8. **Does every sentence describing this computation remain true? Is it in `CLAIMS.md`?**

---

## 5. Deliverables

In `docs/review/`:
- `ROUND3.md`: the 10 most important findings, ranked by effect on client decisions. For each: evidence (command, file:line, numbers) and status (fixed, proposed, or rejected after testing).
- `CLAIMS.md`, `CATALYSTS.md`, `MODEL_TESTS.md` as described above.
- `NUMBERS.md` and `CLIENT_CHANGES.md` updated for this round.
- `UNVERIFIED.md` rewritten: what is still open after this round.
- `data/raw/SOURCES.md`.

Then push `review/round3`, merge into `staging`, and open the pull request `staging` → `main` without merging it. List:
- the commits, one line each with the metric effect
- the commands to rebuild each study from a clean clone

**If time is short:** finish Missions 0–2 completely. A true page beats a new model.
