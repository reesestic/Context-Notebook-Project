# Implementation versions under evaluation

The planned study is **V0 plus up to four evidence-driven Notebook improvements**. The comparison controls are the four methods—no persistent memory, a repo-local `AGENTS.md` note, Project Notebook, and manual AI-to-AI handoff. V1 is an improvement to the current product; the naive alternatives are controls, not a downgraded Notebook version.

The formal baseline uses the six frozen **v3.3** task IDs, all four methods, and both protocols: 48 comparison cells and 72 fresh Codex client invocations per version. V0 completed all 48 cells with no runner failures or protocol violations. Earlier task-pack versions remain preserved and excluded from primary results. Active task and hidden-gold hashes are in `../tasks/frozen_v3_3/TASK_FREEZE.json`.

| Version | Proposed single improvement | Evidence that would justify it | Status |
|---|---|---|---|
| [V0 current baseline](V0_current_baseline/README.md) | Measure the current product snapshot, including the recorded Windows mirror-lock compatibility patch. | Current comparison across the complete battery. | Complete: 48/48 cells, 0 infrastructure failures, 0 protocol violations; report and matrix saved. |
| [V1 task checkpoint](V1_task_checkpoint/README.md) | Add a compact, reviewable task checkpoint for goal, completed work, last attempt/test, blocker, decision, and next action. | V0 had only 2/48 full completions; Notebook end-to-end recall averaged 34.4% and only T1 passed. | Authorized next; V0 commit is being prepared, no V1 product edit yet. |
| [V2 scope and freshness](V2_scope_freshness/README.md) | Make selected-project scope and stale/superseded state explicit at retrieval. | T4 or other runs show wrong-project retrieval, stale facts, or leakage. | Hypothesis only; no product edit. |
| [V3 context selection](V3_context_selection/README.md) | Improve deterministic context selection under measured budgets, based on task needs. | Quality stays intact while irrelevant supplied context or resource totals fall. | Hypothesis only; no product edit. |
| [V4 portable handoff](V4_portable_handoff/README.md) | Add a reviewed, versioned export/import package for supported agents/workspaces. | Setup, transfer, or provider-boundary friction remains after V0–V3. | Hypothesis only; no product edit. |

V1–V4 are candidates, not guaranteed wins. At each approval gate, use the preceding data to confirm the gap, narrow the change, replace it, or stop. Keep V0 recoverable. Do not make a Notebook worse to create a naive baseline.

## Measurement and presentation contract

Keep per-run records and task-level comparisons machine-readable. The later slide charts should use **implementation version V0–V4 on the x-axis and one line per comparison method**. Use separate charts for task quality, input/output/cached tokens, model and human time, user-authored words, provider-reported dollars, and dated cost estimates. Keep controlled retrieval and end-to-end creation separate, and provide per-task views or small multiples. The attached example is a layout cue; presentation styling is intentionally deferred.

The version matrices, raw record schema, metric definitions, runner, and results exports live in this folder. V0 data and charts are Codex-to-Codex only; they cannot establish cross-provider performance. V1 is the next authorized product iteration. V2–V4 remain evidence-gated candidates: confirm each gap from the preceding results before implementation. Human active time and comparable dollars are unavailable in this run setup.
