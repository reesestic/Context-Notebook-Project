> AI-written internal notes for the team. Not the submission README.

# Decisions

Versions measured Mon Nov 30, 2026 with `<tool> --version`:
uv 0.12.19, Python 3.12.14 (uv-managed), git 2.50.1, gh 2.97.0, claude 2.1.323, codex-cli 0.155.1, node 24.21.0. Python packages are pinned in `uv.lock` (mcp 2.3.0, starlette 1.10.0).

| # | Decision | Why |
|---|---|---|
| 1 | `MCPServer` instead of `FastMCP` | Same class, renamed in MCP Python SDK 2.x. `mcp.server.fastmcp` no longer exists in 2.3.0 |
| 2 | Starlette + Jinja2 + small vanilla JS, no HTMX | No CDN file to fetch, so the UI works with no Wi-Fi on stage |
| 3 | No LLM inside the server | No API keys, and the point is that any AI can use the notebook. Drafts are deterministic; the connected AI can refine them |
| 4 | Append-only enforced by SQLite triggers | A rule in Python can be bypassed by the next bug. A trigger cannot |
| 5 | Two provenance fields, `source` and `via` | `source` is what the writer claims. `via` is the client name from the MCP handshake. An AI claiming `user` is visible |
| 6 | Imports never auto-merge | "Verified" means a person accepted it. The classifier only sorts the queue |
| 7 | AI-saved workflows stay pending | Active steps load into every AI's context, so this is the injection surface |
| 8 | Installed Chrome for Playwright | No separate browser download |
| 9 | Commits on `main` | New repo, one writer tonight |
| 10 | Demo reset runs in one database transaction | Swapping folders under an open SQLite file crashed Python once in six test runs |
| 11 | Unknown MCP arguments are errors | Dropping `active=false` switched a workflow on |
| 12 | Workflow proposals keep the user's own words unless the entry's first verb names the work | Guessing from any word was wrong on five realistic non-software projects |
| 13 | Classifier stays word matching | Three clean held-out sets: 8, 10, 10 of 14 conflicts. More rules did not help between the last two, so the page shows near matches to the user instead |
| 14 | Stopped model runs at 30 | The brief's cap. Later changes are covered by tests and by hand-run rehearsals, not by new eval runs |
| 15 | Mass import is one prompt and one paste, plus Claude's ZIP | ChatGPT's export reportedly has no project names, and Gemini has none we could find. A prompt works for all of them. Claude's export names projects and their memory |
| 16 | The mass import preview is kept in memory | The tables are append-only, so staging there would keep projects the user chose to skip |
| 17 | In an empty project, "a number the notebook has not seen" is not flagged | It fired on almost every claim, so it warned about nothing. Weak evidence and low confidence still flag |
| 18 | A date within 7 days of a deadline is held and shown beside it | A real reply said Dec 4 for our Dec 3 talk in different words, and word matching called it new |
| 19 | Two review states, decided on the server | Four states and seven buttons made a new user hesitate (stress test report, Dec 1, kept out of git in `data/`). "Looks fine" is exactly the old strict test, never wider |
| 20 | A conflict is two boxes, and each box is the button | Ro's order. "Keep both" is gone from the page; the value not picked stays under Done |
| 21 | Same date with no shared subject is held, not pick-one | Pick-one would overwrite an unrelated deadline. It still can never be added in one click |
| 22 | A second status in one reply becomes a note | A project has one status. Two in one reply are two facts, not a contradiction. A status that disagrees with the notebook's own still conflicts |
| 23 | Claims of one reply that disagree are found before anything is added | "Add all 22" added 21 and explained later. Now the number on the button is the number added |
| 24 | Only the user turns a workflow off | An injected AI could quietly remove the user's rules |
| 25 | A workflow drafted from a web page has to be edited before it can be kept | Its steps are the page's words about the page's situation |
| 26 | One tag per line: whoever did the writing | "You" plus "through Claude Code" took people a second to read. The detail is inside the entry |
| 27 | With two workflows on, the brief drops their "done when" checks before it drops history | A second workflow pushed out 7 events, 1 link and 1 note. `get_workflow` still has the checks |
| 28 | Waiting claims are compared with each other in one pass, and "Add all" writes exactly what was judged | Layered checks let a third contradiction, a second import or a later click slip something through |
| 29 | An import sent over MCP never looks fine | A connected AI could forge "the user said so" |
| 30 | Quiet UI: one thing matters per screen (Dec 2) | Ro: "Everything seems too important." Author is a grey word, not a coloured badge. At most one filled button per page, none on Overview and Timeline. Review asks one question at a time and ends with what looks fine. Templates, CSS and page script only: no route, tool or data format changed, and every safety rule is the same (`tests/test_browser.py::test_one_thing_matters_per_screen` checks the colour and button rules) |
| 31 | Study the current product as V0, then use four evidence-gated improvements (V1-V4) against the same six tasks and four handoff methods | The project is a research/application project about carrying student work across sessions and agents. Naive methods are comparison controls; product changes follow measured bottlenecks. See `eval/handoff_v2/RESEARCH_ROADMAP.md`. |
