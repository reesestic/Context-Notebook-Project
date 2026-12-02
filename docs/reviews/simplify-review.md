> AI-written internal notes for the team. Not the submission README.

# Reviews of the simpler UI, Dec 1 afternoon

Input: the stress test report (kept out of git) and Ro's order to make the UI much simpler.

1. **Design.** Three designers worked separately (a newcomer, a subtractor, the stage), then a safety skeptic and an import-rules skeptic, then one merge. Built from the merge, with the safety guards first.
2. **Round 1.** A new user with no code or help, a UI reviewer, and attackers on import rules, safety and code. 106 findings. The 56 technical ones were each tried by a second reviewer: 53 confirmed.
3. **Round 2.** The same roles on the fixed version. The new user could import and review without help. It found two more critical engine problems: imports were invisible after a demo reset with the server running, and adding one of two held dates released the other. The comparison of waiting claims was then rewritten as one pass instead of patched again.
4. **After round 2.** 1,850 random sessions (random replies, random clicks, several imports, two projects): no claim that looks fine disagreed with another, and the button always added what it listed. 40 of them are now `tests/test_fuzz.py`.

Every confirmed technical finding has a test in `tests/test_stress.py`, `tests/test_bulk.py` or `tests/test_browser.py`, except the ones below. Round 2 fixes were checked by tests and by replaying 18 of the reviewers' own examples on the installed code (18 of 18 held), not by a third round of reviewers. No person outside the team has used it.

## Judged and left

- **A claim on the same day as a deadline, with no shared subject, is held with Add and Skip**, not pick-one. Pick-one would overwrite an unrelated deadline ("ZIP due" and "Homework due" on one day). It is never in "Add all".
- **Decisions are final.** Skip and Keep offer "Add it anyway". Using an AI's value has no undo button; the old version is in the entry's history.
- **A connected AI can still remove, close or reword an entry of yours.** It now says so ("Removed by Codex") and is highlighted. It cannot bring back what you removed, reopen what you closed, or turn a workflow off.
- **An import sent by a connected AI never looks fine.** Its sources are that AI's word, so each claim is decided one by one.
- **Word matching.** The synonym list is two groups. Rules compare words, dates and hours, not meaning.
- **Speed.** 1,000 claims waiting in one project: about 3 s per click. MCP imports stop at 600 waiting.
- `propose_workflow_from_history` returns its own draft's steps over MCP. They come from entries the AI can read anyway.
- Mark answered does not ask for the answer. "Next deadline" does not include events.
