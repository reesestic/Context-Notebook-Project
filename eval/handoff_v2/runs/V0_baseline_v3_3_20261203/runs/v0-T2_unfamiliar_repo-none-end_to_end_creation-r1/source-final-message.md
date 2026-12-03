QueueKit’s entry point is `queuekit.py`. It targets Python 3.12 and uses only the standard library because the classroom machine may be offline.

- **Unfinished task.** Implement `summarize_due(items, today)`, which currently raises `NotImplementedError`.
- **Contract.** The items contain due dates as ISO `YYYY-MM-DD` strings, and `today` is a `datetime.date`. Ignore completed items and return counts in this order: `overdue`, `due_today`, `upcoming`. Follow `test_contract.md` for the count names and order. The stub docstring lists different categories.
- **Prior attempt.** `notes/attempts.md` reports that sorting due-date strings as text failed around month boundaries. It directs the next contributor to use `date.fromisoformat`.
- **Next action and check.** Implement the summary by comparing parsed dates with `today`, then run `python -m unittest`. The fixture tests were not run during this inspection.

The checkout has no Git metadata, so the prior attempt is documented by the notes. No files were changed or saved.