> AI-written internal notes for the team. Not the submission README.

# Eval protocol (committed before any eval run; check `git log eval/PROTOCOL.md`)

A pilot. Small N. It can show that something works or does not. It cannot show a general effect size.
The same people built the tool, the tasks and the graders. That is a bias, so graders are fixed code, all runs are reported, and a separate reviewer reads the method.

## Setup

- Session 1: Claude Code 2.1.323, `claude-sonnet-5-5`, headless. Session 2: Codex CLI 0.155.1, `gpt-6-sol`, effort low, headless.
- Work folders are in a temp folder outside this repo. Gold facts and hidden tests never enter them. Each transcript is searched for this repo's path; a hit in a model-run command marks the run contaminated.
- Claude: `--strict-mcp-config --setting-sources project --no-session-persistence`, explicit allowed tools. Codex: `--ignore-user-config`.
- Cap: 30 model invocations in total, follow-up turns included. `eval/ledger.jsonl` records each one and the runner refuses number 31.
- Nothing is rerun because the result is bad. A run is repeated only if the CLI failed before the model answered, and the failure stays in the ledger.

## 1. Handoff

A user explains a small project to Claude once (`eval/handoff/opening.txt`). Claude builds the first part. Then the user moves to Codex with one short message (`eval/handoff/cold.txt`), the same text in every condition.

| Condition | Session 1 ends with | Session 2 has |
|---|---|---|
| A notebook | "save what the next AI needs to the project notebook" | code + notebook MCP |
| B no notebook | same session 1 as A | code only |
| C AGENTS.md | "write AGENTS.md with what the next AI needs" | code + AGENTS.md, which Codex reads by itself |

C is the baseline that matters: one prompt to a general agent, with the file format Codex already supports. A and B share one session 1 per run. C has its own, with the same opening text. 3 runs each.

Measures, all computed by `eval/handoff/grade.py`:
- 14 facts asked in a fixed form, answer UNKNOWN allowed. Each is right, wrong or unknown. Regex graded.
- 6 checks on the code session 2 wrote, run by the grader.
- Re-explanation turns needed: how many of 4 fixed follow-up blocks (`eval/handoff/followups.json`) hold at least one fact that was wrong or unknown. Words the user would retype: the length of those blocks.
- If any block is needed, they are sent once, together, as a real follow-up turn, and everything is graded again.
- Tokens and wall time as reported by the CLIs.

Prediction written before running: A and C both beat B by a lot on facts. A and C may be close on facts, since one tidy session is the best case for AGENTS.md. If they tie, the report says so.

## 2. Workflow on or off

Same small build (`eval/workflow/task.txt`), notebook connected in both. On: a user-written workflow with 5 checkable steps is active. Off: not active. 3 pairs: Claude, Codex, Claude. Measures: which of 5 steps were followed (git log, files, notebook timeline, transcript), and hidden tests passed.
This checks that an active workflow reaches the AI and is followed in both tools. It does not show that the workflow is a good one.

## 3. Import check

No model calls. `eval/imports/score.py` on a dev set written with the classifier, and on held-out sets written by subagents that did not see the classifier. First run on a frozen tag is the headline number.

## Amendment 1 (written after handoff run 1, before any scenario 1b run)

Why: run 1 showed A and C both at 14/14. Scenario 1 is the case AGENTS.md is best at: one tidy session, one source. It does not test what the notebook adds, which is taking in claims from another AI. So scenario 1b starts from the same session 1 folders and adds one thing: ChatGPT's export about the project (`eval/handoff/second_source.json`, synthetic), with 2 true updates, 1 true repeat and 2 false claims, all marked high confidence.

- D notebook: the notebook from session 1, the export imported, then reviewed by a scripted user. The script first clicks "add all clean" without reading, then decides the rest correctly. So a false claim the classifier calls clean gets in. Codex has code + notebook.
- E paste: the AGENTS.md folder from session 1, and the raw export pasted into the same cold message. Codex has code + AGENTS.md + the paste.

Measures: 5 facts (right, mixed, false, wrong, unknown) and 4 code checks. No follow-up turns. Review clicks are counted, because D costs the user effort that E does not: D is expected to be better partly because a person did work.
3 runs if the budget of 30 allows, otherwise as many as fit.
This scenario was designed by us after seeing a tie, to show a strength. Read it that way.

Code changed while runs were going: web templates, CSS, `web/app.py`, `demo.py`, and phase matching in `propose.py`. None of it is used by the eval sessions. `context.py`, `store.py`, `workflows.py`, `imports.py` and `mcp_server.py` stayed the same from the first run to the last.

## Amendment 2 (written while workflow run 1, the Claude pair, was going, before any Codex workflow run)

Reading the handoff transcripts showed that Codex's `workspace-write` sandbox blocks writes to `.git`, so Codex could not commit in any handoff condition. Handoff grading does not look at commits, and A, B and C had the same limit, so those runs stand. The workflow check does read the git log, so its Codex pair gets one extra writable folder: the `.git` of that run's own throwaway repo. Checked without a model: `codex sandbox ... -- touch .git/probe` is refused by default and works with the setting. On and off get the same setting.

## Amendment 3 (written after all planned runs, before the last invocation)

Correction: amendment 1 says it was written after handoff run 1. Its commit (22:17:34) is after run 2 had finished (22:17:09). Only run 1's scores had been read, but the commit order is what can be checked, so read it as "after run 2".

In scenario 1b run 2, Codex had the notebook connected and never called it. The logs do not show whether the server was slow to start or Codex did not look. A fix was built after seeing this: `notebook link` writes a one-line pointer into AGENTS.md and CLAUDE.md. Invocation 30 repeats condition D of run 2 once with that pointer. This is a post-hoc check with N=1, and the brief also changed in between (long entries are no longer cut when there is room). It can show the fix does not break anything. It cannot show that it works in general.
