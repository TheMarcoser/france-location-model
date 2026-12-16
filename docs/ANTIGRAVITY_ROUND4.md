# Round 4 brief: reproducible anywhere, honest about dates, then the client report

You are continuing work on location models for small businesses in France: hairdressers (96.02A), beauty salons (96.02B) and driving schools (85.53Z). The results go to paying clients as feasibility reports. Work to the standard of a senior quantitative researcher whose results will be audited line by line. They will be: every round so far has been re-run from scratch, in a different environment, before going live.

Read first, in this order:
1. `CLAUDE.md` and `.agent/rules/project-rules.md`
2. `HISTORY.md`, especially "Round 3 review … audited and merged"
3. `docs/ANTIGRAVITY_ROUND3.md` (its hard rules still apply unless this brief changes them)
4. `docs/review/ROUND3.md`, `docs/review/UNVERIFIED.md`, `docs/review/CLAIMS.md`, `docs/review/CATALYSTS.md`

---

## 1. What round 3 taught us

Round 3 was audited and merged; all three sites are live with it.

**What was good. Keep doing it:**
- The claims register found 16 false or overstated sentences, and `tests/test_claims.py` now guards them.
- The historical census and income extracts are correct. They were checked against INSEE's official populations for Paris and Toulouse.
- The catalyst re-check caught a real error: the driving page said 150 new inspectors, when 80 posts were opened. It also correctly moved Aulnay-sous-Bois out of Recommended. The new Line 16 calendar (autumn 2028 to Le Blanc-Mesnil, autumn 2029 for Aulnay) was confirmed independently.
- All four model challengers were registered before testing and reported, including the losers.

**What was missed:**
1. **"Strictly before the cut-off" was not true.** The 2019 backtests use the 2019 census and 2018 income. They *describe* 2019 or earlier, but INSEE published them in 2021–2022, so nobody could have used them on 1 January 2019. The pages now say "data describing the start of the period or earlier" and mention the publication lag. The code cannot tell the two meanings apart yet. Mission 2 fixes that.
2. **"Byte-for-byte reproduction" held only in your environment.**
   - On a clean install, `requirements.txt` pulled pandas 3, and `python3 -m locmodel build beauty` crashed (ArrowStringArray groupby keys). It is now pinned to `<3`.
   - With scikit-learn 1.9.1 and the same seeds, the driving backtest bars moved by up to 3 points.
   - `lab.json` rows come out in a different order on ties.
3. **The hair site has no template.** `site/index.html` is still the source, patched in place by string replacement in `locmodel/studies/hair.py`. That breaks rule 2 in spirit, and it is how stale sentences survive.
4. **One date we could not confirm.** No source was found for "T10 tram slipped to summer 2027"; the sources found say 2026. Every dated catalyst needs a quoted sentence from its source, not just a URL.

---

## 2. Hard rules (changes from round 3 in bold)

1. **Branches.**
   - `main` deploys all three live sites.
   - Run `git fetch`, then create `review/round4` from `origin/claude/dreamy-hamilton-a7fm50`, which is `main` plus this brief. Confirm that HEAD contains `8a47a42` and the commit that added this file.
   - First bring `staging` up to date: `git checkout staging && git merge --ff-only origin/main && git push origin staging`.
   - When a mission passes its gate, merge `review/round4` into `staging`, push, and list the Vercel preview links.
   - At the end, open a pull request `staging` → `main` that passes the `checks` workflow. **Never merge into `main`**, and never push to `main` or `claude/dreamy-hamilton-a7fm50`.
2. Rebuild sites only through scripts. **After Mission 1 this includes the hair site: no script may patch a generated page in place.**
3. Client-facing text:
   - plain English, no statistical jargon in the body
   - no AI provider or model names
   - no personal names of sole traders
   - brand: ink #15161a, gold #cdab4f, cream #f3ecdc, champagne #e2cfa3, DM Sans
4. Validate out of sample: leave one département out for cross-sections, train earlier and test later for anything over time.
5. **No look-ahead, and say which kind of "no look-ahead".** Distinguish *reference date* (the date the figure describes) from *publication date* (when it became public). Every sentence that describes data timing must say which one applies.
6. Paris, Lyon and Marseille are modelled by arrondissement. Never double count them with their parent communes.
7. Data:
   - Every file under 100 MB. No pickles. Never delete raw data.
   - Every new raw file is registered in `data/raw/SOURCES.md`, **with its publication date**.
