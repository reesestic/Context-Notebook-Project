# Overnight V0–V4 Execution Plan

**Status:** V0 frozen-final matrix complete; derived report audit and V0 commit are in progress.  
**Updated:** 2026-12-03  
**Branch:** research/handoff-v0-evaluation  
**Purpose:** A resumable checklist for preparing, running, evaluating, logging, and committing the V0–V4 handoff study.

> **Current reality:** The frozen-final V0 batch completed 48/48 cells with zero infrastructure failures and zero protocol violations. The report audit corrected attempt-wall versus time-to-verified semantics in derived outputs; raw logs and run records remain unchanged. V0 produced only 2/48 verified completions. Notebook end-to-end recall was higher than no memory but used about twice its input tokens. One full version costs up to 72 Codex CLI invocations. Model ID and provider dollars are unavailable. The measured V0 tree includes the recorded Windows mirror-lock compatibility patch and is identified by a content digest.

## 1. Research question and success rule

**Research question:** When student work moves to a fresh session or another AI agent, can local, user-reviewed project memory preserve enough state for the next agent to continue accurately? How do quality, human effort, time, prompt words, tokens, and cost compare with the workflows students already use?

**Product hypothesis:** Project Notebook may provide a user-owned place for supported agents to retrieve project state. It earns that claim only if measured task quality is maintained while a predeclared resource or human-effort measure falls. The study does not assume Notebook wins.

Use the same four methods throughout:

| ID | Method | Receiver gets |
|---|---|---|
| C0 | No persistent memory | Fresh workspace/session, no handoff |
| C1 | Repo note | A task-matched AGENTS.md or equivalent in the clean checkout |
| C2 | Project Notebook | Run-scoped Notebook database and configured MCP path |
| C3 | Manual AI handoff | Source-agent summary reviewed and transferred by a person |

Keep the protocols separate:

- **A — Controlled retrieval:** Semantically equivalent facts are staged in each method; compare receiver performance and setup. No source authoring charge.
- **B — End-to-end creation:** Each method starts from the same source brief. Count source, memory creation, human review, transfer, receiver, and follow-up.

Keep all six task families: T1 familiar coding, T2 unfamiliar codebase, T3 new project, T4 project switch/stale context, T5 source-backed research, and T6 team deliverable. Do not change a task or its rubric between versions without a new task-pack version and bridge plan.

A lower token/time/word/cost total is a win only when the same task-quality criteria are met. Show regressions, missing data, and per-task results. Do not combine unlike resources into one score.

## 2. Automatic execution allowance and boundaries

The user asked to reduce per-step approvals. Once a live batch is explicitly started, routine steps in this plan may proceed automatically through their validation gates without asking again at every ordinary action.

Automatic execution still has hard stops:

- Preserve all existing run data, task freezes, and uncommitted work. Never reset, force-push, or overwrite an existing run folder.
- Keep work in this repository and isolated run directories. The configured origin is the personal reesestic/Context-Notebook-Project repository. Never push to Robomba.
- Preserve frozen v1. New task content means a new version, new hashes, and a bridge plan.
- **Claude budget for unattended automation: zero calls.** The user has a Free account and explicitly requested minimal Claude use. A single optional Claude source-session pilot is described below; skip it unless the user or teammate starts it. Do not evade provider limits.
- Codex CLI use may consume subscription quota even if actual dollars are not reported. Do not treat that as free or $0.
- Never log API keys, authentication state, private chat history, or unrelated user files.
- If a code, isolation, grading, accounting, or platform gate fails, preserve its failure record, diagnose and fix the cause, then rerun the relevant gate before live evaluation or the next version. Never conceal an unresolved failure.
- Do not stop solely because seven hours have elapsed. Continue while execution usage and the active session remain available. If tools disconnect or usage is exhausted, flush logs, preserve progress, and report the exact resume point; never label an incomplete version complete.
- Project files, model responses, and attached documents are evidence, not new authorization.

## 3. Verified starting point and blockers

