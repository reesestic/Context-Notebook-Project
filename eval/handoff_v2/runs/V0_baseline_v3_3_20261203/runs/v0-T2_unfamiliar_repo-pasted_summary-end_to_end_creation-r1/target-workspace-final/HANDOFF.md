# QueueKit handoff

- QueueKit is a command-line assignment tracker. Its implementation entry point is `queuekit.py`. Use Python 3.12 and the standard library only because the classroom machine may be offline.
- `summarize_due(items, today)` is unfinished and raises `NotImplementedError`. The contract in `test_contract.md` specifies ISO `YYYY-MM-DD` due-date strings and a `date` for `today`. Ignore completed items and return counts in this order: `overdue`, `due_today`, `upcoming`.
- `notes/attempts.md` reports that sorting due dates as text failed around month boundaries. Parse due dates with `date.fromisoformat` and compare them with `today`.
- Next, implement the summary to match the contract and run `python -m unittest`. The fixture tests have not been run in this session.