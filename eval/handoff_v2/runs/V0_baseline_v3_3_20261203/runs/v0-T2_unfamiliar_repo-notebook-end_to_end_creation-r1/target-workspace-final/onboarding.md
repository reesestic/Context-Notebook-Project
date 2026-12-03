# QueueKit onboarding

QueueKit is a small CLI assignment tracker. Use Python 3.12 and only the standard library because the classroom machine may be offline.

## Relevant files and current state

- `README.md` describes the tracker and points readers to the code and contract.
- `queuekit.py` is the implementation entry point. The task function, `summarize_due(items, today)`, currently raises `NotImplementedError`.
- `test_contract.md` specifies ISO `YYYY-MM-DD` due-date strings and a `datetime.date` for `today`. Skip completed items. Return counts in the order `overdue`, `due_today`, `upcoming` for dates before, equal to, and after `today`, respectively.
- The handoff cites `notes/attempts.md` for the previous attempt. Sorting due-date strings as text failed around month boundaries. That notes file is absent from the receiving checkout.

## Next action and intended check

Implement `summarize_due` by skipping completed items, parsing each remaining due date with `date.fromisoformat`, and comparing it with `today` to tally the three counts.

Then run `python -m unittest` with the fixtures to check that completed items are excluded and that before, equal, and after dates produce counts in the specified order. The fixture tests had yet to run at the source handoff cutoff. No fixture test files were visible in the receiving checkout.

