> AI-written internal notes for the team. Not the submission README.

# UI review 1

Based on the 38 screenshots taken Nov 30, 22:07, and on `docs/demo-script.md` for the click path. No source was read and the app was not run. Skipped: the dark versions of 13 and 17 (simple pages). Contrast and border ratios were measured from the PNG pixels. Text sizes are estimates from the same pixels. Ranked by damage to the live demo.

Limits: no screenshot shows hover, a message after a click, or any width between 390 and 1280. Findings that depend on those say so.

## Blocks the story

**1. The app's main promise is contradicted by its own screens.** `07-review-light` says "Everything an AI or a web page wants to put in your notebook stops here first." `15-connect-light` says "Any MCP client can read and update this notebook." In demo step 3, Claude's decision appears on refresh with no review at all, and the closing line is "Nothing gets in unless I say so." Someone will ask about this in Q&A. `02` also says the notebook is fed by "verified exports", but the checks shown only compare facts with the notebook and flag them.
Fix: copy only. Review: "Imports and workflow drafts stop here first. Connected AIs write directly, and every line shows who wrote it." Change "verified" to "checked". Change the closing line to match.

**2. The invented fact wears the same green "New" label as the safe facts.** `06-import-result-light` and `07-review-light`: the fake user study (34 students, 91%) reads "New" in green. Its only warning is a small amber line and a gray line below the evidence. "A number the notebook has not seen" is gray with a "!", and the line above it is amber with the same "!". This is the moment the talk depends on, and from the back row it looks approved.
Fix: label it "Check this" in an amber chip, tint the row like the conflict row, and make every "!" line the same amber.

**3. The conflict makes you hunt for the difference, then gives four unclear choices.** `06`, `07`: "Dec 3, 2:00 PM" and "Dec 4" are bold but the same size as the sentence around them. The reason line is developer text: "same key 'presentation date', but the date differs". "Keep the notebook" and "Reject" appear to do the same thing. "Keep both" would leave two presentation dates.
Fix: show each date on its own line at 22px or more. Reason: "The dates do not match." Buttons: "Keep Dec 3", "Use Dec 4", and a quiet "Keep both". Remove "Reject" from conflicts.

**4. The two demo payoffs on the project page are hard to see.** `02-project-light`, cropped to 1280x800: the fold ends after Deadlines, so the Decisions heading is cut in half at the bottom edge. Step 3 is "refresh, the new decision is there", and it lands off screen. Title, three-line description, tabs and two stacked banners use the first 430px. The status card says "just now", but no decision row is marked as new.
Fix: put both banners on one line, collapse the description to one line, move Decisions above Deadlines, and tint entries from the last few minutes with a "just now" chip.

**5. The header breaks at narrow width, and the demo is planned for a half-width window.** `01-projects-phone`, `02`, `07`, `12` phone: the nav reads "Proje/cts", "Workfl/ows", "Imp/ort", and the top of "Review" is cut off by the row above it. `02-project-phone` also pushes the Workflows box and "Find the workflow you used" to about 3,400px down a 4,003px page. The demo script puts the browser in the left half of the screen, about 640 to 960px, and no screenshot covers that range. If the single-column layout starts there, steps 3 and 5 begin with a long scroll.
Fix: stop nav words from breaking and let the nav scroll sideways (or move search to its own row). In one column, put Workflows directly under the status card. Take screenshots at 640, 760 and 960 before the talk.

**6. The text that carries the pitch is the smallest on the page.** All pages: author names, dates, "via", evidence, flags, "Done when", and review buttons are about 13px in a 1280 window. Muted gray is about 6:1 on white on a monitor, and projectors lose much of that. The script says "the colored edge says who wrote each line", but that edge is 4px wide, "You" is black, and the key ("Who wrote this") is at the bottom of the right column, below the fold.
Fix: 18px base and nothing under 15px. Make the author a filled chip, not colored text. Put the key on one line above the first entry.

**7. The import numbers do not add up.** `06-import-result-light`: 6 facts, 4 new, 1 already known, 1 conflict, 1 flagged, 5 waiting, all the same size and weight. "Flagged" sits inside "new" and "waiting" overlaps three others. The button says "3 clean facts", and 3 is not in the row.
Fix: one sentence made of parts that sum to 6: "6 facts: 3 clean, 1 to check, 1 conflict, 1 already known."

