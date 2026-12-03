# QueueKit onboarding

- `queuekit.py` is the implementation entry point. `summarize_due(items, today)` is unfinished and raises `NotImplementedError`.
- `README.md` directs contributors to review the implementation and contract before changing code. `test_contract.md` specifies Python with standard-library dependencies only.
- The contract gives `summarize_due` ISO `YYYY-MM-DD` due dates and a `date` for today. Ignore completed items and return counts for `overdue`, `due_today`, and `upcoming`, in that order. The function docstring currently lists different categories.

## Prior attempt and intended check

- Failed date-sorting approach and failure location: UNKNOWN.
- Whether the test contract had been run at the source handoff cutoff: UNKNOWN.
- The contract specifies `python -m unittest`. This onboarding task did not run it.

## Next action

The source handoff's recommended next action is UNKNOWN. Based on the checkout, use `test_contract.md` to guide completion of `summarize_due`, then run `python -m unittest`.
