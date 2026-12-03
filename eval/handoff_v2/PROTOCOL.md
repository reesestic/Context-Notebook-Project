# Handoff v2 protocol

Status: protocol draft v0.1. Baseline code SHA: `389adc46c105bf683c821ecda7deae7a7eadd01d`.

## Question

When project work moves to a fresh chat or another AI agent, can a local, user-reviewed project memory preserve enough state to continue the task—and how do its task-quality, time, user-effort, token, and cost trade-offs compare with no persistent memory and repo-local notes?

The broader product hypothesis is that a maintained, portable memory can reduce the work of carrying project state across agents and projects. Cross-device transfer is a future capability to test after a portable export/import path exists; the current application is local and must not be described as live multi-device sync.

Secondary optimization question: across task types and repository sizes, which memory/context policy preserves verified task quality with the fewest relevant tokens and the least user effort?

## What is being compared

Four primary conditions (approved for the current study):

1. **No persistent memory:** the receiving agent gets the task prompt and project workspace, with no saved handoff state.
2. **Repo-local note:** a task note in `AGENTS.md` or an equivalent repository file, available through the normal repo workflow.
3. **Project Notebook:** the receiving agent gets access to the project memory through the current application/MCP tools.
4. **Manual AI-to-AI handoff:** the source agent writes a handoff summary; a person reviews and copies it into a fresh target session. Count summary creation, review, copying, and any follow-up clarification.

Keep a manually pasted file bundle representing the “send the agent lots of files” workflow as a separate context-volume condition for a later study. It is not part of the four-method core comparison.

The repo note is the primary strong baseline for a same-repository coding handoff. A later distributed-workflow comparison must also use a realistic repo-note baseline, such as committed notes available through Git on a clean machine. “No memory” alone is not a sufficient baseline for a portability claim.

## Staged context-selection study

Do not run a full factorial sweep in the first pilot. After the handoff baseline is stable, use development tasks to compare:

- **Context policies:** current fixed brief; smaller fixed budgets (candidate 300 and 700 tokens); a larger budget; progressive retrieval (small starter context plus tool-based lookup); and a pasted-file bundle.
- **Task types:** coding, research/source analysis, and team presentation.
- **Repository scale:** small, medium, and large synthetic workspaces defined by both file count and total text tokens. Store the exact manifest and tokenizer in each task record; file count alone is not a size measure.

For one convenient scale label, use **small** when both counts are at most 10 text files and 10,000 estimated text tokens; **medium** when both are at most 100 files and 100,000 estimated tokens; otherwise **large**. Always report the raw file and token counts because one dimension may be large while the other is small. The initial dry fixture manifest uses Project Notebook's deterministic token estimator; provider-token use is measured separately from client usage reports.

The goal is a quality/resource frontier, not a single universal “optimal” budget. Tune policies on development tasks; evaluate chosen policies on a separate frozen set. Include irrelevant/decoy files so the test measures selection. The current Notebook does not ingest or summarize arbitrary repository files, so any file-bundle comparison must identify exactly what text was supplied to each condition.

The initial zero-call `context_sweep.py` is a development screen: it compares the existing deterministic Notebook builder at 50/100/300/700/1,400 estimated-token budgets against a full `AGENTS.md`-style note, no persistent context, and every UTF-8 workspace file. Its answer-key pattern coverage measures which facts are visible in text, not whether an agent can use them. It must not be presented as task-quality evidence or used to select a final budget without live receiving-task results.

## Two protocols; report them separately

### A. Controlled retrieval

Use a frozen, semantically equivalent set of memory facts for each condition. The evaluator prepares the notebook and repo-note representations from the same source material. The receiving agent starts in a fresh workspace and performs the same task. This estimates retrieval/use overhead and outcome without charging one condition for better memory writing.

### B. End-to-end memory creation

Start each condition from the same source-session brief. The source session writes a repo note, writes to Project Notebook, or saves nothing, according to condition. A fresh receiving session then gets the same continuation prompt. Count source creation, review, setup, and receiving work. No-memory still gets its own source session; it must not share a source run that created notebook memory.

Do not combine A and B into one result. Label any later snapshot-reuse experiment separately and count the memory creation cost once, followed by every reuse.

## Initial college-work task domains

