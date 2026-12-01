> AI-written internal notes for the team. Not the submission README.

# Code review 3 (areas the first two did not cover)

14 findings against commit 1f4bc4c. All fixed, with tests in `tests/test_review_3.py` and `tests/test_propose.py`.

| # | Finding | Fix |
|---|---|---|
| 1 | Proposals were wrong outside software: five realistic projects, none usable, 47 of 93 entries skipped | Rewritten. Only an entry's own first verb can name the kind of work; everything else stays a step in the user's words, in order. Nothing is skipped |
| 2 | Unknown MCP arguments were dropped, so `activate_workflow(active=false)` switched it on | Unknown arguments are an error on every tool |
| 3 | A line break in an AI's entry could fake "From user via app" in `project.md` | One line per entry |
| 4 | `notebook link` changed line endings, broke on some encodings and symlinks, could half-update | Works in bytes, checks everything before writing |
| 5 | Editing an undated event moved it; imports read newest first came out reversed | Placed by when first written; imports read backwards |
| 6 | The brief kept the oldest goals and people, and "call search" could not recover what was left out | Newest first; `search` takes a kind; every active workflow is named; overdue deadlines say so |
| 7 | Rebuild from a wrong folder reported success | Refused |
| 8 | AIs were never told about `update_entry` and had no ids | In the instructions, and ids are in the brief |
| 9 | `notebook demo` wiped the data before noticing the port was taken | Binds first |
| 10 | A command in the demo script failed from the stage folder | Fixed |
| 11 | Blank errors for some bad cards | Say what was wrong |
| 12 | Proposing again after approval made a second copy | Refused with a reason |
| 13 | Tracebacks for damaged files and bad ports | One-line errors |
| 14 | "Every number comes from a file" was not true of the summary sentences | Wording corrected |

The reviewer also recomputed about 90 numbers in `eval/results.md` from the raw files; they match.
