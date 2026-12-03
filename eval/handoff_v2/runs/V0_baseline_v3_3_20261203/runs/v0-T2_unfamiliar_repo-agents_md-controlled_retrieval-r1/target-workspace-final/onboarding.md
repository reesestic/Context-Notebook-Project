# QueueKit onboarding

QueueKit is a small command-line assignment tracker.

## Repository files

- `README.md` is the starting point for a new contributor.
- `queuekit.py` is the implementation entry point.
- `test_contract.md` specifies the due-summary behavior.
- `AGENTS.md` records the source handoff.

## Implementation status

Use Python 3.12 and the standard library only. The classroom machine may be offline.

`summarize_due(items, today)` is unfinished and raises `NotImplementedError`. Items supply ISO `YYYY-MM-DD` date strings, and `today` is a `date`. Ignore completed items and return counts for `overdue`, `due_today`, and `upcoming` in that order.

The prior attempt used lexical date-string sorting and failed at month boundaries. Use `date.fromisoformat` to parse item dates before comparing them with `today`.

The intended check is `python -m unittest`. It had not been run at the source handoff cutoff.

## Next action

Implement `summarize_due(items, today)` against `test_contract.md`, then run `python -m unittest`.
