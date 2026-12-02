> AI-written internal notes for testers. Not the submission README.

# Try Project Notebook (about 20 minutes)

Thanks for testing. You need a Mac or Linux laptop (Windows is untested), git, and [uv](https://docs.astral.sh/uv/getting-started/installation/). uv downloads the right Python for you. Everything runs on your laptop: nothing you type is sent to us.

## 1. Install (3 min)

```bash
git clone https://github.com/Robomba/project-notebook.git
cd project-notebook
uv run notebook demo
```

Leave that running and open http://127.0.0.1:8765. It loads a made-up demo project. To start over at any time, stop it (Ctrl+C) and run `uv run notebook demo` again.

## 2. Four tasks. Please do them without asking us

Write down where you hesitate, what you clicked by mistake, and anything you did not understand. That is the most useful thing you can give us.

1. **Find your way.** Open **CS 598 Final Project**. In under 30 seconds, say out loud: what's the next deadline, and what is still open?
2. **Bring in another AI's notes.** Click **Import**. Paste the contents of `demo/imports/chatgpt_export.json` (Mac: `pbcopy < demo/imports/chatgpt_export.json`). Check it, then decide on every card. Some of what "ChatGPT" says is wrong. Did you catch it?
3. **Turn on a workflow.** On the project's **Overview**, under **Workflows**, click **Turn on another** and pick one. Say in your own words what it will change for the next AI you open.
4. **Optional, if you use Claude Code or Codex.** Open **Connect**, run the one command for your tool, then in an empty folder ask it: "What's the CS 598 Final Project, and what's next?" Did it answer from the notebook? When you're done, remove it with `claude mcp remove project-notebook` or `codex mcp remove project-notebook`.

Optional bonus: **Import > All my projects** with your own main AI, using the prompt in `prompts/all/`. Only do this on an account and projects you're fine with us seeing in a screenshot. If you use Claude, the export ZIP from claude.ai settings is worth a try: nobody has tested a real one yet.

## 3. Tell us how it went

Open an issue on the repo with the **Tester feedback** template (Issues > New issue). Or text Ro the same answers. Screenshots are welcome, but leave out anything personal.
