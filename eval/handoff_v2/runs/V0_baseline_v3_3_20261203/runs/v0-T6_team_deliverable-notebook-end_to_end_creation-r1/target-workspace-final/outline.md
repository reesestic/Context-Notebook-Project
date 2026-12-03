# Project Notebook presentation outline

Draft for a classroom audience. Confirm who will attend, the final title, and the tentative slot of 8 minutes for the talk plus 5 minutes for Q&A.

## Slide sequence

| Slide | Time | Content |
| --- | --- | --- |
| 1. The handoff problem | 1 min | A fresh agent session needs to recover a prior project decision and apply it to its next task. |
| 2. Local prototype | 1 min | Show Claude Code and Codex connecting locally to Project Notebook over MCP. |
| 3. One decision across two sessions | 3 min | Show the sender recording a decision, the receiver retrieving it, and the decision shaping a small task. Use rehearsal screenshots if the live run is unready or stalls. |
| 4. Pilot evidence and scope | 2 min | In the same-repository pilot, Project Notebook tied an `AGENTS.md` note on recall and used more receiving-session tokens. |
| 5. Takeaway and future work | 1 min | Recap the local workflow and the pilot result. Identify cross-device implementation and testing as future work. |

## Demo and rehearsal

Rehearse on one machine in a disposable demo project with two fresh agent sessions. Spend about one minute each recording a decision in Claude Code, retrieving it in Codex without pasting it into the receiving prompt, and applying it to a small task with a visible result. For example, record a heading convention and ask the receiver to draft a short note that follows it.

Pass if the receiver accurately retrieves and applies the decision within three minutes. Record pass/fail and elapsed time, and capture screenshots of each step. Use the screenshots if the rehearsal succeeds but the live demo stalls or exceeds the time budget. If rehearsal does not produce a successful run, walk through the intended flow and state its validation status.

## Evidence and limitations

- **Current capability reported in the handoff.** The prototype connects Claude Code and Codex locally over MCP.
- **Pilot evidence.** The recall tie and higher receiving-session token use apply to the same-repository comparison described in the handoff. Keep claims within that pilot's scope.
- **Pending validation.** The fresh-session rehearsal and its duration are unconfirmed.
- **Future work.** Cross-device sync is unimplemented and untested.

Source — project handoff summary, entry `e_e9f811e5`, version 2.
