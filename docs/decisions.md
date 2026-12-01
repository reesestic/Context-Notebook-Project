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
