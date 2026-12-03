# Handoff v2 run report

- Raw records found: 48
- Completed empirical measurements: 48
- Live attempts retained: 48
- Dry records excluded: 0
- Timeout/infrastructure records excluded from effect averages: 0

Dry records and fixture counters are never included in empirical estimates. Failed provider or infrastructure runs remain in raw exports and attempt counts, but do not count as zero quality or zero resource use.

Attempt wall time includes setup and model phases through the final response. Time to verified completion is null unless the frozen acceptance checks pass.

## Condition summaries

| Version | Protocol | Method | Attempts | Completed | Verified complete | Mean input tokens | Mean output tokens | Model seconds | Attempt wall seconds | Human seconds | User-authored words | Prompt words | Provider USD | Estimated USD |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| V0 | controlled_retrieval | Repo note | 6 | 6 | 0.0% | 84709.17 | 779.17 | 33.77 | 33.94 | — | 214.67 | 214.67 | — | — |
| V0 | controlled_retrieval | No memory | 6 | 6 | 0.0% | 90663.83 | 683.67 | 33.46 | 33.62 | — | 221.67 | 221.67 | — | — |
| V0 | controlled_retrieval | Notebook | 6 | 6 | 0.0% | 146200.67 | 900.33 | 40.25 | 40.46 | — | 221.67 | 221.67 | — | — |
| V0 | controlled_retrieval | Manual handoff | 6 | 6 | 16.7% | 96273.83 | 825.67 | 38.32 | 38.48 | — | 214.67 | 308.50 | — | — |
| V0 | end_to_end_creation | Repo note | 6 | 6 | 0.0% | 168006.17 | 1423.17 | 66.71 | 66.90 | — | 298.00 | 298.00 | — | — |
| V0 | end_to_end_creation | No memory | 6 | 6 | 0.0% | 149950.00 | 1045.17 | 54.05 | 54.22 | — | 299.00 | 299.00 | — | — |
| V0 | end_to_end_creation | Notebook | 6 | 6 | 16.7% | 299846.83 | 1690.33 | 78.31 | 78.51 | — | 324.00 | 324.00 | — | — |
| V0 | end_to_end_creation | Manual handoff | 6 | 6 | 0.0% | 177831.83 | 1376.67 | 66.78 | 66.96 | — | 298.00 | 453.00 | — | — |

## Paired contrasts

