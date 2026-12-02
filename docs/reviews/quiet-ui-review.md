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
| Ticks and off switches below 3:1 contrast; 18 px tick target | minor | Darker `--edge`; 30 px hit area, 44 px on touch screens |
| Green focus box around each new question; counts read twice by screen readers | minor | No ring on focus moved by the script; dots are `aria-hidden` |
| Demo script: the Timeline dot was already there in step 3; no way back to the Overview named; Draft button below the fold | minor | Script reworded; Draft button first under Change; `scripts/rehearse.py` now clicks the script's exact path |

## Round 2

Three fresh reviewers. The demo script passed 64 of 64 checks at 1280 and 760 px. The new user imported and reviewed without help on desktop and on a phone. The attacker broke my fix: the "same spot" click guard let a third click through (three clicks on Decide later added ChatGPT's invented study), silently swallowed a slow reader's real click with no time limit, and did not cover Skip both, the list's Skip or the workflow switches. A stray Enter could still add everything that looked fine.

Replaced, not patched: one visible rule. After a page loads or a new question shows, every button on the page that decides something stays faded and off for 0.8 s, and keys wait the same time; held keys never repeat. Decide later moved to the question's top line, the same spot on every card. Enter no longer adds anything by itself. Lists and menus stay open after an action. Tests: `test_nothing_is_decided_before_it_is_seen`, `test_a_double_click_in_a_list_or_menu_acts_once`, `test_a_stray_enter_adds_nothing`; the first two fail with the rule turned off.

## Round 3

A fresh attacker on the new rule and a presenter on the updated script, including a 6x slower CPU.

The presenter followed `docs/demo-script.md` four times (1280 px, 760 px, 1280 with keys, 1280 with the CPU 6x slower), with raw mouse clicks 1.5 s apart: every sentence and button name matched, no click landed on a held button, no console errors. No blockers, no majors.

The attacker could not get a click or key through the 0.8 s rule at 1x, 6x or 20x CPU, with JavaScript off, or from a second tab. It found one major and five minors outside the rule. The presenter added three minors.

| Finding | Severity | Fixed by |
|---|---|---|
| After a switch reloads the page, focus jumped back to the switch 0.8 s later even if the user had moved to Search, so Enter or Space flipped the workflow | major | Focus goes back only if nothing else has it (`test_a_switch_takes_focus_back_only_if_nothing_else_has_it`) |
| The hold started when the deferred `app.js` ran; at 20x CPU a click before that reached a live button | minor | `theme.js` (a blocking script in the head) holds the same buttons from the first paint, and lets go on its own if `app.js` never loads (`test_buttons_are_held_before_the_page_script_runs`) |
| A double click on Decide later skipped a question unseen | minor | Decide later is held like the answers (`test_decide_later_twice_shows_the_next_question`) |
| After Back, keys did nothing because focus stayed on the nav link | minor | Focus moves to the current question (`test_keys_work_after_coming_back`); round 4 narrowed it to links |
| Focus went to the top of the page after Skip in "See them first" and after Mark done | minor | Focus went to the next item or tick. Round 4 showed this was wrong; see below |
| Buttons flashed at full strength, then faded | minor | Fading in is instant; only waking up is animated. The first try missed: `form[data-keep-scroll] button` outranked `[data-settling]`, which the new test caught |
| "6 items from ChatGPT" above "3 left" | minor | The bar has no count; the card's count is the only count. Its label became "ChatGPT’s import" in round 4 |
| "Why is this here?" on the date question said "A date your notebook does not have." (on main too) | minor | Left out when the question is already about that date, number, link or name (`test_the_date_question_does_not_contradict_itself`) |
| Turning a switch off says only "Workflow turned off." | minor | Not fixed: the message comes from `app.py`, outside this pass |

The five new tests that cover JS or CSS fail with the round 2 `app.js`, `app.css` and `theme.js` and pass with the fixes.

## Round 4

A fresh attacker on the round 3 commit only (`33d6b1d`), then a skeptic re-ran each serious finding from scratch and compared with the round 2 files. The demo path held: step 2 ran four times (1x and 6x CPU, keys, 760 px) with no failure, every page woke within 0.8 s, and a click 1 s after a page or question appeared always worked.

My round 3 focus changes caused three regressions. In each, a key meant for something else changed data. None is on the demo path, and none happens with the round 2 files:

| Finding | Skeptic | Fixed by |
|---|---|---|
| After Mark done with the mouse, focus went to another entry's tick (on the Timeline often off screen), so Space meant to scroll marked a second entry done | reproduced, major | Focus goes back after a reload only when the action came from the keyboard, and only to the same switch or the next item in a Review list. The "tick at the same position" fallback is gone |
| After Skip on the last "See them first" item, focus went to the previous item's Skip, so Space or Enter skipped a second item | reproduced, minor (the attacker said major) | Same rule |
| Back to Review took focus out of the Search box, so typing a query answered questions; typing "plan for 2 people" added ChatGPT's invented user study | reproduced, major | On Back, focus moves to the question only from a header link, never from a box being typed in |

Three minors: a slow `app.js` held a page again after `theme.js` had already woken it (fixed: the first hold only finishes what `theme.js` began); "Import from ChatGPT" read like a button (now "ChatGPT’s import"); after the last tick on the project page focus went nowhere (same as main, left).

Tests: `test_focus_moves_only_for_the_keyboard`, `test_a_late_page_script_does_not_hold_the_page_again`, and stricter `test_keys_work_after_coming_back` and `test_a_switch_takes_focus_back_only_if_nothing_else_has_it` (a mouse click on a switch no longer puts focus back, so Space scrolls). All four fail with the round 3 files and pass with the fixes.

Lesson for the team: every round of "put focus back where it was" added a new way for a stray key to decide something. Focus now moves after a reload only for keyboard readers, who expect it.

## Round 5

A fresh attacker on the round 4 commit (`071ba5d`), then a skeptic per serious finding. The three round 4 regressions are fixed: mouse and touch Mark done, Skip and switches leave focus alone, keyboard focus goes only to the same switch or the next list item, and Back from Search keeps the typing. Demo step 2 passed as written with raw clicks at 1000 px, at 760 px with the CPU 6x slower, and with 1 s gaps. A click 1 s after a page or question appeared was never ignored. The attacker listed every place `app.js` moves focus; the other targets are text boxes and headings, where no key changes data.

| Finding | Skeptic | Fixed by |
|---|---|---|
| If `app.js` arrives more than 0.8 s late, the switch to one question at a time puts another question's button under the cursor with no hold; a click meant for the third question moved the deadline to Dec 4. Caused by my round 4 "no second hold" change | reproduced, minor: needs `app.js` over 0.8 s late; on localhost it ran 30 to 65 ms after the page | Reverted: `app.js` always holds for 0.8 s when it runs (`test_a_late_page_script_holds_the_page_while_it_changes_it`) |
| If `app.js` is late after a decision, the restore code moves focus out of Search, so the typed query answers a question or flips a switch | reproduced, minor, same precondition; also in older versions | Focus is moved for the reader only when focus is on nothing (`test_the_page_never_takes_focus_the_reader_put_somewhere`) |
| After a keyboard switch, the delayed focus fires even if the reader scrolled or clicked during the 0.8 s, so the next Space flips the switch back | minor, also in round 3 | The delayed focus is cancelled by the reader's first key or click (same test; it fails with the cancel removed) |

Both new tests fail with the round 4 files and pass with the fixes. The round 4 minor "a late `app.js` holds an awake page again" is back on purpose: that second hold is what keeps the layout switch safe.

## Judged and left

- **Rule 6, three font sizes.** Pages have 6 to 8 sizes. The mockup itself has 8 (13 to 40 px). Followed the mockup.
- **The waiting row cannot say "3 things from ChatGPT; one date disagrees".** The Overview only gets a count of everything waiting, so it says "6 things from an import wait for you". Splitting it needs an engine change, which this pass did not allow.
- **Author colour** is #687169, not the brief's #8a938c, which fails 4.5:1 for 13 px text.
- **Single-key shortcuts** (1, 2, L, n) cannot be turned off. They are named with `aria-keyshortcuts` and never fire while typing.
- **Enter on the end screen** was in the brief. It is gone: a stray Enter added every item that looked fine, unseen, with no undo. Enter still works on a focused Add them button, as on any button.
- **A late `app.js` holds the page a second time** (visible fade, 0.8 s). It only happens when the script arrives over 0.8 s late; the second hold stops a click landing on a question that just moved under the cursor (round 5).
- **Focus after the last tick or the last Skip** goes to the top of the page, as on main. Moving it to a neighbour made a stray Space act on that neighbour (round 4).
- **"Added 3." has no Undo.** Same as main; a bulk undo needs an engine change.
- **The toast** (Undo, Add it anyway) is unchanged from main and is the darkest thing on screen while it shows.
- No person outside the team has used the new screens. The "new user" reviewers are AI agents.
