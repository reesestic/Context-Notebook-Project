# V0 — Current product baseline

**Status:** complete — frozen-final V0 matrix has 48/48 completed cells, zero infrastructure failures, and zero protocol violations.
**Product anchor SHA:** `389adc46c105bf683c821ecda7deae7a7eadd01d`.
**Repository checkpoint containing the evaluation folder:** `85e0220`.
**Measured tree:** includes the current Windows file-lock compatibility patch in `src/notebook/mirror.py`. The runner stores the exact product and evaluator SHA-256 digests and marks the working tree dirty. Do not call this a pristine checkout.
**Active task pack:** v3.3. Earlier frozen packs are preserved and excluded from formal V0.

## What exists today

1. **Storage:** local SQLite project records, versioned entries, and readable per-project mirror files. History is append-only by database triggers. Entries carry a source claim, MCP client channel (`via`), dates, and state/version fields. See `src/notebook/store.py`, `src/notebook/db.py`, and `docs/architecture.md`.
2. **Entry categories:** summary, status, goal, deadline, decision/reason, question, event, lesson, person, link, and note. Active reusable workflows are versioned separately.
3. **Starting brief:** `get_session_context(project)` calls `context.build`. It requires an explicit project and defaults to a 1,400 estimated-token budget. It places project name/id and available summary/status first, then active workflows, deadlines, recent decisions, questions, goals, lessons, people, events, links, and notes in a fixed order. Entries have per-kind caps and are generally newest-first; deadlines are date-ordered. Long text is clipped in stages. Workflows have special handling and may omit their “done when” text from the brief, directing the agent to `get_workflow`.
4. **Token limit:** a custom deterministic estimator is designed to run high without downloading a tokenizer. Existing tests compare it with o200k_base, but it is not a live count from each provider. The 1,400 setting is a design choice, not a demonstrated optimum.
5. **Follow-up retrieval:** if entries do not fit, the brief states what was omitted and points to `search` or `get_workflow`. Search uses word/date/kind matching and scoring, not embeddings or semantic ranking. `search` can search all projects if the project argument is omitted.
6. **Review/control:** imported facts and workflow proposals enter user review paths. Ordinary MCP `add_entry` and `update_entry` write directly to the store, so the accurate claim is “locally stored, versioned, and reviewable,” not “every AI memory write is preapproved.”
7. **Import conflict handling:** `imports.py` uses deterministic word/date/number rules to flag likely duplicates and conflicts for review. It is not a semantic verifier; three held-out sets caught 8/14, 10/14, and 10/14 planted conflicts (`docs/architecture.md`).
8. **Reusable workflows:** the product can propose versioned workflow cards from project history using fixed code, then wait for user approval. Only active workflows are included in the starting brief. The server does not call an LLM itself.
9. **Provider reach:** local MCP is usable by configured CLI clients; other consumer web chats require manual transfer/import. The product does not automatically capture all chats, select the current project, sync across devices, or learn model weights.

## Is the current method sophisticated?

It is a moderately sophisticated, deterministic, hand-designed memory and retrieval pipeline: typed/versioned storage, project-scoped brief construction, fixed importance ordering, category quotas, conservative token estimation, clipping, omission notices, follow-up tools, import classification, and reusable workflows. It is more than a single pasted summary. It is not task-aware or adaptive: the selector does not inspect the incoming task, learn from successful handoffs, optimize actual provider cost, or use semantic retrieval. The current algorithm already does parts of proposed V2, V4, V5, and V6; V3 and V8 are partial, and V7 is partial/manual.

## Formal V0 results (2026-12-03)

Batch: [`V0_baseline_v3_3_20261203`](../../runs/V0_baseline_v3_3_20261203/). The raw source/target JSONL, final messages, isolated workspaces, Notebook databases, grades, manifests, CSV/JSON/Markdown report, and chart-ready SVGs are preserved there. The frozen v3.3 set used one replicate per task/method/protocol: six task families, four methods, two protocols, 48 completed cells. All client calls were Codex CLI 0.171.0-alpha.13.2; the provider did not expose a dependable model ID or per-run dollars. These are Codex-to-Codex results, not cross-provider evidence.

