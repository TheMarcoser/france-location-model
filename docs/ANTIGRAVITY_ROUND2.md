# Round 2 brief: make the location model correct, consistent and hard to break

You are continuing work on a repository that builds location models for small businesses in France: hairdressers (96.02A), beauty salons (96.02B) and driving schools (85.53Z). The results go to paying clients as feasibility reports. A wrong number here means someone signs a lease in the wrong town. Work to the standard of a senior quantitative researcher whose results will be audited line by line, because they will be.

Read first, in this order: `CLAUDE.md`, `.agent/rules/project-rules.md`, `HISTORY.md` (especially "v2 Mathematical & Econometric Overhaul" and "Review of the v2 overhaul"), `FINDINGS.md` (last two sections), `docs/REVIEW_PROMPT.md` (round 1 brief, still the reference for scope).

---

## 1. What round 1 taught us (read carefully; this is why the rules below exist)

Your previous round was audited by re-running every script.

**What was excellent, so do more of it:**
- You found that `activitePrincipaleNAF25Etablissement` is filled for 100% of open but 5% of closed establishments, and that `has_coords` and `caractereEmployeurEtablissement` leak survival in the same way. That was the most valuable finding of the whole project.
- You separated moves and same-address handovers from real closures and checked the split against BODACC notices. This is new, correct and transferable.
- Every number you reported reproduced exactly when re-run.

**What went wrong. Do not repeat it:**
1. **You found a bug but did not follow its consequences.** The NAF25 leak also corrupted the client-facing hair ranking (`analysis/rank_arr.py`): Toulouse showed +40% shop growth that was really +7.5%, and the top 10 changed after the fix. You left that ranking on the page. Rule: every finding must be traced to every output it touches.
2. **You did not audit your own work as hard as others'.** Your "strictly pre-2019" backtest used 2019–22 population growth and a model fitted on 2026 counts.
3. **You called a model "upgraded" without a fair comparison.** In a clean backtest, the `rank_v2` score separated survival by +5.2 points against +6.0 for the existing method, and lost the growth signal.
4. **Precision theatre.** Many decimals, "exact ML", long bootstrap counts, for a +3-point gain. Report what changes a decision, with honest intervals, in plain words.
5. **Process.**
   - You pushed to `main` from a stale base that lacked two of the three studies.
   - You wrote jargon into a client page.
   - You covered one study out of three.
   - You did not write the requested review documents.
   - You left undeclared dependencies (`lightgbm`, `lifelines`) and a 14 MB pickle.

---

## 2. Hard rules

1. **Branches.** Start from `origin/claude/dreamy-hamilton-a7fm50`, which is the current integrated state of all three studies. Run `git fetch` first and confirm that HEAD contains commit `9583090` or later.
   - Work and commit on `review/round2`.
   - When a mission passes its gate, merge `review/round2` into `staging` and push `staging`. Vercel builds a preview link for each push; list those links.
   - When all missions you completed have passed, open a pull request from `staging` into `main`. Use `gh api` or the GitHub web page, and put the summary of `ROUND2.md` and `CLIENT_CHANGES.md` in the description. The pull request must pass the `checks` workflow.
   - **Never merge into `main` and never push to `main` or `claude/dreamy-hamilton-a7fm50`.** Those deploy the live sites. A person merges the pull request after an independent audit.
2. **Rebuild sites only through scripts.** Never hand-edit `site*/index.html`, `data.json` or `lab.json`. If a page needs new text, write or extend an export/edit script.
3. **Client-facing text:**
   - plain English
   - no statistical jargon in the body (method details go in the Method/Sources sections, still in plain words)
   - no AI provider or model names
   - no personal names of sole traders
   - brand: ink #15161a, gold #cdab4f, cream #f3ecdc, champagne #e2cfa3, DM Sans
4. **Validation standards:**
   - Validate out of sample: leave-one-département-out for cross-sections; train on earlier years and test on later ones for anything over time.
   - Never report in-sample scores as performance.
5. **No look-ahead.** A feature used at date *t* must be knowable at *t*. That includes the vintage of census/BPE data, models fitted on later counts, and snapshot fields such as names, signs, codes, employer flags and coordinates.
6. **Paris, Lyon and Marseille** are modelled by arrondissement. Never double count them with their parent communes.
7. **Data files.** Every data file stays under 100 MB.
   - No pickles for anything new: use parquet or JSON.
   - Never delete raw data.
   - Declare every dependency in `requirements.txt` with a version, and note install workarounds in `HISTORY.md`.
