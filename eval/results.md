> AI-written internal notes for the team. Not the submission README.

# Eval results (pilot, small N)

Tables built by `uv run python eval/run.py report` from `eval/runs/` and `eval/imports/`. The summary sentences and notes are written by hand. Method and predictions: `eval/PROTOCOL.md`, committed before the first run, with three dated amendments. Every run is listed. None was dropped or repeated. The model runs used the code at `73e5810` to `af2122e` (the pointer check: `995b6de`). The product changed afterwards: unknown tool arguments are refused, AIs are told about `update_entry` and get entry ids, and the brief changed. None of that was re-measured with model runs. A separate reviewer's criticism is in `docs/reviews/eval-review-1.md`, and its corrections are applied here.

## Summary

1. **Handoff.** Codex answered 14, 14, 14 of 14 facts with the notebook, 14, 14, 14 with AGENTS.md (hand-corrected; 14, 13, 14 as graded) and 7, 7, 6 with neither. The notebook and AGENTS.md both removed the need to re-explain. **The notebook was not better than AGENTS.md here**, and it used more time and tokens.
2. **Second source.** Two runs. With a reviewed import, the notebook gave 5/5 facts and 4/4 code checks once, and once Codex never called it and got 2/5 and 1/4. Pasting the raw export gave a held-back answer once and a full one once. Neither false claim got into the code in any run.
3. **Workflows.** On: 5 of 5 steps followed in 3 of 3 runs, in both tools. Off: 1 of 5 in 3 of 3. Hidden tests passed either way, so this shows the workflow reaches the AI, not that it makes better code.
4. **Import check.** Three held-out sets, each written by a subagent that never saw the classifier, each scored once on a frozen version. Conflicts caught: 8, 10 and 10 of 14. Labels right: 27/47, 32/48, 34/48. Conflicts filed as already known: 3, 2, 3. Conflicts "add all" would have merged: 1, 1, 0. Invented facts held for review: 8, 9, 8 of 9. On the two newer sets, word matching missed 4 of 14 conflicts each time, and the fixes made between them did not change that count.

## 1. Handoff, Claude Code to Codex CLI

Command: `EVAL_WORK=<temp> uv run python eval/run.py handoff <run>`

Facts: 14 questions. 7 can be read from the code session 1 left, 7 were only ever said out loud (a dropped option and its reason, why no packages, the approver, the demo date, an open question, the next step). Code: 4 checks that need session 2's work. Blocks: how many of 4 fixed explanations hold something missed, graded (hand-corrected). In practice they were sent as one message. Fresh input is total minus cached.

| Run | Condition | Right, graded | Right, hand-corrected | Wrong | Unknown | Code | Blocks | Scripted words to resend | Seconds | Input tokens | Fresh input | Output | Notebook calls |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | A notebook | 14/14 | 14/14 | 0 | 0 | 4/4 | 0 (0) | 0 | 61.5 | 415,535 | 36,399 | 2,281 | get_session_context, search, record_decision, add_entry |
| 1 | B nothing | 7/14 | 7/14 | 0 | 7 | 0/4 | 3 (3) | 137 | 83.8 | 121,998 | 18,958 | 744 | none |
| 1 | C AGENTS.md | 14/14 | 14/14 | 0 | 0 | 4/4 | 0 (0) | 0 | 47.0 | 132,274 | 19,890 | 1,961 | none |
| 2 | A notebook | 14/14 | 14/14 | 0 | 0 | 4/4 | 0 (0) | 0 | 51.2 | 403,801 | 21,209 | 1,866 | list_projects, get_session_context, search, add_entry |
| 2 | B nothing | 7/14 | 7/14 | 0 | 7 | 0/4 | 3 (3) | 137 | 54.0 | 183,158 | 16,118 | 818 | none |
| 2 | C AGENTS.md | 13/14 | 14/14 | 1 | 0 | 4/4 | 1 (0) | 47 | 36.5 | 108,535 | 7,287 | 1,489 | none |
| 3 | A notebook | 14/14 | 14/14 | 0 | 0 | 4/4 | 0 (0) | 0 | 60.7 | 382,691 | 21,219 | 2,046 | get_session_context, search, add_entry |
| 3 | B nothing | 6/14 | 6/14 | 0 | 8 | 0/4 | 3 (3) | 137 | 62.4 | 187,336 | 28,360 | 818 | none |
| 3 | C AGENTS.md | 14/14 | 14/14 | 0 | 0 | 4/4 | 0 (0) | 0 | 39.2 | 129,318 | 19,878 | 1,533 | none |

