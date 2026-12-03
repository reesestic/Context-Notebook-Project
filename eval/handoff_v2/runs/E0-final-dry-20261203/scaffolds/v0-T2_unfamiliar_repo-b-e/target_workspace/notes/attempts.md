# Prior attempt

Sorting due-date strings as ordinary text looked plausible but failed around month boundaries. Parse dates with `date.fromisoformat`; do not add `python-dateutil` because the classroom machine may be offline.