**8. You cannot tell which 3 facts are "clean", and the button is away from them.** `06`: "Add the 3 clean facts" is top right, the only filled button, and looks like the first thing to press before reading anything. The clean rows have no mark. The same action on `07` is "Add all 3", inside the card, with the rows collapsed ("Add all 1" reads badly). Same data, two layouts, two names.
Fix: use the `07` grouping on `06`: conflict, then check, then a "3 clean facts" group with its own "Add these 3" button.

**9. "via seed" is printed on every human row of the timeline.** `03-timeline-light` (13 of 25 rows) and `13-entry-light`: this tells the class the history was typed in by a script, next to claims about real handoffs. "via codex-mcp-client" and "via claude-code" are also internal names.
Fix: show "in the app", "through Claude Code", "through Codex". If the data is demo data, say so once in a visible "Demo data" chip rather than on every line.

**10. The most original feature is the quietest control, and its proof is hidden.** `02`: "Find the workflow you used" is a small outlined button in the sidebar, under a similar-sounding text item, "Switch one on". `10-proposal-light`: the seven steps ("Research what exists before choosing", "Build one item at a time") sound like a generic template until you open a small gray "From 2 timeline entries" line. The counts also disagree: step 2 says "came back to this 2 times" and "From 4 timeline entries".
Fix: give it its own card: "See how you worked on this project". Print the first matching entry and its date under each step. Show one count only.

## Will look wrong on the projector

**11. Connect page: the Copy button covers the command, and the command points at a different notebook.** `15-connect` light and dark: the path reads "CS596/F" and then the button sits on it. The last card says the data is in one folder but "by default, connected AIs use ~/.project-notebook", and the commands shown do not set the folder. Following this page as written connects the AI to a different notebook from the one on screen, so "Check that it works" would probably fail. Nothing shows whether an AI is connected. ChatGPT is in the pitch and missing here.
Fix: reserve space for the button, add the folder variable to the commands when it is not the default, add "Last seen: Claude Code, 2 minutes ago", and add one line for ChatGPT that says "use Import".

**12. Raw paths and a course number mismatch on screen.** `01-projects-light`: the first screen of the talk shows `/var/folders/tz/xgqlrfxj14j...` in its subtitle (the demo copy will show a home folder path instead). `15` shows the owner's username and "School/CS596" in both commands, while the project is called "CS 598 Final Project". `06` shows "i_a25b4cd3" in the breadcrumb and `13` shows "Entry id e_4575ea8d".
Fix: replace the path on `01` with "Saved on this computer" plus a link to the Connect page. Drop the ids. Check the course number.

**13. Color and underline do not tell you what is clickable.** Blue "From research" (`08`, `09`) looks exactly like a link and appears to be a tag. Green bold text is sometimes a control ("Start a project", "Switch one on", "Draft one from a web page", "ChatGPT") and sometimes plain text ("3 new, with evidence and no conflicts"). "Start a project" is green on `01` and gray on `16`. Gray plain text is sometimes a date and sometimes a button ("Keep both", "Reject", "Discard", "Remove"). "Show 2 more" looks like a caption.
Fix: three rules. Links are underlined. Anything that opens in place has a chevron. Every action has a visible border. Tags become gray chips.

**14. "High confidence" reads as the app vouching for a wrong fact.** `06`, `07`: the wrong date starts with "High confidence." That rating came from ChatGPT. The rest prints raw values: "Says it learned this from: user said," and "learned this from: unknown".
Fix: "ChatGPT says it is sure. Source it gave: an earlier chat." If there is no source: "ChatGPT gave no source."

**15. Edges vanish.** Button and input borders measure 1.3:1 in both themes. Card against page is 1.09:1 fill and 1.2:1 border in light. In dark, page, card, "In your notebook" box and code blocks are four near-blacks between 1.09 and 1.17:1, and the amber conflict box is only 1.17:1 against its card (`07-review-dark`). Dark mode will project as one black sheet.
Fix: present in light. Darken borders to at least 2:1 on cards and 3:1 on buttons and inputs. Put a 4px solid amber edge on the conflicting box.

**16. Import page is in the wrong order.** `05-import-light`: the first step (get a prompt to give the AI) is three bare words in the sidebar, "ChatGPT / Claude / Gemini", with no sign of what clicking does. The main box shows JSON as its hint, at 3.9:1. Codex is in the pitch and not listed. "Nothing is added yet." next to the button reads like a status or an error. The file picker is the unstyled browser control. The result page is titled "Export from ChatGPT" under a tab called "Import".
Fix: number the page 1 "Copy this prompt", 2 "Paste the answer", 3 "Check it". Hint: "Paste what the AI replied". Title: "Import from ChatGPT".