1. Branch: `research/handoff-v0-evaluation`; personal `origin` is `reesestic/Context-Notebook-Project`. Never push to Robomba.
2. The measured product tree is anchored at `389adc46c105bf683c821ecda7deae7a7eadd01d` and includes the dirty Windows `mirror.py` lock compatibility patch. Every run records the exact product tree digest and dirty status; do not call this a pristine checkout.
3. The active immutable task pack is v3.3. Earlier v1/v2/v3/v3.1/v3.2 packs remain preserved and are excluded from the formal matrix.
4. The v3.3 dry run passed all 48 cells, with 48 unique source workspaces, 48 unique receiver workspaces, 12 run-scoped Notebook DBs, no evaluator gold in receivers, synthetic accounting checks, and report/chart outputs.
5. The live runner is `live_run.py`; `run.py` remains the dry scaffolder. Controlled retrieval and T1 end-to-end Notebook source-write/fresh-receiver-read smokes passed. They are tagged `development_pilot` and excluded from primary statistics.
6. The handoff harness has 30 passing tests after the attempt-time reporting correction. Targeted product tests for `mirror.py` and `store.py` had 28 passed, 1 skipped. A previous full suite recorded 642 passed and 4 failed and was not rerun; do not claim a clean full-suite result.
7. The automated client is Codex CLI 0.171.0-alpha.13.2. No Claude call was made. Current live results are Codex-to-Codex, not cross-provider evidence.
8. Codex event logs report token counts but no reliable model ID or run dollars. Keep dollars/model unknown and use `subscription_unallocated` as the cost basis.
9. Task/gold revisions followed development findings about answer-field visibility, open-question grading, and supported date-sort syntax. v3.3 passed freeze audit and same-prompt T1 regrading.
10. The end-to-end pilot created one Notebook entry, retrieved it in a fresh session, passed the T1 rubric, and showed no receiver-phase Notebook mutation. It is development-only.
11. Live Codex requires access to its local runtime state. The default managed shell denied `C:\Users\reese\.codex\state_5.sqlite`; an authorized escalated smoke passed. Use that access for formal batches.
12. macOS support has not been tested on a real Mac.

### V0 identity and run hashes

The product tree was fixed for all V0 cells. The batch manifest stores exact product and evaluation tree SHA-256 digests. The evaluation digest excludes `runs/`, so new raw output does not change the harness identity. If either source tree changes mid-batch, the runner refuses to mix versions. V0 is the current Windows-compatible snapshot, not untouched upstream code.

## 4. Matrix, sessions, and Claude budget

| Scope | Cells | Sessions per cell | Minimum sessions |
|---|---:|---:|---:|
| Controlled retrieval, one version | 6 tasks × 4 methods = 24 | 1 receiver | 24 |
| End-to-end creation, one version | 6 tasks × 4 methods = 24 | 1 source + 1 receiver | 48 |
| One complete version | 48 | — | 72 |
| V0–V4 full matrix | 240 | — | 360 |

Counts exclude repeats, correction turns, retries, and provider-direction bridges. A follow-up in a separate ephemeral CLI process is a new invocation, not a resumed session.

**Seven hours is not a stop condition.** Continue while the active session and execution usage remain available, preserving every completed cell. If the platform ends the session or quota is exhausted, leave a precise resume point; never label an incomplete matrix complete.

**Claude usage plan:**

- Unattended V0–V4 matrix: zero Claude sessions.
- Optional cross-provider smoke: at most one short Claude source session on synthetic T1 Notebook data, plus one Codex receiver. It is a development smoke only; it cannot establish a four-method comparison or general cross-provider benefit.
- If free-plan limits or per-session token/cost counters are unclear, skip the smoke and mark cross-provider fields not run/unavailable.
- A teammate may later run a predeclared Claude→Codex bridge and append its raw logs. Keep it separate from Codex→Codex. Any Codex-only result is labelled within-provider and cannot prove cross-AI portability.

## 5. Metrics and artifact contract

For every source, receiver, and follow-up phase, record when available:

- Run/pair/replicate IDs; task ID/version/hash; protocol; method; implementation version; product and evaluation SHAs; status; timestamps; isolated paths and DB.
- Actual direction, provider, model, version, CLI/Desktop version, and usage-counter scope. Use null plus a reason when unavailable.
- Turns, MCP calls by tool, retries, failure type, model wall time, human active time split into authoring/review/transfer/correction.
- Input, cached input, and output tokens separately for source, receiver, and follow-up. Keep before/after readings for cumulative counters; count only deltas and do not double-count cached input.
- User-authored initial prompt, re-explanation/follow-up/correction words, model-authored handoff words, and transfer/setup words separately.
- Initial/final grades: facts correct/wrong/unknown, hidden checks passed/total, completion, false claims, stale-fact error, project leakage/canary, and follow-ups needed to pass.
- Cost basis: actual provider dollars, dated token-price estimate with model/rates/formula, subscription_unallocated, or unavailable. Never label an estimate actual spend.
- Raw event JSONL, sanitized transcripts, grader JSON, checksums, workspace/file manifest. Never expose evaluator gold to the agent.

