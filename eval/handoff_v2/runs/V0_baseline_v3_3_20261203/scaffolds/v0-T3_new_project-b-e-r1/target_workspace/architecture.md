# FocusLog architecture

## First milestone

FocusLog is a personal study-session tracker for a class project. The CLI runs offline on a lab computer, records each session’s course, task, minutes, and short note, and prints one total across courses for the current reporting week. Accounts, cloud sync, and a GUI are out of scope.

## Runtime and storage

Use a single Python 3 script with `add` and `weekly` subcommands. The standard library keeps the prototype to one file and avoids package downloads. The two subcommands match the two required actions.

Append one session per row to local `focuslog.csv` with columns `date,course,task,minutes,note`. CSV persists across runs and can be inspected with ordinary lab tools. Automatically capture the local calendar date so the weekly report can assign sessions to a reporting week. Require a nonblank course and task and a positive integer for minutes to keep weekly totals meaningful.

## Current state

The source session completed planning from `brief.md` and settled the CLI and storage design. Implementation is pending.

## Open question

Does the reporting week run Monday–Sunday, Sunday–Saturday, or cover a rolling seven days? The handoff leaves this undecided.

## Next implementation step

Once implementation is authorized, run `python --version` on the lab machine, then create `focuslog.py` and implement `python focuslog.py add COURSE TASK MINUTES NOTE` using `argparse` and `csv`. Validate before writing, create the CSV header on first write, append a row with today’s local date, and verify that two separate invocations preserve both rows. This step can proceed before the week definition is settled.
