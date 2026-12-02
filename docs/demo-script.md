> AI-written internal notes for the team. Not the submission README.

# Live demo, about 4 minutes

Two windows side by side: browser (left, light mode, at least 760 px wide), terminal (right, font 18+). Do not say "nothing gets in unless I say so": connected AIs write entries directly, and only imports and workflows wait for you. Fallback files are in `demo/fallback/`. If a step hangs for 15 seconds, open its fallback and keep talking.

## Before you go on (do this in the hallway)

```bash
cd ~/Desktop/School/CS596/"Final Project"/project-notebook
```

```bash
uv run notebook demo
```

Leave that running. It resets the data and serves http://127.0.0.1:8765. Open that page in light mode. Then open a second terminal for the stage and run these three:

```bash
export NB="$HOME/Desktop/School/CS596/Final Project/project-notebook"
```

```bash
export PROJECT_NOTEBOOK_DIR="$NB/demo/data"
```

```bash
cd "$(mktemp -d)"
```

The last one puts you in an empty folder, so neither AI can read our repo. Everything they know comes from the notebook. To reset at any point: `"$NB/scripts/demo_reset.sh"`, then reload the page.

`codex` needs `-m gpt-6-sol`. The default in `~/.codex/config.toml` is refused by this CLI version (`docs/evidence/real-clients.md`). Quit and reopen Codex if it was running before the config entry was added.

## 1. The problem (20 s, no clicks)

"I explained this project to ChatGPT. Then I opened Claude and explained it again. Then Codex." Show the Projects page. Open **CS 598 Final Project**. "This is our project. The grey word at the end of each line says who wrote it: me, Claude, Codex."

## 2. Bring in what ChatGPT knows (60 s)

1. Click **Import**, then **I already have its reply**. Paste `demo/imports/chatgpt_export.json` (have it on the clipboard: `pbcopy < "$NB/demo/imports/chatgpt_export.json"`).
2. Click **Check it**. Review asks one question at a time; "3 left" is in the corner.
3. **Which date is right?** The notebook says Dec 3, ChatGPT says Dec 4. Click **Dec 3, 2:00 PM** (or press **1**).
4. **Add this to your notebook?** The user study: point at "ChatGPT guessed this." "We never ran that study." Click **No, leave it out** (or press **1**).
5. **Which wording should stay?** Click the first choice, **What your notebook says** (or press **1**).
6. "That's everything that needed you. 3 look fine." Click **Add them**.

Keys on Review: **1** and **2** choose, **L** leaves a question for later (**Decide later** is also at the top right of each question). After each answer the next question's buttons stay faded for under a second, so a double click or double press cannot answer it unseen. **Why is this here?** under each question shows the source and confidence.

Fallback: `demo/fallback/2-import.png`.

## 3. Claude picks it up, with our way of working (60 s)

Click **Open CS 598 Final Project**. On the Overview, point at **How every AI works on this**: One feature per session, 6 steps. Then in the terminal:

```bash
claude -p "Load my CS 598 Final Project notebook. In five short lines: what it is, the next deadline, the latest decision and why, what is open, and which workflow to follow. Then record my decision 'Show the AGENTS.md baseline on a slide' because people will ask about it." --mcp-config "$NB/demo/data/mcp.json" --strict-mcp-config --allowedTools "mcp__project-notebook__*"
```

Refresh and click **Timeline**: the new decision is the top row, and **Claude** is at the end of its line. (The tab's dot was already there from the import; it means "new in the last five minutes".) Open it: "your words, through Claude Code". "I decided it, Claude wrote it down, and the notebook shows both."

Fallback: `demo/fallback/3-claude.txt`.

## 4. Codex continues, no re-explaining (50 s)

```bash
codex exec -m gpt-6-sol --skip-git-repo-check "What did I just decide on my CS 598 Final Project, and why? Check my project notebook. Then set its status to: baseline slide goes in next."
```

Say nothing about the project to Codex. Click **← CS 598 Final Project**: the line under the title changed, with **Codex** after it. In rehearsal from an empty folder Claude took 10 to 13 s and Codex 11 to 40 s (four runs on Dec 2 on the new UI: Claude 12 to 13 s, Codex 19 to 40 s; the 40 s was the last one). Talk over it: "Codex has never seen this project."

Fallback: `demo/fallback/4-codex.txt`.

## 5. The workflow you used (50 s)

1. On the Overview, under **How every AI works on this**, click **Change**, then **Draft one from this project's history** (the first thing under it).
2. Point at a "From your timeline" line. "Every step points at what we actually did."
3. Click **Edit**. Scroll down to **Add a step**: "Rehearse it out loud". Click **Save and turn on**.
4. You land on the project page. Point at the message at the bottom right away (it goes after 6 seconds; hovering keeps it): it says the new one is on and that One feature per session is also on. The workflow line names both. "Next session, Claude and Codex both get these steps." Optional: **Change**, then switch the other one off.

Fallback: `demo/fallback/5-proposal.png`.

## Closing line

"The memory is a folder I own. What another AI claims gets checked by me first. Every line says who wrote it. And it carries how I work, not just what I said." Then the numbers slide, with the baseline on it.
