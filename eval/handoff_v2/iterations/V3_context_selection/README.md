# V3 — deterministic context selection

**Status:** candidate for an evidence-driven iteration after V2; no code change yet.

## Proposed change

Improve deterministic task-aware selection and budgets using measured quality-versus-resource results. No adaptive LLM call is required for the candidate.

## Current-product gap to verify first

The current builder uses a fixed importance order, category quotas, clipping, and a 1,400 estimated-token default. The budget is not proven optimal and the builder does not select based on the active task.

## Evidence gate

Use development tasks for policy tuning; do not choose a policy on frozen outcomes. Confirm on the same frozen tasks and report context bytes/tokens and provider counters separately.

Use the same six tasks, four methods, and two protocol modes as V0. Preserve per-run records, regression outputs, all missing values, and the prior code SHA. A resource win counts only when verified task quality is maintained and the predeclared total is lower. If V0 does not show a relevant gap, revise or skip this hypothesis with the user before implementation.

The sibling `comparison_matrix.csv` contains the 48 planned cells for this version. All values remain `not_run` / `not_measured`; this is a coverage plan, not evidence.