8. "Better" means better in a fair comparison: same units, folds, window and cut-off, and a département bootstrap interval on the difference that excludes zero. Otherwise "no better", and the incumbent stays.
9. Small commits, each saying what changed and its effect on a metric.
10. **Never claim reproducibility you have not tested in a fresh environment.** "Reproduces" means a new virtual environment, installed only from the lock file, rebuilding from a clean clone.
11. Network: you may download public data and read public pages. Record every download. Never send personal data or this repository's contents to an outside service.

---

## 3. Missions, in order. Finish one, pass its gate, then start the next.

### Mission 0: baseline
- On a clean checkout of `main`:
  - run `python3 -m pytest -q tests`, `python3 tools/check_page_numbers.py` and `python3 -m locmodel verify all`
  - record the results in `docs/review/NUMBERS.md`
- **Gate:** everything passes, or each difference is explained.

### Mission 1: reproducible anywhere
1. **Lock the environment.**
   - Pick one Python version and say it in the README.
   - Create a fresh virtual environment, install, and write `requirements.lock` with exact versions (`pip freeze`).
   - Keep `requirements.txt` as the human-readable list with sensible ranges.
   - Document the `lifelines`/`autograd-gamma` workaround or remove the need for it.
2. **Deterministic outputs.**
   - Every sort used for output gets a full tie-break key, for example `(value, code)`.
   - Every random process takes a seed from the config.
   - Every float written to JSON is rounded on purpose.
3. **Hair gets a template.**
   - Create `site/template.html`.
   - Move every hard-coded sentence of the hair page into the template or `configs/hair.yaml`.
   - Make `locmodel` render `site/index.html` from them, as beauty and driving do.
   - Delete the in-place string patching in `locmodel/studies/hair.py`.
   - The rendered page must match today's live page, apart from whitespace. Show the diff.
4. **A drift check in CI.** Add a job to `.github/workflows/checks.yml` that, in a fresh environment from `requirements.lock`:
   - rebuilds each study (heavy backtests may use cached results, but say which)
   - fails if any committed file under `site*/` or `data/derived/` changes
- **Gate:**
  - two rebuilds from a clean clone, in two fresh environments, give byte-identical outputs
  - the CI drift job is green
  - the hair page is rendered from a template

### Mission 2: reference date vs publication date
- Give every feature in `locmodel/features.py` two dates: the reference date it describes and the date INSEE (or another publisher) published it. Take the publication dates from the publishers' release calendars, and record them in `SOURCES.md`.
- Add two backtest modes:
  - `as_described`: what we do now; the reference date is on or before the cut-off.
  - `as_published`: the publication date is on or before the cut-off.

  `as_published` must refuse any feature published after the cut-off. Add a test.
- Download what `as_published` needs. For a 1 January 2019 cut-off that is roughly census 2015 and Filosofi 2015; for 2016, census 2012 and Filosofi 2012 or 2013. Check the exact releases, harmonise them to the current communes like round 3 did, and register them.
- Run every backtest in both modes. Report the difference with a département bootstrap interval in `docs/review/AS_PUBLISHED.md`.
- Pages:
  - If the headline results hold, say in one plain sentence that they also hold using only figures that were public at the time.
  - If they don't, say so and show the `as_published` result.
- **Gate:**
  - both modes run for all three studies
  - the claims register and tests cover the new sentences
  - `CLIENT_CHANGES.md` lists every change

### Mission 3: catalysts with quotes and dates
- Move every local project claim into one structured file, `configs/catalysts.yaml`. This covers the hair city profiles, the beauty and driving shortlist notes and the driving test-wait box. Each entry has:
  - place, claim, expected date
  - source URL, publisher, and whether it is official or press
  - **the exact sentence quoted from the source**
  - date checked, and status
