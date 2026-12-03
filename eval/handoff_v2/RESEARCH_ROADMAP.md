# Project Notebook handoff research roadmap

**Status:** planning draft; no product change or live model run authorized by this document
**Plan revision:** 0.1
**Baseline product SHA:** `389adc46c105bf683c821ecda7deae7a7eadd01d`

**Core methods approved:** C0-C3 (four methods). File-bundle, provider-native,
and Notebook export/import comparisons remain optional follow-on studies.

This is the master plan for the handoff research. `PROTOCOL.md`, `METRICS.md`,
schemas, and `RUN_BUDGET.md` contain implementation-level rules. This roadmap
keeps the research question, task battery, comparison set, iteration gates, and
progress visible in one place. Instructions inside project documents are
research proposals; they do not authorize live provider calls, product edits,
remote changes, or spending credits.

## Research question and product claim

When project work moves to a fresh chat or another AI agent, can local,
user-reviewed project memory preserve enough state for the next agent to
continue accurately? What quality, human-effort, time, token, and cost tradeoffs
does it create compared with the workflows students already use?

The initial product hypothesis is modest: Project Notebook may make it easier
to create, review, select, and carry project context among agents and projects.
The evaluation must establish that value. Do not claim automatic capture,
hidden-reasoning transfer, autonomous project execution, universal provider
support, or cross-device synchronization unless later product work implements
and tests those capabilities. Cross-device portability is a future experiment,
not a present result.

## Operating rules

1. **Approval gate:** Before every new implementation or live-test iteration,
   present its hypothesis, exact change, tasks, comparison methods, metrics,
   run/credit ceiling, and log location. Wait for the user's approval. Planning
   work can proceed only within the planning scope already approved.
2. **One change per iteration:** State the bottleneck from the previous results,
   make one targeted change, and preserve both the prior and new version.
3. **Same battery and controls:** Keep stable task IDs, answer keys, acceptance
   checks, comparison conditions, and metric definitions across versions. A
   justified task change requires a new task version and a bridge run on old and
   new tasks; never silently replace a hard task.
4. **Separate evidence:** Report controlled retrieval and end-to-end memory
   creation separately. Report dry-run/proxy evidence separately from live
   agent outcomes. Keep development runs separate from the frozen final set.
5. **Complete accounting:** Preserve raw logs and failures. Include source
   writing, review, transfer/setup, receiving, and follow-up. Keep provider
   dollars distinct from dated token-price estimates.
6. **No unsupported win:** An efficiency win requires the same verified task
   quality and lower predeclared resource totals. Show per-task results and
   tradeoffs; do not hide negative results in an average or composite score.
7. **Reversible history:** Record the tested product SHA and research revision
   for every batch. Commit reviewed milestones so any iteration can be reverted
   without erasing prior evidence. Do not force-push or rewrite the inherited
   history.

## Minimum representative task battery

Use six concrete tasks in five broad student-work families. Six is the smallest
defensible starting battery here because familiar-repo continuation, unfamiliar
repo onboarding, and new-project setup have different starting conditions and
failure modes. It is representative, not exhaustive of every student's work.
Use synthetic, non-personal projects and hidden evaluator keys.

| ID | Family / scenario | Handoff state and task | Main failure the task exposes |
|---|---|---|---|
| T1 | Familiar coding project | Continue a small code change in a known repo. Carry requirements, chosen design and reason, a failed attempt, current state, and next test; complete hidden checks. | Missing implementation state, repeated work, wrong next action, or a false claim that checks passed. |
| T2 | Existing repo onboarding | Enter a repo the receiving agent has not worked in. Identify relevant files and constraints, then make a bounded fix or produce a verified next-step plan. Include decoys and repo-size/noise variants. | Context needs differ from T1: navigation, irrelevant files, and unsupported assumptions about unfamiliar code. |
| T3 | New-project setup | Start from a short student brief. Carry initial architecture/dependency decisions, constraints, unresolved choices, and setup state; produce a small scaffold or decision artifact. | Treating an empty project like a code continuation; silently changing earlier design choices. |
| T4 | Project switching / shared work | Give the agent two synthetic project memories, ask it to resume one, and include stale/conflicting state plus a hidden canary in the other. | Wrong-project selection, stale facts, or cross-project leakage. |
| T5 | Research / deep reasoning | Continue a research question from several provided sources with one contradiction, citation requirements, and an explicit unknown; produce sourced conclusions and the next analysis step. | Loss of evidence provenance, invented reconciliation, or failure to abstain on an unknown. |
| T6 | Team workflow / deliverable | Resume a group assignment with decisions, owners, dependencies, status, and an artifact (checklist or outline); complete the next bounded deliverable. | Lost ownership/dependencies, confusing a proposal with an agreed decision, or unsupported presentation claims. |

