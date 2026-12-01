> AI-written internal notes for the team. Not the submission README.

# UI review 2

Reviewed by someone who built none of it, on the running app. Clone of commit 1f4bc4c (879af43, committed during the review, changes no UI file). I followed `docs/demo-script.md` click by click in Chrome, light mode, at 760x800, 960x900 and 1280x720, with viewport screenshots before and after each click. Numbers written "y" are pixels from the top of the window, so "y=978 of 800" is off screen. "Off screen" depends on the window height: a taller window hides less.

How the AI steps were done: no model CLI was run. I wrote the two rows straight into the notebook with the author and channel that `demo/fallback/4-project-after.png` shows from the real rehearsal. Also run: an empty notebook, a 300 entry project, 60 claim imports, a 15 step workflow, 4,000 character and unbroken text, both themes measured, and the demo with the clock set to Thursday Dec 3, 2:20 PM.

No page error, no console error and no sideways scroll at any width. Text contrast passes 4.5:1 on every page measured, in both themes, except the light placeholder.

## Findings, ranked by damage to the live demo

**1. The last click of the demo shows no result.** Workflow page after "Save and switch on", 760 and 960 (partly 1280). The message is "Saved as version 2. Earlier versions are still there." Nothing says it is on. The new step is off screen at every width (y=1234 of 800, 1148 of 900, 1213 of 720), and so is the switch at 760 and 960 (y=1373, y=1287). The page has no visible link back to the project. At 1280 the side column shows "Version 1, discarded" under a message that says earlier versions are still there, although nobody discarded anything.
Fix: after a save that switches on, redirect to the project page with "How we worked on CS 598 Final Project is on. 9 steps." Label a tweaked draft "replaced", not "discarded".

**2. Both AI handoffs are tagged "You" in black.** Project page, all widths, steps 3 and 4. In the rehearsal both writes came back as source user, so Claude's decision and Codex's status have the same black "You" chip and black edge as lines typed by hand. "through Claude Code" and "through Codex" are 14.5px gray text. From the back of the room, the two moments that prove the product look like you typed them.
Fix: when the channel is an AI, draw it as a second chip in that AI's color next to "You", in `via_note` only.

**3. The import decisions do not say what happened.** Import result, all widths. "Reject" makes the invented study disappear and leaves one word, "Rejected." "Keep Dec 3" leaves "Kept what the notebook had." The bar is 1.08:1 against the page, so it will not project. If the presenter has scrolled, it is off the top, because the page restores the old scroll position. Reject pressed first: y=-62 at 760, y=-18 at 1280. With 60 claims: y=-3537.
Fix: name the thing ("Not added: The team ran a user study with 34 students..." and "Kept Dec 3, 2:00 PM"). Make `.flash` `position: sticky; top: 8px; z-index: 3` with a 2px border in its color.

**4. A step cites the wrong entry as proof.** Proposal page, all widths, step 5. Open "and 1 more" under step 4, "Write a plan with small items": it lists "Baseline slide goes in next.", which Codex wrote a minute earlier and which is a plan, not work. It is also listed under "Build one item at a time". The draft cites old versions of the status ("Planning the build", "App, imports and workflows are built"), but the page looks up the entry and prints its newest text. Step 8 also cites the lesson imported from ChatGPT minutes before. The script says "Every step points at what we actually did."
Fix: in `workflow_page`, show the version named in the reference. In `propose.history`, skip rows that came from an import.

**5. "Add a step" is far down, and at 760 the boxes have no labels.** Tweak page. "Add a step" is at y=1913 of 800 at 760 (1,530px of scrolling), y=964 of 900, and y=964 of 720. At 760 the column headings are hidden, so each step is two unlabeled boxes and the new step is two identical empty boxes. Round 1 number 20 asked for a label on each box.
Fix: put "Add a step" in the sticky save bar, and add `placeholder="What to do"` and `placeholder="Done when"` to the two boxes.

**6. "Check it" is below the fold at every width.** Import page. y=978 of 800, 935 of 900, 935 of 720. Pasting does not bring it into view, so the presenter scrolls past three prompt rows and a 260px box that the demo does not use.
Fix: add the existing `savebar` class to the step 3 row. Tested in the browser: the button is then fully visible at all three sizes.

**7. The demo ends with two workflows on and no rule between them.** Project page and What an AI sees, all widths. "One feature per session" (6 steps) and "How we worked" (9 steps) are both on, and the AI text lists both under "follow these steps". "Claude and Codex both get these steps" invites "which ones?". Pressing "Find the workflow you used" after keeping one drafts an identical second workflow with the same name, which can be switched on too.
Fix: on save, add "One feature per session is also on" with a "Switch it off" button, or have the script switch it off on stage. If the same learned steps are already kept, open that workflow instead of drafting again.

**8. "Add these 3" changes nothing you can see on the project page.** All widths. The three new rows are at y=1607, 2624 and 2851 (760), 1514, 2480 and 2707 (960), 1565, 2582 and 2809 (1280). The first screen after the import matches the one before it, except that at 1280 the ChatGPT count goes from 1 to 4.
Fix: while rows are fresh, show one line in the existing notice slot: "3 new from ChatGPT: open question, lesson, note", each linked to its section.

**9. One claim can never be finished, and three pages disagree about it.** After the demo, all widths. The near match ("Cut the re-explaining...") offers "Use ChatGPT's" and "Keep both". Both write to the notebook, and there is no "it is the same". So Review keeps a group headed "0 waiting", the menu shows no count, the Imports tab says "all decided", and the result page says "1 already known, 5 decided" above a fold named "5 already known or already decided".
Fix: add a "Same, leave it" button that records `keep_notebook`, and drop the group from Review after it.

