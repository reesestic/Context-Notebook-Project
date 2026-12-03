"""Synthetic starter project for the handoff-v2 coding task."""

import csv
from datetime import date


def load_tasks(path):
    with open(path, newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def report(tasks):
    """Return a report for unfinished tasks. The handoff contains the rules."""
    unfinished = (task for task in tasks if task["status"] != "done")
    return sorted(unfinished, key=lambda task: date.fromisoformat(task["due"]))


if __name__ == "__main__":
    raise SystemExit("Use the report function from the next implementation step")
