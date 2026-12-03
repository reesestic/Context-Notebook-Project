# Handoff v2 run report

- Raw records found: 1
- Eligible empirical records: 0
- Dry records excluded: 1

Dry records and fixture counters are never included in empirical estimates.

## Condition summaries

| Protocol | Condition | Attempts | Verified complete | Mean input tokens | Mean output tokens | Mean model seconds | Mean user words | Provider USD | Estimated USD |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| — | — | 0 | — | — | — | — | — | — | — |

No empirical records are present. This is expected for fixture-only dry validation.

## Interpretation limits

- Review `records.csv` for per-run values and missing-phase coverage before comparing means.
- Controlled retrieval and end-to-end memory creation have separate reports and charts.
- Input and cached-input tokens are separate views; cached input is a subset of input.
- Provider-reported USD and rate-card estimates are separate columns and charts.
- Break-even is computed only for paired end-to-end runs with source and receiving cost for both conditions.
- Version charts need multiple code SHAs for a before/after comparison; one version is not evidence of improvement.
- Efficiency wins require maintained verified quality and lower measured resources under the predeclared protocol.

## Controlled retrieval charts

![Verified completion](charts/controlled_retrieval/quality.svg)

![Token use](charts/controlled_retrieval/tokens.svg)

![Time](charts/controlled_retrieval/time.svg)

![User words](charts/controlled_retrieval/words.svg)

![Cost](charts/controlled_retrieval/cost.svg)

![Version comparison](charts/controlled_retrieval/versions.svg)

## End-to-end creation charts

![Verified completion](charts/end_to_end_creation/quality.svg)

![Token use](charts/end_to_end_creation/tokens.svg)

![Time](charts/end_to_end_creation/time.svg)

![User words](charts/end_to_end_creation/words.svg)

![Cost](charts/end_to_end_creation/cost.svg)

![Break-even](charts/end_to_end_creation/break_even.svg)

![Version comparison](charts/end_to_end_creation/versions.svg)
