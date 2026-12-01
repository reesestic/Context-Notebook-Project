> AI-written internal notes for the team. Not the submission README.

# QUESTIONS (and the default taken)

1. **The registered idea promises a comparison with built-in memory; the brief only compares with retyping.** Default: added a third eval condition, AGENTS.md written by session 1 and read natively by Codex.
2. **Can an AI activate a workflow it saved itself?** The brief's tool list allows it. Default: no. Cards saved over MCP or imported from a URL stay pending until approved in the UI.
3. **Do clean import facts merge automatically?** Default: no. Nothing from an import enters the notebook until the user accepts it. Clean facts get one "accept all" button.
4. **Git identity was not set on this Mac.** Default: repo-local identity using the GitHub noreply address. Global config untouched.
5. **Team UIDs in git?** Default: no. They go in the ZIP by hand (`docs/TEAM_TASKS.md`).
6. **Codex approval prompts for notebook writes.** Default: the persistent Codex entry does not auto-approve. Eval runs use a per-run override for this server only.
7. **`codex` with your current config fails on stage.** `~/.codex/config.toml` sets `model = "gpt-6.1-sol"`, and codex-cli 0.155.1 rejects it for this login (`docs/evidence/real-clients.md`). Default: I did not edit your model setting (outside the one allowed entry). Demo and eval commands pass `-m gpt-6-sol`.
8. **Side effect found and undone: Codex trust entries.** Running `codex exec` with a writable sandbox made the CLI add `trust_level = "trusted"` to `~/.codex/config.toml` for 17 throwaway eval folders. That went past the one entry the brief allows. Default: removed exactly those 17. `diff ~/.codex/config.toml.bak-notebook ~/.codex/config.toml` now shows only the `[mcp_servers.project-notebook]` entry. Codex also kept its own session logs for these runs under `~/.codex/sessions/2026/11/30/`; I left those alone.
9. **Course number.** The handout says CAS CS 598, the folder says CS596. Default: the demo project is called "CS 598 Final Project".
10. **Codex runs on stage.** If you run `codex` in a writable sandbox in the demo folder, it will add a trust entry again. The demo command uses the default read-only sandbox, which did not.
