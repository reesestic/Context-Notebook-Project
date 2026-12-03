# FocusLog architecture

## First milestone

Build a local command-line tracker that records study sessions and reports weekly totals. Each session records the date in ISO format, course, task, minutes, and note. Accounts, cloud services, synchronization, and a GUI are out of scope.

## Runtime and storage

Use Python with only its standard library so FocusLog can run on an offline lab computer without third-party dependencies.

Store sessions in CSV so students can inspect and back up the file with ordinary tools. SQLite was considered and deferred to keep the first prototype easy to inspect and export.

## Current state

The source session completed the project brief. No project code exists yet.

## Open question

Should a later version support multiple users? This remains undecided.

## Next implementation step

Define a small module layout and implement CSV validation plus weekly totals.
