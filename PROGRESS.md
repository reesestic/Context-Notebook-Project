> AI-written internal notes for the team. Not the submission README.

# PROGRESS

## Mon Nov 30, 9:40 PM ET
- Plan approved. Repo initialized. Dependencies locked (`uv.lock`).
- Next: A1, A2 (storage).

## 9:55 PM ET
- Passing: A1 to A6, M1, M3, M4, F1, F5, F6. Evidence in `docs/evidence/real-clients.md`.
- Model sessions used so far on smoke tests: Claude 1, Codex 1 (plus 2 Codex calls rejected before any model ran).
- Next: imports (I1 to I3), URL import, propose, then web UI over all of it.

## 10:05 PM ET
- Rule broken once: commit `Classifier: partial overlap...` went in (and was pushed) with 1 failing test, because I chained commands with `;`. Fixed in the next commit. `.git/hooks/pre-commit` now runs pytest and blocks the commit (local hook, not in the clone).
- Passing: A1 to A6, M1 to M4, W1 to W3, I1 to I4, F1 to F6.
- Held-out import set 1, first run on frozen classifier (tag `classifier-frozen`): 27/47 labels, 8/14 conflicts, 3 conflicts hidden as duplicates. See `eval/imports/heldout/first_run.txt`. Set 1 is now contaminated. Set 2 is being written by a separate subagent and will be run once on the next frozen tag.

## 10:22 PM ET
- Handoff eval done: 3 runs x A, B, C. Raw in `eval/runs/`. Facts right of 14: A 14 14 14, B 7 7 6, C 14 13 14. A used about 3x the input tokens of C (382k to 416k against 109k to 132k, cached tokens included).
- Workflow pairs and second-source runs are running. Cap: 19 of 30 used before them.
- Held-out import set 2 (headline): 32/48 labels, 10/14 conflicts, 9/9 invented facts held for review.
- UI review by a subagent is in `docs/reviews/ui-review-1.md`. Most findings are fixed in `b83ea67`; not counted one by one.
- Frozen until the eval is done: `context.py`, `store.py`, `workflows.py`, `imports.py`, `mcp_server.py`.

## 10:35 PM ET
- Eval finished, 30 of 30 invocations. `eval/results.md`. Short version: the notebook ties AGENTS.md on one tidy handoff and costs more; workflows load in both tools (5/5 against 1/5); Codex ignored a connected notebook once in five planned runs, so `notebook link` was added.
- Demo rehearsed for real: browser half with `scripts/rehearse.py`, CLI half with `claude -p` (10 s) and `codex exec` (11 s) from an empty folder.
- Extra model sessions outside the eval: 2 smoke tests, 4 for demo rehearsal.
- Next: fresh-clone check, polish, robustness, morning report.

## 12:15 AM ET, Dec 1
- Three code reviews (41 numbered findings) and two UI reviews by subagents that did not write the code. All code findings fixed with tests; UI findings fixed except: no jump to a date on a long timeline, no one-click undo after a review choice, and dark mode is not recommended on a projector (`docs/reviews/ui-review-2.md`). Notes in `docs/reviews/`.
- 346 tests. All 14 tools called live: `docs/evidence/all-tools.md`.
- Final CLI rehearsal on the final server code: Claude 11 s, Codex 18 s.
- Left: final fresh clone, morning report, push.

## Dec 1, morning: mass import
- Ro asked for a way to import all projects from their main AI. Added: `src/notebook/bulk.py`, Import > All my projects, a Review page that stays short with many imports, `prompts/all/`, `tests/test_bulk.py`.
- Real replies from Claude and Codex (made-up memory, `docs/evidence/mass-import/`; unedited except that a first name was changed to "Dana" afterwards): both parsed with 0 claims dropped. They exposed three classifier problems, fixed and tested. Held-out sets scored again: `eval/results.md`.
- Not verified: a real claude.ai ZIP, the prompt inside real ChatGPT, Claude or Gemini web apps.

