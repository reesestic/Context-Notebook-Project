# FocusLog handoff

## Requirements

Build a small personal study-session tracker for a class project. The first milestone is a command-line prototype that runs offline on a lab computer, records course, task, minutes, and a short note, and prints weekly totals. Accounts, cloud sync, and a GUI are outside this milestone.

## Settled design decisions

- Use two commands, `add COURSE TASK MINUTES NOTE` and `weekly`. They cover the two required actions and can be exercised directly from a terminal.
- Store one session per row in a local UTF-8 CSV file with columns `date,course,task,minutes,note`. This keeps records across runs without a service or database and lets standard CSV quoting handle commas in notes.
- Assign the local date when adding a session. Require a positive whole number for minutes and reject invalid input before writing so totals remain meaningful.
- Define `weekly` as the current local calendar week, Monday through Sunday. Print minutes per course and a grand total, with zero minutes for an empty week. These defaults make the report predictable and easy to check.

## Open question

Does the lab computer already have Python 3, and which command launches it? Python 3 is the preferred starting point because its standard library covers argument parsing, CSV, and dates without internet access.

## Next implementation step

On the lab computer, run `python --version` (or `py -3 --version` if needed). Once Python 3 is confirmed, create `focuslog.py` with the `add` command and verify that `add "Biology" "Review notes" 25 "Read, then quiz"` writes one dated row with all four inputs intact. Add `weekly` after that check passes.
