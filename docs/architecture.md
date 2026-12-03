> AI-written internal notes for the team. Not the submission README.

# Architecture

```mermaid
flowchart LR
  subgraph Clients["AIs the user already has"]
    CC["Claude Code"]
    CX["Codex CLI"]
    OT["any MCP client"]
  end
  subgraph Exports["AIs with no MCP"]
    CG["ChatGPT / Gemini / Claude app"]
  end
  CC -- stdio --> MCP
  CX -- stdio --> MCP
  OT -- "HTTP /mcp" --> MCP
  MCP["MCP server, 14 tools"] --> Store
  CG -- "paste JSON, schema 1.0" --> Check["classifier: new, duplicate, conflict, flags"]
  Web["web page URL"] --> Draft["workflow draft"]
  MCP -- "import_export, save_workflow" --> Check
  Check --> Review
  Draft --> Review
  Review{{"Review: the user decides"}} --> Store
  Store["store: append-only, versioned"] --> DB[("SQLite")]
  Store --> Files["readable files per project"]
  DB --> App["web app on localhost"]
  App --- Review
```

## Parts

| File | Job |
|---|---|
| `src/notebook/db.py` | Schema. Triggers reject UPDATE and DELETE on every history table |
| `src/notebook/store.py` | Projects and versioned entries. All reads and writes go through here |
| `src/notebook/mirror.py` | Writes readable files; `rebuild` restores the database from them |
| `src/notebook/context.py` | The session brief, with a hard size limit |
| `src/notebook/imports.py` | Export schema check, classifier, review choices |
| `src/notebook/bulk.py` | Mass import: reads a reply about many projects, or Claude's export ZIP, and hands each picked project to `imports.py` |
| `src/notebook/workflows.py` | Workflow cards, versions, approval, activation, diff |
| `src/notebook/propose.py` | Drafts the workflow a project followed, from its timeline |
| `src/notebook/urlfetch.py` | Fetches a public page safely and drafts a card |
| `src/notebook/mcp_server.py` | The 14 MCP tools |
| `src/notebook/web/` | The local web app |

## Choices worth defending in Q&A

1. **The user is the only one who can approve.** No MCP tool accepts an imported fact, approves a workflow, or deletes anything. Tested in `tests/test_mcp_stdio.py::test_pending_gate`. An AI can turn an approved workflow on. It cannot turn one off, or turn back on one the user turned off (`tests/test_stress.py`).
2. **Append-only by trigger.** The database refuses UPDATE, DELETE and INSERT OR REPLACE on history. An AI that writes something wrong through MCP can be corrected but cannot hide it. It is still your file: a program that drops the triggers, as our own demo reset does, can change anything.
3. **`source` and `via`.** `source` is what the writer claims. `via` is the client name from the MCP handshake, which the model does not choose. Each line carries one tag, and the channel decides it, not the claim: an AI that says its words are yours still shows as itself. Version and channel are inside the entry.
4. **No model inside.** The classifier and the proposal are fixed code. The connected AI can improve a draft, and that draft waits for the user too.
5. **The proposal** takes Agent Workflow Memory (Wang et al., 2024, https://arxiv.org/abs/2409.07429), which induces reusable routines from an agent's past tasks, and applies it to a person's project history. Our input is the notebook timeline, each step cites entries, and nothing is kept until the user says so.

## Known limits

- The review gate covers the MCP channel. An AI that also has shell access on the same machine could edit the files or call the local web app. That is true of any local file and we do not claim otherwise.
- `via` is the name a client gives at connection. A dishonest client program could lie. A model inside an honest client cannot.
- The classifier compares words, not meaning. On three held-out sets it caught 8, 10 and 10 of 14 conflicts (`eval/results.md`). Claims filed as already known are shown next to the matching entry unless they are word for word the same, so a person can catch what it missed. That last part was not tested with people. Dates get extra rules (same day, or a week apart, with a shared subject or hour), and those rules also compare words and a short list of synonyms.
- A conflict makes the user pick one of two. When both were true, the other one stays readable under Done with a link that adds it by hand.
- A claim on the same day as a deadline, with nothing else in common, is held with Add and Skip, not pick-one. Picking would overwrite an unrelated deadline.
- The size estimate is ours. `tests/test_context.py` and `tests/test_review_1.py` check it against the o200k_base tokenizer, including on hashes, digits, CJK and emoji. Romanized Chinese and random letters in Arabic, Hindi, Thai or Korean script can still go past 1,500 (about 2,300 at worst). Claude's own count is unverified.
- An AI only uses the notebook if it looks. In our eval Codex skipped it once in five planned runs (`eval/results.md`). `notebook link` adds a one-line pointer to AGENTS.md and CLAUDE.md.
- `import_workflow_from_url` sends a request, so it accepts only short addresses with no query over MCP. A path can still carry a little data out.
- The proposal uses word patterns to name phases, so its wording is general.
- One user, one computer. No sync, no sharing.

## Future work

Automatic collection of workflows with no review is left out on purpose: the handout warns that a "self-evolving agent" leaves open what it learns and how that is measured. Meaning-based comparison and a shared team notebook are the obvious next steps.

## Handoff research direction

The current application is being studied as a shared, user-controlled memory/action path for agents—not as an autonomous multi-agent orchestrator. The class-facing question is whether project state in this local notebook helps a fresh session or another configured agent continue work, and what it costs in quality, human effort, time, prompt words, tokens, and dollars. MCP lets connected agents read and update structured project state; the user remains in control of imports and workflow approval. The application does not currently capture every chat, infer the active project, transfer hidden model reasoning, or sync across devices.

The research keeps the product unchanged for V0, compares it with no saved memory, repo-local `AGENTS.md`, and manual AI-to-AI handoff, then considers four evidence-driven improvements. The fixed task battery, two separate protocols, metric/log schema, run budget, version candidates, and next-session handoff are maintained in [`eval/handoff_v2/RESEARCH_ROADMAP.md`](../eval/handoff_v2/RESEARCH_ROADMAP.md). These evaluation plans describe future tests, not product capabilities or measured wins.

## Mass import (Import, All my projects)

1. The user picks their main AI and sends it one prompt (`prompts/all/`), or for Claude uploads the data export ZIP.
2. `bulk.read` turns that into projects with claims. It is forgiving: several replies can be pasted together, a reply that was cut off keeps every whole project and names the one it lost, and a bad claim is dropped and counted. A repair only makes a claim look weaker, never stronger.
3. The preview lives in memory only. A project the user does not pick is never written (`tests/test_bulk.py::test_the_whole_way_through` checks the files).
4. Each picked project becomes one ordinary import, so every claim still waits for review. Review has two states. **Needs you** is asked one question at a time: pick one of two values, or yes or no. **Looks fine** (new, sourced, nothing against it) comes after the questions, and one button adds exactly what it lists. Every count in the app comes from the same field.

Limits, all real: the ZIP reader follows third-party notes on Claude's export format (`docs/sources.md`), not an official schema, and has only been run on made-up files. ChatGPT's export is refused, because it reportedly does not say which chat belongs to which project. Chats are never read. Not reachable over MCP.
