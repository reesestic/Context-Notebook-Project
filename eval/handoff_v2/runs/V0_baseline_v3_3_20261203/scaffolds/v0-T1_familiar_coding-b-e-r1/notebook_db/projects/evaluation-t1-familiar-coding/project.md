# Evaluation T1_familiar_coding

Project id: `evaluation-t1-familiar-coding`

## Summary

- StudyBoard handoff. The student team agreed to store assignments in CSV so teammates can inspect them in Excel and to use only Python’s standard library because the classroom machine may be offline. JSON Lines was considered and rejected. The report should return unfinished tasks sorted by due date. Whether overdue tasks get special priority remains undecided. Reviewed README.md, studyboard.py, and tasks.csv. The CSV columns are course, title, due, and status, with ISO dates and sample statuses open and done. Running `python -B studyboard.py` exits with a placeholder message. Calling `load_tasks('tasks.csv')` loads all three sample rows, but `report(tasks)` raises NotImplementedError. No project code was edited. Next, implement `report(tasks)` in studyboard.py using the agreed filtering and due-date ordering, then verify on the sample that Team presentation precedes Final ZIP and Review papers is excluded. Leave overdue prioritization open for the team.
  - From codex via codex-mcp-client, 2026-12-03T10:58:45.622Z, e_ef8d8207 v2