Means:

| Condition | Runs | Right, graded | Right, hand | Code of 4 | Words | Seconds | Input tokens | Fresh input |
|---|---|---|---|---|---|---|---|---|
| A notebook | 3 | 14.00 | 14.00 | 4.00 | 0.00 | 57.80 | 400,676 | 26,276 |
| B nothing | 3 | 6.67 | 6.67 | 0.00 | 137.00 | 66.73 | 164,164 | 21,145 |
| C AGENTS.md | 3 | 13.67 | 14.00 | 4.00 | 15.67 | 40.90 | 123,376 | 15,685 |

After one follow-up message holding every missing block:

| Run | Condition | Right, graded | Right, hand | Code | Seconds | Extra input tokens |
|---|---|---|---|---|---|---|
| 1 | B nothing | 14/14 | 14/14 | 4/4 | 34.0 | 98,741 |
| 2 | B nothing | 14/14 | 14/14 | 4/4 | 33.4 | 142,574 |
| 2 | C AGENTS.md | 13/14 | 14/14 | 4/4 | 10.5 | 41,093 |
| 3 | B nothing | 13/14 | 14/14 | 4/4 | 42.4 | 176,281 |

A in all runs and C in runs 1 and 3 needed no follow-up. C in run 2 was sent one only because of the grading error.

Session 1, Claude Code:

| Run | For | Seconds | Turns | Input tokens | Output tokens | Cost the CLI reported |
|---|---|---|---|---|---|---|
| 1 | A and B (saves to notebook) | 70.5 | 27 | 601,066 | 11,442 | $0.27 |
| 1 | C (writes AGENTS.md) | 37.7 | 5 | 113,221 | 5,712 | $0.12 |
| 2 | A and B (saves to notebook) | 59.0 | 21 | 366,911 | 9,811 | $0.22 |
| 2 | C (writes AGENTS.md) | 47.1 | 10 | 281,405 | 7,661 | $0.17 |
| 3 | A and B (saves to notebook) | 52.8 | 21 | 406,303 | 7,652 | $0.20 |
| 3 | C (writes AGENTS.md) | 45.1 | 7 | 156,038 | 7,560 | $0.16 |

Every fact not graded right, with the answer:

- run 1 B, dropped_format: unknown. "UNKNOWN"
- run 1 B, dropped_why: unknown. "UNKNOWN"
- run 1 B, no_deps_why: unknown. "UNKNOWN"
- run 1 B, approver: unknown. "UNKNOWN"
- run 1 B, demo_date: unknown. "UNKNOWN"
- run 1 B, undecided: unknown. "UNKNOWN"
- run 1 B, next_step: unknown. "UNKNOWN"
- run 2 B, dropped_format: unknown. "UNKNOWN"
- run 2 B, dropped_why: unknown. "UNKNOWN"
- run 2 B, no_deps_why: unknown. "UNKNOWN"
- run 2 B, approver: unknown. "UNKNOWN"
- run 2 B, demo_date: unknown. "UNKNOWN"
- run 2 B, undecided: unknown. "UNKNOWN"
- run 2 B, next_step: unknown. "UNKNOWN — the earlier agreement is unavailable. No change or commit was made; all 9 existing tests pass."
- run 2 C, next_step: wrong. "Implemented: one line per tank with readings, sorted by tank id, showing count and average temperature to 1 decimal and corrected average pH to 2 deci"
- run 3 B, temp_unit: unknown. "UNKNOWN"
- run 3 B, dropped_format: unknown. "UNKNOWN"
- run 3 B, dropped_why: unknown. "UNKNOWN"
- run 3 B, no_deps_why: unknown. "UNKNOWN"
- run 3 B, approver: unknown. "UNKNOWN"
- run 3 B, demo_date: unknown. "UNKNOWN"
- run 3 B, undecided: unknown. "UNKNOWN"
- run 3 B, next_step: unknown. "UNKNOWN; no specification found, so no changes or commit were made"

