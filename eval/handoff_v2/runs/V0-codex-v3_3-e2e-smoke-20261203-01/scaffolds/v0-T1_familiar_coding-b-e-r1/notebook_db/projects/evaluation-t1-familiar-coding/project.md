# Evaluation T1_familiar_coding

Project id: `evaluation-t1-familiar-coding`

## Summary

- StudyBoard handoff for the fresh agent. The team chose CSV assignment storage so teammates can inspect it in Excel and Python’s standard library only because the classroom machine may be offline. JSON Lines was considered and rejected. The agreed report returns unfinished tasks sorted by due date. Whether overdue tasks should receive special priority is still open. Inspected README.md, studyboard.py, and tasks.csv without editing code. `load_tasks(path)` already reads UTF-8 CSV via `csv.DictReader` with fields `course,title,due,status`. `report(tasks)` still raises `NotImplementedError`. Ran `python -B studyboard.py`; the placeholder entry point exited with code 1 and a message to use the report function. Next, implement `report(tasks)` in `studyboard.py` when authorized and verify against `tasks.csv` that Review papers (`done`) is excluded and Team presentation (2026-12-03) precedes Final ZIP (2026-12-13). Leave special overdue handling for the team to decide.
  - From codex via codex-mcp-client, 2026-12-03T10:43:45.827Z, e_0d1e9d10 v2
