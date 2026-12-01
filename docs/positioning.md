> AI-written internal notes for the team. Not the submission README.

# Positioning

Built-in memory belongs to the tool that made it. Claude's memory stays in Claude and ChatGPT's stays in ChatGPT, so every switch starts with explaining the project again. A workspace that routes one task between accounts (Team 2, who present just before us) passes context along inside that workspace. Ours is different in three ways. First, the memory is a folder the user owns, and any AI reads and writes it through MCP, with no workspace to move into. Second, what other AIs already know comes in through verified imports: each claim is compared with the notebook, conflicts are shown side by side, and nothing goes in until the user accepts it. Third, it carries how you work, not just what you are working on: versioned workflows that the user approves once and every AI then follows.

## If someone asks "why not just ask Claude to write AGENTS.md?"

Do it, and for one tidy session between two coding tools it may work just as well. We measured that as a baseline and report it (`eval/results.md`). The notebook is for what that file does not do: it lives outside one repo, it takes in claims from ChatGPT or Gemini and catches where they disagree, it records who wrote each thing and when, it keeps every version, and it lets you switch a way of working on for one project in every tool at once.

## Temporary or lasting problem?

Built-in memory will get better. What will not change is that each vendor's memory is its own, and that an AI can state something wrong with confidence. Ownership and review do not get solved by a smarter model.

(Team 2's project is described here only from the brief Ro wrote. Nothing about it was checked.)
