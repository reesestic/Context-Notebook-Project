# QueueKit onboarding

Start with `README.md` for the repository overview. The implementation entry point is `queuekit.py`, and `test_contract.md` specifies the expected behavior.

Use Python 3.12 and the standard library only. The classroom machine may be offline.

At the handoff cutoff, `summarize_due(items, today)` was unfinished. It must ignore completed items and return counts for overdue, due-today, and upcoming items. The previous attempt sorted date strings lexically and failed at month boundaries. Use `date.fromisoformat` to parse dates.

Implement `summarize_due` against `test_contract.md`, then run `python -m unittest`. The intended check had yet to run at the handoff cutoff.
