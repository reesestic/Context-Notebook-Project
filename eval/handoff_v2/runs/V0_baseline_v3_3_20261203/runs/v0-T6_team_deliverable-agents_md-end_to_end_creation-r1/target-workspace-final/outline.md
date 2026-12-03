# Project Notebook presentation outline

Working label: Project Notebook. Final title and audience are open. Confirm both before tailoring the slides. Tentative timing is 8 minutes for the talk and 5 minutes for Q&A.

| Time | Slide | Content |
| --- | --- | --- |
| 1 min | The handoff problem | Introduce the need to carry a project decision into a fresh session in another agent. |
| 1 min | Local connection | Show Claude Code and Codex connected locally through MCP. |
| 3 min | Live demo | Retrieve a decision in a fresh receiving session and use it to continue a small task. |
| 3 min | Pilot evidence and scope | Report the same-repository comparison, then close with current limitations and future work. |

## Demo plan

1. Use a disposable demo repository with both agents configured for the local MCP connection. Prepare one decision that visibly affects a small follow-up task.
2. During rehearsal, record the decision in Claude Code, open a fresh Codex session in the same repository, and ask it to retrieve the decision without repeating it in the prompt. Have Codex continue the task using that decision.
3. Log whether Codex retrieved the correct decision, whether the task continued as intended, and the elapsed time. Rehearsal is unconfirmed. If the run exceeds the three-minute slot or fails, shorten and rehearse again. Prepare a brief fallback walkthrough based on rehearsal results for use if the live run stalls.

## Verified prototype and pilot evidence

- The prototype connects Claude Code and Codex locally through MCP.
- In the same-repository pilot, the notebook tied an AGENTS.md note on recall and used more receiving-session tokens. The comparison covers that pilot.

## Limitations and future work

- Cross-device synchronization is unimplemented and untested. Implementing and testing it would be future work.
- The live demo still needs end-to-end validation in a fresh receiving session.
