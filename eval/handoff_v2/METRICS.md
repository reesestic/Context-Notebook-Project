# Metric definitions

The record format is [`schemas/run.schema.json`](schemas/run.schema.json). A run record keeps phase measurements separate; summaries must preserve unknown values rather than silently treat them as zero.

## Resource measures

| Field | Unit | Rule |
| --- | --- | --- |
| `tokens.source_*` | provider-reported tokens | Source-session usage, including memory creation and edits. |
| `tokens.target_*` | provider-reported tokens | Receiving-session usage before follow-up. |
| `tokens.followup_*_delta` | provider-reported tokens | Extra usage to reach the same acceptance criteria after the initial handoff. |
| `time_seconds.setup/source/target/followup` | seconds | Wall time by phase; `total_until_verified` ends only at verified completion. |
| `time_seconds.human_active` | seconds | Human active work, excluding unattended model wall time. |
| `user_words.*` | words | User-authored instructions and corrections, counted by Unicode word tokens; model text is excluded. Manual transfer steps are separate. |
| `memory_operations.*` | operation counts | Count created/updated notebook entries or repo-note artifacts and review actions; unavailable counts remain null. |
| `cost.*_provider_reported_usd` | USD | Dollars reported by the provider for that phase. Never infer from subscription access. |
| `cost.*_estimated_usd` | USD estimate | Calculated only with a recorded model-specific, dated rate card. Never presented as actual spend. |
| `experimental_factors.*` | mixed | Workspace scale, available text, context policy/budget, actual supplied context tokens, selected item IDs, relevance, and the tokenizer for each token count. |

Cached input is a subset of input, not an additional token category. For cumulative-session counters, a resumed-session delta is `after_resume - before_resume`; if counters reset, decrease, or are unavailable, the delta is null. Per-turn and per-session values use the resumed phase's reported value directly only when the provider report is known to isolate that phase. Unknown scope remains null.

Use per-run and per-phase values before condition averages. Report denominators and missing coverage. A resource total is comparable only when all required phases are measured under the same basis. Provider-reported dollars and rate-card estimates must remain separate. Dry fixtures validate accounting code only and are excluded from empirical summaries.

## Quality measures

Facts are graded against evaluator-only accepted patterns. For answerable facts, a blank or `UNKNOWN` answer is unknown; a non-matching assertion is wrong. For an unanswerable fact, an accepted `UNKNOWN` response is correct. Acceptance checks run deterministic, read-only checks against the isolated output workspace. The grader never executes model-generated programs. `verified_complete` is true only when every critical fact/check passes and no forbidden claim or cross-project canary is found.

## Efficiency decision

Compare conditions on the same task and protocol mode. Report task-quality difference alongside each resource difference. Claim an efficiency improvement only when verified quality is maintained and the predeclared total resource measure is lower with adequate measurement coverage. Show mixed and negative results explicitly.
