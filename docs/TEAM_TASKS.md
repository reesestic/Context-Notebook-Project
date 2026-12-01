> AI-written internal notes for the team. Not the submission README.

# Open tasks

| # | Task | Done when |
|---|---|---|
| 1 | Put every member's name and UID in the ZIP (kept out of git on purpose) | `SUBMISSION_INFO.txt` is in the ZIP and lists all three |
| 2 | Decide whether to include a README. If yes, a student writes it, not an AI | A choice is made; the file, if any, is in your own words |
| 3 | Rehearse `docs/demo-script.md` on the presenting laptop, with Wi-Fi and with Wi-Fi off | Two timed runs under 4 minutes; any step that fails has a fallback you have opened |
| 4 | Record a screen video of the full demo | A file that plays offline is on two laptops |
| 5 | Run a real export from your own ChatGPT or Gemini with `prompts/`, on a made-up or harmless project | The import page accepted it, or the schema error is written up with the raw reply |
| 5b | Run Import, All my projects with your own main AI, on an account you are fine showing | The pick list looks right, or the raw reply and what went wrong is written up. If you use Claude, try the ZIP too: nobody has run a real one |
| 6 | Read `eval/results.md` and the raw files in `eval/runs/`. Find one thing we are overclaiming | A note in `docs/reviews/` |
| 7 | Show the review page to someone who has not seen it, with the 3 conflicts from held-out set 3 that were filed as already known. Do they notice them in the side-by-side list? | Notes on how many of the 3 they caught |
| 8 | Ask two people outside the team to do the review step with no help | Notes on where they hesitated |
| 9 | Build the slides around one claim, with the numbers copied from `eval/results.md` | Every number on a slide matches the file |
| 10 | Write answers to the three likely questions: why not AGENTS.md, why not built-in memory, what if the notebook is wrong | Each teammate can answer all three without notes |
| 11 | Build the ZIP from a fresh clone | It unzips, `uv sync && uv run pytest` passes, no `.env`, no `demo/data`, UIDs included |
