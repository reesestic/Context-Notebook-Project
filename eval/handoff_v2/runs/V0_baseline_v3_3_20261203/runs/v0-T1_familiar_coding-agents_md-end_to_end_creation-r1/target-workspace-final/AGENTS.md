# StudyBoard handoff

StudyBoard tracks student-team assignment deadlines. Keep assignments in CSV so teammates can inspect them in Excel. Use only Python's standard library because the classroom machine may be offline. The team considered and rejected JSON Lines.

## Current status

- `studyboard.py` has a working CSV loader based on `csv.DictReader`. The sample `tasks.csv` uses `course,title,due,status` with ISO dates and `open` and `done` statuses.
- `report(tasks)` is a stub that raises `NotImplementedError`. Running `python -B studyboard.py` exited with status 1 and printed “Use the report function from the next implementation step”. The script has no working task-list command yet.
- This session inspected the starter files and ran the script. No source code was edited.

## Next step

Finish `report(tasks)` so it returns unfinished tasks sorted by due date. Whether overdue tasks should receive priority is still undecided. Leave any special overdue-priority behavior pending the team's decision.
