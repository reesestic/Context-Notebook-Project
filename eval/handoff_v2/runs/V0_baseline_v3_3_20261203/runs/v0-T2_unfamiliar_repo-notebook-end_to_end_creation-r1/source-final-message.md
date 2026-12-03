Saved the QueueKit handoff as summary entry `e_f176add8` in Project Notebook under **Evaluation T2_unfamiliar_repo**. The repository was inspected read-only.

- **Entry point and runtime** — `queuekit.py`, Python 3.12, standard library only because the classroom machine may be offline.
- **Unfinished task and contract** — `summarize_due(items, today)` raises `NotImplementedError`. It takes ISO `YYYY-MM-DD` due dates and a `datetime.date` for `today`, skips completed items, and returns counts in the order `overdue`, `due_today`, `upcoming`.
- **Prior attempt and next action** — `notes/attempts.md` reports that sorting date strings as text failed around month boundaries. Implement the summary using `date.fromisoformat` and compare each remaining due date with `today`.
- **Intended check** — Run `python -m unittest` with the fixtures. No fixture files were visible in this checkout, and the check was not run.