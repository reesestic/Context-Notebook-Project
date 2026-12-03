# Project Notebook presentation outline

Working title: Project Notebook. The final title is undecided.

## Slide sequence

| Time | Slide | Content |
| --- | --- | --- |
| 0:00–1:00 | The handoff problem | Explain what a receiving agent needs to pick up a task: a prior decision and enough context to act on it. |
| 1:00–2:15 | Current prototype | Summarize the local Claude Code and Codex MCP evidence reported in the project handoff. |
| 2:15–5:15 | Local handoff demo | Show a fresh session in the second agent retrieving one decision and using it to continue a small task. |
| 5:15–7:00 | Comparison and limitations | Present the same-repo `AGENTS.md` comparison and the scope of the measurements. |
| 7:00–8:00 | Future work | Validate cross-device sync after implementation and repeat the comparison on more handoffs before claiming broader benefits. |
| 8:00–13:00 | Q&A | Allow five minutes for questions. |

## Demo and rehearsal

Before presenting, rehearse on one machine using the local Claude Code and Codex MCP setups in a disposable demo environment outside the receiving workspace and its persistent handoff memory. Have one agent record a simple decision, such as where a sample report belongs. Start a fresh session in the other agent, give it the task without revealing the decision, and ask it to retrieve the decision and apply it. Check that both the retrieved decision and the resulting action match the original, and time the full sequence against the three-minute slot.

Use the live flow if the rehearsal succeeds within the slot. Save a short capture of a successful rehearsal as a fallback and identify it as recorded if used. If the rehearsal cannot establish the full flow, use the slot to explain the documented local evidence and the gap in validation.

## Evidence and limitations

- **Verified current evidence.** The project handoff reports local Claude Code and Codex MCP evidence. The measured same-repo comparison with `AGENTS.md` tied on recall. The notebook used more tokens and more receiving-session time.
- **Limitations.** The handoff provides no numerical results or raw run logs. The single same-repo comparison supports only the reported result for that comparison. Cross-device sync is unimplemented and untested. The proposed live sequence still requires rehearsal.
- **Future work.** Implement and test cross-device sync, and repeat the comparison across additional representative handoffs.

Source: [Project handoff](HANDOFF.md).
