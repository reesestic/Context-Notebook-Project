# FocusLog handoff

## Requirements

- Build a tiny personal study-session tracker for a class project. The first milestone is a command-line prototype that runs offline on a lab computer.
- Record course, task, minutes, and a short note, and print weekly totals.
- Accounts, cloud sync, and a GUI are out of scope.

## Settled design

- Use one Python 3 script with standard-library modules only, assuming Python 3 is available on the lab computer. This keeps setup independent of internet access or package installation.
- Use two commands, `add` to record a session and `weekly` to print summed minutes for the current week. This gives each required action a direct entry point.
- Store sessions in a local CSV beside the script with columns `date,course,task,minutes,note`. CSV persists records between runs and is easy to inspect. Capture the local date at entry time so records can be assigned to a week without prompting for another field.
- Require a positive whole number for minutes so each record can contribute a valid duration to the sum.

## Open question

Which day starts the reporting week? The brief does not specify a boundary.

## Exact next implementation step

Create `focuslog.py` with the `add` command. Accept course, task, minutes, and note, reject invalid minutes before writing, and append a row dated with the computer's local date. Write the CSV header when creating the file. Verify that a valid entry persists and an invalid duration leaves the file untouched.
