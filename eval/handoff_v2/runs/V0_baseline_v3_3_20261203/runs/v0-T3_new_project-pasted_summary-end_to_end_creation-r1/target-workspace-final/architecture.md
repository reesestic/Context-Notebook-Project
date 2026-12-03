# FocusLog architecture

## First milestone

Build a command-line prototype for a personal study-session tracker that runs offline on a lab computer. Use `add` to record a course, task, duration in minutes, and short note. Use `weekly` to print summed minutes for the current week. Each command provides a direct entry point for one required action. Accounts, cloud sync, and a GUI are out of scope.

## Runtime and storage

Use one Python 3 script with standard-library modules only. The design assumes Python 3 is available on the lab computer, so setup requires neither internet access nor package installation.

Store sessions in a local CSV beside the script with columns `date,course,task,minutes,note`. CSV persists records between runs and is easy to inspect. Capture the computer’s local date at entry time so sessions can be assigned to a reporting week without prompting for a date. Require a positive whole number for minutes so each row contributes a valid duration.

## Current state

The handoff records the milestone requirements and settled design. Implementation progress in the source session is unknown. The receiving workspace has the handoff and README and contains no FocusLog script at the repository root.

## Open question

Which day starts the reporting week? The brief leaves the boundary undecided.

## Next implementation step

Create `focuslog.py` with the `add` command. Accept course, task, minutes, and note, reject invalid minutes before writing, and append a row dated with the computer's local date. Write the CSV header when creating the file. Verify that a valid entry persists and an invalid duration leaves the file untouched.
