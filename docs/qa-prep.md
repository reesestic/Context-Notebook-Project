> AI-written internal notes for the team. Not the submission README.

# Likely questions, with numbers you can defend

Every number is in `eval/results.md`. Sentences you may and must not say are at the end of `docs/reviews/eval-review-1.md`.

**Why not just ask Claude to write AGENTS.md?** We tested that. On one clean handoff it ties: 14 of 14 facts in 3 of 3 runs for both (one AGENTS.md answer was graded wrong by our regex and corrected by hand). It used less time and fewer tokens. So the notebook is not a better AGENTS.md. It does things that file does not: checks claims from ChatGPT and Gemini, keeps who said what and every old version, lives outside one repo, and turns a way of working on or off in every tool.

**Then what is the contribution?** Three parts. One memory the user owns that any MCP client reads and writes. A review step between what another AI claims and what every AI will believe. Workflows as something you approve once and carry between tools: with one on, Claude and Codex both followed all 5 steps in 3 of 3 runs, against 1 of 5 with it off (4 of 4 against 0 of 4 if you drop the weak check).

**Does the notebook make the code better?** We did not show that. Hidden tests passed with and without the workflow.

**How good is the checking?** It is word matching, no model. On three sets written by agents that never saw it: 8, 10 and 10 of 14 conflicts caught. It files some real conflicts as already known (3, 2, 3), so the page now shows those next to your entry. Invented facts: 8, 9 and 8 of 9 were held for one-by-one review, mostly because they contained a number or name the notebook had not seen, not because we can tell truth from fiction.

**Did it ever fail?** Yes. With the notebook connected, Codex ignored it once in five planned runs and got 2 of 5 facts. We do not know if it was slow to start or if Codex did not look. We added a one-line pointer file; one repeat with it got 5 of 5. That is one run.

**Can an AI poison the memory?** An AI can write an entry, and you see which AI wrote it. It cannot accept an import, approve a workflow, read an unapproved one, turn a workflow off, or delete anything over MCP. It can mark an entry done or removed; that shows in the Timeline and the entry keeps every version. An AI with shell access on your computer can edit any file, including these. We do not claim to stop that.

**Why does it cost more tokens?** Most of it is Codex listing every tool the account has, and more back-and-forth. The brief itself is under 1,500 tokens on ordinary text in 12 languages and on hostile ASCII (`tests/test_review_1.py`, `tests/test_review_2.py`); the demo project's is 933.

**Is it agentic, or a CRUD app?** The agents do the work: they load the project, follow the workflow, record decisions and draft workflows through 14 tools. We have no chatbot. The handout names this pattern: tools and interfaces that let an existing agent work with the application.

**Temporary problem or lasting one?** Better built-in memory will not make it yours, and a smarter model can still state a wrong date. Ownership and review stay.

**What is yours and what existed?** Existing: MCP, the SDK, SQLite, the papers the library cites (`docs/sources.md`), and Agent Workflow Memory's idea of inducing workflows. Ours: the notebook, the import check and review, workflow approval and versions, the proposal from a person's own timeline, and the pilot.

**How much did AI write?** Be ready to answer this straight. The code, tests, docs and the first evaluation were written by Claude overnight from Ro's brief. Say what the team decided and changed.