8. **"Better" means better in a fair comparison:**
   - same units, same folds, same outcome window, same data cut-off
   - a bootstrap interval by département on the difference that excludes zero
   - otherwise call it "no better" and keep the incumbent
9. **Small commits,** each one saying what changed and the effect on a metric. If a change makes a number worse, say so.

---

## 3. Missions, in order. Finish one, pass its gate, then start the next.

### Mission 0: baseline ledger (gate for everything else)
Re-run and record the current headline numbers in `docs/review/NUMBERS.md`: value, script, input files, date. For each number, note where a client sees it (page section, `data.json` key).
- **Hair:**
  - density LODO 0.504, kriging 0.538
  - ranking backtest +6.0 pts (rho 0.23)
  - salon survival AUC: 0.594 location only, 0.666 business only, 0.681/0.695 full
  - national shop stock 67,205 → 68,386
  - 3-year survival by type
- **Beauty:** density LODO 0.426; growth 2019→23 R² 0.313; survival AUC 0.571/0.521.
- **Driving:**
  - register density 0.345
  - growth rank correlation 0.67 (markets with 10+ schools)
  - survival AUC 0.634, and 0.635 with competitors
  - companies 88% vs sole traders 66%

**Gate:** every number reproduces, or you explain the difference.

### Mission 1: an automatic leak detector, run on all three studies
Build `tools/leak_audit.py`. For every field taken from a snapshot file (SIRENE établissements and unités légales, BAN coordinates, names and signs, codes, employer flags, size bands):
- compare its fill rate and value distribution between open and closed establishments, within the same opening cohort
- report a "fake AUC": how well the field alone separates survivors from closed businesses
- flag any field where the fill rate differs by more than 5 points, or the solo AUC exceeds 0.55