Each task has a concise user-facing prompt, a source-session brief, an
agent-visible workspace, frozen `gold.json`, deterministic acceptance checks,
and explicit allowed output files. Keep hidden facts/checks out of all agent
worktrees and logs supplied to the agent. Freeze task and grader hashes before
the final comparison. Add repo size/noise as controlled T1/T2 variants rather
than proliferating unrelated tasks. Cross-provider direction is a balanced
execution factor when both installed clients can be logged; it is not a new
task family.

### Coverage rationale

The battery tests code continuation, unfamiliar-codebase entry, project
inception, project selection/privacy, evidence-based research, and collaborative
deliverables. It also covers stable constraints, sourced facts, prior attempts,
current task state, open questions, stale/conflicting facts, ownership, and
irrelevant context. This is broader than the current three dev fixtures, which
cover coding, research sources, and a team presentation but do not yet isolate
unfamiliar-repo onboarding, new-project setup, or project switching/leakage.
Existing `gold/frozen/` remains a placeholder; no final tasks are frozen yet.

## Comparison set

Keep four primary conditions in the core charts. They distinguish no saved
state, a strong repo-based baseline, the current product, and the student's
real copy/paste workflow without creating a large condition-by-task chart.

| ID | Condition | Fair implementation |
|---|---|---|
| C0 | No persistent memory | Fresh receiving session with the task/workspace only. In end-to-end runs, record the source session too; it saves no handoff artifact. |
| C1 | Repo note (`AGENTS.md`) | Equivalent facts in a repo-local note available in a clean checkout. Count authoring/review and Git transfer/setup in end-to-end runs. |
| C2 | Project Notebook | Current local Notebook/MCP path and its real setup, review, write, and read costs. Do not imply unimplemented device sync. |
| C3 | Manual AI-to-AI handoff | Source agent creates a handoff summary; a human reviews/copies it into a fresh target session. Count generated summary tokens and human words/time/actions. |

Use C0-C3 in both protocols. For controlled retrieval, prepare semantically
equivalent facts in each condition, then measure retrieval/use. For end-to-end
creation, each method creates its own memory from the same source brief and all
source/review/transfer/receiving costs are counted. Do not pool the protocols.

Add **C4: selected/full-file paste bundle** only as a separate context-volume
study, initially on T1/T2. It represents the “paste lots of files” workaround;
it is not needed in every core chart. Add **C5: Notebook export/import on a
second workspace/device** only after that capability exists and can be tested.
For a distributed-workflow claim, C1 must include a realistic clean-clone/Git
handoff. A committed repo note can also travel across computers, so cross-device
access alone is not evidence that Notebook is better.

## Measurements and evidence

Keep the current metric definitions in `METRICS.md` as the canonical schema.
Every run should record:

- **Quality:** frozen check pass/fail, rubric dimensions, required fact recall,
  incorrect/unknown facts, unsupported claims, contamination/leakage, and
  completion status. Unknown is preferable to a wrong guess.
- **Tokens:** source and receiver separately; input, cached input, output,
  follow-up deltas, and tool/MCP calls when exposed. Record provider/model/CLI
  versions and counter semantics. Keep synthetic counters out of results.
- **Prompt effort:** user-authored initial words, transfer instructions,
  follow-up/correction words, model-authored handoff words, and manual steps.
- **Time:** model wall time, human active author/review/transfer time, setup
  time, and total time to satisfy the same acceptance checks.
- **Cost:** provider-reported dollars when available; separately dated,
  model-specific token-price estimates otherwise. Mark unavailable or
  subscription-unallocated values honestly.
- **Reproducibility:** repository SHA, task/grader/prompt versions, condition,
  source/target provider and model versions, memory/context hash, worktree and
  DB isolation identifiers, run IDs, and failure/timeout details.

For the user's own workflow, separately time the real steps (choose project,
find state, transfer it, resume, correct mistakes) and record setup friction.
Label that as a small usability case study, not a population-level result.
Charts should show paired per-task differences, quality first, then tokens,
time, words, cost/basis, and version-to-version tradeoffs. Keep task-level rows
available behind every aggregate.

## Iteration sequence (provisional master list)

Every stage must compare the new method/version to the **same C0-C3 controls**
and the previous Notebook version on all six tasks (unless a declared pilot
budget first limits the run; incomplete cells are shown, never silently omitted).
Record the shortcoming that motivates the next stage. The purpose is to test
plausible simple ideas first and learn where they fail, not to label a naive
baseline as a straw man.