| Protocol | Method | Verified complete | Memory-only recall | Mean input tokens | Mean output tokens | Model seconds | User / prompt words |
|---|---|---:|---:|---:|---:|---:|---:|
| Controlled retrieval | No memory | 0/6 | 0.0% | 90,664 | 684 | 33.5 | 222 / 222 |
| Controlled retrieval | Repo note | 0/6 | 70.3% | 84,709 | 779 | 33.8 | 215 / 215 |
| Controlled retrieval | Notebook | 0/6 | 62.8% | 146,201 | 900 | 40.3 | 222 / 222 |
| Controlled retrieval | Manual handoff | 1/6 | 71.7% | 96,274 | 826 | 38.3 | 215 / 309 |
| End-to-end creation | No memory | 0/6 | 0.0% | 149,950 | 1,045 | 54.0 | 299 / 299 |
| End-to-end creation | Repo note | 0/6 | 21.9% | 168,006 | 1,423 | 66.7 | 298 / 298 |
| End-to-end creation | Notebook | 1/6 | 34.4% | 299,847 | 1,690 | 78.3 | 324 / 324 |
| End-to-end creation | Manual handoff | 0/6 | 24.7% | 177,832 | 1,377 | 66.8 | 298 / 453 |

Verified completion required all critical facts/checks and no false claim or project leak. The two successful cells were manual handoff on controlled T1 and Notebook on end-to-end T1. Every other cell remains a completed attempt with its partial facts/checks preserved; “completed” does not mean “task passed.”

The results do **not** show an efficiency win. In end-to-end creation, Notebook had the highest memory-only recall (34.4%) and the only Notebook completion (T1), but its mean input tokens were about 2.0× no memory and 1.8× the repo note, and its model wall time was about 24 seconds above no memory. In controlled retrieval, Notebook had lower recall than the repo note and manual handoff, with about 1.7× the repo note's mean input tokens. The sample is one replicate and is descriptive, not statistically general.

Human active/review/copy time and provider dollars were not observed; null values are not zero. The `pasted_summary` method is a scripted file-transfer proxy, not an actual human review/copy study. The Codex subscription does not provide comparable per-run USD, so cost remains `subscription_unallocated`. Cached-input tokens are recorded separately as a subset of input, not added a second time.

During post-run audit, the original runner put elapsed attempt time in `total_until_verified` even for tasks that did not pass. The original `record-live.json` and event logs are unchanged. The derived report and V0 matrix now expose that elapsed value as `total_attempt_wall_seconds` and leave `total_until_verified_seconds` null unless the task passed; see [`DERIVATION_NOTE.md`](../../runs/V0_baseline_v3_3_20261203/report/DERIVATION_NOTE.md).

### V1 evidence gate

V0 shows poor task continuation overall: only 2/48 cells met the full acceptance criteria. Notebook memory-only recall in end-to-end creation averaged 34.4%, but success was limited to familiar coding T1; project entry, switching, research, and team-deliverable cases did not reach full completion. That supports testing a compact task checkpoint as a targeted hypothesis, not claiming it will win. V1 will add current goal, completed work, last attempt/test, blocker, decision, and next action, then repeat the same six tasks, four methods, two protocols, and measures. It must also preserve the task-checkpoint fields for future comparisons.

## Existing evidence (not a new V0 result)

