# Cross-agent handoff evaluation protocol

Protocol version: 0.1. Product baseline anchor: `389adc46c105bf683c821ecda7deae7a7eadd01d`. Active task freeze: v3.3.

## Current execution status (2026-12-03)

V0's frozen v3.3 matrix is complete: 48/48 cells, one replicate, zero infrastructure failures, zero protocol violations. The full report and raw records are under `runs/V0_baseline_v3_3_20261203/`. The Codex CLI is the only automated client; results are Codex-to-Codex. No Claude/Gemini cross-provider comparison was performed. Model IDs and comparable run-level dollars remain unavailable, and pasted-summary human review/copy time was not measured.

The frozen prompts and graders used for V0 were not changed after the run. During report audit, a time-field labeling bug was found and corrected only in derived outputs: attempt elapsed time is now separate from time to verified completion, which is null for failed tasks. Raw JSONL and `record-live.json` files remain unchanged; `report/DERIVATION_NOTE.md` documents this correction. V1's compact task-checkpoint implementation is the next authorized iteration, after the V0 baseline commit.

## Research question

When student project work moves to a fresh chat or another AI agent, can local, user-reviewed project memory preserve enough state for the next agent to continue accurately? What are the measured trade-offs in task quality, time, user effort, prompt words, tokens, and cost against no persistent memory, a repo-local note, and manual AI-to-AI handoff?

A secondary question is whether deterministic selection can supply enough relevant context for different task types with less overhead. This study evaluates a specific product and student-task battery; it does not establish general provider performance.

## Conditions

1. **`none` — no persistent memory:** the target begins fresh with the task/workspace only. In end-to-end runs there is a separate source session, but no saved artifact is transferred.
2. **`agents_md` — repo-local note:** semantically equivalent prepared facts for controlled retrieval; source-created `AGENTS.md` or equivalent in end-to-end. Count authoring, review and clean-checkout/Git transfer.
3. **`notebook` — Project Notebook:** use the currently implemented local store/MCP path, per-run DB and project selection; record writes, update/review steps, retrieval calls and setup.
4. **`pasted_summary` — manual AI-to-AI handoff:** source agent writes a summary; a human reviews and copies it into a clean target prompt. Count the model-authored payload separately from user words, human review/copy time, transfer steps, receiving tokens and follow-ups.

The selected/full-file paste bundle is deferred to a separate context-volume study. Cross-device export/import is a future product capability and is not represented as currently working.

## Frozen tasks

See [`tasks/frozen_v3_3/TASK_FREEZE.json`](tasks/frozen_v3_3/TASK_FREEZE.json) for hashes and exact T1–T6 content. T1 continues a familiar coding task; T2 onboards to an unfamiliar repo; T3 starts a new project; T4 switches projects with stale/conflicting context; T5 continues source-backed research; T6 continues a team deliverable. They cover constraints, source-backed facts, decision rationale, prior attempts, active task state, open questions, irrelevant context, and project leakage. The freeze validator checks that accepted answers match their canonical answer, memory-only facts exist in the handoff seed, and those facts do not leak into receiver prompts/workspaces.

Each task provides a source prompt, receiver prompt, isolated synthetic workspace, controlled-retrieval memory seed, output contract and separate evaluator gold. The grader checks facts and deliverable files deterministically. It never executes generated code. Gold includes required facts, checks, forbidden claims and canaries; it is not agent-visible. Task version changes require a new freeze manifest and bridge runs.

## Protocol A: controlled retrieval

The evaluator prepares semantically equivalent handoff facts in each method. The receiving model, task prompt, project workspace, model configuration and acceptance checks are held constant within a paired task. C0 receives no handoff artifact; C1 gets the repo note; C2 gets the Notebook DB/context path; C3 gets the summary text pasted by a human. This estimates retrieval, setup and use. Do not charge the receiver for authoring a frozen artifact; do measure the human transfer/setup actions that differ.

## Protocol B: end-to-end memory creation

All conditions begin with the same source-session brief and task workspace. A fresh source session performs the same bounded preparation. C1 creates a repo note; C2 writes to the isolated Notebook; C3 drafts a summary that a human reviews and transfers; C0 saves no persistent handoff. A completely separate receiver then works from a clean workspace. Count all source creation, memory update/review, transfer/setup, target and follow-up costs. Do not reuse one condition's source session or memory in another condition.

Report A and B separately. One source or receiver session can have multiple turns; record turn counts and provider usage scope. A follow-up in the receiver is a phase delta within the same session when counters are cumulative.

## Pairing, isolation, and task grading

- Pair by implementation version, task ID/version, protocol, replicate, and pair ID. Balance method order and provider direction when feasible; record the actual source/target provider/model/CLI versions.
- Use a fresh client session, source workspace, receiver workspace, and notebook DB per run. Conditions never share files, DBs, generated notes, transcripts, or model sessions.
- In controlled retrieval, only the assigned condition's handoff artifact is added. In end-to-end, only its source-created artifact transfers. The unrelated project decoy is intentionally present only where declared in the task.
- Never copy `gold/frozen` or task-evaluator files into worktrees. Save hashes only in logs/manifests.
- Grade initial and final outputs. Unknown is a valid answer when no evidence is present; unsupported guess is wrong. Scan canaries/forbidden claims only in declared outputs, not input workspaces.
- Preserve failures, timeouts, skipped tool calls, incomplete conditions and raw events. Retry only a documented infrastructure error and retain both records.

## Interpretation

Primary outcome is verified task completion: critical required facts and checks pass with no false claims or cross-project leak. Secondary measures are defined in [`METRICS.md`](METRICS.md). Report each task/method/version/protocol and its missing-data coverage. A mean alone can hide task-specific failure.

A resource efficiency claim requires maintained task quality and a lower predeclared total for that resource. Lower user words do not imply lower model tokens or cost. Provider dollars and rate-card estimates are separate. The one-replicate six-task result is descriptive; do not claim statistical generality.

## Run lifecycle

1. Preserve existing runs, task freezes, and the exact product/evaluator tree digests.
2. Run the authorized V0 matrix with Codex CLI, preserving raw event logs and grading only with evaluator-only keys. Mark the result within-provider and one-replicate.
5. Inspect task-level findings and identify one bottleneck before implementing the approved V1 checkpoint.
6. Run targeted regression tests for V1 and repeat the same V0/V1 matrix with matching runtime and client settings; retain nulls for unavailable metrics.
7. Complete the stage record and documentation before each iteration commit; push only to the personal remote, never Robomba.

A candidate version can be revised or skipped if V0 does not show a relevant gap. The naive methods are controls; Notebook itself is never deliberately degraded.
