> AI-written internal notes for the team. Not the submission README.

# PLAN

Every item starts `failing`. It flips to `passing` only when its test passes.

| ID | Feature | Concrete test | Status |
|---|---|---|---|
| A1 | Projects and entries with source, via, timestamp | `tests/test_store.py::test_entry_records_source_and_via` | failing |
| A2 | Append-only history, edits create versions | `tests/test_store.py::test_triggers_block_update_and_delete`, `test_edit_creates_version` | failing |
| A3 | Plain-file mirror and rebuild from mirror | `tests/test_mirror.py::test_rebuild_roundtrip` | failing |
| A4 | Session context under 1,500 tokens, trims loudly | `tests/test_context.py::test_budget_on_big_project` | failing |
| A5 | Search across projects | `tests/test_store.py::test_search` | failing |
| A6 | Safe under concurrent writers | `tests/test_concurrency.py` | failing |
| M1 | MCP server over stdio, every tool works | `tests/test_mcp_stdio.py` | failing |
| M2 | Streamable HTTP at `/mcp` | `tests/test_mcp_http.py` | failing |
| M3 | Claude Code calls tools for real | transcript in `docs/evidence/` | failing |
| M4 | Codex CLI calls tools for real | transcript in `docs/evidence/` | failing |
| W1 | Projects list, project page, add and edit entry | `tests/test_web.py` | failing |
| W2 | Host and Origin checks, escaping | `tests/test_web_security.py` | failing |
| W3 | Screenshots, light and dark, every screen | `scripts/screenshots.py` output reviewed | failing |
| I1 | Export schema v1 and prompts for 3 AIs | `tests/test_imports.py::test_schema` | failing |
| I2 | Classify new, duplicate, conflict, unsupported | `tests/test_imports.py` | failing |
| I3 | Nothing merges without a user choice | `tests/test_imports.py::test_nothing_merges_without_user` | failing |
| I4 | Review queue UI | `tests/test_web_imports.py` | failing |
| F1 | Workflow cards, versions, parent, diff, switch back | `tests/test_workflows.py` | failing |
| F2 | 5 to 7 seeded workflows, each source verified | `tests/test_seeds.py`, `docs/sources.md` | failing |
| F3 | Import from URL goes to pending only | `tests/test_urlfetch.py`, `tests/test_workflows.py` | failing |
| F4 | Propose workflow from history: keep, tweak, discard | `tests/test_propose.py` | failing |
| F5 | Per-project activation appears in session context | `tests/test_context.py::test_active_workflow_steps` | failing |
| F6 | AI cannot approve or activate a pending card | `tests/test_mcp_stdio.py::test_pending_gate` | failing |
| E1 | Eval protocol committed before any run | git log order | failing |
| E2 | Handoff eval, 3 conditions x 3 runs | `eval/results.md` | failing |
| E3 | Workflow on/off, 3 runs each | `eval/results.md` | failing |
| E4 | Import verification, dev and held-out | `eval/results.md` | failing |
| D1 | Demo seed, reset in one command | `tests/test_demo_reset.py` | failing |
| D2 | Demo script with fallbacks | rehearsed, `docs/demo-script.md` | failing |
| D3 | architecture, positioning, decisions, TEAM_TASKS | files exist | failing |
| Z1 | Fresh clone: sync, pytest, demo | log in `docs/evidence/` | failing |
| Z2 | Skeptical review of UI and eval method | notes in `docs/reviews/` | failing |
