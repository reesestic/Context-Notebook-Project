# Progressive retrieval

**Status:** candidate only; no product edit or live run approved for this stage.
**Stage:** V6_progressive_retrieval
**Question:** Improve the compact starter brief plus follow-up MCP queries only if agents fail to find omitted details or tool overhead is too high.

## What the current product already does

Partly present: omission notices point to search or get_workflow; agents can retrieve more through MCP.

Read the V0 audit and linked source before changing code. Test the gap; do not duplicate an existing feature or strip it from the current baseline.

## Proposed single change

Measure whether required facts were omitted, retrieved, used correctly, and at what token/tool/time overhead.

Keep the four comparison methods fixed: no persistent memory, repo-local note, Project Notebook, and manual AI-to-AI handoff. Use the same six planned task IDs and both protocol modes in `comparison_matrix.csv`. A stage may be narrowed or skipped if V0 results show no gap.

## Hypothesis and acceptance gate

**Hypothesis:** write a falsifiable prediction from the previous completed stage before code changes.
**Acceptance:** maintain frozen task checks and required-fact quality; report a resource reduction only when source, receiving, and follow-up phases are comparably measured. Add stage-specific safety checks for the proposed change.
**Regression plan:** record exact test suites/commands, runtime, expected prior-version behavior, pass/fail/skip counts, and artifact paths.

## Evaluation and recordkeeping

The matrix is a coverage template, not result data. Every metric cell begins unmeasured. Fill it from append-only records under `../../runs/<batch>/<run_id>/`, validate with `../../schemas/run.schema.json`, and generate the report under `../../reports/<batch>/`. Keep controlled retrieval separate from end-to-end creation. Include model/version, code SHA, pair ID, failures, user words, source and target tokens, cached tokens, time, human effort, MCP calls, verified checks, wrong/unknown facts, leakage, and cost basis.

**Known evidence now:** Candidate only; evaluation/refinement, not a wholly absent feature.

## Iteration closeout

Attach raw run IDs, matrix/report, charts or chart paths, regression records, tradeoff summary versus prior Notebook version and C0–C3, next bottleneck, and tested SHA. Only then make one commit for this iteration. Do not commit a partial or untested product version.