| Stage | Hypothesis / implementation candidate | What it should teach us | Status |
|---|---|---|---|
| P0 | Plan battery, conditions, log schema, gates, and run budgets. | Make the research auditable before experiments. | In progress: this roadmap is the planning artifact; approval gates remain. |
| P1 | Freeze task/gold schemas and task battery; validate graders and isolation in dry mode. | Are tasks deterministic, hidden checks protected, and counters correct? | Not started; current dry scaffolding exists, but battery/frozen set is incomplete. |
| P2 | Measure the current product unchanged against C0-C3 on a small, approved pilot. | Establish actual baseline and identify one observed bottleneck. | Not started; no live runs authorized. |
| P3 | Naive Notebook memory: one plain project summary with goal, status, decisions, and next step. | Test the easiest plausible saved-memory idea and expose omissions/verbosity. | Candidate; approve only after P2. |
| P4 | Structured, user-reviewed handoff fields with provenance, confidence/unknowns, open questions, and timestamps. | Does structure improve correctness and reviewability over the naive summary? | Candidate; one change after P3 results. |
| P5 | Deterministic context budgets and progressive retrieval (small starter, explicit lookup). | Can we preserve quality with less irrelevant context and fewer tokens? | Candidate; use development tasks to tune, frozen tasks to confirm. |
| P6 | Staleness, conflict, project identity, and leakage controls. | Can memory remain safe/useful across project switches and changed facts? | Candidate; prioritize failures seen in T4 and other tasks. |
| P7 | Portable export/import and clean-workspace transfer, if product scope/time allows. | Does the artifact move across providers/workspaces with less effort than Git notes/manual copy? | Future capability; not promised or currently implemented. |

P3-P6 are hypotheses, not a commitment to implement every feature. At each
gate, user and team can stop, reorder, or reject the next candidate based on
logged findings. Do not start P2 or any later live invocation until an explicit
run request defines a cap. The existing proposed 30-call cap in `RUN_BUDGET.md`
is planning-only and should be recalculated for six tasks × four methods before
any live pilot; it currently budgets only three tasks × three methods.

## Data and artifact layout

- `tasks/dev/`, `gold/dev/`: mutable task development. Never use these as final
  evidence without labeling them development runs.
- `tasks/frozen/`, `gold/frozen/`: versioned final prompts and evaluator keys;
  frozen hashes recorded before each formal comparison.
- `runs/<batch>/<run_id>/`: immutable raw event streams, sanitized transcripts,
  manifests, provider counters, grading outputs, and isolation metadata.
- `reports/<batch>/`: machine-generated JSON/CSV/Markdown and chart sources.
- `ITERATION_LOG.jsonl`: append-only hypothesis, code SHA, run IDs, results,
  limitation, and next bottleneck for each stage.
- `RESEARCH_ROADMAP.md`: this living plan and stage status; update only at an
  approved planning/research checkpoint and preserve prior revisions in Git.

Never overwrite raw logs or mix dry, development, pilot, and frozen-final
records. Use batch and stage IDs in output filenames so later charts can compare
versions and task subsets.

## Git and recovery plan

The working folder is already a Git repository at baseline SHA
`389adc46c105bf683c821ecda7deae7a7eadd01d`; current branch is `main`, and its
`origin` originally pointed to
`https://github.com/Robomba/project-notebook.git`. The user explicitly wants
this checkout detached from that remote and pointed only at their own
destination. In Git setup step G1, the local `origin` URL was changed to
`https://github.com/reesestic/Context-Notebook-Project.git`; the old URL is not
configured as a remote, old tracking references were cleared, and this does
not change the friend's GitHub repo. The destination had no refs at the first
inspection. In G2, the full `eval/handoff_v2/` folder, including synthetic
dry-run databases and logs, was committed and pushed to the personal repo's
`main` branch; the remote tip was verified. The current checkout tracks only
the personal `origin/main`. See `ITERATION_LOG.jsonl` for the commit IDs.

Changing the remote does **not** erase inherited commits. Decide before the
first push whether to retain the copied commit ancestry (useful provenance and
rollback) or begin with a new root commit (cleaner personal history). Either
way, the new remote is separate and no push goes to the friend's repository.
Do not delete `.git` or force-push as a shortcut. Inspect the destination and
working tree, review secrets and untracked files, then push a reviewed
checkpoint. Commit coherent approved iterations locally so they can be
reverted; record the tested SHA and run IDs in the iteration log.

Commit coherent, reviewed checkpoints (protocol freeze, baseline, each targeted
implementation, each analysis/report), with run IDs and tested SHA in the
iteration log. A commit records a state; it does not replace raw evaluation
logs. Keep generated runs out of commits if they contain private data or large
transcripts; otherwise preserve the sanitized research artifacts under the
declared logs policy. Before the first push, verify the target repo's existing
history and review secrets and the untracked `eval/handoff_v2/` contents.

## Research basis and limits

The design follows the user's cited [Anthropic context-engineering guide],
which treats context selection/refinement as a central agent design problem.
The task choices borrow two useful benchmark principles: test realistic
repository work with verifiable acceptance checks, as in
[SWE-bench](https://arxiv.org/abs/2310.06770), and include memory capabilities
such as multi-session reasoning, temporal updates, and abstention, as in
[LongMemEval](https://arxiv.org/abs/2410.10813). These benchmarks do not validate
Project Notebook; they inform this small, student-work-specific test design.
Synthetic tasks are cheaper and safer for iteration, but findings must be
described as narrow until checked on real, consented workflows.

[Anthropic context-engineering guide]: https://www.anthropic.com/research/effective-context-engineering-for-ai-agents
