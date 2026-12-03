# Project Notebook cross-agent handoff research

**Current step:** V0 frozen-final matrix complete; the V0 report audit and commit are in progress. V1 compact task checkpoint is the next authorized product iteration, supported as a hypothesis by low V0 completion and partial memory-only recall.

**Research question:** When project work moves to a fresh chat or another AI agent, can local, user-reviewed project memory preserve enough state for the next agent to continue accurately? How do quality, time, human effort, prompt words, tokens, and cost compare with the workflows students already use?

**Product hypothesis:** Project Notebook may offer a user-owned, reviewable place to keep project state and let configured agents retrieve it, reducing the effort of carrying work between sessions and eventually across providers/workspaces. The distinction is the shared memory/action path and user control—not a claim that the product already beats `AGENTS.md`, automatically captures every chat, syncs devices, or runs a project autonomously. The experiment must establish what value exists.

## Project and class framing

Frame the work as applying Agentic AI and context-engineering ideas to a student workflow: preserving task state across sessions and agents while choosing enough context to continue without repeatedly pasting a large repository. The research loop is: **measure current workflow → find a failure or cost → make one targeted change → regression-check → compare against the same controls → record what the evidence says → choose the next change**. A result may improve, stay flat, or get worse; each is informative.

The present product is already more than a flat note: local SQLite and readable project mirrors; typed, versioned entries; source/channel metadata; a deterministic starting-context builder; a size estimate, section quotas, fixed priorities and clipping; omission notices; MCP tools for search and specific retrieval; import review/classification; and draft/approved workflow cards. It is moderately sophisticated but hand-designed, not task-adaptive. The 1,400-token default is not known to be optimal. It does not automatically capture every conversation, select the current project, carry hidden model reasoning, synchronize devices, or connect every consumer AI web chat directly. See [V0 audit](iterations/V0_current_baseline/README.md) and [product architecture](../../docs/architecture.md).

## Stable task battery

Use six synthetic tasks: enough to cover distinct student-work states without creating a chart for every minor variation. Each task has an agent-visible prompt/workspace, a separate handoff memory fixture for controlled retrieval, and evaluator-only `gold.json` with deterministic facts/checks. Repo size/noise can later be a declared T1/T2 variant; do not silently change the frozen tasks.

| ID | Student scenario | Failure mode it exposes |
|---|---|---|
| T1 | Continue a familiar small coding project | Lost constraints, decision rationale, failed attempt, current state, or next test. |
| T2 | Onboard to an unfamiliar existing repo | Poor navigation, ignored constraints, or invented test status. |
| T3 | Start a project from a brief | Forgotten scope/decisions, silent resolution of an open question, or premature complexity. |
| T4 | Switch projects with stale/conflicting context | Wrong project, superseded facts, or cross-project leakage. |
| T5 | Continue research with synthetic conflicting/limited sources | Unsupported synthesis, lost provenance, or claims beyond what evidence shows. |
| T6 | Continue a team deliverable | Lost ownership/state/decisions or unsupported presentation claims. |

Active task IDs, prompts, fixtures, hidden keys, and hashes are listed in [`tasks/frozen_v3_3/TASK_FREEZE.json`](tasks/frozen_v3_3/TASK_FREEZE.json). Earlier packs remain preserved; changing content requires a new task-pack version and bridge comparisons. Hidden gold must never be copied into an agent worktree, prompt, or memory.

## Comparison methods

Use the same four methods in every active version:

| ID | Method | What the receiver gets |
|---|---|---|
| C0 | No persistent memory | Fresh session and project workspace only. |
| C1 | Repo-local note | A prepared or source-created `AGENTS.md`/equivalent available in a clean checkout; include realistic Git transfer for handoff accounting. |
| C2 | Project Notebook | Current local Notebook and MCP path with per-run DB, project selection, reads, writes, review, and setup measured. |
| C3 | Manual AI-to-AI handoff | Source agent creates a summary; a person reviews/copies it into a fresh receiver. Count its writing, review, copying, prompt words, and setup. |

The “paste lots of files” workflow is a separate context-volume experiment after the core. Do not add it to every current chart. A repo note can travel between computers with Git, so Notebook must beat a realistic repo-note/manual workflow on some measured user problem before claiming distributed-workflow value.

## Two protocols (report separately)

**A. Controlled retrieval:** provide semantically equivalent frozen facts through each method and measure how the receiving agent uses them. This isolates retrieval/use. Memory writing cost is not part of this protocol; human transfer/setup still is.

**B. End-to-end memory creation:** each method starts from the same source brief; a source session creates its artifact (or saves nothing for C0), then an isolated receiving session continues. Include source writing, memory operations, human review, transfer/setup, receiver and follow-up. Do not reuse a source session or memory artifact across conditions.

For both protocols use fresh workspaces/client sessions, unique Notebook DBs, and run-specific repo notes/handoff files. A follow-up stays in the same receiving session and is measured as a delta when provider counters are cumulative. Preserve raw logs, partial runs, failures, timeouts, and missing metrics.

## Required measures

