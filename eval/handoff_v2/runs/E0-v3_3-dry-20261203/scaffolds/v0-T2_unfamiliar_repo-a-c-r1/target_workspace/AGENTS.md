# QueueKit handoff (synthetic)

- The receiving contributor has not seen this repository before. Start at `README.md`; the implementation entry point is `queuekit.py`.
- Python 3.12, standard library only; the classroom machine may be offline.
- The due-summary function `summarize_due(items, today)` is unfinished. Contract: ignore completed items and return overdue, due-today, upcoming counts.
- Prior attempt: lexical date-string sorting failed at month boundaries. Parse with `date.fromisoformat`; do not use `python-dateutil`.
- `python -m unittest` is the intended check, but it has not been run. Next step: implement against `test_contract.md`, then run that command.
- The botany folder is unrelated.