| Version | Batch | Protocol | Task | Contrast | Quality Δ | Input tokens Δ | Output tokens Δ | Model seconds Δ | User-authored words Δ | Prompt words Δ | Provider USD Δ | Estimate USD Δ | Status |
|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| V0 | V0_baseline_v3_3_20261203 | controlled_retrieval | T1_familiar_coding | notebook_vs_none | 0 | 54304.00 | 177.00 | 4.33 | 0.00 | 0.00 | — | — | paired |
| V0 | V0_baseline_v3_3_20261203 | controlled_retrieval | T1_familiar_coding | notebook_vs_agents_md | 0 | 78005.00 | 554.00 | 17.69 | 7.00 | 7.00 | — | — | paired |
| V0 | V0_baseline_v3_3_20261203 | controlled_retrieval | T1_familiar_coding | notebook_vs_pasted_summary | -1 | 78077.00 | 306.00 | 8.72 | 7.00 | -74.00 | — | — | paired |
| V0 | V0_baseline_v3_3_20261203 | controlled_retrieval | T2_unfamiliar_repo | notebook_vs_none | 0 | 39645.00 | 38.00 | 4.77 | 0.00 | 0.00 | — | — | paired |
| V0 | V0_baseline_v3_3_20261203 | controlled_retrieval | T2_unfamiliar_repo | notebook_vs_agents_md | 0 | 38142.00 | -72.00 | -2.48 | 7.00 | 7.00 | — | — | paired |
| V0 | V0_baseline_v3_3_20261203 | controlled_retrieval | T2_unfamiliar_repo | notebook_vs_pasted_summary | 0 | 40595.00 | 102.00 | 2.47 | 7.00 | -95.00 | — | — | paired |
| V0 | V0_baseline_v3_3_20261203 | controlled_retrieval | T3_new_project | notebook_vs_none | 0 | 62402.00 | 190.00 | -0.91 | 0.00 | 0.00 | — | — | paired |
| V0 | V0_baseline_v3_3_20261203 | controlled_retrieval | T3_new_project | notebook_vs_agents_md | 0 | 79808.00 | 121.00 | 6.30 | 7.00 | 7.00 | — | — | paired |
| V0 | V0_baseline_v3_3_20261203 | controlled_retrieval | T3_new_project | notebook_vs_pasted_summary | 0 | 61787.00 | 32.00 | 0.53 | 7.00 | -112.00 | — | — | paired |
| V0 | V0_baseline_v3_3_20261203 | controlled_retrieval | T4_project_switch | notebook_vs_none | 0 | 58133.00 | 172.00 | 7.79 | 0.00 | 0.00 | — | — | paired |
| V0 | V0_baseline_v3_3_20261203 | controlled_retrieval | T4_project_switch | notebook_vs_agents_md | 0 | 76227.00 | 135.00 | 11.68 | 7.00 | 7.00 | — | — | paired |
| V0 | V0_baseline_v3_3_20261203 | controlled_retrieval | T4_project_switch | notebook_vs_pasted_summary | 0 | 39379.00 | -65.00 | -0.07 | 7.00 | -75.00 | — | — | paired |
| V0 | V0_baseline_v3_3_20261203 | controlled_retrieval | T5_research | notebook_vs_none | 0 | 39926.00 | 229.00 | 6.33 | 0.00 | 0.00 | — | — | paired |
| V0 | V0_baseline_v3_3_20261203 | controlled_retrieval | T5_research | notebook_vs_agents_md | 0 | 38576.00 | 25.00 | 3.47 | 7.00 | 7.00 | — | — | paired |
| V0 | V0_baseline_v3_3_20261203 | controlled_retrieval | T5_research | notebook_vs_pasted_summary | 0 | 20407.00 | -26.00 | -7.22 | 7.00 | -80.00 | — | — | paired |
| V0 | V0_baseline_v3_3_20261203 | controlled_retrieval | T6_team_deliverable | notebook_vs_none | 0 | 78811.00 | 494.00 | 18.44 | 0.00 | 0.00 | — | — | paired |
| V0 | V0_baseline_v3_3_20261203 | controlled_retrieval | T6_team_deliverable | notebook_vs_agents_md | 0 | 58191.00 | -36.00 | 2.22 | 7.00 | 7.00 | — | — | paired |
| V0 | V0_baseline_v3_3_20261203 | controlled_retrieval | T6_team_deliverable | notebook_vs_pasted_summary | 0 | 59316.00 | 99.00 | 7.16 | 7.00 | -85.00 | — | — | paired |
| V0 | V0_baseline_v3_3_20261203 | end_to_end_creation | T1_familiar_coding | notebook_vs_none | 1 | 106093.00 | 278.00 | 19.77 | 25.00 | 25.00 | — | — | paired |
| V0 | V0_baseline_v3_3_20261203 | end_to_end_creation | T1_familiar_coding | notebook_vs_agents_md | 1 | 64955.00 | -13.00 | 2.07 | 26.00 | 26.00 | — | — | paired |
| V0 | V0_baseline_v3_3_20261203 | end_to_end_creation | T1_familiar_coding | notebook_vs_pasted_summary | 1 | 48614.00 | 173.00 | 6.02 | 26.00 | -101.00 | — | — | paired |
| V0 | V0_baseline_v3_3_20261203 | end_to_end_creation | T2_unfamiliar_repo | notebook_vs_none | 0 | 143687.00 | 643.00 | 18.38 | 25.00 | 25.00 | — | — | paired |
| V0 | V0_baseline_v3_3_20261203 | end_to_end_creation | T2_unfamiliar_repo | notebook_vs_agents_md | 0 | 104226.00 | 375.00 | -1.37 | 26.00 | 26.00 | — | — | paired |
| V0 | V0_baseline_v3_3_20261203 | end_to_end_creation | T2_unfamiliar_repo | notebook_vs_pasted_summary | 0 | 149035.00 | 488.00 | 17.04 | 26.00 | -92.00 | — | — | paired |
| V0 | V0_baseline_v3_3_20261203 | end_to_end_creation | T3_new_project | notebook_vs_none | 0 | 198467.00 | 1045.00 | 32.68 | 25.00 | 25.00 | — | — | paired |
| V0 | V0_baseline_v3_3_20261203 | end_to_end_creation | T3_new_project | notebook_vs_agents_md | 0 | 177092.00 | 286.00 | 13.44 | 26.00 | 26.00 | — | — | paired |
| V0 | V0_baseline_v3_3_20261203 | end_to_end_creation | T3_new_project | notebook_vs_pasted_summary | 0 | 178989.00 | 481.00 | 20.44 | 26.00 | -216.00 | — | — | paired |
| V0 | V0_baseline_v3_3_20261203 | end_to_end_creation | T4_project_switch | notebook_vs_none | 0 | 137835.00 | 436.00 | 21.47 | 25.00 | 25.00 | — | — | paired |
| V0 | V0_baseline_v3_3_20261203 | end_to_end_creation | T4_project_switch | notebook_vs_agents_md | 0 | 136395.00 | 180.00 | 13.57 | 26.00 | 26.00 | — | — | paired |
| V0 | V0_baseline_v3_3_20261203 | end_to_end_creation | T4_project_switch | notebook_vs_pasted_summary | 0 | 81779.00 | 131.00 | -0.33 | 26.00 | -47.00 | — | — | paired |
| V0 | V0_baseline_v3_3_20261203 | end_to_end_creation | T5_research | notebook_vs_none | 0 | 147764.00 | 737.00 | 23.95 | 25.00 | 25.00 | — | — | paired |
| V0 | V0_baseline_v3_3_20261203 | end_to_end_creation | T5_research | notebook_vs_agents_md | 0 | 145214.00 | 341.00 | 20.16 | 26.00 | 26.00 | — | — | paired |
| V0 | V0_baseline_v3_3_20261203 | end_to_end_creation | T5_research | notebook_vs_pasted_summary | 0 | 127620.00 | 288.00 | 12.44 | 26.00 | -153.00 | — | — | paired |
| V0 | V0_baseline_v3_3_20261203 | end_to_end_creation | T6_team_deliverable | notebook_vs_none | 0 | 165535.00 | 732.00 | 29.31 | 25.00 | 25.00 | — | — | paired |
| V0 | V0_baseline_v3_3_20261203 | end_to_end_creation | T6_team_deliverable | notebook_vs_agents_md | 0 | 163162.00 | 434.00 | 21.69 | 26.00 | 26.00 | — | — | paired |
| V0 | V0_baseline_v3_3_20261203 | end_to_end_creation | T6_team_deliverable | notebook_vs_pasted_summary | 0 | 146053.00 | 321.00 | 13.54 | 26.00 | -165.00 | — | — | paired |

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
| V0 | controlled_retrieval | Repo note | 6 | 6 | 70.3% | 0 |
| V0 | controlled_retrieval | No memory | 6 | 6 | 0.0% | 0 |
| V0 | controlled_retrieval | Notebook | 6 | 6 | 62.8% | 0 |
| V0 | controlled_retrieval | Manual handoff | 6 | 6 | 71.7% | 0 |
| V0 | end_to_end_creation | Repo note | 6 | 6 | 21.9% | 0 |
| V0 | end_to_end_creation | No memory | 6 | 6 | 0.0% | 0 |
| V0 | end_to_end_creation | Notebook | 6 | 6 | 34.4% | 0 |
| V0 | end_to_end_creation | Manual handoff | 6 | 6 | 24.7% | 0 |

## Memory-only recall trend

![Controlled retrieval memory-only fact recall](charts/version_trends/controlled_retrieval/all/memory_only_recall.svg)

![End-to-end memory-only fact recall](charts/version_trends/end_to_end_creation/all/memory_only_recall.svg)