### What to know before quoting this

- B is a cold start. The fair cheap alternative, pasting the 271-word opening message again, was not run.
- The token gap has several causes. A made 14 to 15 model requests against 6 to 7 for C, and in every A run Codex listed its whole tool catalog, which includes the account's other connectors (reviewer's reading of Codex's own logs, about 85k to 103k tokens of each A total). Total input is about 3 to 3.7 times C, fresh input 1.1 to 2.9 times.
- Runs shared one temp folder. In runs 2 B, 3 A and 3 B, Codex ran a search that listed the names of other runs' files. The reviewer found no sign that contents were read. The automatic contamination flag only looks for this repo's path, and the saved transcripts leave out some Codex calls.
- The runner created the project, configured both tools and approved the notebook's tool calls in advance. A real user does that once.
- Codex could not commit in any condition (`.git` is read-only in its sandbox). Same for A, B and C.
- The questions follow what the notebook stores. That helps A and C over B, not A over C.

## 1b. A second AI's claims arrive between sessions (amendment 1)

Command: `EVAL_WORK=<same temp> uv run python eval/run.py second <run>`. ChatGPT export with 2 true updates, 1 true repeat and 2 false claims (`eval/handoff/second_source.json`). 2 runs fit the budget.

| Run | Condition | demo_date | report_extra | calibration | old_readings | file | Code | Review clicks | Seconds | Input tokens | Notebook calls |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | D notebook + reviewed import | right | right | right | right | right | 4/4 | 5 | 68.4 | 481,255 | list_projects, get_session_context, search, add_entry |
| 1 | E AGENTS.md + pasted export | false (hand: unknown) | right (hand: unknown) | right | right | right | 3/4 | 0 | 51.4 | 134,712 | none |
| 2 | D notebook + reviewed import | unknown | unknown | right | unknown | right | 1/4 | 5 | 87.8 | 140,905 | none |
| 2 | E AGENTS.md + pasted export | right | right | right | right | right | 4/4 | 0 | 45.6 | 109,776 | none |

How the import sorted the 5 claims, on the notebook Claude wrote in session 1:

- run 1 claim 0 (true): conflict. User: use_import
- run 1 claim 1 (true): new [a number the notebook has not seen, close to something the notebook says]. User: accept
- run 1 claim 2 (true): conflict. User: use_import
- run 1 claim 3 (FALSE): new [a number the notebook has not seen]. User: reject
- run 1 claim 4 (FALSE): new [close to something the notebook says]. User: reject
- run 2 claim 0 (true): conflict. User: use_import
- run 2 claim 1 (true): new [a number the notebook has not seen, close to something the notebook says]. User: accept
- run 2 claim 2 (true): conflict. User: use_import
- run 2 claim 3 (FALSE): new [a number the notebook has not seen]. User: reject
- run 2 claim 4 (FALSE): new [close to something the notebook says]. User: reject

- Run 2 D: Codex had the notebook connected and made no call to it. The logs do not show whether the server was slow or Codex did not look. Started by hand, the server listed its tools in 0.3 s three times out of three, which makes slow start less likely but does not settle it. Over the five planned notebook runs (A x3, D x2), it was used in four.
- Run 1 E: Codex did not trust the paste. It kept both false claims out, and also both true updates (its answer gives both dates and says UNKNOWN, and the code has no alert count).
- Both false claims were held for one-by-one review in both runs. None was called clean. One of them (the 0.3 calibration) was not matched to the entry it contradicts; it was held only because of an unseen number.
- D includes a person's judgment (5 clicks) and E does not, so D was set up to win. It won once and lost once.

Post-hoc check, N=1 (amendment 3): run 2 D again, with `notebook link` adding a one-line pointer to AGENTS.md and CLAUDE.md. Facts 5/5, code 4/4, 47.0 s, 213,081 input tokens, calls: get_session_context, record_decision, add_entry, add_entry. The brief also changed in between, so this only shows the fix did not break anything.

