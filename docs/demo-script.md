> AI-written internal notes for the team. Not the submission README.

# Live demo, about 4 minutes

Two windows side by side: browser (left, light mode, at least 760 px wide), terminal (right, font 18+). Do not say "nothing gets in unless I say so": connected AIs write entries directly, and only imports and workflows wait for you. Fallback files are in `demo/fallback/`. If a step hangs for 15 seconds, open its fallback and keep talking.

## Before you go on (do this in the hallway)

```bash
cd ~/Desktop/School/CS596/"Final Project"/project-notebook
```

```bash
export PROJECT_NOTEBOOK_DIR="$PWD/demo/data"
```

```bash
uv run notebook demo
```

Leave that running. It resets the data and serves http://127.0.0.1:8765. Open that page. In a second terminal, run the same `cd` and `export`, then start `claude` once and approve the `project-notebook` server when it asks (first time only), then quit it. To reset at any point, from any terminal: `scripts/demo_reset.sh`.

`codex` needs `-m gpt-6-sol`. The default in your config is refused by this CLI version (`docs/evidence/real-clients.md`).

## 1. The problem (20 s, no clicks)

"I explained this project to ChatGPT. Then I opened Claude and explained it again. Then Codex." Show the Projects page. Open **CS 598 Final Project**. "This is our project. The tags say who wrote each line: me, Claude, Codex."

## 2. Bring in what ChatGPT knows (60 s)

1. Click **Import**. Under The AI's answer, paste `demo/imports/chatgpt_export.json` (have it on the clipboard: `pbcopy < demo/imports/chatgpt_export.json`).
2. Click **Check it**.
3. Read the line at the top: "6 claims: 1 conflict, 1 to check, 3 clean, 1 already known."
4. Point at the conflict: the notebook says Dec 3, ChatGPT says Dec 4. Click **Keep Dec 3**.
5. Point at the user study: ChatGPT worked it out itself. "We never ran that study." Click **Reject**.
6. Click **Add these 3**.

Fallback: `demo/fallback/2-import.png`.

## 3. Claude picks it up, with our way of working (60 s)

Show **How to work on this** on the project page: One feature per session is on. Then in the terminal:

```bash
claude -p "Load my CS 598 Final Project notebook. In five short lines: what it is, the next deadline, the latest decision and why, what is open, and which workflow you should follow. Then record the decision 'Show the AGENTS.md baseline on a slide' because people will ask about it." --allowedTools "mcp__project-notebook__*"
```

Refresh the project page: the new decision is highlighted, tagged Claude.

Fallback: `demo/fallback/3-claude.txt`.

## 4. Codex continues, no re-explaining (50 s)

```bash
codex exec -m gpt-6-sol --skip-git-repo-check "What did we just decide on my CS 598 Final Project, and why? Then mark a status: Claude's decision is confirmed, slide goes in next."
```

Say nothing about the project to Codex. Refresh: the status is now tagged Codex.

Fallback: `demo/fallback/4-codex.txt`.

## 5. The workflow you used (50 s)

1. On the project page click **Find the workflow you used**.
2. Point at a "From your timeline" line. "Every step points at what we actually did."
3. Click **Tweak it**. **Add a step**: "Rehearse it out loud". Click **Save and switch on**.
4. Back on the project page it is switched on. "Next session, Claude and Codex both get these steps."

Fallback: `demo/fallback/5-proposal.png`.

## Closing line

"The memory is a folder I own. What another AI claims gets checked by me first. Every line says who wrote it. And it carries how I work, not just what I said." Then the numbers slide, with the baseline on it.