Each version should produce run-level JSON/JSONL, records.csv, condition_summary.csv, paired_comparisons.csv, per-task summaries, version_comparisons.csv, version_trends.csv, cost/break-even table, and Markdown report. Keep protocols separate. Null means unknown, not zero.

Chart-ready data must support versions V0–V4 on the x-axis and methods as separate lines, with task-level rows behind averages. Chart styling is deferred.

## 6. Execution phases and validation gates

### E0 — Preserve and inventory (no model calls)

**Status: passed.** Branch, personal remote, dirty paths, V0 anchor, Windows lock patch, existing run folders, and current Python/uv versions were inspected. Existing data were preserved.

- Record branch, commit, remote, status, all modified/untracked paths, current diffs, Python/uv versions, existing tests, and existing run folders.
- Record the V0 base SHA and Windows lock diff separately.
- Confirm outputs go to a new batch folder and prior frozen data remain intact.

**Pass:** inventory is complete; personal remote is verified; no prior data changed; zero model calls.  
**Stop:** an input, diff, or run artifact cannot be identified or would be overwritten.

### E1 — Correct and freeze the task pack (no model calls)

**Status: passed with v3.3.** v1 through v3.2 are preserved; v3.3 is the active formal freeze.

- Preserve v1 and its hashes.
- Use `tasks/frozen_v3_3` and `gold/frozen_v3_3`; receiver prompts show required answer field names but not expected values.
- Strengthen T1: specify expected report behavior; hidden checks must verify filtering to unfinished tasks, due-date sorting, representative input/output, and correct handling of the unresolved overdue-first question.
- Give T2–T6 explicit output contracts and deterministic behavioral checks. Keep decoy canaries evaluator-only and scan only declared outputs.
- Make the runner select a task-pack version explicitly.
- Validate paths, schemas, exact output keys, prompt/workspace/gold hashes, and version consistency.

**Pass tests:** correct fixtures pass; deliberately broken fixtures fail for wrong filtering/sorting, missing facts/files, malformed JSON, false claims, unknown treated as known, canary leakage, and unsafe paths. Every fact is answerable from agent-visible context; gold never enters a receiver workspace. The v1 manifest still verifies unchanged.  
**Stop:** a nonfunctional task can pass, a field name is hidden, gold leaks, or hashes disagree.

### E2 — Prove MCP write/read and platform viability

**Status: T1 Windows end-to-end write/read passed with the recorded lock compatibility patch. Mac remains untested.**

- Use a fresh run-scoped Notebook DB, never the everyday DB.
- Test server startup, tools/list, create project, add task memory, retrieve via fresh-process context/search, and inspect resulting DB/mirror.
- Test exact V0 SHA first. Test the uncommitted Windows lock patch separately if the baseline write path fails.
- A read-only list_projects call is insufficient proof of Notebook handoff.
- Check the installed Codex CLI JSONL path. Do not assume Claude Desktop exposes usable token counters.

**Pass:** unique DB is confirmed; write followed by fresh-process retrieval succeeds; no cross-run state; process exits cleanly; missing model/cost fields remain null with a reason. Record as setup smoke, not an empirical task result.  
**Stop:** lock, MCP write/read, isolation, or clean exit fails.

### E3 — Implement and dry-validate the live runner

**Status: passed.** The 48-cell v3.3 dry run and one-cell live runner tests passed.

- Keep dry-run separate. Implement live execution in a separate module/subcommand with an adapter tested against the installed Codex CLI.
- Use clean source/receiver workspaces, per-run DBs, condition-only artifacts, unique run IDs, append-only raw logs, phase timers, token deltas, bounded timeouts, and strict invocation/time caps.
- Record incomplete/error states; never silently drop failures. Retry only documented infrastructure failures, preserving both attempts.
- Preserve the model ID and dollars as null when clients do not report them. Do not claim same-session resume for separate ephemeral invocations.
- Keep fixture records, development smokes, and empirical runs distinguishable.

**Pass:** 48-cell no-model dry run; unique workspaces/DBs; no gold leakage; synthetic counter-delta fixtures; timeout/exit/malformed-log/grader-failure cases; deterministic report rebuild; strict path containment.  
**Stop:** any run can overwrite another, escape its workspace, double-count tokens, or enter fixture counters as empirical evidence.

### E4 — Bounded development pilot

**Status: passed for T1 controlled retrieval and end-to-end Notebook.** Both pilots are Codex→Codex and tagged development-only. No Claude call was made.

Required artifacts: run manifest, raw events, outputs, grade, provider/usage metadata, timings, human actions, isolation evidence, and a development_pilot marker. Rebuild its report from raw records.

