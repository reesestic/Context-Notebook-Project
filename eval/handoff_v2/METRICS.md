# Metric definitions and record contract

Canonical raw-record format: [`schemas/run.schema.json`](schemas/run.schema.json). Every cell has a run record, including incomplete runs; missing values stay `null`. CSV exports are derived from raw JSON, not edited by hand.

## Outcomes

| Measure | Required value | Rule |
|---|---|---|
| Verified completion | Boolean and critical checks/facts passed ÷ total | True only if critical facts/checks pass with no false claim or cross-project leak. Preserve initial and final grade. |
| Fact quality | Correct, wrong, unknown, total | Unknown is distinct from wrong. Unknown counts as acceptable only for a fact marked unanswerable in the frozen key. |
| Task checks | Passed, total, plus check-level output | Deterministic, read-only, safe checks on declared output files. No generated code execution. |
| False claims / leakage | Counts and matching evidence | Scan forbidden claims and cross-project canaries only in declared deliverables. |
| Follow-up burden | Turns, tokens, words, time and cost | Continue in the same receiver session; preserve cumulative-counter deltas and every user correction. |

## Usage and effort measures

**Tokens.** Capture source, target, and resumed follow-up input, cached input, and output separately. Cached input is a subset of input and must not be added twice. Record provider/model/version, CLI version, turn counts, counter scope (`per_turn`, `per_session`, `cumulative_session`, `unknown`), tool/MCP calls, and extraction source. If cumulative, `followup_delta = after_resume - before_resume`; if a counter resets, falls, or is unavailable, set delta null and record why. Source and target totals remain separate; total only when required phases have comparable observed counters.

**Words.** Count user-authored source instructions, initial receiver instructions, follow-ups, and corrections with the canonical Unicode word counter. Define `initial_handoff` as the user's instruction text excluding any pasted source-agent payload. Track a manually pasted payload separately because it may be model-authored. The report therefore has both **user-authored words** and **prompt words**, where prompt words = user-authored words + pasted handoff payload words. Record model-authored handoff words, copied payload words, and payload tokens in `handoff_artifact`; these are not user-authored word counts. Record transfer step count. Do not double-count the copied block in the user-authored prompt field.

**Time.** Record model wall time by phase; one-time setup; total attempt wall time through the final response; time to verified completion; human active time; and human authoring, review, transfer, and correction time separately. `total_attempt_wall_seconds` is valid for completed and unsuccessful tasks. `total_until_verified_seconds` is populated only when the frozen acceptance criteria pass; failed or incomplete tasks remain null. Human times are active labor, not elapsed model time. When both total and components are measured, preserve both and note the timing method.

**Cost.** Provider-reported dollars are actual only when the provider reports comparable run-level values. Keep them by source/target/follow-up phase. Rate-card estimates are a separate set of fields with model, date, ID, uncached input, cached input, output rates and formula. For subscription-based CLI sessions without measured dollars use `subscription_unallocated`; when usage or price is unavailable use `unavailable`. Never write an estimate into provider-reported fields or interpret unknown as zero.

## Context and reproducibility

Record task ID/version, implementation version V0–V4, product code SHA, evaluation/harness SHA, prompt/task/gold hashes, condition, protocol, replicate, pair/run/batch IDs, run time, source/target provider and model versions, workspace scale/file count/text bytes/available token estimate, estimator ID, supplied context tokens/tokenizer, context policy/budget, relevant tokens/item IDs, retrieval/MCP calls, DB/worktree isolation paths, raw log and grader output paths, status/failure reason. Do not put secrets or personal chat content in the tree.

`repository_text_bytes` and estimated available tokens describe local fixture contents; provider-reported prompt tokens describe actual session usage. They are different measures. The current product's local token estimator is not a provider tokenizer.

## Aggregation and charts later

The report exports `records.csv`, `condition_summary.csv`, `paired_comparisons.csv`, `version_comparisons.csv`, `version_trends.csv`, `summary.json` and `report.md`. `version_trends.csv` is ready for the requested visual grammar: implementation V0–V4 on x, four conditions as separate series. Keep quality, input/cached/output tokens, model time, human time, user words, provider dollars, and estimated dollars as separate charts. Split controlled retrieval from end-to-end creation; retain per-task rows/small multiples. Final presentation styling is intentionally not part of this setup.

Always publish denominator/coverage counts with averages. Keep development, dry, pilot, and frozen-final runs separate. No composite efficiency score. An efficiency win requires quality maintained and a lower predeclared total; show negative findings, uncertainty, unsupported metrics, and per-task exceptions.