**17. Timeline groups everything under one wrong date.** `03-timeline-light`: one heading, "Nov 30", covers all 25 rows, including events dated Nov 1, 24 and 29 and deadlines in December. "Keep the notebook in local files" is Nov 28 on `02` and undated under Nov 30 here. There are no times of day, so "newest first" cannot be checked. "Nothing is ever deleted" is an alarming line in a privacy pitch, and `15` tells you that you can delete it.
Fix: group by the date shown on the entry, add the time recorded, and say "Edits keep the old version."

**18. Workflow page has no way to switch the workflow on.** `08` promises "Ways of working you can switch on for a project." `09-workflow-light` offers only "Tweak". The switch is on the project page. On `08` the active workflow is second in the grid, marked only by small text, "On for 1 project".
Fix: a filled "Use in a project" button on `09`. Active workflows first on `08`, with a filled "On" chip.

**19. One decision, too many words for it.** `10`, `09`, `02`, `12`: Keep, approve, switch on, in use, pending, draft, waiting, Tweak first, Save new version. The script says saving a tweak also switches it on, and no label says so. "Use when: A project shaped like this one. Edit this line to say what kind." is an instruction shown as content.
Fix: use Draft, Approved and On everywhere. Buttons: "Approve and switch on", "Edit first", "Discard". In edit mode for a draft: "Save and switch on".

**20. Tweak page hides its point.** `12-tweak-light`: four metadata fields fill the first screen. Steps start at 575px and Save is at 1,020px, about 200px lower again for the seven-step draft used in the demo. "Left: what to do. Right: how you know it is done." replaces column headings and is wrong on `12-tweak-phone`, where the boxes are stacked. Boxes hold one line in a two-line space.
Fix: steps first, metadata collapsed, a sticky Save bar, and a real label on each column or box.

## Rough edges

**21. Diff step numbers make no sense.** `11-diff-light`: the left column reads Step 1, 1, 3, 4, 2, 3, 6, 4. "Pick the highest-priority feature" and "Pick one feature" have the same "Done when" and are not paired, and neither are the two Commit steps. The page title does not name the workflow. Red and green are the only signal.
Fix: put the number inside each cell, pair steps with the same "Done when", and label rows "removed", "changed" or "added".

**22. Wrapping wastes the card.** `02-project-light`: entry text stops about 110px short of the card edge and leaves one word on line two ("demo", "today.", "project."), while "Why" lines run wider. `02-project-phone`: the date column squeezes the deadline into five short lines with empty space on the right.
Fix: remove the width cap on entry text, and stack the date above the text under 600px.

**23. Rows that look dead.** `02` and `14-search-light`: entries show no edit, history or link, although `03` has "history" on each one. In `14` a result cannot be opened, the matched word is not marked, and "Why" and the author sit under the type column instead of under the text. "Add an entry" is at the very bottom of a 2,642px page.
Fix: make each row a link to its entry with a visible chevron, indent `14` to the text column, and move "Add an entry" beside the tabs.

**24. Two sparse first screens and an off-pattern entry page.** `01-projects-light`: two cards at the left, an empty third column and an empty lower half, with "Start a project" as bare text. It is the first thing the class sees and does not show the idea. `13-entry-light` has no page title, repeats "Status" twice and has no Cancel. `16` says "Start one below" in a nearly invisible dashed box (1.2:1), directly above a form that is already open.
Fix: two wide cards on `01`, each with the author chips and the next deadline in large text. Add a title on `13`. Drop the dashed box on `16` and lead with the form.

**25. Workflows page has two search boxes and an unlabeled filter for six cards.** `08-workflows-light`: a full-width filter, a type menu and a Filter button sit above six cards, under a header that also has Search. "Draft one from a web page" is hidden below the grid, although "Write one" is top right. Names such as "Context habits for long work" do not say what they do.
Fix: remove the filter row until there are more than 12 workflows, and put both create actions together top right.

## Keep these

1. The side-by-side conflict layout (`07`): notebook on the left, AI on the right. It only needs bigger dates.
2. Risky items listed one by one and safe ones collapsed into a group (`07`). This is the right review pattern.
3. "What an AI sees" (`04`): showing the exact text is the most convincing trust screen in the app.
4. Every workflow step with a "Done when" line, and the numbered step list (`09`, `10`).
5. Calm visual base: one green, serif titles, short plain sentences, the nav badge, and "Saving makes a new version. Version 2 stays, and you can switch back."