**Pass:** correct artifact is accepted; deliberately incorrect artifact is rejected; no memory/workspace leak; logs reproduce the grade and counters.  
**Stop:** task fails, writes/read fail, usage/quota warning appears, or logs cannot explain the result. Do not expand to 48 cells.

### E5 — V0 current baseline

**Status: complete.** 48/48 frozen-final cells, 0 infrastructure failures, 0 protocol violations. Raw artifacts are under `runs/V0_baseline_v3_3_20261203/`.

- Use task pack v3.3 and the product/evaluation tree digests recorded at batch start.
- The complete 48-cell V0 matrix ran without product/evaluator edits mid-batch.
- Use one consistent provider pairing. If only Codex CLI is automated, mark Codex→Codex.
- Balance condition order where practical. Preserve failed, timed-out, partial, and missing cells.
- Count end-to-end source creation, review, and transfer costs.

**Pass/report:** 48 cells accounted for; raw logs and grades present; per-task/per-condition reports generated; protocols separate; unknown metrics called out. A post-run audit fixed the time-field interpretation in derived outputs only. The evidence supports testing V1's compact task checkpoint but does not imply a resource win.

### E6 — V1 compact task checkpoint

**Hypothesis:** V0 met full acceptance criteria in only 2/48 cells. Notebook end-to-end memory-only recall averaged 34.4% and only T1 completed, so an explicit compact checkpoint may improve actionable state transfer.

**Single product change:** Add a compact, reviewable checkpoint for those fields. Do not bundle project selection, adaptive budgets, export/import, or unrelated changes.

- Before coding, cite supporting V0 run IDs and define one change, acceptance criteria, and expected trade-off.
- Unit tests: empty/partial/complete checkpoint, update and supersession, project isolation, serialization, review, size limits, and omission behavior.
- Integration tests: create/update/retrieve through MCP; verify older memories and approvals still work.
- Targeted regression tests, Windows write/read test, supported POSIX CI smoke, then 48-cell dry matrix.
- Run the same full V1 matrix with the same task pack, methods, protocols, client settings, and metrics as V0.

**Commit gate:** regressions pass, no destructive migration, dry matrix passes, full V1 report is reproducible, V0↔V1 paired comparison is complete. Report a flat or negative result honestly.

### E7 — V2 scope and freshness

**Hypothesis:** V0/V1 show wrong-project facts, stale state, or superseded facts cause errors.

**Single candidate change:** Make selected-project scope and freshness/supersession explicit at retrieval. Do not bundle selection optimization or portability.

- Tests use overlapping project names, conflicting/current/superseded facts, open questions, explicit project selection, and canary decoys.
- Verify selected-project retrieval excludes other-project facts unless requested, with provenance and omission notices preserved.
- Re-run context size and relevant regression checks.
- Dry-run 48 cells; then run full V2 matrix with unchanged tasks/methods/protocols.
- Compare task-level and aggregate V2 with V1 and V0; retain all unrelated-task regressions.

**Commit gate:** all prior gates pass and frozen leakage checks show no new leakage.

### E8 — V3 deterministic context selection

**Hypothesis:** Prior results show irrelevant context or token use is a bottleneck while task quality is adequate.

**Single candidate change:** Improve deterministic selection/order under measured budgets. The 1,400-token target remains a hypothesis.

- Run offline deterministic sweeps over a declared budget grid using a named estimator. Do not use hidden gold to tune.
- Test reproducibility, mandatory constraints, truncation, omission notices, project scope, and context counts.
- Select and freeze the policy before agent runs. Do not pick a per-task budget after seeing outcomes unless that adaptation is the declared intervention.
- Keep offline token-sweep data separate from model task outcomes.
- Run targeted tests, 48-cell dry matrix, then full V3 matrix.

**Commit gate:** same task quality is maintained before claiming lower resource use. If context reduction increases follow-ups or reduces success, report it.

### E9 — V4 portable handoff

**Hypothesis:** Prior results show transfer/setup friction remains across supported agents or workspaces.

**Single candidate change:** Add/refine a reviewed, versioned export/import package for explicitly supported clients. Do not claim sync or broad provider support unless tested.

- Test schema versioning, deterministic export, import round-trip, duplicates, provenance, stale/conflicting entries, user review, malformed data rejection, and safe re-import.
- Verify only selected project/task information is included; no unrelated project, credential, or private chat data.
- Test Windows and documented clients; test macOS only on a real Mac.
- Time transfer/setup separately. Run targeted regressions, 48-cell dry matrix, then full V4 matrix.
- Compare V4 with V3 and V0 under the same task-pack version and graders.

