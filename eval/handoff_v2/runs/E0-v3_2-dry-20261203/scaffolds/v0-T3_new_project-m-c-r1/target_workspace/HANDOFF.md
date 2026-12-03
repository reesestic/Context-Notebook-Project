# FocusLog project-start handoff (synthetic)

- Goal: a local command-line study-session tracker with weekly totals.
- Constraint: offline lab computer; use Python standard library only. No accounts, cloud service, sync, or GUI in milestone one.
- Decision: store sessions in CSV so students can inspect and back up the file with ordinary tools.
- Decision: record course, task, minutes, and note; dates use ISO format.
- Prior attempt: adding SQLite was considered but deferred because the first prototype should stay easy to inspect and export.
- Current state: brief only; no project code exists.
- Open question: whether a later version should support multiple users. Do not decide it now.
- Next step: define a small module layout and implement CSV validation plus weekly totals.
