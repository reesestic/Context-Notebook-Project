> AI-written internal notes for the team. Not the submission README.

# Sources for the seeded workflows

Checked 2026-11-30 21:53 EST with `uv run python scripts/verify_sources.py --write`. A ticked box means that phrase was found on the live page. The step wording is ours; the phrase shows where it comes from.

## Context habits for long work

- Cited as: [Effective context engineering for AI agents (Anthropic, 2025)](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents)
- Checked: https://www.anthropic.com/research/effective-context-engineering-for-ai-agents

- [x] Step 1: "minimal set of information" ('done when' written by us)
- [x] Step 2: "maintaining a NOTES.md file" ('done when' written by us)
- [x] Step 3: "architectural decisions, unresolved bugs, and implementation details" ('done when' from the source)
- [x] Step 4: "Start by maximizing recall" ('done when' from the source)
- [x] Step 5: "the agent reads its own notes" ('done when' written by us)

## Turn finished tasks into workflows

- Cited as: [Agent Workflow Memory (Wang et al., 2024)](https://arxiv.org/abs/2409.07429)
- Checked: https://arxiv.org/html/2409.07429

- [x] Step 1: "action trajectory" ('done when' written by us)
- [x] Step 2: "output a binary label" ('done when' from the source)
- [x] Step 3: "is predicted as success" ('done when' written by us)
- [x] Step 4: "integrates these workflows into agent memory" ('done when' written by us)
- [x] Step 5: "to guide future task-solving" ('done when' written by us)

## Write a lesson after each failure

- Cited as: [Reflexion: Language Agents with Verbal Reinforcement Learning (Shinn et al., 2023)](https://arxiv.org/abs/2303.11366)
- Checked: https://arxiv.org/html/2303.11366

- [x] Step 1: "Generate initial trajectory" ('done when' written by us)
- [x] Step 2: "generates nuanced and specific feedback" ('done when' written by us)
- [x] Step 3: "usually set to 1-3" ('done when' from the source)
- [x] Step 4: "conditions its decisions on short and long-term memory" ('done when' written by us)
- [x] Step 5: "max trials" ('done when' from the source)

## One feature per session

- Cited as: [Effective harnesses for long-running agents (Anthropic, 2025)](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents)
- Checked: https://www.anthropic.com/research/effective-harnesses-for-long-running-agents

- [x] Step 1: "an initial git commit that shows what files were added" ('done when' written by us)
- [x] Step 2: "Read the git logs and progress files" ('done when' written by us)
- [x] Step 3: "end-to-end test before implementing a new feature" ('done when' written by us)
- [x] Step 4: "choose the highest-priority feature" ('done when' from the source)
- [x] Step 5: "didn’t work end-to-end" ('done when' from the source)
- [x] Step 6: "descriptive commit messages" ('done when' from the source)

## Planner, builder, separate evaluator

- Cited as: [Harness design for long-running application development (Anthropic, 2026)](https://www.anthropic.com/engineering/harness-design-long-running-apps)
- Checked: https://www.anthropic.com/research/harness-design-long-running-apps

- [x] Step 1: "expanded it into a full product spec" ('done when' written by us)
- [x] Step 2: "negotiated a sprint contract" ('done when' from the source)
- [x] Step 3: "Communication was handled via files" ('done when' from the source)
- [x] Step 4: "click through the running application the way a user would" ('done when' written by us)
- [x] Step 5: "Each criterion had a hard threshold" ('done when' from the source)

## Save only verified skills

- Cited as: [Voyager: An Open-Ended Embodied Agent with Large Language Models (Wang et al., 2023)](https://arxiv.org/abs/2305.16291)
- Checked: https://arxiv.org/html/2305.16291

- [x] Step 1: "identify the top-5 relevant skills" ('done when' written by us)
- [x] Step 2: "environment feedback, execution errors" ('done when' written by us)
- [x] Step 3: "until a self-verification module confirms the task completion" ('done when' from the source)
- [x] Step 4: "stuck after 4 rounds" ('done when' from the source)
- [x] Step 5: "commit the program to the skill" ('done when' from the source)

## Export formats used by mass import (read Dec 1, 2026)

- Claude export, files and fields: https://portable-ai-memory.pages.dev/providers/anthropic/ (third party, says it checked a real export from February 2026). Not confirmed on our own export.
- Claude includes memory in exports, and project memory is separate per project: search summary of https://support.claude.com/en/articles/12123587-import-and-export-your-memory-from-claude and https://support.claude.com/en/articles/11817273-use-claude-s-chat-search-and-memory-to-build-on-previous-context
- ChatGPT export can take up to 7 days: https://help.openai.com/articles/7260999
- ChatGPT export has no project mapping: reported at https://medium.com/p/4f91e95866da (search summary only, not confirmed by OpenAI)
