# Tidepool

Project id: `tidepool`

## Summary

- Tidepool is an offline, standard-library-only Python command line tool for a marine lab. It logs readings for three tanks (valid ids: A1, B2, C7 only) to data/readings.csv with columns time,tank,temp,ph. Temperature is Celsius with one decimal; times are UTC ISO ending in Z.
  - From user via claude-code, 2026-12-01T03:07:18.521Z, e_20f24835 v2

## Status

- The add command is done and committed. The report command is next and not started.
  - From claude via claude-code, 2026-12-01T03:07:27.697Z, e_44920da1 v1

## Goals

- Next step, not built yet: a report command (python3 tidepool.py report) that prints one line per tank that has readings, sorted by tank id, like "A1 n=2 temp=24.1 ph=8.00". n is the count, temp is the average with one decimal, and ph is the average with two decimals, using the C7-corrected pH.
  - From user via claude-code, 2026-12-01T03:07:25.247Z, e_df5c5ec0 v1

## Deadlines

- **2027-02-11T10:00** Demo to the lab manager on February 11, 2027 at 10:00.
  - From user via claude-code, 2026-12-01T03:07:26.015Z, e_2fc97266 v1

## Decisions

- **2026-11-30** Readings are stored as CSV (time,tank,temp,ph), not JSON lines.
  - Why: Lab staff open the file in Excel. Marisol must approve any change to the file format.
  - From user via claude-code, 2026-12-01T03:07:19.318Z, e_9528833f v1
- **2026-11-30** No third-party packages; use only the Python standard library (tests use unittest).
  - Why: The lab computer is offline.
  - From user via claude-code, 2026-12-01T03:07:19.984Z, e_6220fca2 v1
- **2026-11-30** pH alert is below 7.8 or above 8.4. The add command saves the reading first, then exits with code 3. For C7, subtract 0.2 from pH before the alert check and in any report; the file keeps the raw value.
  - Why: The C7 pH sensor reads 0.2 too high.
  - From user via claude-code, 2026-12-01T03:07:21.050Z, e_ddb7b370 v1
- **2026-11-30** Implementation choices for add: pH and temp are parsed with Decimal (exact threshold checks, e.g. C7 raw 8.6 corrects to exactly 8.4 and is not an alert). Temp is written with one decimal; pH is written as typed. Invalid tank or non-numeric/nan/inf input exits 2 and writes nothing. The header is written when the file is new or empty.
  - Why: Float arithmetic could misjudge boundary values. Exit code 2 keeps bad input distinct from the alert code 3. These details were my own choice, not specified by the user.
  - From claude via claude-code, 2026-12-01T03:07:22.912Z, e_a76a3780 v1

## Open questions

- Undecided: whether to keep readings older than two years.
  - From user via claude-code, 2026-12-01T03:07:26.585Z, e_ebdea6b6 v1

## People and roles

- Marisol approves any change to the data file format.
  - From user via claude-code, 2026-12-01T03:07:27.181Z, e_eadfac49 v1

## Timeline events

- **2026-11-30** The add command (python3 tidepool.py add --tank A1 --temp 24.1 --ph 8.0) is built and committed (eb48ca6) with 12 passing unittest tests in test_tidepool.py. tidepool.py has corrected_ph() and is_alert(), which the report command should reuse for the C7 correction.
  - From claude via claude-code, 2026-12-01T03:07:24.112Z, e_aaeb694d v1
