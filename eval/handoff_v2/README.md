# Handoff evaluation setup

Start with [`NEXT_SESSION.md`](NEXT_SESSION.md) for the resume point and [`RESEARCH_ROADMAP.md`](RESEARCH_ROADMAP.md) for the agreed research question, tasks, methods, version ladder, and gates.

## Current status

This folder contains a reproducible study of Project Notebook as local project memory for fresh-session handoff. V0's v3.3 frozen-final matrix is complete: 48/48 cells, zero infrastructure failures, and zero protocol violations. The six-task results, raw logs, isolated workspaces, reports, matrices, and charts are saved under `runs/V0_baseline_v3_3_20261203/`. The next authorized product iteration is V1's compact task checkpoint, followed by the same four-method comparison. The measured V0 product tree includes the Windows mirror-lock compatibility patch and is identified by its content digest.

The only automated client available for this batch is Codex CLI 0.171.0-alpha.13.2. Current results are Codex-to-Codex fresh-session evidence, not cross-provider transfer. The CLI event stream does not expose a model ID or per-run dollar cost. See [`NEXT_SESSION.md`](NEXT_SESSION.md) and [`OVERNIGHT_EXECUTION_PLAN.md`](OVERNIGHT_EXECUTION_PLAN.md) for run state and gates.

## Quick links

- [`PROTOCOL.md`](PROTOCOL.md): controlled retrieval and end-to-end creation procedures.
- [`METRICS.md`](METRICS.md): raw fields, accounting rules, and chart-ready exports.
- [`RUN_BUDGET.md`](RUN_BUDGET.md): 72-invocation full version floor and current client limits.
- [`OVERNIGHT_EXECUTION_PLAN.md`](OVERNIGHT_EXECUTION_PLAN.md): ordered preparation, validation gates, run limits, V0–V4 steps, and resume checklist.
- [`tasks/frozen_v3_3/TASK_FREEZE.json`](tasks/frozen_v3_3/TASK_FREEZE.json): active six-task freeze and hashes.
- [`iterations/README.md`](iterations/README.md): V0–V4 with per-stage folders and matrices.
- [`ITERATION_LOG.jsonl`](ITERATION_LOG.jsonl): append-only setup and evaluation history.

## What setup validation means

Dry scaffolds, schema checks, graders, counter-delta fixtures and reports test the harness mechanics only. Their values are synthetic and excluded from empirical effect estimates. A green dry test does not show task success, token savings, lower cost, or faster handoff.
