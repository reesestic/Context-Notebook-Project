# Project Notebook presentation outline

Working title: Project Notebook — Picking up a project in a fresh agent session

Tentative timing is 8 minutes plus 5 minutes of Q&A. Confirm the timing, audience, and final title before presenting.

| Slide | Time | Content |
| --- | ---: | --- |
| 1. The handoff problem | 1 min | Show how a project decision can be lost when work moves to a fresh agent session. |
| 2. The local prototype | 1 min | Explain Model Context Protocol (MCP) as the interface agents use to access notebook tools. Introduce the reported working local connection between Claude Code and Codex. |
| 3. One decision, two sessions | 4 min | Record a decision in the first agent, retrieve it in the second, and show how it changes a small task. |
| 4. Pilot evidence and limitations | 2 min | Present the same-repository recall and token results, then cover the remaining validation. |

## Demo and readiness

- Rehearse with fresh Claude Code and Codex sessions on the same machine and repository. Use a disposable demo project and a simple decision, such as formatting dates as YYYY-MM-DD in a sample report.
- Record the decision in Claude Code. In Codex, ask it to retrieve the project's formatting decision and update the sample report without giving it the decision in the prompt. Show the retrieved decision and the resulting edit.
- Time the entire run. Record whether Codex retrieves the decision and applies it correctly. Use the live demo if the rehearsal succeeds within four minutes. If it runs long, show excerpts from a successful rehearsal. If it fails, use the setup slide to explain the intended workflow and report which step failed.

## Current evidence

The project brief, as summarized in [HANDOFF.md](HANDOFF.md), reports a working local MCP connection between Claude Code and Codex. In the same-repository pilot, Project Notebook tied an `AGENTS.md` note on recall and used more receiving-session tokens. End-to-end demo readiness remains unconfirmed.

## Future work

Validate the live demo with the timed rehearsal. Cross-device synchronization is unimplemented and untested. Any future sync claim requires an implementation and cross-device validation.
