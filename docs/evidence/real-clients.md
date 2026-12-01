> AI-written internal notes for the team. Not the submission README.

# Real client evidence (trimmed from raw JSON streams, Nov 30, 2026)

Claude Code 2.1.323, `claude -p ... --mcp-config <file> --strict-mcp-config --model claude-sonnet-5-5 --output-format stream-json`

```
{"model": "claude-sonnet-5-5", "mcp_servers": [{"name": "project-notebook", "status": "connected", "source": "dynamic"}]}
CALL ToolSearch {"query": "select:mcp__project-notebook__get_session_context,mcp__project-notebook__record_decision,mcp__project-notebook__list_projects", "max_results": 3}
CALL mcp__project-notebook__get_session_context {"project": "Smoke Test"}
CALL mcp__project-notebook__record_decision {"project": "smoke-test", "decision": "Use ISO dates", "why": "They sort correctly", "source": "user"}
TEXT I loaded the Smoke Test project context, which had no prior entries, and recorded the decision "Use ISO dates" with the reason "They sort correctly" (entry e_d98018d8).
```

Codex CLI 0.155.1, `codex exec --json --ephemeral --ignore-user-config -s workspace-write -c mcp_servers.project-notebook...`, no approval override

```
TEXT I’ll load the “Smoke Test” notebook, read its decision, and add the status entry.
CALL get_session_context {"project": "Smoke Test"} -> # Smoke Test Project id: smoke-test What it is: A throwaway project for checking real clients.  ## Recent decisions - 2026-12-01: Use ISO dates (why: They sort correctly) [user]  Record what you decide or finish with record_decision and add_entry, so the next AI does not have to ask.
CALL add_entry {"project": "smoke-test", "kind": "status", "text": "Codex was here", "source": "codex"} -> {   "entry_id": "e_1e22b481",   "version": 1,   "kind": "status",   "text": "Codex was here",   "state": "active",   "source": "codex",   "via": "codex-mcp-client",   "created_at": "2026-12-01T02:46:19.738Z",   "project": "smoke-test" }
TEXT The recorded decision in “Smoke Test” is to use ISO dates because they sort correctly. I added the status entry “Codex was here”.
```

Model note: `gpt-6.1-sol` (the default in `~/.codex/config.toml`) is rejected by codex-cli 0.155.1 with this login: "not supported when using Codex with a ChatGPT account". Pass `-m gpt-6-sol`.
