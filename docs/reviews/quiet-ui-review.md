> AI-written internal notes for the team. Not the submission README.

# Reviews of the quiet UI, Dec 2

Input: `data/ui-redesign-brief.md` (kept out of git) and its three-screen mockup. Ro: "It looks good, but it's not intuitive. Everything seems too important."

Branch `quiet-ui`: templates, CSS and page script only. No route, MCP tool, data format or engine code changed (`git diff main..quiet-ui --stat -- src` touches only `src/notebook/web/templates/` and `src/notebook/web/static/`).

## Round 1: five reviewers, each checked by a skeptic

Lenses: the brief and mockup, safety regressions, a new user who read no code, accessibility and keyboard, the demo script followed literally. 44 findings: 27 confirmed by the skeptics, 17 judged not a problem, 0 not reproduced. No reviewer found a broken route or a lost safety rule in the templates. The key and click handling I added for Review did open new holes:

| Finding | Severity after the skeptic | Fixed by |
|---|---|---|
| A double press or a held key decided the next question unseen; in the demo it added ChatGPT's invented user study | blocker | Keys and clicks wait 500 ms after a question appears; key repeats are ignored (`test_nothing_is_decided_before_it_is_seen`, which fails with the guard turned off) |
| A second click on "Decide later" landed on the next card's "Yes, add it" | major | A second click on the same spot does nothing until the pointer moves |
| A stray Enter added everything that looked fine without listing it | minor | Enter only acts when the end title has focus (`test_enter_adds_what_looks_fine_only_from_the_end`) |
| `/review#drafts` hid the workflow drafts behind the questions | major | The link jumps past the questions (`test_a_link_to_the_drafts_shows_the_drafts`) |
| Counter went 1 of 3, 1 of 2, nothing | minor | Counts down: 3 left, 2 left, 1 left |
| Invented facts shown as a statement | minor | "Add this to your notebook?" with the claim under it |
| Ticks and off switches below 3:1 contrast; 18 px tick target | minor | Darker `--edge`; 30 px hit area |
| Green focus box around each new question; counts read twice by screen readers | minor | No ring on focus moved by the script; dots are `aria-hidden` |
| Demo script: the Timeline dot was already there in step 3; no way back to the Overview named; Draft button below the fold | minor | Script reworded; Draft button first under Change; `scripts/rehearse.py` now clicks the script's exact path |

## Round 2

Fresh reviewers re-attacked the fixes, ran the updated demo script at human speed, and tried the app as a new user on desktop and phone. Results are in the last section of this file.

## Judged and left

- **Rule 6, three font sizes.** Pages have 6 to 8 sizes. The mockup itself has 8 (13 to 40 px). Followed the mockup.
- **The waiting row cannot say "3 things from ChatGPT; one date disagrees".** The Overview only gets a count of everything waiting, so it says "6 things from an import wait for you". Splitting it needs an engine change, which this pass did not allow.
- **Author colour** is #687169, not the brief's #8a938c, which fails 4.5:1 for 13 px text.
- **Single-key shortcuts** (1, 2, L, n) cannot be turned off. They are named with `aria-keyshortcuts` and never fire while typing.
- **The toast** (Undo, Add it anyway) is unchanged from main and is the darkest thing on screen while it shows.
- No person outside the team has used the new screens. The "new user" reviewers are AI agents.