- **Task quality:** exact required facts correct/wrong/unknown; deterministic acceptance checks; verified completion; false claims; stale-fact errors; cross-project leakage; follow-ups to reach the same acceptance criteria.
- **Tokens:** source and receiving sessions separately; input, cached input, output and follow-up deltas; tool/MCP calls; provider/model/version; counter scope. Cached input is a subset of input, not additional total usage.
- **User effort:** user-authored initial instructions, handoff/re-explanation/follow-up/correction words; model-authored handoff size separately; manual transfer steps.
- **Time:** model wall time by phase; human active time split into authoring, review, transfer/setup, and correction; time to verified completion. Count one-time setup separately.
- **Cost:** provider-reported run dollars separately from a model/version/date/rate-card token-price estimate. Use `unavailable` or `subscription_unallocated` when not observable. Never present an estimate as actual spend.
- **Context/workspace:** repo SHA; file count, text bytes and estimated available tokens with estimator ID; supplied context tokens and tokenizer; context policy/budget; relevant/retrieved item IDs.
- **Reproducibility:** implementation version, product SHA, evaluation SHA, frozen task/gold/prompt hashes, condition, protocol, replicate/pair/run IDs, direction/provider/model/CLI versions, isolated paths/DB, raw and grader artifact paths.

No result is hard-coded in a chart. Null means unknown/unobserved, not zero. Report per-task rows and metric coverage with any means. Do not combine protocols or synthesize a single “efficiency score.” Claim a resource win only if task quality is maintained and the declared resource total is lower.

## Research basis

The team's CS 598 materials motivate studying how agents use tools, preserve task state, and continue after a context/session change. The [Anthropic context-engineering guide](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents) supplies a useful design principle: test the smallest high-signal context that maintains the desired outcome, and weigh upfront context against just-in-time retrieval overhead. That is why this study records quality alongside prompt/token totals, separates retrieval from memory creation, and treats the 1,400-token default as a hypothesis rather than an optimum. The guide informs the experiment; it is not evidence that Notebook works or saves resources.

## Active version sequence

**V0 + four improvements** is the active plan. V0 is current code measured unchanged; V1–V4 each target one evidence-backed bottleneck. The four naive workflows are comparison methods, not a deliberately downgraded product. Full stage detail and matrices are in [`iterations/`](iterations/README.md).

1. **V0 — baseline:** measure the current product with C0–C3.
2. **V1 — task checkpoint:** if state reconstruction is a measured problem, add a compact, reviewable goal/state/decision/attempt/blocker/open-question/next-action checkpoint.
3. **V2 — scope/freshness:** if stale or wrong-project use appears, make selected-project identity and superseded state explicit in the retrieval boundary.
4. **V3 — deterministic selection:** if irrelevant context or token use is a bottleneck, test task-aware fixed priorities/budgets with quality held constant.
5. **V4 — portable handoff:** if transfer/setup friction remains, test a reviewed, versioned export/import package over explicitly supported agents/workspaces. Do not call this device sync unless it exists and is tested.

V1 is authorized and follows V0. V2–V4 remain conditional candidates selected from measured bottlenecks; keep each change narrow and supported by the previous report. The user authorized continuing the evaluation/implementation sequence toward V0–V4 without stopping at seven hours while execution usage remains. Run regression checks and dry isolation/accounting before each live matrix. Preserve all previous versions and complete logs, task-level comparisons, reports, and version folders before committing an iteration.

## Workload and approval gate

A full unreplicated version covers 6 tasks × 4 methods × 2 protocols: **24 controlled receiver sessions + 24 end-to-end source sessions + 24 end-to-end receiver sessions = 72 client sessions per version**, before retries/follow-ups. V0–V4 is 360 sessions before any repeats. The first approved live run must set a strict invocation/credit ceiling; the planning number is not authorization. See [`RUN_BUDGET.md`](RUN_BUDGET.md).

## Logs and artifacts

- `tasks/dev/`, `gold/dev/`: mutable task development.
- `tasks/frozen/`, `gold/frozen/`: frozen v1 prompts and evaluator keys plus hash manifest.
- `runs/<batch>/<run_id>/`: append-only source/target events, sanitized transcripts, manifests, counters, grader output and isolation details. Dry fixture records stay labeled dry and are excluded from evidence.
- `reports/<batch>/`: `records.csv`, `condition_summary.csv`, `paired_comparisons.csv`, `version_comparisons.csv`, `version_trends.csv`, JSON, Markdown and optional diagnostic SVGs. Data are organized for later small line graphs: versions on x; one method per line; protocols separate; task-level views retained. Final slide aesthetics are intentionally deferred.
- `iterations/V0..V4/`: shared 48-cell planning matrices and stage hypotheses. Fill only from run records.
- `ITERATION_LOG.jsonl`: append-only setup, test, run, commit, result, limitation and next-bottleneck events. Never rewrite prior findings; append corrections.
- [`NEXT_SESSION.md`](NEXT_SESSION.md): exact resume point and immediate next action.

## Git and safety

The checkout is on `research/handoff-v0-evaluation`. Its only configured remote is the user's personal `https://github.com/reesestic/Context-Notebook-Project.git`; do not configure or push to the Robomba repository. Keep current product behavior recoverable as V0. Review generated/raw artifacts for private information before any push. Setup work is separate from product implementation commits.

## Current status

V0 completed all 48 frozen-final cells across six tasks, four methods, and two protocols. It had zero infrastructure failures and zero protocol violations. Only 2/48 cells met all acceptance criteria; Notebook had 1/6 verified end-to-end completions and averaged 34.4% memory-only recall at higher input tokens/time than no memory. The result does not establish an efficiency win, cross-provider performance, human labor savings, or dollar savings. The complete raw records and derived charts are under `runs/V0_baseline_v3_3_20261203/`. The next action is finish its V0 commit and implement the authorized V1 checkpoint, then evaluate V1 with the same matrix. Presentation styling remains deferred; later charts use version on x and handoff method lines. See [`NEXT_SESSION.md`](NEXT_SESSION.md).
