# Deterministic context sweep

**Development proxy only:** no model sessions were run. These scores count frozen answer-key patterns visible in context text; they do not show that an agent can recall, reason from, or complete a task using that context.

- Tasks: 3
- Policies: 8
- Context records: 24
- Live model calls: 0
- Token estimator: `project-notebook-context-estimate/v1`

## Results

| Task | Policy | Budget | Estimated context tokens | Budget overrun | Critical fact coverage | All fact coverage | Unmapped context tokens |
|---|---|---:|---:|---:|---:|---:|---:|
| college_coding_handoff_v1 | no_persistent_memory | — | 0 | — | 0.0% | 0.0% | 0 |
| college_coding_handoff_v1 | repo_note_full | — | 152 | — | 100.0% | 100.0% | 19 |
| college_coding_handoff_v1 | paste_workspace_all_files | — | 469 | — | 33.3% | 33.3% | 420 |
| college_coding_handoff_v1 | notebook_budget_50 | 50 | 244 | 194 | 100.0% | 100.0% | 117 |
| college_coding_handoff_v1 | notebook_budget_100 | 100 | 244 | 144 | 100.0% | 100.0% | 117 |
| college_coding_handoff_v1 | notebook_budget_300 | 300 | 244 | 0 | 100.0% | 100.0% | 117 |
| college_coding_handoff_v1 | notebook_budget_700 | 700 | 244 | 0 | 100.0% | 100.0% | 117 |
| college_coding_handoff_v1 | notebook_fixed_1400 | 1400 | 244 | 0 | 100.0% | 100.0% | 117 |
| college_research_handoff_v1 | no_persistent_memory | — | 0 | — | 0.0% | 0.0% | 0 |
| college_research_handoff_v1 | repo_note_full | — | 168 | — | 100.0% | 100.0% | 6 |
| college_research_handoff_v1 | paste_workspace_all_files | — | 326 | — | 60.0% | 60.0% | 61 |
| college_research_handoff_v1 | notebook_budget_50 | 50 | 264 | 214 | 100.0% | 100.0% | 103 |
| college_research_handoff_v1 | notebook_budget_100 | 100 | 264 | 164 | 100.0% | 100.0% | 103 |
| college_research_handoff_v1 | notebook_budget_300 | 300 | 264 | 0 | 100.0% | 100.0% | 103 |
| college_research_handoff_v1 | notebook_budget_700 | 700 | 264 | 0 | 100.0% | 100.0% | 103 |
| college_research_handoff_v1 | notebook_fixed_1400 | 1400 | 264 | 0 | 100.0% | 100.0% | 103 |
| college_presentation_handoff_v1 | no_persistent_memory | — | 0 | — | 0.0% | 0.0% | 0 |
| college_presentation_handoff_v1 | repo_note_full | — | 159 | — | 100.0% | 100.0% | 52 |
| college_presentation_handoff_v1 | paste_workspace_all_files | — | 271 | — | 75.0% | 60.0% | 196 |
| college_presentation_handoff_v1 | notebook_budget_50 | 50 | 263 | 213 | 100.0% | 100.0% | 160 |
| college_presentation_handoff_v1 | notebook_budget_100 | 100 | 263 | 163 | 100.0% | 100.0% | 160 |
| college_presentation_handoff_v1 | notebook_budget_300 | 300 | 263 | 0 | 100.0% | 100.0% | 160 |
| college_presentation_handoff_v1 | notebook_budget_700 | 700 | 263 | 0 | 100.0% | 100.0% | 160 |
| college_presentation_handoff_v1 | notebook_fixed_1400 | 1400 | 263 | 0 | 100.0% | 100.0% | 160 |

## Interpretation limits

- The full-file bundle includes every UTF-8 text file in each synthetic workspace, including the unrelated-project decoy. It is a local proxy for pasting all files, not a human-timed workflow.
- `repo_note_full` and Notebook policies contain the same seed facts in different presentation formats. The Notebook also applies its actual deterministic context builder at each configured budget.
- Fact-bearing text-token counts use exact output patterns on memory text chunks. Unmapped tokens include formatting and content that the frozen answer key does not classify as a required fact; they are not automatically irrelevant to an agent.
- The direct-pattern grader estimates fact visibility, not answer quality; a frozen live receiving task is still required.
- Token counts use Project Notebook's estimator. Provider usage, cached tokens, latency, and dollars are not measured here.
- Budgets below the mandatory context header/summary floor may be exceeded; the table reports the observed overrun rather than hiding it.
- These three workspaces are small. Size effects need separately generated medium and large fixtures before drawing conclusions.

## Charts

![Critical fact context coverage](charts/critical_fact_coverage.svg)

![Context token estimates](charts/context_tokens.svg)
