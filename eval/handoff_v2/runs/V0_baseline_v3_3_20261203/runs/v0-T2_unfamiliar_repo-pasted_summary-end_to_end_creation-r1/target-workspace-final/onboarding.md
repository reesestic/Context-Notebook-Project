# QueueKit onboarding

- `queuekit.py` is the implementation entry point. `summarize_due(items, today)` currently raises `NotImplementedError`.
- Use Python 3.12 and the standard library only because the classroom machine may be offline.
- `test_contract.md` defines the expected behavior. Due dates are ISO `YYYY-MM-DD` strings and `today` is a `date`. Ignore completed items and return counts in this order: `overdue`, `due_today`, `upcoming`.
- `HANDOFF.md` attributes a prior attempt to `notes/attempts.md`. Sorting due dates as text reportedly failed around month boundaries. The cited notes file is absent from the receiver workspace.
- Implement `summarize_due` by parsing due dates with `date.fromisoformat` and comparing them with `today`. Then run `python -m unittest` to check the contract. The fixture tests had yet to run at the handoff cutoff.
