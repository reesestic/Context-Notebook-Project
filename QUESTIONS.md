> AI-written internal notes for the team. Not the submission README.

# QUESTIONS (and the default taken)

1. **The registered idea promises a comparison with built-in memory; the brief only compares with retyping.** Default: added a third eval condition, AGENTS.md written by session 1 and read natively by Codex.
2. **Can an AI activate a workflow it saved itself?** The brief's tool list allows it. Default: no. Cards saved over MCP or imported from a URL stay pending until approved in the UI.
3. **Do clean import facts merge automatically?** Default: no. Nothing from an import enters the notebook until the user accepts it. Clean facts get one "accept all" button.
4. **Git identity was not set on this Mac.** Default: repo-local identity using the GitHub noreply address. Global config untouched.
5. **Team UIDs in git?** Default: no. They go in the ZIP by hand (`docs/TEAM_TASKS.md`).
6. **Codex approval prompts for notebook writes.** Default: the persistent Codex entry does not auto-approve. Eval runs use a per-run override for this server only.
7. **`codex` with your current config fails on stage.** `~/.codex/config.toml` sets `model = "gpt-6.1-sol"`, and codex-cli 0.155.1 rejects it for this login (`docs/evidence/real-clients.md`). Default: I did not edit your model setting (outside the one allowed entry). Demo and eval commands pass `-m gpt-6-sol`.