Run it on 96.02A, 96.02B and 85.53Z. Then trace every flagged field to every script that uses it (`grep`). For each use, say whether it is a leak (it compares open with closed, or past with present) or harmless (a count of today's stock only).

Fields to check explicitly:
- `named`, `nails`, `clientele` and `afro` (derived from current names)
- `has_enseigne`
- `trancheEffectifsEtablissement`
- `categorieJuridiqueUniteLegale` (can a legal form change after creation?)
- `sexeUniteLegale` (unknown "U" is twice as common among closed units)
- `activitePrincipaleRegistreMetiersEtablissement` (beauty uses it for shop vs home; is it fixed at registration or updated?)

Add the detector as a pytest under `tests/`, so the `checks` workflow runs it on every pull request.

**Gate:** a table of every snapshot field × study × use, each with a verdict. Every real leak is fixed and propagated through Mission 3.

### Mission 2: moves and handovers in beauty and driving
Port the competing-risks split from `survival/` (moves: same SIREN reopens within ±90 days; handovers: a different SIREN opens at the same address within [−60, +180] days) into a reusable function, and apply it to beauty and driving.
- Re-estimate survival, closure rates and anything in the rankings or shortlists built on closures.
- Driving schools often move or change owner: quantify how much this matters there.
- Validate against BODACC where possible, as you did for hair.

**Gate:** before/after tables for every affected client-facing number.

### Mission 3: follow-through audit
For every fix in Missions 1–2, and for anything else you change:
- list every derived file, ranking, shortlist, page section, city profile and social post (`social/posts/legendes.md`) that depends on it
- regenerate each one through its script
- write a diff of client-facing numbers in `docs/review/CLIENT_CHANGES.md`, listing:
  - places that moved in or out of a top 10 or shortlist
  - claims on a page that changed meaning
  - hand-written texts (city profiles in `data.json` → `cities`) whose numbers are now stale

Rewrite stale hand-written texts with correct numbers. Keep researched facts and their sources. Do not invent new local facts: if a new place enters a top 10, mark its profile as needing research rather than filling it with guesses.

**Gate:** a script `tools/check_page_numbers.py` (it exits non-zero on any mismatch; the `checks` workflow runs it) that extracts every number from each `data.json` and checks it against its derived source. It must pass for all three sites.

### Mission 4: finish the hair study properly
- **Backtest "room":** it currently compares 2019 counts with a model fitted on May 2026 counts. Refit the density model on data knowable in 2019 (SIRENE stock at 1 Jan 2019; the census vintage closest to 2019 that INSEE publishes) and re-run the backtest. If you cannot get the older census, say so and test with only slow-moving variables.
- **Two entry-threshold estimates:** the old one (`pipeline/br.py`: about 900 people within 5 km, the sixth salon needs 40% more) and `pipeline/br_v2.py` (about 450 effective residents, then 850–920 per salon) give different answers. Explain why in plain words, decide which one the page should use, and justify the choice with a fit comparison on held-out towns.
- **Pickle:** replace `data/derived/survival/scorer_artifacts.pkl` with parquet/JSON plus code that rebuilds the model.
- **Archive dead code:** move dead or superseded scripts (`analysis/edit_page*.py`, `rank_final2/3/5.py`, `analysis_v2.py`, etc.) to `legacy/` with a README naming what replaced each one.
  - Before moving anything, confirm the live site is reproduced from a clean clone by the documented pipeline order in `HISTORY.md`. Note that `analysis/edit_v2_plain.py` patches `index.html` and must run on the pre-patch page.

### Mission 5: uncertainty that clients can read
For all three rankings and the driving shortlist:
- bootstrap by département, re-fitting the whole pipeline (model, shrinkage, scores) in each replicate
- show each place's 80% rank interval
- report how many of today's top 10 stay in the top 20 in 80% of replicates

Keep the existing "random weightings" interval separate from this one; it measures something else, and the page should say which is which, in plain words. Add the intervals to the pages through the export scripts.

### Mission 6: one shared library (only after Missions 1–5 pass)
Create `locmodel/` with these modules:
- **panel:** any NAF list; legal-form split; consistent shop definition; moves and handovers
- **geo:** commune history; Paris/Lyon/Marseille arrondissements; spatial lags
- **features:** with vintages
- **validate:** LODO, time splits, bootstrap, leak audit
- **models**
- **rank**
- **export**

Add one config per study (`configs/*.yaml`) and one command per study that rebuilds every derived file and the site. Refactor the three studies onto it only after the new path reproduces Mission 0's ledger to ±0.005.

Add pytest coverage for:
- stock identities: stock(t2) = stock(t1) + openings − closures
- no double counting of Paris, Lyon and Marseille
- LODO folds never contain the test département
- the leak detector
- `lab.json` columns match what `lab.js` reads

### Mission 7: better models (only with the comparison protocol in rule 8)
Ideas, in order of expected value. Pre-register each comparison in `docs/review/MODEL_TESTS.md` before running it.
- catchment/gravity accessibility from IRIS residents for arrondissements and driving schools
- département random effects
- count models with an exposure offset for small towns
- pooling of growth windows for the forecasts

Keep a winner only if it passes rule 8.

---

## 4. Self-audit before every commit that changes a number

Answer these in the commit message or in `docs/review/ROUND2.md`:
1. Could any input be known only after the forecast or opening date?
2. Is any field a snapshot that differs between open and closed units?
3. Was anything selected or tuned on the same folds that report the score?
4. Are arrondissements and parent cities ever both counted?
5. Is any group under 30 units? If so, is it shrunk, and does the text say "small sample"?
6. What else uses this file? Did you regenerate it?
7. Did a client-facing number or a top-10 member change? Is it listed in `CLIENT_CHANGES.md`?

---

## 5. Deliverables

Write these in `docs/review/`:
- `ROUND2.md`: the 10 most important findings, ranked by effect on client decisions. For each:
  - evidence (command, file:line, numbers)
  - status: fixed, proposed, or rejected after testing
- `NUMBERS.md`: before and after for every headline number.
- `CLIENT_CHANGES.md`: every client-visible change, by study and by place.
- `LEAKS.md`: the field × study × use table.
- `UNVERIFIED.md`: what you could not check, and what data or access would settle it.

Push `review/round2` and list:
- the commits, one line each with the metric effect
- the commands to reproduce each study from a clean clone

Merge into `staging` only, and open the pull request `staging` → `main` without merging it. The work will be re-run and audited before it goes live.

**If time is short:** do Missions 0–3 completely rather than all missions partly. A traced, propagated fix is worth more than five new models.
