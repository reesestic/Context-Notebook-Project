# Frozen task definitions

The v1 task battery is T1–T6. Hashes for task JSON, gold, prompts, workspaces and memory seeds are stored in [`TASK_FREEZE.json`](TASK_FREEZE.json). The task files and workspace fixtures are agent-visible; `gold/frozen/` is evaluator-only. The evaluation runner copies only each selected workspace and condition artifact into an isolated run folder.

Any change to a prompt, fixture, seed memory, task scope, or acceptance criterion requires a task-version bump, a new freeze record, preservation of old records, and bridge runs. Do not change a frozen task silently to improve results.
