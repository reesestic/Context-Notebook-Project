# Run budget and credit policy

## Local dry validation

- Live model invocations: **0**.
- Validate task/gold/run schemas, deterministic graders, aggregation, resumed-session token deltas, and chart generation with stubbed or recorded fixture events.
- Dry records must be labeled `dry_run` and excluded from empirical effect estimates.
- The deterministic context sweep may read synthetic fixtures and build isolated local Notebook databases. It makes zero provider calls and reports fact-pattern visibility only, not task performance.
- No product behavior changes during this stage.
- The first implementation run is local fixture replay only: it must not launch Claude, Codex, or any other model.

## Proposed first live pilot (not run)

Ceiling: **42 model invocations** across both protocols, including source sessions, receiving sessions, follow-ups, and any infrastructure retries.

- Three existing synthetic development scenarios × four primary conditions.
- Controlled retrieval: 12 fresh receiving sessions. End-to-end memory creation: 12 source plus 12 fresh receiving sessions. Nominal total: 36 calls.
- Up to six remaining calls are reserved for follow-ups or documented infrastructure recovery. If the cap is reached, stop and report incomplete cells.
- This pilot does not cover the complete six-task battery. A separate cap must be approved for the frozen six-task comparison; do not imply the pilot covers every student-work scenario.
- The first pilot is descriptive. Expand to more task scenarios only after inspecting the raw logs, quality failures, and provider usage.
- A post-change comparison needs its own separately declared cap and must reuse the frozen final task set. Do not silently reuse or expand the 42-call ceiling.
- The proposed live budget is a ceiling for planning, not authorization. No provider call should occur without a later explicit user request.

## Cost fields

- Store provider-reported dollars as `provider_reported`; never infer these from a CLI subscription.
- Store token-price calculations as `list_price_estimate`, together with model, date, and input/cache/output rates.
- Use `unavailable` or `subscription_unallocated` when no comparable run-level cost exists.
- Do not start live runs until the user explicitly asks to spend the declared budget. No credentials, account identifiers, or secrets belong in the repository logs.
