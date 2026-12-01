> AI-written internal notes for the team. Not the submission README.

# Code review 1 (a subagent that did not write the code, Nov 30, about 10:50 PM)

15 findings, each proven with a throwaway script against commit 5b027aa, plus four smaller ones. All are fixed in the next commit, with tests in `tests/test_review_1.py`.

| # | Finding | Fix |
|---|---|---|
| 1 | One-word contradictions ("before the eval" / "after the eval") were filed as "Already known" with no way to overrule | Words traded in place are a conflict; a shared link no longer makes two claims the same; "Already known" has buttons |
| 2 | `get_workflow` over MCP returned drafts and discarded cards, steps included | Refused unless approved |
| 3 | A project name with line breaks could fake an "Active workflows" section in the brief | Names are one line, no comment markers |
| 4 | Rebuild broke on U+2028 and on a Finder `.DS_Store`, and could not be retried | Odd line breaks normalized, non-projects skipped, half-built file removed |
| 5 | Double click could accept a fact twice, or accept and reject it | One transaction, one decision per fact enforced by a unique index, one submit per click |
| 6 | "Keep both" on a status replaced yours | Refused, button hidden |
| 7 | "Use import" kept the old reason and the done state | Fields set explicitly; clearing a field works |
| 8 | A click decided whatever was current, not what was shown | The page sends the version it showed; a mismatch is refused |
| 9 | 58 s pages with 1,000 entries and 400 imported facts | Parsed sentences cached, classification reused until entries change |
| 10 | The brief went past 1,500 tokens on hashes, digits, capitals, CJK, emoji | Estimate charges close to worst case; name, summary and status are budgeted too |
| 11 | An AI's card could pass as "your timeline shows" or "written by you" | Evidence and origin cannot be set over MCP; the page says who drafted it |
| 12 | Tweak dropped the timeline evidence | Carried through the form |
| 13 | Demo reset failed half the time under traffic | Resets inside one database transaction. (A first fix that swapped folders crashed Python once in six runs: SQLite's memory-mapped index vanished under an open connection. Caught by rerunning the tests) |
| 14 | `INSERT OR REPLACE` bypassed the append-only triggers | Colliding inserts are refused too |
| 15 | Second "Check it" click gave an error; typed text was lost on errors; three inputs gave 500s; servers starting together could hit a lock | Redirects to the import; text restored; caught; retried |
| + | URL tool could carry notes out in a query string | No `?` or `#` and 200 characters at most over MCP. A path can still carry a little |
| + | Badly nested HTML took quadratic time | One-pass parser |
| + | Approve and discard at the same moment could both land | Checked inside the write |
| + | Timeline cut at 400 rows without saying so | Says so |

Tried and not broken by the reviewer: HTML escaping on 19 pages, Host and Origin checks, approving or accepting anything over MCP, rebuild on ordinary data.
Not tested by the reviewer: real DNS and redirects in URL fetch, and the model CLIs.
