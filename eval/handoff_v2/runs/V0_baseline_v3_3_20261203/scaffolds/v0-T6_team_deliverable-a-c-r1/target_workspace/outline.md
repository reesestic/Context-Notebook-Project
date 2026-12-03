# Project Notebook presentation outline

Working title: Project Notebook. Final title undecided.

## Slide sequence

| Time | Slide | Talking point |
| --- | --- | --- |
| 0:00–0:50 | The handoff problem | Frame the question: can a fresh coding-agent session recover a prior decision and act on it? |
| 0:50–2:00 | What exists today | The handoff reports local MCP evidence for Claude Code and Codex. Keep the scope to a local setup. |
| 2:00–5:00 | Live demo | Record one decision in Claude Code, retrieve it in a fresh Codex session, and apply it to a small task. |
| 5:00–6:30 | Measured comparison | In the same-repo comparison with `AGENTS.md`, recall tied. The notebook used more tokens and more receiving-session time. |
| 6:30–8:00 | Limits and next work | Cross-device sync is unimplemented and untested. Present the demo rehearsal outcome and propose what to test next. |
| 8:00–13:00 | Q&A | Allow five minutes for questions. |

## Demo and rehearsal

Use a disposable local setup for the rehearsal and live demo. Configure both agents to use the same local notebook and prepare a small scratch task with a decision that changes the result, such as an agreed output filename.

1. In Claude Code, record the decision and a one-line rationale (45 seconds).
2. Open a fresh Codex session with only a neutral task prompt. Ask it to retrieve the prior decision and state the choice and rationale (60 seconds).
3. Ask Codex to continue the scratch task. Show that the output follows the retrieved decision (45 seconds).
4. Reserve 30 seconds for startup or tool latency.

Before presenting, rehearse the full sequence from a clean receiver session. Check that the decision and rationale are recovered without revealing them in the prompt, verify the resulting output, and time the run. Capture a successful rehearsal for playback if the live run stalls. If rehearsal fails, show the documented local MCP evidence and report the step that failed.

## Evidence and limitations

- **Verified current evidence.** The project handoff reports local MCP evidence for Claude Code and Codex. The measured same-repo comparison tied on recall, with higher token use and longer receiving-session time for the notebook. The handoff supplies no numeric measurements.
- **Pending validation.** The fresh-session demo is a proposed sequence. Validate it end to end before presenting.
- **Future work.** Cross-device sync would require implementation and testing. Broader comparisons would be needed to assess recall, token use, and receiving-session time beyond the measured same-repo case.
