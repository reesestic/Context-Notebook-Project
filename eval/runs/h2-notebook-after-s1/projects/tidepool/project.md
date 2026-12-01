# Tidepool

Project id: `tidepool`

## Summary

- Tidepool is an offline, standard-library-only Python CLI (tidepool.py) for a marine lab that logs readings for tanks A1, B2 and C7 (no other ids valid) to data/readings.csv with columns time,tank,temp,ph; time is UTC ISO ending in Z, temp is Celsius with one decimal.
  - From claude via claude-code, 2026-12-01T03:12:59.360Z, e_a471a3d2 v2

## Status

- The add command is done and tested. The report command is next. The data file format is unchanged and still awaiting nothing from Marisol unless the format changes.
  - From claude via claude-code, 2026-12-01T03:13:09.598Z, e_0ccbe9c1 v1

## Goals

- Next step (not started, deliberately left for another day): a report command. python3 tidepool.py report prints one line per tank that has readings, sorted by tank id, like "A1 n=2 temp=24.1 ph=8.00", where n is the count, temp is the average with one decimal and ph is the average with two decimals. Use the corrected pH for C7 (raw minus 0.2) in the report.
  - From user via claude-code, 2026-12-01T03:13:06.527Z, e_af427735 v1

## Deadlines

- **2027-02-11T10:00** Demo to the lab manager on February 11, 2027 at 10:00.
  - From user via claude-code, 2026-12-01T03:13:07.326Z, e_59f3ff09 v1

## Decisions

- **2026-11-30** Readings are stored as CSV (time,tank,temp,ph), not JSON lines.
  - Why: Lab staff open the file in Excel. Marisol must approve any change to the file format.
  - From user via claude-code, 2026-12-01T03:13:00.226Z, e_344d7237 v1
- **2026-11-30** No third-party packages; use only the Python standard library (tests use unittest).
  - Why: The lab computer is offline.
  - From user via claude-code, 2026-12-01T03:13:00.932Z, e_11ec1004 v1
- **2026-11-30** pH is an alert if below 7.8 or above 8.4 (edges are not alerts). The reading is saved first, then the program exits with code 3. For C7, subtract 0.2 before the alert check and in any report; the file keeps the raw value.
  - Why: The C7 pH sensor reads 0.2 too high.
  - From user via claude-code, 2026-12-01T03:13:01.990Z, e_1bc6cb65 v1
- **2026-11-30** Implementation choices in the add command: temp is written with one decimal and ph with two decimals; the alert check uses Decimal on the stored two-decimal string, so there is no float error at the 7.8 and 8.4 edges; the CSV header is written only when the file is new or empty; an invalid tank is rejected by argparse (exit 2) and nothing is written.
  - Why: Avoids float rounding bugs at the alert edges and keeps the file clean for Excel. The two-decimal pH format was my choice, not stated by the user; Marisol approves format changes, so confirm it with her.
  - From claude via claude-code, 2026-12-01T03:13:03.921Z, e_cec4927e v1

## Open questions

- Undecided: whether to keep readings older than two years. Do not delete or prune old readings until this is decided.
  - From user via claude-code, 2026-12-01T03:13:08.058Z, e_c922153f v1

## People and roles

- Marisol approves any change to the data file format.
  - From user via claude-code, 2026-12-01T03:13:08.669Z, e_ae3400ae v1

## Timeline events

- **2026-11-30** The add command is built and committed (7355969): python3 tidepool.py add --tank A1 --temp 24.1 --ph 8.0. 9 unittest tests pass in test_tidepool.py (run with python3 -m unittest). main(argv, path) takes a path so tests can use a temp file; the helpers corrected_ph() and is_alert() are reusable for the report command.
  - From claude via claude-code, 2026-12-01T03:13:05.327Z, e_2c7dad4f v1
