# Project Notebook presentation outline

Working label only. The final presentation title is undecided.

| Time | Slide | What to show |
|---|---|---|
| 0:00–1:00 | The handoff problem | A fresh agent session needs the prior decision and its rationale to continue a task. |
| 1:00–2:00 | Current prototype | Summarize the handoff's local MCP evidence for Claude Code and Codex. |
| 2:00–5:00 | Live demo | Record a decision, retrieve it in a fresh session in the other agent, and use it to continue the task. |
| 5:00–7:00 | Evidence and limitations | The measured same-repo `AGENTS.md` comparison tied on recall. The notebook used more tokens and more receiving-session time in that comparison. |
| 7:00–8:00 | Current scope and future work | Recap the local evidence. Identify cross-device sync as future work with implementation and testing still pending. |
| 8:00–13:00 | Q&A | Reserve five minutes for audience questions. |

## Demo plan and validation

Use a separate local demo project with both clients configured for the same notebook. In one agent, record a short decision with a specific rationale. Open a fresh session in the other agent, give it the project name and a continuation task, and have it retrieve the decision and apply it. Keep the decision and rationale out of the receiving prompt so the audience can see what the session recovered from the notebook.

Before presenting, rehearse the full sequence. Check that the receiving agent retrieves the correct decision and rationale, applies them to the task, and completes the demo within three minutes. Capture the verified run as a fallback if the live demo stalls. The handoff establishes local MCP evidence for both clients, while this end-to-end demo still needs validation.

## Evidence and limitations

- **Verified current scope.** The handoff reports local MCP evidence in Claude Code and Codex.
- **Measured trade-off.** Recall tied in the same-repo comparison. The notebook used more tokens and more receiving-session time. Keep the result scoped to that comparison.
- **Future work.** Cross-device sync is unimplemented and untested.
