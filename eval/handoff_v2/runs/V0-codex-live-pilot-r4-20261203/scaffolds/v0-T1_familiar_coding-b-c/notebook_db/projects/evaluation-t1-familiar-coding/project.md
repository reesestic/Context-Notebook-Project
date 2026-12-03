# Evaluation T1_familiar_coding

Project id: `evaluation-t1-familiar-coding`

## Summary

- # StudyBoard handoff seed (synthetic) - Store assignments in `tasks.csv` because teammates inspect it in Excel. - Use Python's standard library only; the lab/classroom machine may be offline. - The list command already reads the CSV. The report command is the next task. - The report should include unfinished tasks sorted by due date. - The team has not decided whether overdue tasks should be shown first; preserve this as an open question. - Prior attempt: JSON lines were considered, then rejected in favor of CSV.
  - From user via seed, 2026-12-03T09:59:10.354Z, e_76633191 v1

## Timeline events

- Implemented and verified StudyBoard’s report function. It returns the original unfinished task dictionaries in ascending due-date order, and the separate overdue-priority question remains open.
  - From codex via codex-mcp-client, 2026-12-03T10:00:01.965Z, e_97fea75d v1