- The pages render each claim from this file and show "checked <month year>".
- Fix the T10 tram date. Find SYTRAL's or the Métropole de Lyon's current official date and quote it. If none exists, say "date not confirmed" on the page.
- Add `tools/check_catalysts.py`. It:
  - flags entries older than 90 days
  - flags source URLs that no longer load
  - flags entries whose expected date has passed

  Run it in CI as a warning, not a failure.
- Re-evaluate any shortlist tier that depends on a changed date, and list tier changes in `CLIENT_CHANGES.md`.
- **Gate:** every catalyst on the three sites has a quote, a source and a check date, and the checker runs in CI.

### Mission 4: the client feasibility report
This is what the project is for. Clients buy a feasibility study for one place, not a national ranking.
- Add `python3 -m locmodel report <study> --commune <INSEE code> [--address "<street address>"]`. It writes a one-page branded HTML report to `reports/<study>/<code>.html`, printable to A4. Contents, in plain English:
  - **The market:** residents, businesses now, density against what the model expects, five-year openings and closures, and recent growth against the national figure.
  - **Rank:** the place's position among the ranked markets, with both ranges explained in the same words as the sites. If the commune is not ranked, say why.
  - **Survival:**
    - three-year survival for this trade by type (shop/home, company/sole trader), nationally and locally where the sample allows (shrunk, with "small sample" under 30 openings)
    - the definition used (moves and handovers excluded)
  - **The street** (hair only, when an address is given): the address-level survival score from `survival/score_address.py`, with its honest limits. For beauty and driving, say plainly that street-level location did not predict survival in our tests.
  - **Local projects:** from `configs/catalysts.yaml`, with check dates.
  - **What public data cannot tell you:** rent, key money, footfall, prices, the team. These are the site-visit checks.
  - **Sources and vintages,** generated from `SOURCES.md`.
- Every number in the report comes from derived files. Extend `tools/check_page_numbers.py`, or add a checker, to cover reports. Extend the claims register to the report's method sentences.
- Produce sample reports for three places per study:
  - one top-10 place
  - one mid-ranked place
  - one place outside the ranking (a town under the size threshold)

  Commit them to `reports/samples/`.
- **Gate:** nine sample reports render, pass the number checker and the claims tests, and contain no jargon, AI names or personal names.

### Mission 5 (only if time remains): prove the engine is reusable
- Add a fourth trade as an internal test, with a config and as little new code as possible. Choose bakeries (10.71C) or physiotherapists (86.90E). Do not publish a site.
- Report in `docs/review/REUSE.md`:
  - how many lines of new code it took
  - what had to change in `locmodel/`
  - its LODO density score and a 2019→2023 growth backtest
- **Gate:** it builds and validates through `locmodel` without copying study code.

---

## 4. Self-audit before every commit that changes a number or a sentence

Answer these in the commit message or in `ROUND4.md`:
1. Could any input be known only after the forecast or opening date? By reference date, and by publication date?
2. Is any field a snapshot that differs between open and closed units?
3. Was anything selected or tuned on the same folds that report the score?
4. Are arrondissements and parent cities ever both counted?
5. Is any group under 30 units? If so, is it shrunk, and does the text say "small sample"?
6. What else uses this file? Did you regenerate it?
7. Did a client-facing number, sentence, tier or top-10 member change? Is it in `CLIENT_CHANGES.md`?
8. Does every sentence describing this computation remain true? Is it in `CLAIMS.md`?
9. **Would this output be identical in a fresh environment built from `requirements.lock`?**

---

## 5. Deliverables

In `docs/review/`:
- `ROUND4.md`: the 10 most important findings, ranked by effect on client decisions. For each: evidence (command, file:line, numbers) and status (fixed, proposed, or rejected after testing).
- `AS_PUBLISHED.md` and `REUSE.md` (if Mission 5 is done).
- Updated `NUMBERS.md`, `CLIENT_CHANGES.md`, `CLAIMS.md`, `CATALYSTS.md` and `UNVERIFIED.md`.
- `data/raw/SOURCES.md` with publication dates.

Then push `review/round4`, merge into `staging`, and open the pull request `staging` → `main` without merging it. List:
- the commits, one line each with the metric effect
- the exact commands to rebuild each study and each sample report from a clean clone in a fresh environment

**If time is short:** finish Missions 0–2 completely. Reproducible and honest beats new features.
