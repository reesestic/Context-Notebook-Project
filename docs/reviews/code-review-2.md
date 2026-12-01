> AI-written internal notes for the team. Not the submission README.

# Code review 2 (a different subagent, on the fixes for review 1)

12 findings, proven against commit d089d76. All fixed in the next commit, with tests in `tests/test_review_2.py` and `tests/test_browser.py`.

| # | Finding | Fix |
|---|---|---|
| 1 | A notebook hit by the old double-decision bug could not be opened or rebuilt | Unique index dropped (the trigger already enforces it); old triggers upgraded on open; rebuild keeps the first decision |
| 2 | "Use ChatGPT's" erased the date when the import left it out (caused by fix 7 of review 1) | Keeps the date; a deadline cannot lose its date |
| 3 | "option A / option B", "opt in / opt out" were folded away as identical | Identical now means word for word, small words included |
| 4 | Size estimate cut Russian, Hindi and others to a fifth, and still missed Welsh and letter salad | Rewritten per script and per word shape, checked against a real tokenizer |
| 5 | The new page parser failed on unclosed menus and lists, and picked steps from related posts | Open tags kept on a stack; first article preferred |
| 6 | Seven fixes had no test that would notice them breaking | Tests added, six of them in a real browser |
| 7 | "Add these 200" took 36 s | Only the accepted fact is classified again |
| 8 | Restoring typed text could blank a box or bring back removed steps | Fixed |
| 9 | Pressing Stop left a form dead | Cleared after 3 s |
| 10 | Near misses left Review once the last waiting fact was decided | They stay until decided |
| 11 | REPLACE through the hidden rowid still worked on three tables | Refused |
| 12 | Comment markers could be assembled; a client named "app" passed as the user | Stripped in a loop; names reserved |

Held up under attack: 625 random edits through a second connection with no stale answer, demo reset killed midway eight times, normal rebuild and backup.

Left as is: romanized Chinese, and random letters in Arabic, Hindi, Thai or Korean script, can still push the brief past 1,500 tokens (estimates run 0.62 to 0.92 of real, so about 2,300 at worst). Real text in 12 languages and hostile ASCII stay under.
