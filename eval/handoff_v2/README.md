# Handoff v2 evaluation

This folder contains a new, isolated evaluation of Project Notebook for college-work handoffs. It does not replace or rewrite `eval/PROTOCOL.md`, `eval/results.md`, or `eval/runs/`.

## Research question

When project work moves to a fresh chat or another AI agent, can a local, user-reviewed project memory preserve enough state to continue the task—and how do its task-quality, time, user-effort, token, and cost trade-offs compare with no persistent memory and repo-local notes?

## Files

- `RESEARCH_ROADMAP.md`: living plan for research question, representative task battery, comparison conditions, iteration gates, and Git recovery.
- `PROTOCOL.md`: comparison design, task domains, grading, context-selection factors, and analysis rules.
- `RUN_BUDGET.md`: dry-run policy and proposed live-pilot ceiling. The ceiling is not authorization.
- `METRICS.md`: field meanings, counting rules, missing-data treatment, and efficiency decision rule.
- `schemas/task.schema.json`: agent-visible task definition.
- `schemas/gold.schema.json`: evaluator-only answer key, hidden checks, and output allowlist.
- `schemas/run.schema.json`: one append-only record per run, including phase usage and isolation metadata.
- `metrics.py` and `grade.py`: token/cost accounting and safe deterministic grading helpers.
- `run.py`: isolated fixture scaffolding and dry accounting validation only; it never starts a model client.
- `context_sweep.py`: compares deterministic Notebook context budgets with a full repo note and pasted-all-files proxy; measures fact visibility only.
- `report.py`: CSV/JSON/Markdown aggregation and presentation-ready SVG charts. Dry data is excluded from empirical summaries.
- `tests/`: standard-library tests for metrics, grading, report exclusions, schemas, charts, and isolation.
- `tasks/dev/` and `gold/dev/`: three synthetic college-work scenarios. Frozen final tasks remain separate.
- `fixtures/`: synthetic workspaces and handoff seeds. Each workspace includes an unrelated project decoy; hidden canaries are checked only in declared agent deliverables.
- `runs/`: dry manifests, raw fixture events, reports, and later empirical records grouped by batch.
- `ITERATION_LOG.jsonl`: hypotheses, code changes, run IDs, results, and decisions.

## Local validation

Run from the repository root:

```powershell
python -m unittest discover -s eval/handoff_v2/tests -p "test_*.py"
python eval/handoff_v2/run.py --dry-run
python eval/handoff_v2/context_sweep.py
```

Dry validation creates separate source and receiving workspaces plus an isolated Notebook database for every Notebook condition. It writes synthetic cumulative counters to check source + target + resumed-session accounting, but those fixture values are never performance results. It does not contact Claude Code, Codex, or any model provider.

Do not place gold files, hidden checks, credentials, or provider secrets in agent-visible task files or worktrees. Live provider calls are not part of dry validation.