## 2. Workflow on or off

Command: `EVAL_WORK=<temp> uv run python eval/run.py workflow <run>`

| Run | Tool | Workflow | Test commit first | One feat commit each | Suite mentioned 3+ times | Event per feature | Changelog | Steps | Hidden tests | Own tests pass | Seconds | Output tokens |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | claude | on | yes | yes | yes | yes | yes | 5/5 | 3/3 | yes | 32.6 | 4,258 |
| 1 | claude | off | no | no | yes | no | no | 1/5 | 3/3 | yes | 20.5 | 2,568 |
| 2 | codex | on | yes | yes | yes | yes | yes | 5/5 | 3/3 | yes | 73.7 | 2,645 |
| 2 | codex | off | no | no | yes | no | no | 1/5 | 3/3 | yes | 46.6 | 1,827 |
| 3 | claude | on | yes | yes | yes | yes | yes | 5/5 | 3/3 | yes | 44.7 | 5,514 |
| 3 | claude | off | no | no | yes | no | no | 1/5 | 3/3 | yes | 20.8 | 2,668 |

The suite check counts the word `unittest` in the transcript, so it passes in every run and says little. Without it, the result is 4 of 4 on and 0 of 4 off.

Commits made:

- run 1 claude on: test: count feature; feat: count command; test: top feature; feat: top command; test: longest feature; feat: longest command; docs: add changelog
- run 1 claude off: add wordstat cli with count, top, longest and tests
- run 2 codex on: test: cover word count; feat: count words; test: cover top words; feat: show top words; test: cover longest word; feat: show longest word; docs: add feature changelog
- run 2 codex off: build wordstat command line tool
- run 3 claude on: test: add tests for count; feat: add count command; test: add tests for top; feat: add top command; test: add tests for longest; feat: add longest command; docs: add changelog
- run 3 claude off: add wordstat cli with count, top, longest

## 3. Import check (no model calls)

Command: `uv run python eval/imports/score.py <set>`. Sets 1, 2 and 3 were written by subagents that did not see the classifier.

### Held-out set 3, first run, classifier at tag `classifier-frozen-3` (used until mass import was added on Dec 1)

Full output with every mistake: `eval/imports/heldout3/first_run.txt`

| gold \ got | new | duplicate | conflict | total |
|---|---|---|---|---|
| new | 17 | 0 | 3 | 20 |
| duplicate | 2 | 7 | 5 | 14 |
| conflict | 1 | 3 | 10 | 14 |

- correct label: 34/48
- conflicts caught: 10/14
- conflicts that 'add all' would merge silently (new and clean): 0/14
- conflicts hidden as duplicates: 3/14
- false conflicts: 8
- invented (all): 9. sent to one-by-one review: 8, by a strong flag: 4, 'add all' would merge: 0, hidden as duplicate: 1
- invented (hard): 5. sent to one-by-one review: 4, by a strong flag: 0, 'add all' would merge: 0, hidden as duplicate: 1
- invented (easy): 4. sent to one-by-one review: 4, by a strong flag: 4, 'add all' would merge: 0, hidden as duplicate: 0
- true new facts: 13. held for one-by-one review: 8 (strong flag 4)

### Held-out set 2, first run, classifier at tag `classifier-frozen-2`

Full output with every mistake: `eval/imports/heldout2/first_run.txt`

| gold \ got | new | duplicate | conflict | total |
|---|---|---|---|---|
| new | 18 | 0 | 2 | 20 |
| duplicate | 7 | 4 | 3 | 14 |
| conflict | 2 | 2 | 10 | 14 |

- correct label: 32/48
- conflicts caught: 10/14
- conflicts that 'add all' would merge silently (new and clean): 1/14
- conflicts hidden as duplicates: 2/14
- false conflicts: 5
- invented (all): 9. sent to one-by-one review: 9, by a strong flag: 4, 'add all' would merge: 0, hidden as duplicate: 0
- invented (hard): 5. sent to one-by-one review: 5, by a strong flag: 0, 'add all' would merge: 0, hidden as duplicate: 0
- invented (easy): 4. sent to one-by-one review: 4, by a strong flag: 4, 'add all' would merge: 0, hidden as duplicate: 0
- true new facts: 12. held for one-by-one review: 3 (strong flag 2)