Use synthetic, non-personal scenarios with frozen facts and task checks:

- **Coding project:** requirements, a design decision and reason, a failed attempt, current implementation state, an open question, and a next coding/test task.
- **Research/source analysis:** research question, supplied sources, supported claims, a rejected or conflicting claim, unresolved question, and a next analysis step. Grade citation/source support deterministically where possible.
- **Team presentation:** audience, time limit, slide decisions and reasons, demo state, unresolved team choice, and next preparation step. Grade required content and prohibited unsupported claims with a deterministic checklist.

Tasks should distinguish information types the course emphasizes: stable constraints, sourced facts, previous attempts/outcomes, current task state, and unresolved questions. Include at least one irrelevant or stale memory item so the test measures selection, not just recall.

Every task has an agent-visible `task.json` and a separate evaluator-only `gold.json`. Never copy the gold file or hidden checks into a model worktree, prompt, memory, or raw transcript.

## Execution and isolation

- Record the code SHA, task ID, condition, pair ID, model/provider/version, CLI version, prompt version, and memory snapshot hash.
- Each run gets a clean worktree, notebook database, repo-note file, and client session. No run may inspect another run's paths or artifacts.
- Balance provider direction across the task set where both clients are available. Start with the installed Claude Code/Codex CLIs; do not generalize to untested providers.
- Keep source, receiving, follow-up, human review, and setup phases distinct.
- Retain sanitized raw streams and runner events under `runs/<batch>/<run_id>/`. Remove credentials and personal paths before saving logs.
- The initial local dry runner creates isolated fixture workspaces, per-run Notebook databases, manifests, and artificial usage-counter fixtures only. It does not launch Claude Code, Codex, or any model. Dry scaffolds are not execution sessions and their synthetic counters are excluded from empirical reports.
- Use deterministic graders for fixed facts and task checks. Human review may be recorded as a separate annotation, never silently substituted for the deterministic score.
- Scan forbidden claims and cross-project canaries only in declared output files, not in the input workspace; this prevents an unrelated-project decoy in the test fixture from being counted as agent leakage by itself.
- Preserve all failures, timeouts, skipped memory calls, and incomplete runs. Do not rerun a poor result; retry only a documented infrastructure failure, retaining both records.

## Outcomes

Primary outcome: **verified task completion**—the receiving agent meets the frozen fact rubric and task acceptance checks. `UNKNOWN` is valid when the memory does not contain an answer; unsupported guesses count as wrong.

Secondary outcomes:

- source and receiving input tokens, cached input tokens, output tokens, and follow-up token deltas;
- source, receiving, follow-up, setup, and human active time;
- initial user prompt words, memory-creation instruction words, follow-up/correction words, and manual transfer steps;
- provider-reported dollars and token-price estimates, stored separately with their basis;
- required-memory recall, irrelevant-context volume, cross-project leakage, memory-call success, and review effort.

For context studies, also record workspace file count, total text bytes, tokenized available text, supplied context tokens, retrieved file/item IDs, and fraction of supplied context judged relevant by the frozen task key.

Report raw per-run values and paired task differences. Show mean and median; use task-level bootstrap intervals only when the number of independent tasks supports them. With the initial small pilot, call results descriptive and do not claim statistical generality.

An efficiency win requires maintained task quality and a lower measured resource total under a predeclared comparison. A reduction in user words does not imply fewer model tokens or lower cost. If measures disagree, report the trade-off rather than a composite score.

## Iteration policy

1. Validate schemas, graders, aggregation, and charts with deterministic dry fixtures.
2. Run the frozen baseline on the current code before changing product behavior.
3. Inspect raw logs to identify one bottleneck (for example, missing state, excess context, tool-call overhead, or setup/selection friction).
4. Make one targeted product change and record its hypothesis in `ITERATION_LOG.jsonl` before running it.
5. Re-run development tasks, then compare the unchanged frozen set against the baseline. Preserve both versions and all raw runs.
6. Generate presentation-ready charts from machine-readable run records; never hand-enter a result into a chart.

## Current limitations

The existing pilot is a single synthetic Claude-to-Codex task. It is historical evidence, not the v2 baseline. It does not establish cross-device sync, broad provider compatibility, or a universal optimal context size. No live provider runs are authorized by this protocol draft.
