# Run budget and credit policy

## Current setup and authorization status

- The user authorized the six-task/four-method/both-protocol V0 matrix and the evidence-driven V1 checkpoint iteration. V0 is complete at 48/48 cells; two earlier T1 development-only Codex smokes remain excluded from primary results.
- The user authorized all six tasks, four comparison methods, and both protocols. Use the installed Codex CLI only and label the actual direction Codex-to-Codex. This cannot establish cross-provider portability.
- The measured product snapshot is based on `389adc46c105bf683c821ecda7deae7a7eadd01d` plus an uncommitted Windows `mirror.py` file-lock compatibility patch. Every run records the exact product tree digest and dirty status; do not describe it as a pristine checkout.
- The live Codex runner, isolated Notebook MCP path, dry matrix, isolated DB, accounting, graders, and reports passed. T1 pilots remain development-only. The V0 batch had 0 infrastructure failures and 0 protocol violations.

## Full comparison size

One unreplicated version uses all six tasks, four methods, and two distinct protocols:

| Protocol | Cells | Sessions per cell | Sessions |
|---|---:|---:|---:|
| Controlled retrieval | 6 × 4 = 24 | 1 fresh receiver | 24 |
| End-to-end memory creation | 6 × 4 = 24 | 1 source + 1 receiver | 48 |
| **Per version** | **48 comparison cells** | | **72 sessions** |
| **V0–V4 full sequence** | **240 cells** | | **360 sessions** |

These are floor counts before replicates, follow-up conversations, or documented infrastructure retries. A follow-up executed as a separate ephemeral Codex invocation adds one invocation; do not label it a resumed same-session delta unless resume behavior is verified. If two provider directions are balanced for each task/method/protocol, plan additional cells explicitly rather than silently changing this matrix.

V0 used one replicate per cell across the same six tasks, four methods, and two protocols; results are descriptive, not statistically general. Future versions reuse the same frozen task set, methods, graders, and protocols, with bridge runs if any task changes. Any reduced or interrupted matrix must be labeled incomplete.

## Current measurement limits

User authorization covers the planned one-replicate V0 matrix and the V1 iteration after baseline analysis. The exact source/receiver model ID and dollar cost are not exposed by the current Codex CLI event stream; do not fabricate either. No Claude or Gemini CLI is available in this run environment. The live runner records fresh client sessions and stops short of claiming same-session continuation. Keep retries limited to documented infrastructure errors with both attempts retained. If the initial quality is incomplete, any correction is counted separately; ephemeral sessions are not reported as resumed sessions.

## Cost accounting

- Provider-reported dollars are actual only when the provider exposes them for that run and phase.
- Token-price calculations are estimates; store model, date, rate-card ID, input/cached/output rates and formulas.
- Subscription use without run-level dollars is `subscription_unallocated`, not $0.
- Unknown or incomparable cost is `unavailable`; keep it out of dollar savings claims.
- Never store API keys, account IDs, auth state, or sensitive chat history in this research tree.
