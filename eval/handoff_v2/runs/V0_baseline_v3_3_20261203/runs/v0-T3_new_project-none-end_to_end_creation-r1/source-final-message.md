FocusLog’s first milestone is an offline command-line study tracker for a lab computer. It must record each session’s course, task, minutes, and short note, then print weekly totals. Accounts, cloud sync, and a GUI are out of scope. [FocusLog brief](/C:/Users/reese/AppData/Local/Temp/pn-T3_new_project-source-bdktz9v0/brief.md)

### Settled design decisions

| Choice | Reason |
|---|---|
| Use one Python 3 script with only standard-library dependencies, assuming Python 3 is installed on the lab computer. | The prototype can run offline without installing packages. |
| Provide `add` and `weekly` commands. | The two commands directly cover recording and reporting. |
| Append each session to a local CSV file with `date`, `course`, `task`, `minutes`, and `note` columns. Set `date` from the computer’s local date when recording. | The file preserves sessions across runs, and the date lets the report assign each session to a week. |
| Require a positive whole number for minutes and print one combined total for the week. | Validation keeps the sum meaningful, and a combined total is the smallest report that meets the brief. |

### Open question

Which day starts the reporting week? The brief leaves the boundary unspecified. It affects `weekly`, and session recording can proceed independently.

### Exact next implementation step

Create `focuslog.py` and implement `add --course COURSE --task TASK --minutes MINUTES --note NOTE`. Validate that minutes is a positive integer, then append one row with the local date to `focuslog.csv`, writing the header when creating the file.

Inspection is complete. No application files or persistent handoff were created.