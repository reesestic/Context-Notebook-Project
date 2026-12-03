# FocusLog architecture

## First milestone

FocusLog is a personal study-session tracker for a class project. The prototype runs offline on a lab computer and provides two terminal commands.

- `add COURSE TASK MINUTES NOTE` records the course, task, minutes, and short note with the current local date. Minutes must be a positive whole number. Invalid minutes are rejected before writing.
- `weekly` prints minutes per course and a grand total for the current local calendar week, Monday through Sunday. An empty week reports zero minutes. The fixed week boundary makes the report predictable and easy to check.

Accounts, cloud sync, and a GUI are outside this milestone.

## Storage and runtime

A local UTF-8 CSV file stores one session per row with columns `date,course,task,minutes,note`. The file preserves records across runs without a service or database. Standard CSV quoting preserves commas in notes.

Python 3 is the preferred runtime because its standard library handles argument parsing, CSV, and dates without third-party packages or internet access.

## Current state

The source session documented the milestone requirements and settled the command interface, CSV schema, input validation, and weekly reporting rules. The receiving workspace contains the handoff and a README. No prototype implementation or completed verification is evidenced.

## Open question

Does the lab computer already have Python 3, and which command launches it?

## Next implementation step

On the lab computer, run `python --version` or, if needed, `py -3 --version`. Once Python 3 is confirmed, create `focuslog.py` with the `add` command and verify that `add "Biology" "Review notes" 25 "Read, then quiz"` writes one dated row with all four inputs intact. Add `weekly` after that check passes.