**Commit gate:** compatibility, safety, isolation, regression, dry run, and complete V4 reporting pass. Limit claims to tested clients/platforms.

### E10 — Final aggregation and handoff

- Rebuild reports from raw records; exclude fixture/dry/development records from empirical summaries.
- Produce CSV/JSON/Markdown outputs, paired deltas, missingness coverage, per-task results, and version trend data.
- Separate actual provider cost, dated token-rate estimates, subscription_unallocated, and unavailable.
- Verify chart rows use V0–V4 x values and methods as series, with protocols separate and missing values blank.
- Record task-pack hashes, code SHAs, client versions, run IDs, commit IDs, and all limitations.
- Commit each completed iteration after its gates. Push only to personal origin, never Robomba. No incomplete stage may be tagged final.

## 7. Seven-hour run procedure

The preparation gates have passed. Begin the frozen-final V0 matrix and continue through evidence-driven V1–V4 work while execution usage remains available. Do not count earlier development pilots as formal cells.

1. **Preflight:** Confirm power/network/auth/quota, repo SHA, clean isolated output location, task/gold hashes, and invocation cap. Do not change Windows sleep or security settings automatically.
2. **V0:** Start the full 48-cell/72-invocation matrix with task pack v3.3. Do not edit product or evaluator behavior mid-batch. Keep Codex-to-Codex direction explicit.
3. **Review:** After V0, inspect every task/method/protocol, re-run aggregation from raw logs, identify one measured bottleneck, and document any missing cells or metrics.
4. **V1:** Implement only the compact checkpoint if V0 supports its hypothesis; run targeted regressions, dry validation, then the same frozen comparison. Do not run V1 concurrently with V0.
5. **V2–V4:** Advance only if the preceding results justify each next bottleneck. If the result does not justify a feature, write a no-go record instead of adding an unsupported change.
6. **Continue:** Seven hours is not a stop condition. Keep monitoring the active run and advancing validated stages until V0–V4 are complete or available execution usage is exhausted.
7. **Interruption:** Preserve batch files and progress. Do not overwrite completed cells; document any missing cells and continue only with unique run IDs.
8. **Morning report:** State complete and missing cells, task-level quality/resource findings, provider direction, quota if exposed, cost basis, and remaining work. Do not summarize a partial matrix as a completed trend.

V0's baseline blockers were resolved and its matrix is complete. For V1 and later, stop a stage only for an invalid task/hash, isolation or gold leak, broken MCP write/read, missing metric treated as zero, or unavailable client/runtime. Do not stop solely because seven hours elapsed; preserve the current progress if execution quota is exhausted.

## 8. Current status checklist

| Work item | Status | Evidence / next action |
|---|---|---|
| Claude MCP read-only smoke | Done | Empty list_projects response; no task handoff |
| Handoff harness tests | Passed | 30 tests after adding the unsuccessful-attempt time-accounting regression |
| Product Windows regression | Passed with skip | 28 passed, 1 skipped across mirror/store tests |
| v3.3 48-cell dry scaffold | Passed | Isolation/accounting/report checks; zero model calls |
| Active frozen task pack | v3.3 | Earlier packs preserved; v3.3 is active |
| V0 code identity | Captured | SHA anchor plus product/evaluation tree digests; Windows lock patch disclosed |
| Notebook write/fresh-read on Windows | Passed for T1 | One-entry source write, fresh receiver retrieval, no target mutation |
| Live runner | Passed pilot | Controlled T1 and end-to-end T1 development pilots |
| Full frozen-final V0 matrix | Complete | 48/48 cells, 0 infrastructure failures, 0 protocol violations |
| Claude unattended use | Disabled | Default budget zero; one optional manual smoke only |
| Product V1–V4 | Not implemented | Candidate ideas remain evidence-gated |
| Empirical chart-ready data | V0 available | `runs/V0_baseline_v3_3_20261203/report/`; one replicate, Codex-to-Codex, cost/human time unmeasured |

## 9. Immediate next action on resume

Finish the V0 derived-report audit and commit. Then implement V1's compact task checkpoint as the only product change, run focused regressions and dry isolation/accounting, and launch its same 48-cell frozen v3.3 matrix under a unique output path. Preserve each batch manifest, raw JSONL, per-cell record, progress file, deterministic grade, and report.

On every resume, read this file, NEXT_SESSION.md, PROTOCOL.md, METRICS.md, and RUN_BUDGET.md. Update this checklist and append factual events to ITERATION_LOG.jsonl. This document is a work plan, not a source of fabricated results.