- **Historical one-task pilot:** Notebook carried 14/14 graded facts and passed 4/4 new code checks without the 137-word re-explanation. `AGENTS.md` matched recall, took less time, and used fewer tokens. The source session reported about $0.23 for Notebook memory creation versus $0.15 for the repo note; a comparable receiving-session dollar cost was unavailable. This is a small historical test, not the v2 six-task baseline.
- **Deterministic context sweep:** 3 synthetic development tasks × 8 policies = 24 records. It reports text-pattern visibility and local estimated context size, not model task success or provider token usage. It cannot establish an efficiency win.
- **Dry harness:** v3.3 generated 48 isolated cells, 48 source and 48 receiver workspaces, and 12 run-scoped Notebook databases; gold stayed outside receiver workspaces, accounting passed, and report/chart outputs were written. Synthetic counters are not performance values.
- **Controlled T1 Notebook development smoke:** one `get_session_context` call retrieved 228 context-estimator tokens. The original v3.2 grade is retained; regrading the same prompt/output with v3.3 passed 6/6 facts and 4/4 checks. It used 133,681 input (126,592 cached), 812 output tokens, and 40.3 seconds. Not a V0 comparison cell.
- **End-to-end T1 Notebook development smoke:** source created one Notebook entry; a fresh receiver retrieved it, passed 6/6 facts and 4/4 checks, and did not change the memory digest. It used 139,463 source input (127,488 cached) + 181,442 receiver input (158,080 cached), 622 + 993 output, and about 77 seconds total. Not a V0 comparison cell.
- **Development-only evidence:** earlier T1 smokes and context sweeps remain separate from the 48-cell frozen-final V0 matrix above.

## Regression baseline

The codebase has tests for context limits/order, MCP behavior, append-only storage, import classification/review, workflows, and the v2 dry harness. For a version comparison, record the exact command, runtime version, pass/fail/skip counts, duration, and artifact. Do not infer a new test result from an older run.

### Windows-focused regression triage (2026-12-03)

- The initial full suite collected and ran with a test-only Windows adapter: **642 passed, 4 failed**. The four failures were test/environment assumptions: unprivileged symlink creation, a POSIX-only invalid path, and locale-default text decoding.
- After narrowly correcting those test assumptions, the affected subset completed with **3 passed, 2 skipped, 0 failed** in 2.44 seconds. The two skips are symlink checks requiring a Windows privilege unavailable to this account. The full suite was not rerun, per the user's direction; this is not a claim that the complete suite currently has zero failures.
- `python -m compileall -q src` passed. Raw output and adapter details are under `../../runs/V0_baseline_20261203/regression/`.
- The V0 working tree now includes a Windows lock implementation alongside POSIX `fcntl`. The targeted mirror/store tests passed with one skipped symlink permission case. The full test suite remains 642 passed/4 failed from an earlier run; it was not rerun. This patch is included in the current product-tree digest and must be disclosed in V0 reporting.

### Earlier Codex MCP setup smoke (2026-12-03; not a task result)

- A read-only Codex CLI call reached an isolated Notebook MCP server and called `list_projects` successfully. The raw event stream is `../../runs/dev-v0-mcp-smoke-20261203/attempt-2.raw.jsonl`; stderr and exit code are alongside it.
- The call reported 53,832 input tokens (45,952 cached), 86 output tokens, and 10.9 seconds wall time. Codex did not report a model ID or dollar amount. This includes MCP/tool configuration overhead and is one setup observation only; do not treat it as a comparative V0 metric or estimate a recurring floor from one sample.
- An earlier invocation with incompatible CLI flags failed before a model session. Its stderr and exit code are retained in the same folder.
- A separate authenticated PONG smoke reported 17,612 input (13,952 cached) and 6 output tokens. It is also setup-only, not a handoff result.

## V0 decision

Keep this measured V0 snapshot intact. The first authorized product iteration is the compact checkpoint described above. Do not change comparison methods, frozen tasks, graders, or protocols to improve the V1 result; if a defect requires a correction, preserve the old version and document a bridge.


## Frozen measurement scope

The six tasks are `T1_familiar_coding`, `T2_unfamiliar_repo`, `T3_new_project`, `T4_project_switch`, `T5_research`, and `T6_team_deliverable`. The four methods are `none`, `agents_md`, `notebook`, and `pasted_summary`. Each protocol has 24 cells. Active frozen prompts and evaluator-only keys are hash-listed in `../../tasks/frozen_v3_3/TASK_FREEZE.json`. The iteration matrix is populated for all 48 V0 records and points to the retained raw logs and grades.
