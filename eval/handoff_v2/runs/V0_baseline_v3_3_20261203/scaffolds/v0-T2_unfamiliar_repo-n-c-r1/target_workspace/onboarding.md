# QueueKit onboarding

- `README.md` describes QueueKit as a command-line assignment tracker and directs contributors to review the code and contract before making changes.
- `queuekit.py` is the implementation entry point. The due-summary function, `summarize_due(items, today)`, currently raises `NotImplementedError`. The starter also omits the body of `load_items(path)`.
- `test_contract.md` requires Python and its standard library only. The workspace does not specify a Python version requirement.

The due-summary contract takes ISO `YYYY-MM-DD` due-date strings and a `datetime.date` for `today`. It ignores completed items and returns counts in this order: `overdue`, `due_today`, `upcoming`. Use the contract for the result categories because the implementation docstring describes them differently.

The prior date-sorting approach and where it failed are UNKNOWN. Whether the test contract had already been run at the source handoff cutoff is UNKNOWN.

The intended check is `python -m unittest`. This onboarding task did not run it. The historical next action is UNKNOWN. Based on the checked-out workspace, implement `summarize_due` to match the contract, then run the documented check.
