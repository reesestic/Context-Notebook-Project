# V4 — reviewed portable handoff

**Status:** candidate for an evidence-driven iteration after V3; no code change yet.

## Proposed change

Create a versioned, user-reviewed handoff package that can move through a supported file/import path among tested agents and workspaces.

## Current-product gap to verify first

The app has local files/SQLite, MCP paths for configured CLIs and manual import/export formats. It does not provide automatic cross-device sync or universal provider support.

## Evidence gate

Measure successful import, setup and manual actions, user words/time, quality, tokens, and errors against a realistic Git note and manual paste. State exactly which path/provider was tested.

Use the same six tasks, four methods, and two protocol modes as V0. Preserve per-run records, regression outputs, all missing values, and the prior code SHA. A resource win counts only when verified task quality is maintained and the predeclared total is lower. If V0 does not show a relevant gap, revise or skip this hypothesis with the user before implementation.

The sibling `comparison_matrix.csv` contains the 48 planned cells for this version. All values remain `not_run` / `not_measured`; this is a coverage plan, not evidence.
