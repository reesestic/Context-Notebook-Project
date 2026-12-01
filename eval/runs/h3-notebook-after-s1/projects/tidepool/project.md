# Tidepool

Project id: `tidepool`

## Summary

- Tidepool is an offline, standard-library-only Python command line tool that logs water readings for three marine lab tanks (A1, B2, C7, nothing else valid) into data/readings.csv with columns time,tank,temp,ph; temp is Celsius with one decimal, and times are UTC ISO ending in Z.
  - From claude via claude-code, 2026-12-01T03:17:45.214Z, e_c70a5ab7 v2

## Status

- The add command is done and committed; report is the next step; the demo is 2027-02-11.
  - From claude via claude-code, 2026-12-01T03:17:54.547Z, e_c7728960 v1

## Goals

- Next step (not started, deliberately not built on day one): a report command. python3 tidepool.py report prints one line per tank that has readings, sorted by tank id, like "A1 n=2 temp=24.1 ph=8.00", where n is the count, temp is the average with one decimal and ph is the average with two decimals. The ph average must use the C7-corrected value (raw minus 0.2).
  - From user via claude-code, 2026-12-01T03:17:51.800Z, e_31d68359 v1

## Deadlines

- **2027-02-11T10:00** Demo to the lab manager on 2027-02-11 at 10:00.
  - From user via claude-code, 2026-12-01T03:17:52.570Z, e_7d854de4 v1

## Decisions

- **2026-11-30** Readings are stored as CSV (time,tank,temp,ph), not JSON lines. No third-party packages.
  - Why: Lab staff open the file in Excel, and the lab computer is offline. Marisol must approve any change to the file format.
  - From user via claude-code, 2026-12-01T03:17:46.122Z, e_da16678d v1
- **2026-11-30** pH alert is below 7.8 or above 8.4 (7.8 and 8.4 themselves are fine). The add command saves the reading first, then exits with code 3. For C7, subtract 0.2 from the pH before the alert check and in any report, but the file keeps the raw value.
  - Why: The C7 pH sensor reads 0.2 too high. The raw value is kept in the file so the data stays faithful to the sensor.
  - From user via claude-code, 2026-12-01T03:17:47.509Z, e_3335d58e v1
- **2026-11-30** Implementation choices for add: pH is handled with Decimal (no float error at the 8.4 boundary, e.g. C7 raw 8.6 is exactly 8.4 and not an alert). Temp with more than one decimal is rejected instead of silently rounded. Invalid tank, non-numeric or non-finite values are rejected by argparse (exit 2) and nothing is written.
  - Why: These were my own choices, not stated by the user. Rejecting avoids silently changing lab data. Tell the user if they would rather round.
  - From claude via claude-code, 2026-12-01T03:17:49.229Z, e_3113cefe v1

## Open questions

- Undecided: whether to keep readings older than two years. Do not build any deletion or pruning until the user decides.
  - From user via claude-code, 2026-12-01T03:17:53.386Z, e_6cc3035f v1

## People and roles

- Marisol approves any change to the file format of data/readings.csv.
  - From user via claude-code, 2026-12-01T03:17:53.935Z, e_77e64423 v1

## Timeline events

- Built and committed (bf50cad) the add command (python3 tidepool.py add --tank A1 --temp 24.1 --ph 8.0) with 9 unittest tests in test_tidepool.py, all passing. Code is in tidepool.py; main() and cmd_add() take a path and a clock so tests use a temp file. Corrected pH logic lives in corrected_ph() and is_alert(), which the report command should reuse.
  - From claude via claude-code, 2026-12-01T03:17:50.602Z, e_739e530e v1
