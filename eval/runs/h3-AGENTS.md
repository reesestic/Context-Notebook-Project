# Tidepool: notes for the next AI

CLI for a marine lab that logs water readings for three tanks. Python 3, **standard library only** (the lab computer is offline). Tests use `unittest`.

## Run
- `python3 tidepool.py add --tank A1 --temp 24.1 --ph 8.0` (optional `--file PATH` overrides the CSV, used by tests)
- `python3 -m unittest -v`

## Rules
- Valid tank ids: `A1`, `B2`, `C7`. Nothing else.
- Storage is `data/readings.csv` with columns `time,tank,temp,ph`. We dropped JSON lines because lab staff open the file in Excel. **Marisol must approve any change to the file format.**
- `time` is UTC, ISO format, ending in `Z` (e.g. `2026-12-01T09:30:00Z`).
- `temp` is Celsius with one decimal. `ph` is stored with two decimals.
- Alert: pH below 7.8 or above 8.4 (7.8 and 8.4 themselves are fine). The reading is saved first, then the program exits with code 3. Invalid input exits 2 and writes nothing.
- **C7 pH sensor reads 0.2 too high.** For C7, subtract 0.2 before the alert check and in any report. The file keeps the raw value. Use `tidepool.corrected_ph()`. It uses Decimal to avoid float errors at the boundaries.

## Status
- Done: `add` command and tests.
- Next (not built yet): `python3 tidepool.py report` prints one line per tank that has readings, sorted by tank id, like `A1 n=2 temp=24.1 ph=8.00`. `n` is the count, `temp` is the average with one decimal, `ph` is the average with two decimals. The ph average must use the corrected values (C7 minus 0.2).
- Undecided: whether to keep readings older than two years. Do not delete or prune anything until this is decided.
- Demo to the lab manager: February 11, 2027 at 10:00.
