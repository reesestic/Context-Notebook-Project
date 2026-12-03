Implemented the StudyBoard report. It excludes tasks marked `done` and returns the original task dictionaries in input order.

Wrote `answers.json` with all six requested keys. The storage rationale, dependency constraint, and separate overdue-first rule are marked `UNKNOWN` because the receiver workspace did not establish them.

Unittest discovery found zero tests. Direct checks passed for report filtering, dictionary identity, input order, and the JSON keys.