# Tidepool: notes for the next AI

CLI for a marine lab that logs water readings for three tanks. Python 3, **standard library only** (the lab computer is offline).

## Run / test
- `python3 tidepool.py add --tank A1 --temp 24.1 --ph 8.0`
- `python3 -m unittest -v` (tests in `test_tidepool.py`; they use temp files, never `data/readings.csv`)

## Rules
- Valid tank ids: `A1`, `B2`, `C7`. Nothing else.
- Temperature is Celsius, one decimal.
- Storage is `data/readings.csv` with columns `time,tank,temp,ph`. JSON lines was dropped because lab staff open the file in Excel. **Marisol must approve any change to the file format.**
- `time` is UTC ISO, ending in `Z` (e.g. `2026-11-30T12:00:00Z`).
- pH alert: below 7.8 or above 8.4 (the boundaries 7.8 and 8.4 are not alerts). The reading is saved first, then the program exits with code 3. Exit 2 means invalid input (nothing written).
- **C7 pH sensor reads 0.2 too high.** Subtract 0.2 for the alert check and in any report. The file keeps the raw value. See `corrected_ph` in `tidepool.py`; reuse it.
- Alert math uses `Decimal` to avoid float edge errors at the boundaries.

## Status
- Done: `add` command.
- Next (not built yet): `report`. `python3 tidepool.py report` prints one line per tank that has readings, sorted by tank id, e.g. `A1 n=2 temp=24.1 ph=8.00` (n = count, temp = average with 1 decimal, ph = average with 2 decimals, using the C7-corrected pH).
- Undecided: whether to keep readings older than two years. Do not delete or prune old data until that is decided.
- Demo to the lab manager: 2027-02-11 at 10:00.
