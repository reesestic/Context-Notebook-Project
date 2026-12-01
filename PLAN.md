> AI-written internal notes for the team. Not the submission README.

# PLAN

Every item starts `failing`. It flips to `passing` only when its test passes.

| ID | Feature | Concrete test | Status |
|---|---|---|---|
| A1 | Projects and entries with source, via, timestamp | `tests/test_store.py::test_entry_records_source_and_via` | passing |
| A2 | Append-only history, edits create versions | `tests/test_store.py::test_triggers_block_update_and_delete`, `test_edit_creates_version` | passing |
| A3 | Plain-file mirror and rebuild from mirror | `tests/test_mirror.py::test_rebuild_roundtrip` | passing |
| A4 | Session context under 1,500 tokens, trims loudly | `tests/test_context.py::test_budget_on_big_project` | passing |
| A5 | Search across projects | `tests/test_store.py::test_search` | passing |
| A6 | Safe under concurrent writers | `tests/test_concurrency.py` | passing |
| M1 | MCP server over stdio, every tool works | `tests/test_mcp_stdio.py` | passing |
| M2 | Streamable HTTP at `/mcp` | `tests/test_mcp_http.py` | passing |
| M3 | Claude Code calls tools for real | transcript in `docs/evidence/` | passing |
| M4 | Codex CLI calls tools for real | transcript in `docs/evidence/` | passing |
| W1 | Projects list, project page, add and edit entry | `tests/test_web.py` | passing |
| W2 | Host and Origin checks, escaping | `tests/test_web_security.py` | passing |
| W3 | Screenshots, light and dark, every screen | `scripts/screenshots.py` output reviewed | passing |
| I1 | Export schema v1 and prompts for 3 AIs | `tests/test_imports.py::test_schema` | passing |
| I2 | Classify new, duplicate, conflict, unsupported | `tests/test_imports.py` | passing |
| I3 | Nothing merges without a user choice | `tests/test_imports.py::test_nothing_merges_without_user` | passing |
| I4 | Review queue UI | `tests/test_web.py`, `scripts/rehearse.py` | passing |
| F1 | Workflow cards, versions, parent, diff, switch back | `tests/test_workflows.py` | passing |
| F2 | 5 to 7 seeded workflows, each source verified | `tests/test_seeds.py`, `docs/sources.md` | passing |
| F3 | Import from URL goes to pending only | `tests/test_urlfetch.py`, `tests/test_workflows.py` | passing |
| F4 | Propose workflow from history: keep, tweak, discard | `tests/test_propose.py` | passing |
| F5 | Per-project activation appears in session context | `tests/test_context.py::test_active_workflow_steps` | passing |
| F6 | AI cannot approve or activate a pending card | `tests/test_mcp_stdio.py::test_pending_gate` | passing |
| E1 | Eval protocol committed before any run | git log order | passing |
| E2 | Handoff eval, 3 conditions x 3 runs | `eval/results.md` | passing |
| E3 | Workflow on/off, 3 runs each | `eval/results.md` | passing |
| E4 | Import verification, dev and held-out | `eval/results.md` | passing |
| D1 | Demo seed, reset in one command | `tests/test_demo_reset.py` | passing |
| D2 | Demo script with fallbacks | rehearsed, `docs/demo-script.md` | passing |
| D3 | architecture, positioning, decisions, TEAM_TASKS | files exist | passing |
| Z1 | Fresh clone: sync, pytest, demo | log in `docs/evidence/` | passing |
| Z2 | Skeptical review of UI and eval method | notes in `docs/reviews/` | passing |
