"""Synthetic starter project for the handoff-v2 coding task."""

import csv
from datetime import date


def load_tasks(path):
    with open(path, newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def report(tasks):
    """Return the existing task dictionaries for unfinished tasks."""
    return [task for task in tasks if task["status"] != "done"]


if __name__ == "__main__":
    raise SystemExit("Use the report function from the next implementation step")
