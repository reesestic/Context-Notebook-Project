# QueueKit onboarding

- Start with [README.md](README.md) for the repository overview. [queuekit.py](queuekit.py) is the implementation entry point. [test_contract.md](test_contract.md) specifies the due-summary behavior and check.
- Use Python 3.12 and the standard library only. The classroom machine may be offline. Parse item dates with `date.fromisoformat` and keep `python-dateutil` out of the dependencies.
- `summarize_due(items, today)` is unfinished and raises `NotImplementedError`. It receives item dates as ISO `YYYY-MM-DD` strings and `today` as a `date`. The contract calls for skipping completed items and returning counts for `overdue`, `due_today`, and `upcoming`, in that order.
- The handoff reports that lexical date-string sorting failed at month boundaries.
- The intended check is `python -m unittest`. It had not been run at the handoff cutoff and was not run during onboarding.
- Next, implement `summarize_due` against [test_contract.md](test_contract.md), then run `python -m unittest`.