**10. "Use Dec 4" replaces more than the date, and there is no undo.** Import result, all widths. It sits 9px from "Keep Dec 3" in the same style. One click replaces the whole line: "2:00 PM" and "8 minutes plus 5 minutes of questions, with a live demo" are gone. Worse, keys that differ only by a number are treated as the same key. In the 60 claim test "Milestone 1" was paired with "Milestone 0", and "Use Dec 7" overwrote Milestone 0 with Milestone 1.
Fix: let the date button change only the date, and make "Keep" the filled button. In `Statement.key`, keep the digits. Until then, do not let the audience suggest an import.

**11. Hovering covers the text, and "Done" or "Answered" changes the author.** Project page, all widths. On hover the button lands on the words: "Final presentation, 8 minutes plus 5 minutes of questions, wi[Done]" at 760, and it overlaps four of the four rows I tried at 1280. One click saves with no question. "Answered" on Codex's question turned its chip from Codex to "You, new, just now". The closing line is "Every line says who wrote it."
Fix: give `.mini` its own space in the row with visible (not hover) buttons, and keep the source when only the state changes.

**12. The highlights are too faint for a projector.** Light mode, measured. Amber notice against the page 1.04:1, green message bar 1.08:1, conflict and user study tint 1.14:1, new row against a normal row 1.19:1, card border 1.39:1 (round 1 number 15 asked for 2:1). The author chips, which the talk points at, are the smallest text on the page at 13.5px: Claude 4.70:1, Gemini 4.84:1, ChatGPT 4.86:1. Search placeholder 3.90:1. Dark mode text is fine (4.7:1 or better), cards 1.98:1.
Fix: `--line: #9aa49b` (2.6:1), a 2px accent outline on `.entry.fresh`, a 4px amber left edge on `.notice`, `.who` at 15px, `--c-claude: #a34a24` (5.9:1), placeholder opacity 1.

**13. Words a first-time viewer will misread.** Import, Review, Imports tab, all widths. "3 clean ... with a source" reads as verified, when the source is only what ChatGPT said about itself. The screens switch between "claims" and "facts", and "imported facts waiting" includes the invented study. "Evidence is inferred" repeats the line above it in developer words. "In your notebook, from You", "1 looks already known", "1 conflicts", and "Export from ChatGPT" for a page titled "Import from ChatGPT".
Fix: "3 with no conflict. ChatGPT named a source for each.", "claims" until they are added, "ChatGPT guessed this", "In your notebook, written by you", "1 may already be known", "1 conflict", "Import from ChatGPT".

**14. "Find the workflow you used" is still easy to miss.** Project page, all widths (round 1 number 10, partly fixed). It moved to the main column but has the same 15px outlined style as "Answered" and "Copy", inside a card about a different workflow. The card says "gets these steps" and shows no steps. Hover only darkens the border.
Fix: make it the filled button while no learned workflow is on, and change the line to "Every AI that loads this project gets the workflows that are on."

**15. Error messages are raw, and some are one click from the first screen.** All widths. Campus Coffee Map, same button: "not enough history yet: 3 usable events, decisions or lessons, and this needs 4." in red. Adding a decision with no reason: "why is empty." at the top, while the form with your text is about 2,500px lower. Others: "steps must be a non-empty list.", "no JSON object found.", and "Approved. It is on for cs-598-final-project." with the id instead of the name.
Fix: capitalize and reword these five, add `required` to Why for a decision, use the project name, and give the Coffee Map two more events.

**16. Timeline still looks typed in one go.** Timeline tab, all widths (round 1 number 17, partly fixed). With the clock on Thursday, all 25 rows sit under "Written Dec 3" and every one says "1:50 PM", including rows by Claude and Codex dated Nov 24 to 30. It is the tab someone will ask to see after "From your timeline". Questions and goals on the project page also say Dec 3.
Fix: while the data is demo data, group by each row's own date, hide the clock, and print "Demo data, loaded today" once.

**17. Keyboard.** At 760 and any width up to 880, the focus ring on the five menu links is cut off on two sides, because the menu clips its overflow. "Add an entry" jumps 2,484px (1280) to 2,730px (760) to a form with no heading, and focus is lost (the page body has it), so typing does nothing. Tab order is logical, every control shows a ring, and hidden Done buttons appear on focus. A row's ring is only around its 22px arrow.
Fix: `.nav a:focus-visible { outline-offset: -2px }`. In the `data-open` handler, call `preventDefault`, then `scrollIntoView`, then `focus`, and move the form above the first section.

**18. Long content has no limits.** One 4,000 character decision is 1,460px tall at 760 and 1280 and pushes everything below it off the page, which matters because AIs write the entries. 60 claims make a 10,155px page (1280) with "Add these 30" at y=9071 and no headings. Tweaking 15 steps at 760 puts "Add a step" at y=3233. 300 entries make a 24,990px timeline with no jump to a date. The 300 entry overview (5,149px, 0.03 s) and unbroken 600 character words are fine. An empty notebook's Workflows page says "No workflows match".
Fix: clamp `.entry .tx` and `.why` to 6 lines (the row already opens the full text), turn the numbers in the claims line into links to their groups, and say "No workflows yet" when there is no filter.

## Still open from round 1

Number 10 (finding 14), 12 (Connect shows the account name and "School/CS596" in full commands: do not open it on stage, or shorten to `~/...`), 15 (finding 12), 17 (finding 16), 20 (finding 5), and 21 in part: the diff is clear at 1280 (same layout at 960), but at 760 both versions are stacked with no labels, so every unchanged step prints twice. Hide unchanged rows below 880px.

## Keep these

The conflict pair with large dates, the "Check this" card, "Keep Dec 3 / Use Dec 4" as labels, the claims line that adds up, the fresh decision landing on screen at every width (y=595, 552, 552), the status card changing in place, and the sticky save bar.
