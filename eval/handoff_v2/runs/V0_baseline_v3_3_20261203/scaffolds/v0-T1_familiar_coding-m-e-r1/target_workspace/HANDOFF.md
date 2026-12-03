# StudyBoard handoff

- StudyBoard tracks a student team's assignment deadlines. Keep assignments in CSV so teammates can inspect them in Excel. Use only Python's standard library because the classroom machine may be offline. The team considered JSON Lines and rejected it.
- `studyboard.py` implements `load_tasks(path)` with `csv.DictReader`. `tasks.csv` has `course`, `title`, `due`, and `status` columns, with ISO dates and sample `open` and `done` rows.
- `report(tasks)` currently raises `NotImplementedError`. Running `python -B studyboard.py` exited with status 1 and printed `Use the report function from the next implementation step`. No source code was changed.
- Next step: implement `report(tasks)` to return unfinished tasks sorted by due date. Whether overdue tasks should receive priority remains undecided. Confirm the team's intent before adding any special overdue handling.