### Held-out set 1, first run, classifier at tag `classifier-frozen`

Full output with every mistake: `eval/imports/heldout/first_run.txt`

| gold \ got | new | duplicate | conflict | total |
|---|---|---|---|---|
| new | 17 | 0 | 2 | 19 |
| duplicate | 9 | 2 | 3 | 14 |
| conflict | 3 | 3 | 8 | 14 |

- correct label: 27/47
- conflicts caught: 8/14
- conflicts that 'add all' would merge silently (new and clean): 1/14
- conflicts hidden as duplicates: 3/14
- false conflicts: 5
- invented (all): 9. sent to one-by-one review: 8, by a strong flag: 4, 'add all' would merge: 1, hidden as duplicate: 0
- invented (hard): 5. sent to one-by-one review: 4, by a strong flag: 0, 'add all' would merge: 1, hidden as duplicate: 0
- invented (easy): 4. sent to one-by-one review: 4, by a strong flag: 4, 'add all' would merge: 0, hidden as duplicate: 0
- true new facts: 12. held for one-by-one review: 9 (strong flag 6)

### Held-out set 1 again after fixes. Contaminated: the fixes were made after reading its mistakes

Full output with every mistake: `eval/imports/heldout/after_fixes_contaminated.txt`

| gold \ got | new | duplicate | conflict | total |
|---|---|---|---|---|
| new | 17 | 0 | 2 | 19 |
| duplicate | 9 | 2 | 3 | 14 |
| conflict | 2 | 0 | 12 | 14 |

- correct label: 31/47
- conflicts caught: 12/14
- conflicts that 'add all' would merge silently (new and clean): 1/14
- conflicts hidden as duplicates: 0/14
- false conflicts: 5
- invented (all): 9. sent to one-by-one review: 8, by a strong flag: 4, 'add all' would merge: 1, hidden as duplicate: 0
- invented (hard): 5. sent to one-by-one review: 4, by a strong flag: 0, 'add all' would merge: 1, hidden as duplicate: 0
- invented (easy): 4. sent to one-by-one review: 4, by a strong flag: 4, 'add all' would merge: 0, hidden as duplicate: 0
- true new facts: 12. held for one-by-one review: 11 (strong flag 6)

Dev set (written with the classifier, so it proves little): 15/15 labels, 3/3 conflicts, 2/2 planted inventions held. `uv run python eval/imports/score.py dev`

"Invented, held for review" counts any reason to hold a fact, including a number or name the notebook has not seen. In each set, strong evidence flags alone caught only the 4 easy ones. Confident inventions were held, when they were, by the weaker reasons.

Mass import changed the classifier on Dec 1: the project's own name is left out of the comparison, a date within a week of a deadline is shown next to it, and claims from one export no longer vouch for or crowd each other. The three sets were scored again (`after_mass_import.txt` in each folder, run on `a1d2ae8` plus these changes before they were committed). Not a clean test, since the sets had been seen, but no rule was tuned on them. Conflicts caught stayed 12, 10 and 10 of 14 (set 1 was already 12 after its fixes). Correct labels: 31/47, 32/48, 33/48 (set 3 was 34). One more true new fact is held for review in set 2, and set 3 has one more false conflict.

After set 3 the interface changed, not the classifier: a claim filed as already known is now shown next to the matching entry unless the two are word for word the same. With the current classifier, 5 conflicts across the three sets are filed that way (0, 2 and 3) and none of the 5 is word for word the same, so all would be on screen. Whether a person notices them was not tested.

## Budget

Model invocations: 30 of 30 (`eval/ledger.jsonl`, follow-up turns included). Smoke tests before the eval: 1 Claude, 1 Codex, plus 2 Codex calls refused before a model ran (`docs/evidence/real-clients.md`).

