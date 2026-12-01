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
