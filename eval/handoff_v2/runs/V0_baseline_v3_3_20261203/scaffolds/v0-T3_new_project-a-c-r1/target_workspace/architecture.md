# FocusLog architecture

## First-milestone scope

FocusLog is a local command-line tracker for study sessions with weekly totals. Each session records a date in ISO format, course, task, minutes, and note. Accounts, cloud services, sync, and a graphical interface are excluded from milestone one.

## Storage and runtime

Store sessions in CSV so students can inspect and back up the file with ordinary tools. SQLite was considered and deferred to keep the first prototype easy to inspect and export.

Use only the Python standard library so the tracker can run on an offline lab computer without installing third-party dependencies.

## Current state

The project brief is complete. No project code has been written.

## Open question

Whether a later version should support multiple users remains undecided.

## Next implementation step

Define a small module layout and implement CSV validation plus weekly totals.
