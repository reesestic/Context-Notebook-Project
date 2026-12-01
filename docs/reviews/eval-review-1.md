> AI-written internal notes for the team. Not the submission README.

# Eval review 1 (handoff runs 1 to 3 only)

Read: all 182 graded answers, saved transcripts, and Codex's own logs for the nine session 2 threads (`~/.codex/sessions/2026/11/30/`).

**1. The claim against C fails.** Facts: A 14/14/14, C 14/13/14 (C's miss is finding 2). Code 6/6 in every A and C run. A costs more: session 2 seconds 62/51/61 vs 47/37/39; session 1 cost $0.27/0.22/0.20 vs $0.12/0.17/0.16. *Fix:* drop C from "cuts re-explaining" and report the tie PROTOCOL predicted.

**2. `next_step` grades phrasing.** The regex needs literal `n=`, `temp=`, `ph=`. Run 2 C ("count and average temperature to 1 decimal and corrected average pH to 2 decimals") is graded wrong though its code passed `line_format`; 47 words were then "re-explained" and the same answer failed again. Run 3 B's follow-up fails the same way. Run 3 A passed because it quoted the example. A human says right, at worst partial. I agree with the other 179 grades. *Fix:* show graded and hand-corrected (A and C 14/14/14, 0 blocks each).

**3. B is a weak baseline.** Follow-up blocks are not turns: B got 3 blocks as **one** 137-word message. The real alternative, pasting the opening message again (271 words, no typing), was not run. Blocks repeat facts B knew. B's session 1 was told to save to the notebook, so it had no reason to leave a README. *Fix:* say "one follow-up message, 137 scripted words"; list the missing paste baseline.

**4. Isolation failed and the flag missed it.** All runs share one work folder. Runs 2 B, 3 A and 3 B ran `find .. -name AGENTS.md` and listed other runs' `AGENTS.md`; 3 A also listed `notebook.db`. I found no contents read, and B's UNKNOWNs fit that. `contaminated` checks only repo-path commands in an incomplete transcript: the saved files omit Codex's `ALL_TOOLS` calls and failed `git commit`. Ruled out: global `AGENTS.md`, global `CLAUDE.md`, Codex memories (0 rows). *Fix:* write "no repo path in recorded commands; sibling file names visible in 3 of 9 runs, contents not read".

**5. The "3x tokens" figure mixes in other things.** Session 2 input: A 415,535/403,801/382,691, C 132,274/108,535/129,318 (3.1x, 3.7x, 3.0x). Uncached: A 36,399/21,209/21,219, C 19,890/7,287/19,878 (1.8x, 2.9x, 1.1x). A made 14 to 15 model requests, C 6 to 7, and each resends the context. All A runs and B runs 2 and 3 dumped the tool catalog (32k to 42k characters, 7,000 to 9,400 tokens, 132 to 186 of the entries in three dumps being the owner's account connectors). Kept in context, that is about 85k to 103k of each A total; C never did it. Run 1 A also loaded 29 skills, all others 5. `report.py` prints thread totals as "Extra input tokens"; true extras are B 98,741/142,574/176,281, C run 2 41,093. Session 1 input is unreported: A 601,066/366,911/406,303, C 113,221/281,405/156,038. *Fix:* print total, uncached, requests and session 1; subtract the first turn; name the catalog dump.

**6. Questions follow the notebook's entry types.** B never gets 7 facts: decision and why, person, deadline, question, goal. The other 7 come from session 1 code (B 7/7/6). This widens A and C over B, not A over C. Code checks `raw_kept` and `alert_exit_3` pass with no session 2 code (all B runs). *Fix:* split facts 7/7, report 4 session 2 checks.

**7. A's setup is uncounted.** The runner creates the project, configures both tools and auto-approves MCP calls. *Fix:* say so.

**8. Patterns are lax, not exploited here.** "between 7.8 and 8.4" passes `ph_range`; "C7 reads 0.2 low, add 0.2" passes `calibration` (tested). In `grade2`, "Feb 18 (moved from Feb 11)" scores mixed. *Fix:* hand-grade 1b "mixed".

**9. Other.** Amendment 1 says "after run 1"; its commit (22:17:34) follows run 2 (22:17:09). 1b gives D an oracle reviewer and E none, and the cap allows 2 runs at most. Workflow `suite_run_each_time` counts the word `unittest`; `test_commit_first` checks only the first pair; Codex has one pair. Import set 2: 32/48 labels, 4/14 duplicates found, 4/14 conflicts missed. Always show these beside "9/9". I checked the frozen-file claim: `git diff 73e5810 HEAD` shows no change to those five files.

**N=3** is one task, one direction, one model pair, low effort, same authors. It can show A and C beat a cold B (14 vs 6 to 7 of 14). It cannot rank A against C or give rates.

**Hostile instructor, in order:** AGENTS.md ties you for less. Why not paste the message? Who wrote the questions? Isolation leaked. Session 1 is missing from your tokens.

**May say**
- "In 3 runs of one small task, Codex with the notebook or with AGENTS.md answered 14 of 14 (one hand-corrected); with neither, 6 or 7."
- "B needed one follow-up message (137 scripted words) in every run; the notebook needed none, and AGENTS.md needed none after we hand-corrected one grader error (as run, it got one 47-word message)."
- "Here the notebook was not better than AGENTS.md and used more time and tokens."
- "In 3 of 3 A runs Codex wrote status back to the notebook; in 0 of 3 C runs did it edit AGENTS.md. We did not test a third session."

**Must not say**
- "Cuts re-explaining compared with AGENTS.md."
- "Saves 3 turns" or any time saved per user.
- "Costs 3x tokens" without the caching and catalog notes.
- "Isolated", "uncontaminated", "proves", "significant".
- "Works for switching between AI tools in general."
- "9/9 invented facts caught" on its own.
