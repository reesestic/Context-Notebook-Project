# Evaluation T3_new_project

Project id: `evaluation-t3-new-project`

## Summary

- FocusLog handoff from `brief.md`. Planning complete, implementation pending. Requirements - Build a tiny personal study-session tracker for a class project. The first milestone is a CLI that runs on a lab computer without internet, records course, task, minutes, and a short note, and prints weekly totals. Accounts, cloud sync, and a GUI are out of scope. Settled design - Use one Python 3 standard-library script with `add` and `weekly` subcommands. This keeps the prototype to one file and avoids package downloads. Check that Python 3 is available on the lab machine before implementing. - Append sessions to local `focuslog.csv` with columns `date,course,task,minutes,note`. CSV provides persistent, inspectable storage, and the automatically captured local calendar date lets `weekly` assign sessions to a week. - Require nonblank course and task and positive integer minutes to keep recorded sessions and totals meaningful. Have `weekly` print the sum of minutes across courses for the current reporting week, the smallest output that meets the brief. Open question - What defines a reporting week: Monday–Sunday, Sunday–Saturday, or a rolling seven days? Leave this unresolved until the reporting behavior is specified. Exact next implementation step - Once implementation is authorized, run `python --version` on the lab machine, then create `focuslog.py` and implement `python focuslog.py add COURSE TASK MINUTES NOTE` using `argparse` and `csv`. Validate before writing, create the CSV header on first write, append a row with today’s local date, and verify that two separate invocations preserve both rows. This step can proceed before the week definition is settled.
  - From codex via codex-mcp-client, 2026-12-03T11:12:52.928Z, e_0aa5ee87 v2

## Decisions

- **2026-12-03** Use a single Python 3 standard-library CLI with `add` and `weekly` commands. Store one session per row in local `focuslog.csv`, with local date, course, task, minutes, and note. Require nonblank course and task and a positive integer for minutes. The weekly command sums minutes across courses for the selected week.
  - Why: Python’s standard library avoids network installs. Two commands match the two required actions. CSV persists across runs and supports inspection with ordinary lab tools. The date identifies the reporting week, input validation keeps totals meaningful, and one aggregate delivers the smallest useful weekly report.
  - From codex via codex-mcp-client, 2026-12-03T11:12:43.872Z, e_5631c823 v1
