> AI-written internal notes for the team. Not the submission README.

# All 14 tools through a real MCP client, 2026-12-01 00:09 EST

`uv run python scripts/all_tools.py`

```
ok  create_project({"name": "Tool Check", "summary": "A throwaway project."})
      -> { "id": "tool-check", "name": "Tool Check" }
ok  list_projects({})
      -> { "id": "tool-check", "name": "Tool Check", "summary": "A throwaway project.", "open_questions": 0, "updated_at": "2026-12-01T05:09:53.472Z" }
ok  add_entry({"project": "tool-check", "kind": "deadline", "text": "Hand in", "date": "2099-01-02"})
      -> { "entry_id": "e_c879872c", "version": 1, "kind": "deadline", "text": "Hand in", "date": "2099-01-02", "state": "active", "source": "codex", "via": "codex-mcp-client", "created_at": "2026-12-01T05:09:53.491Z", "project": "tool-che
ok  update_entry({"entry_id": "e_c879872c", "date": "2099-01-03"})
      -> { "entry_id": "e_c879872c", "version": 2, "kind": "deadline", "text": "Hand in", "date": "2099-01-03", "state": "active", "source": "codex", "via": "codex-mcp-client", "created_at": "2026-12-01T05:09:53.495Z", "project": "tool-che
ok  record_decision({"project": "tool-check", "decision": "Use SQLite", "why": "One file"})
      -> { "entry_id": "e_be8bd0c5", "version": 1, "kind": "decision", "text": "Use SQLite", "why": "One file", "date": "2026-12-01", "state": "active", "source": "codex", "via": "codex-mcp-client", "created_at": "2026-12-01T05:09:53.498Z"
ok  add_entry({"project": "tool-check", "kind": "event", "text": "Read the brief and picked a scope"})
      -> { "entry_id": "e_94f279b1", "version": 1, "kind": "event", "text": "Read the brief and picked a scope", "state": "active", "source": "codex", "via": "codex-mcp-client", "created_at": "2026-12-01T05:09:53.501Z", "project": "tool-ch
ok  add_entry({"project": "tool-check", "kind": "event", "text": "Built the first version"})
      -> { "entry_id": "e_d3d75489", "version": 1, "kind": "event", "text": "Built the first version", "state": "active", "source": "codex", "via": "codex-mcp-client", "created_at": "2026-12-01T05:09:53.504Z", "project": "tool-check" }
ok  add_entry({"project": "tool-check", "kind": "event", "text": "Tested it"})
      -> { "entry_id": "e_8f6cf98d", "version": 1, "kind": "event", "text": "Tested it", "state": "active", "source": "codex", "via": "codex-mcp-client", "created_at": "2026-12-01T05:09:53.507Z", "project": "tool-check" }
ok  search({"query": "SQLite"})
      -> { "entry_id": "e_be8bd0c5", "version": 1, "kind": "decision", "text": "Use SQLite", "why": "One file", "date": "2026-12-01", "state": "active", "source": "codex", "via": "codex-mcp-client", "created_at": "2026-12-01T05:09:53.498Z"
ok  search({"project": "tool-check", "kind": "event"})
      -> { "entry_id": "e_8f6cf98d", "version": 1, "kind": "event", "text": "Tested it", "state": "active", "source": "codex", "via": "codex-mcp-client", "created_at": "2026-12-01T05:09:53.507Z", "project": "tool-check" }{ "entry_id": "e_d
ok  import_export({"json": {"schema_version": "1.0", "ai": "chatgpt", "project": "Tool Check", "facts": [{"kind": "deadline", "t)
      -> { "import_id": "i_5e24d714", "project": "tool-check", "ai": "chatgpt", "facts": 1, "new": 0, "duplicate": 0, "conflict": 1, "flagged": 1, "clean": 0, "waiting": 1, "next": "Nothing was merged. The user reviews these in the noteboo
ok  propose_workflow_from_history({"project": "tool-check"})
      -> { "id": "how-we-worked-on-tool-check", "name": "How we worked on Tool Check", "version": 1, "state": "pending", "purpose": "The steps Tool Check followed, taken from its own timeline.", "when_to_use": "A project shaped like this o
ok  save_workflow({"card": {"name": "My flow", "purpose": "p", "when_to_use": "w", "steps": ["One", "Two"]}})
      -> { "id": "my-flow", "version": 1, "state": "pending", "next": "The user has to approve this in the notebook app before any AI can load it." }
ok  activate_workflow({"project": "tool-check", "id": "my-flow"})
      -> refused: Error executing tool activate_workflow: workflow 'my-flow' is pending. The user has to approve it in the notebook app before it can be switched on.
ok  get_workflow({"id": "my-flow"})
      -> refused: Error executing tool get_workflow: workflow 'my-flow' is pending. The user has to approve it in the notebook app first.
ok  list_workflows({})
      -> 
ok  import_workflow_from_url({"url": "https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents"})
      -> { "id": "effective-harnesses-for-long-running-agents", "name": "Effective harnesses for long-running agents", "version": 1, "state": "pending", "purpose": "As AI agents become more capable, developers are increasingly asking them 
ok  get_session_context({"project": "tool-check"})
      -> # Tool Check Project id: tool-check What it is: A throwaway project. ## Deadlines - 2099-01-03: Hand in [codex e_c879872c] ## Recent decisions - 2026-12-01: Use SQLite (why: One file) [codex] ## Recent events - Tested it [codex] -

14 of 14 tools called, 0 unexpected results, never called: none
```