## Dec 1, afternoon: stress test and a much simpler UI
- A stress test on the demo data (report kept out of git, `data/cowork-test-report.md`) found 11 bugs. Ro's top priority: the UI was too wordy and too complicated.
- Rebuilt: Review (two states, Add and Skip, pick one of two for a conflict), Overview (four things), Timeline (everything else, with filters), Import (two steps), one tag per entry, help behind "?".
- All 11 bugs fixed with tests (`tests/test_stress.py`, `tests/test_bulk.py`, `tests/test_browser.py`).
- Three designs, then two rounds of reviewers who did not write the code. Round 1: 106 findings, 56 technical ones tried by a second reviewer, 53 confirmed. Round 2 found two more critical ones; the engine part was rewritten as one pass. What was judged and left is in `docs/reviews/simplify-review.md`.
- 1,850 random sessions on the final engine: 0 problems.
- Counts that changed on purpose: the sample import of 6 projects now shows 21 that look fine and 8 that need you (was 22 ready, 5 waiting, 2 known). "Add all 21" adds 21.

## Dec 2: quiet UI (branch `quiet-ui`)
- Ro: "It looks good, but it's not intuitive. Everything seems too important." Brief and mockup kept out of git (`data/ui-redesign-brief.md`).
- Templates, CSS and page script only. Author is a grey word, rows have no boxes, at most one filled button per page and none on Overview or Timeline, Review asks one question at a time (keys 1, 2, L), Timeline has one Show menu, Import shows one step at a time.
- `tests/test_browser.py::test_one_thing_matters_per_screen` checks the button and colour rules on 16 pages plus the Review end screen, light and dark.
- Five reviewers plus skeptics, then four more rounds of attackers and skeptics: `docs/reviews/quiet-ui-review.md`. The blocker (a double press answered the next question unseen) is fixed with one visible rule: deciding buttons stay faded and off for 0.8 s after a page or question appears. Rounds 4 and 5 found that putting focus back after a reload let a stray Space or typed key act on another item; focus now goes back only for keyboard readers, only when focus is on nothing, and not after the reader's next key or click. Each fix has a browser test that fails without it.
- Demo script on the new labels. Rehearsed on a throwaway copy, steps 1 to 5, with the real CLIs: Claude 12 s, Codex 20 s; again on the round 3 code: Claude 13 s, Codex 19 s; on the final code (`9d29b9d`): Claude 12 s, Codex 40 s. The clicks of steps 1, 2 and 5 were done by a script, so human times are not measured. Screenshots retaken, with a before/after pair of the Overview (`docs/screenshots/18-overview-*.png`).

## Dec 3: cross-agent handoff research setup
- Reframed the class project around whether user-reviewed project memory helps a fresh agent continue student work, with quality and resource trade-offs reported separately.
- Active plan is unchanged V0 plus four evidence-gated improvements; the four comparison methods are no memory, repo-local `AGENTS.md`, Project Notebook, and manual AI-to-AI handoff.
- At initial planning time, prepared the T1-T6 task/gold set, protocols, metric definitions, and V0-V4 matrices; no product behavior was changed and no live run had yet been made.
- At initial planning time, the runner was dry-only and V0 had not begun. This was superseded by the live runner and completed V0 matrix recorded below.
- Resume from `eval/handoff_v2/NEXT_SESSION.md`; branch `research/handoff-v0-evaluation`, personal origin only.

- E0 final local validation: 14/14 handoff-evaluation tests passed; dry-only runner created 48 isolated task/method/protocol scaffolds and 12 isolated Notebook DBs. Synthetic accounting validated source + receiver + resumed-delta arithmetic. Report contained 0 empirical records. No model sessions or credit use. Detailed output: `eval/handoff_v2/runs/E0-final-dry-20261203/`.

- V0 frozen-final evaluation completed on task pack v3.3: 48/48 cells, 72 Codex CLI invocations upper bound, 0 infrastructure failures, 0 protocol violations, 0 Claude calls. Raw logs and derived reports: `eval/handoff_v2/runs/V0_baseline_v3_3_20261203/`.
- V0 had 2/48 verified completions: manual handoff on controlled T1 and Notebook on end-to-end T1. Notebook end-to-end memory-only recall averaged 34.4%, but input tokens averaged 299,847 versus 149,950 for no memory and model wall time 78.3s versus 54.0s. This is not an efficiency win; one replicate is descriptive only. Provider dollars and human active time were unavailable.
- Post-run audit separated total attempt wall time from time to verified completion in derived reports. Raw V0 records and logs are preserved; failed tasks now have null time-to-verified. See `eval/handoff_v2/runs/V0_baseline_v3_3_20261203/report/DERIVATION_NOTE.md`.
- V1 compact task checkpoint is the next authorized improvement. V0 commit/report audit precedes the V1 product edit and repeat matrix. Only personal `origin` is authorized; never push to Robomba.
