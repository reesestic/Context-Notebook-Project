# QueueKit handoff

- Entry point: `queuekit.py`. Use Python 3.12 and the standard library because the classroom machine may be offline.
- Unfinished task: implement `summarize_due(items, today)`. The stub's docstring differs from the contract in `test_contract.md`, which specifies the counts and order below.
- Contract: items have ISO `YYYY-MM-DD` due-date strings and `today` is a `date`. Ignore completed items. Return counts in this order: `overdue` (before today), `due_today` (equal to today), and `upcoming` (after today).
- Prior attempt: `notes/attempts.md` records that sorting due dates as text failed around month boundaries. It directs contributors to use `date.fromisoformat` without adding `python-dateutil`.
- Next action: implement the counts using parsed dates, align the docstring with the contract, and run `python -m unittest`. The fixture tests have not been run in this session.
