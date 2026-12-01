"""Session context: one compact brief an AI reads at the start of a session.

The size limit is a guarantee. Sections are added in a fixed order of importance,
and whatever does not fit is replaced by a line that says how much was left out
and which tool returns it. Nothing is dropped silently.
"""

from __future__ import annotations

import math
import re

from .store import Notebook, today
from .workflows import Workflows

TOKEN_BUDGET = 1400  # target is under 1,500; the gap absorbs tokenizer differences
_PIECE = re.compile(r"[a-z]+|[A-Z][a-z]+|[A-Z]+|[0-9]+|[^\sA-Za-z0-9]")
_MIXED = re.compile(r"(?=\S*[0-9])(?=\S*[A-Za-z])[A-Za-z0-9+/=_-]{12,}|[A-Za-z0-9+/=_-]{25,}")


def estimate_tokens(text: str) -> int:
    """An estimate that runs high on purpose, with no tokenizer download.

    Ordinary words cost about what they should. Hashes, keys, digits, capitals and
    other scripts cost a tokenizer far more per character, so they are charged
    close to the worst case. tests/test_context.py checks this on hostile text."""
    total = text.count("\n")
    for blob in _MIXED.findall(text):
        total += math.ceil(len(blob) * 0.85)
    for piece in _PIECE.findall(_MIXED.sub(" ", text)):
        first = piece[0]
        if not piece.isascii():
            total += len(piece.encode())
        elif first.isdigit():
            total += math.ceil(len(piece) / 2)
        elif first.isupper() and len(piece) > 1 and piece.isupper():
            total += math.ceil(len(piece) / 1.6)
        elif first.isalpha():
            total += math.ceil(len(piece) / 5)
        else:
            total += 1
    return total


def _fit(text: str, limit: int, max_tokens: int) -> str:
    """Shorten until it fits. Only hostile or very unusual text needs more than the first cut."""
    text = _clip(text, limit)
    while len(text) > 20 and estimate_tokens(text) > max_tokens:
        text = _clip(text, max(20, int(len(text) * 0.7)))
    return text


def _clip(text: str, limit: int) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 3].rstrip() + "..."


def _line(entry: dict, limit: int, why_limit: int) -> str:
    out = "- "
    if entry["date"]:
        out += f"{entry['date']}: "
    out += _clip(entry["text"], limit)
    if entry["why"]:
        out += f" (why: {_clip(entry['why'], why_limit)})"
    return f"{out} [{entry['source']}]"


def build(nb: Notebook, project: str, *, budget: int = TOKEN_BUDGET) -> dict:
    """Use the longest entry length at which nothing has to be left out. If even short
    entries do not fit, use short ones and say what is missing."""
    out: dict = {}
    for limit in (900, 450, 220):
        out = _build(nb, project, budget, limit)
        if not any(reason == "budget" for reason in out["why_omitted"].values()):
            break
    return out


def _build(nb: Notebook, project: str, budget: int, limit: int) -> dict:
    why_limit = max(160, limit // 2)

    def line(entry: dict, cap: int | None = None) -> str:
        return _line(entry, min(limit, cap) if cap else limit, why_limit)

    info = nb.project(project)
    live = nb.entries(info["id"])
    by_kind: dict[str, list[dict]] = {}
    for entry in live:
        by_kind.setdefault(entry["kind"], []).append(entry)

    def newest(kind: str) -> list[dict]:
        return sorted(by_kind.get(kind, []), key=lambda e: e["row_id"], reverse=True)

    deadlines = sorted(by_kind.get("deadline", []), key=lambda e: e["date"] or "9999")
    upcoming = [d for d in deadlines if not d["date"] or d["date"][:10] >= today()]
    past = [d for d in deadlines if d not in upcoming]
    workflows = Workflows(nb).active_for(info["id"])

    head = [f"# {_fit(info['name'], 120, 60)}", f"Project id: {info['id']}"]
    for kind, title, cap in (("summary", "What it is", 700), ("status", "Status", 500)):
        if by_kind.get(kind):
            head.append(f"{title}: {_fit(by_kind[kind][0]['text'], cap, 240)}")
    foot = ["", "Record what you decide or finish with record_decision and add_entry, "
                "so the next AI does not have to ask."]

    # Ordered by what hurts most when it is missing.
    sections: list[tuple[str, list[str], str, int]] = []
    if workflows:
        lines = []
        for wf in workflows:
            lines.append(f"- {wf['name']} (id: {wf['workflow_id']}, v{wf['version']}): {_clip(wf['purpose'], 140)}")
            for n, step in enumerate(wf["steps"], 1):
                done = f" Done when: {_clip(step['done_when'], 100)}" if step["done_when"] else ""
                lines.append(f"  {n}. {_clip(step['do'], 170)}{done}")
        sections.append(("Active workflows (follow these steps)", lines, "get_workflow", 99))
    sections += [
        ("Deadlines", [line(e) for e in upcoming + past], "search", 8),
        ("Recent decisions", [line(e) for e in newest("decision")], "search", 10),
        ("Open questions", [line(e) for e in newest("question")], "search", 8),
        ("Goals", [line(e) for e in by_kind.get("goal", [])], "search", 6),
        ("Lessons", [line(e) for e in newest("lesson")], "search", 5),
        ("People", [line(e) for e in by_kind.get("person", [])], "search", 8),
        ("Recent events", [line(e) for e in newest("event")], "search", 6),
        ("Links", [line(e) for e in newest("link")], "search", 5),
        ("Notes", [line(e) for e in newest("note")], "search", 6),
    ]

    # An upper bound on what the notices and footer could still cost.
    reserve = estimate_tokens("\n".join(foot)) + 24
    out, omitted, why_omitted = list(head), {}, {}
    used = estimate_tokens("\n".join(out)) + reserve
    for title, lines, tool, cap in sections:
        if not lines:
            continue
        block, kept = [f"\n## {title}"], 0
        cost = estimate_tokens(block[0]) + 2
        for line in lines[:cap]:
            extra = estimate_tokens(line) + 2
            # keep room for this section's own "not shown" notice
            if used + cost + extra + 20 > budget:
                break
            # workflows come first, but may not crowd out deadlines and decisions
            if tool == "get_workflow" and cost + extra > budget * 0.55:
                break
            block.append(line)
            cost, kept = cost + extra, kept + 1
        left = len(lines) - kept
        if left:
            why_omitted[title] = "budget" if kept < min(cap, len(lines)) else "cap"
        if kept == 0:
            omitted[title] = left
            continue
        if left:
            omitted[title] = left
            block.append(f"- ({left} more lines not shown. Call {tool}.)")
            cost += 20
        out += block
        used += cost
    skipped = [t for t in omitted if f"\n## {t}" not in out]
    if skipped:
        out.append("\nNot shown, call search: " + ", ".join(skipped) + ".")
    text = "\n".join(out + foot)
    return {
        "project": info["id"],
        "text": text,
        "estimated_tokens": estimate_tokens(text),
        "omitted": omitted,
        "why_omitted": why_omitted,
        "active_workflows": [w["workflow_id"] for w in workflows],
    }
