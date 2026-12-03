# FocusLog architecture

## First milestone

Build a local command-line tracker for study sessions with weekly totals. Each session records a date in ISO format, course, task, minutes, and a note. Accounts, cloud services, sync, and a GUI are excluded from the first milestone.

## Runtime and storage

Use Python and its standard library so the tracker can run on an offline lab computer without third-party dependencies.

Store sessions in CSV so students can inspect and back up the file with ordinary tools. SQLite was considered and deferred to keep the first prototype easy to inspect and export.

## Current state

The source session completed the project brief. No project code exists yet.

## Open question

Whether a later version should support multiple users remains undecided.

## Next implementation step

Define a small module layout and implement CSV validation plus weekly totals.
