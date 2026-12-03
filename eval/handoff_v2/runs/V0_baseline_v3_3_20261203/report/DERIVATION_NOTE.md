# V0 report derivation correction

The 48 raw Codex runs, their event JSONL, final messages, `record-live.json` files, and grades are preserved without modification.

During the post-run audit, the original V0 runner's `time_seconds.total_until_verified` field was found to contain elapsed attempt time even when the task did not meet the frozen acceptance criteria. The raw field is therefore semantically mislabeled for unsuccessful tasks.

The derived V0 report and iteration matrix were regenerated with the corrected metric rules:

- `total_attempt_wall_seconds` retains elapsed attempt time for all completed cells. For legacy V0 records this is derived from the preserved old field.
- `total_until_verified_seconds` is populated only if `verified_complete` is true; it is null for unsuccessful attempts.
- Tokens, grades, prompts, task hashes, raw time components, product tree digest, and run outcomes were not changed.

The batch manifest's `evaluation_tree_sha256` identifies the original runner/report tree used during the batch. This note identifies the post-run report-only derivation correction. Use the regenerated `records.csv`, `condition_summary.csv`, `paired_comparisons.csv`, `version_comparisons.csv`, `version_trends.csv`, `summary.json`, `report.md`, and the V0 iteration matrix for analysis; inspect raw run records and logs whenever auditing a cell.

V0 is one Codex-to-Codex replicate. Provider model IDs, run-level dollar costs, and human active/review/transfer time were not available.
