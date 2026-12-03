# Handoff v2 run report

- Raw records found: 1
- Completed empirical measurements: 0
- Live attempts retained: 0
- Dry records excluded: 1
- Timeout/infrastructure records excluded from effect averages: 0

Dry records and fixture counters are never included in empirical estimates. Failed provider or infrastructure runs remain in raw exports and attempt counts, but do not count as zero quality or zero resource use.

## Condition summaries

| Version | Protocol | Method | Attempts | Completed | Verified complete | Mean input tokens | Mean output tokens | Model seconds | Human seconds | User-authored words | Prompt words | Provider USD | Estimated USD |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| — | — | — | 0 | — | — | — | — | — | — | — | — |

No empirical records are present. This is expected for fixture-only dry validation.

## Paired contrasts

| Version | Batch | Protocol | Task | Contrast | Quality Δ | Input tokens Δ | Output tokens Δ | Model seconds Δ | User-authored words Δ | Prompt words Δ | Provider USD Δ | Estimate USD Δ | Status |
|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| — | — | — | — | — | — | — | — | — | — | — | — | — | No complete empirical pairs |

## Interpretation limits

- Review raw `records.csv` and per-task `version_comparisons.csv`; null means unmeasured, never zero.
- Controlled retrieval and end-to-end memory creation are separate.
- Input and cached-input tokens are separate views; cached input is a subset of input.
- Provider-reported dollars and dated rate-card estimates are separate measures and charts.
- Break-even uses paired end-to-end source and receiving phase costs only.
- Version trend lines use V0–V4 as the x-axis and the four handoff methods as series; missing versions remain gaps.
- Efficiency wins require maintained verified quality and lower predeclared resource totals; there is no composite score.

## Version trends

Controlled retrieval — completion:

![Controlled retrieval completion by version](charts/version_trends/controlled_retrieval/all/quality.svg)

Controlled retrieval — input tokens:

![Controlled retrieval tokens by version](charts/version_trends/controlled_retrieval/all/input_tokens.svg)

End-to-end creation — completion:

![End-to-end completion by version](charts/version_trends/end_to_end_creation/all/quality.svg)

End-to-end creation — input tokens:

![End-to-end tokens by version](charts/version_trends/end_to_end_creation/all/input_tokens.svg)

The `charts/version_trends/<protocol>/<task_id>/` folders contain the same metric set per task. Each implementation version also has a method-comparison chart set under `charts/<protocol>/<version>/`.


## Evaluation stage and validity

- Development or task-design records retained but excluded from primary summaries: 0.
- Frozen-final attempts with protocol violations: 0.
- Only records tagged `run_stage=frozen_final`, completed, and free of protocol violations enter effect and resource averages.
- All sessions in this run set are Codex-to-Codex. These data do not establish cross-provider handoff performance.
- The pasted-summary condition is an automated copy proxy. Human review, typing, transfer time, and active time are not measured.
- Notebook retrieved-context tokens use the Project Notebook estimator; provider input/cached/output tokens remain separate measurements.

## Memory-only fact recall

This measures answer-key facts explicitly unavailable from the receiver prompt/workspace before handoff. UNKNOWN is not recall.

| Version | Protocol | Method | Attempts | Completed | Memory-only recall | Protocol violations |
|---|---|---|---:|---:|---:|---:|

## Memory-only recall trend

![Controlled retrieval memory-only fact recall](charts/version_trends/controlled_retrieval/all/memory_only_recall.svg)

![End-to-end memory-only fact recall](charts/version_trends/end_to_end_creation/all/memory_only_recall.svg)
