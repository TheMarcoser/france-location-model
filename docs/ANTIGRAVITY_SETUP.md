# Connecting this repo to Antigravity

## 1. Get the code

1. Install Antigravity and sign in with your Google account.
2. Connect GitHub. In Antigravity, use **Clone repository** (Source Control panel, or the start screen) and sign in to GitHub when asked. Or, in a terminal:
   ```bash
   git clone https://github.com/TheMarcoser/france-location-model.git
   cd france-location-model
   git checkout claude/dreamy-hamilton-a7fm50
   git checkout -b review/antigravity
   ```
   - The repo is private, so your GitHub login must have access.
   - It is about 4–5 GB because all the data is committed. Clone on a fast connection with enough disk space.
   - The latest work is on `claude/dreamy-hamilton-a7fm50`. The new `review/antigravity` branch keeps the agent's changes away from the branch that deploys the live sites.
3. **File → Open Folder** → `france-location-model`.

## 2. Python environment (in Antigravity's terminal)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

The scripts need Python 3.11 or newer. Check one runs:

```bash
python3 driving/backtest.py
```

## 3. Rules

Antigravity reads workspace rules from `.agent/rules/`. This repo includes `.agent/rules/project-rules.md`, a copy of CLAUDE.md's constraints. If your version doesn't pick it up, add it by hand: open the **Customizations** panel → **Rules** → **Workspace**, and paste the file's contents.

## 4. Start the review

1. Open the Agent Manager or agent panel and start a new conversation.
2. Pick the strongest Gemini model and **Planning** mode, so it writes a plan and task list first.
3. Allow terminal commands. "Request review" is the safer setting, since the scripts read large files.
4. Send:
   > Read `docs/REVIEW_PROMPT.md` and `.agent/rules/project-rules.md`, then carry out the full review across all three studies (hair, beauty, driving), section by section. Work on branch `review/antigravity`. Start with sections 1–2 and show me the plan before changing code.
5. The run is long. Ask it to commit after each section, so you can review diffs one by one.

## 5. Bring the results back

Push the branch:

```bash
git push -u origin review/antigravity
```

Then, in a Claude Code session, ask for a review of the `review/antigravity` branch and to merge what holds up.
