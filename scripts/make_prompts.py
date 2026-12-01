"""Write the export prompts. One body, one line changed per AI, so the schema cannot drift."""
from pathlib import Path

BODY = """I keep my own project notebook and want to add what you know about one project.

Project: [PUT YOUR PROJECT NAME HERE]

{memory}

Output one JSON object and nothing else, in this exact shape (schema version 1.0):

{{
  "schema_version": "1.0",
  "ai": "{ai}",
  "project": "[same project name]",
  "facts": [
    {{
      "kind": "deadline",
      "text": "One fact, in one plain sentence.",
      "key": "short name of the thing, like presentation date",
      "date": "2026-12-03",
      "why": "only for decisions: the reason",
      "confidence": "high",
      "evidence": {{"type": "user_said", "detail": "where you learned this"}}
    }}
  ]
}}

Rules:
1. kind is one of: summary, goal, status, decision, question, person, link, deadline, event, note, lesson.
2. One fact per item. Leave out key, date and why when they do not apply. Dates are YYYY-MM-DD, or YYYY-MM-DDTHH:MM with a time.
3. confidence is high, medium or low.
4. evidence.type is user_said (I told you), document (a file or page I gave you), conversation (came up while we worked), inferred (you worked it out), or unknown.
5. Do not guess. If you are not sure I said it, mark it inferred or unknown with low confidence. Leaving a fact out is better than making one up.
6. No more than 60 facts. Put the most recent and important first. No passwords, keys, or private details about other people.
"""
MEMORY = {
    "chatgpt": "Use your saved memories, this chat, and any earlier chats or project files you can see.",
    "claude": "Use your memory, this conversation, and any past chats or project knowledge you can search.",
    "gemini": "Use your saved info, this chat, and any past chats or connected files you can see.",
}
out = Path(__file__).resolve().parents[1] / "prompts"
for ai, memory in MEMORY.items():
    (out / f"{ai}.txt").write_text(BODY.format(ai=ai, memory=memory), encoding="utf-8")
(out / "VERSION").write_text("1.0\n")
