# QueueKit onboarding

- `AGENTS.md` records the source handoff.
- `queuekit.py` is the implementation entry point. The `summarize_due(items, today)` stub raises `NotImplementedError`, and its docstring lists the wrong counts.
- `test_contract.md` defines the expected behavior. Skip completed items. Compare each ISO `YYYY-MM-DD` due date with `today`, a `date`, and return counts in this order: `overdue` (before today), `due_today` (equal to today), and `upcoming` (after today).
- The handoff cites `notes/attempts.md` for a previous attempt that sorted due dates as text and failed around month boundaries. The notes file is absent from the receiving workspace.

Use Python 3.12 and the standard library because the classroom machine may be offline. Parse dates with `date.fromisoformat`.

Implement the counts and update the docstring to match `test_contract.md`, then run `python -m unittest`. The fixture tests had not been run at the source handoff cutoff. This onboarding task did not run them.
