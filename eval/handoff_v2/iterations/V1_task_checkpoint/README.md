# V1 — compact task checkpoint

**Status:** V0 results support this experiment. The user authorized the V1 checkpoint change and same-matrix evaluation; implementation is next after the V0 commit.

## Proposed change

Add one concise, user-reviewable record of current task goal/state, decisions and rationale, last attempt/test, blocker/open question, and next action. Keep it isolated from the baseline until the change is approved.

## Current-product gap to verify first

Current storage has typed entries, statuses, decisions and workflows, but there is no single task-continuation checkpoint contract or measured proof that the current brief preserves these fields in a useful handoff.

## Evidence gate

V0 achieved verified completion in only 2/48 cells. Notebook end-to-end memory-only recall averaged 34.4%, with one full success on familiar coding T1; no Notebook cell completed T2–T6. This supports testing whether a compact action-oriented checkpoint preserves work state. It does not predict a win.

V1 will add one user-reviewable task checkpoint with current goal, completed work, last attempt/test, blocker, decision, and next action. The same six tasks, four methods, and two protocols stay frozen. The other three methods remain controls; only Notebook receives this product change.

Use the same six tasks, four methods, and two protocol modes as V0. Preserve per-run records, regression outputs, all missing values, and the prior code SHA. A resource win counts only when verified task quality is maintained and the predeclared total is lower. If V0 does not show a relevant gap, revise or skip this hypothesis with the user before implementation.

The sibling `comparison_matrix.csv` contains the 48 planned cells for this version. It includes attempt-wall time separately from time to verified completion. Values remain `not_run` until the implementation, regressions, dry validation, and live V1 matrix finish.
