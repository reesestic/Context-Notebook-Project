# Evaluation T2_unfamiliar_repo

Project id: `evaluation-t2-unfamiliar-repo`

## Summary

- QueueKit is a CLI assignment tracker with implementation entry point `queuekit.py`. It supports Python 3.12 and the standard library only because the classroom machine may be offline. The unfinished task is `summarize_due(items, today)`, which currently raises `NotImplementedError`. Per `test_contract.md`, item due dates are ISO `YYYY-MM-DD` strings and `today` is a `datetime.date`. Skip completed items and return counts in the order `overdue`, `due_today`, `upcoming` for dates before, equal to, and after `today`. `notes/attempts.md` reports that sorting date strings as text failed around month boundaries. Next, implement the summary by filtering completed items, parsing dates with `date.fromisoformat`, and comparing them with `today`. Then run `python -m unittest` with the fixtures. Fixture tests were not run during this handoff, and no fixture test files were visible in this checkout.
  - From codex via codex-mcp-client, 2026-12-03T11:06:00.675Z, e_f176add8 v2
