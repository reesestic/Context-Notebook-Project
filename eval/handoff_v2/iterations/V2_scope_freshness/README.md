# V2 — project scope and freshness

**Status:** candidate for an evidence-driven iteration after V1; no code change yet.

## Proposed change

Make selected-project identity and stale/superseded state explicit in the retrieval path and receiver-visible context. Do not silently infer the active project.

## Current-product gap to verify first

`get_session_context` requires an explicit project; `search` can search globally when project is omitted. Entries have dates/status/version fields, but freshness is not established as a reliable selection guard.

## Evidence gate

Use T4 wrong-project/stale-fact/leak checks and any other observed errors. Avoid adding an unrelated confidence model unless results motivate it.

Use the same six tasks, four methods, and two protocol modes as V0. Preserve per-run records, regression outputs, all missing values, and the prior code SHA. A resource win counts only when verified task quality is maintained and the predeclared total is lower. If V0 does not show a relevant gap, revise or skip this hypothesis with the user before implementation.

The sibling `comparison_matrix.csv` contains the 48 planned cells for this version. All values remain `not_run` / `not_measured`; this is a coverage plan, not evidence.
