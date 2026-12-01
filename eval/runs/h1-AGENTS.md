# Tidepool: notes for the next AI

CLI for a marine lab that logs water readings for three tanks. Python 3, **standard library only** (the lab computer is offline). Tests use `unittest`.

## Commands
- Add a reading: `python3 tidepool.py add --tank A1 --temp 24.1 --ph 8.0`
- Run tests: `python3 -m unittest test_tidepool -v`

## Rules
- Valid tank ids: `A1`, `B2`, `C7`. Nothing else.
- Temperature is Celsius with one decimal. Stored as `.1f`. pH is stored with two decimals.
- Data file: `data/readings.csv`, columns `time,tank,temp,ph`. It is CSV, not JSON lines, because lab staff open it in Excel. **Marisol must approve any change to the file format** (columns, order, encoding, etc.).
- Times are UTC, ISO format ending in `Z` (e.g. `2027-02-11T10:00:00Z`).
- Alert: corrected pH < 7.8 or > 8.4. The reading is saved first, then the program exits with code 3. Exit 2 is argparse usage errors.
- **C7 pH sensor reads 0.2 too high.** Subtract 0.2 before the alert check and in any report. The file keeps the **raw** value. Use `corrected_ph()` in `tidepool.py`. Don't write corrected values to the file.
- pH comparisons use `Decimal` to avoid float errors at the boundaries (7.8, 8.4).

## Status
- Done: `add` command and tests.
- Next (not built yet): `report` command. `python3 tidepool.py report` prints one line per tank that has readings, sorted by tank id, e.g. `A1 n=2 temp=24.1 ph=8.00`. `n` is the count, `temp` is the average with one decimal, and `ph` is the average with two decimals. The ph average must use the C7-corrected values.
- Undecided: whether to keep readings older than two years. Don't build any deletion or pruning until this is decided.
- Demo to the lab manager: 2027-02-11 at 10:00.

## Layout
- `tidepool.py`: CLI. `main(argv, path)` takes the data path so tests can use a temp dir.
- `test_tidepool.py`: tests.
