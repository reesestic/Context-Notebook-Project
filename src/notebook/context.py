"""Session context: one compact brief an AI reads at the start of a session.

The size limit is a guarantee. Sections are added in a fixed order of importance,
and whatever does not fit is replaced by a line that says how much was left out
and which tool returns it. Nothing is dropped silently.
"""

from __future__ import annotations

import math
import re
import unicodedata

from .store import Notebook, local_date, today
from .workflows import Workflows

TOKEN_BUDGET = 1400  # target is under 1,500; the gap absorbs tokenizer differences
_PIECE = re.compile(r"[a-z]+|[A-Z][a-z]+|[A-Z]+|[0-9]+|[^\sA-Za-z0-9]")
_MIXED = re.compile(r"(?=\S*[0-9])(?=\S*[A-Za-z])[A-Za-z0-9+/=_-]{12,}|[A-Za-z0-9+/=_-]{25,}")
_PAIRS = set(
    "th he in er an re on at en nd ti es or te of ed is it al ar st to nt ng se ha as ou io le ve co me de hi "
    "ri ro ic ne ea ra ce li ch ll be ma si om ur ca el ta la ns di fo ho pe ec pr no ct us ac ot il tr ly nc "
    "et ut ss so rs un lo wa ge ie wh ee wi em ad ol rt po we na ul ni ts mo ow pa im mi ai sh ir su id os iv "
    "ia am fi ci vi pl ig tu ev ld ry mp fe bl ab gh ty op wo sa ay ex ke fr oo av ag if ap gr od bo sp rd do "
    "uc bu ei ov by rm ep tt oc fa ef cu rn sc gi da yo cr cl du ga qu ue ff ba ey ls va um pp ua up lu go ht "
    "ru ug ds lt pi rc rr eg au ck ew mu br bi pt ak pu ui rg ib tl ny ki rk ys ob mm fu ph og ms ye ud mb ip "
    "ub oi rl gu dr".split())


def _char_cost(ch: str) -> float:
    code = ord(ch)
    if unicodedata.category(ch)[0] == "M":  # vowel signs and accents that sit on another letter
        return 0.8 if code > 0x360 else 1.0
    if not ch.isalpha():
        return float(len(ch.encode()))  # emoji and symbols
    if code < 0x250:
        return 1.3  # accented Latin
    if code < 0x2E80:
        return 0.9  # Greek, Cyrillic, Hebrew, Arabic, Indic, Thai
    for codec in ("gb2312", "shift_jis", "euc_kr"):  # everyday Chinese, Japanese and Korean characters
        try:
            ch.encode(codec)
            return 1.4
        except UnicodeEncodeError:
            continue
    return 3.0  # rare characters


def _word_cost(word: str) -> float:
    if len(word) < 4:
        return 1.0
    pairs = [word[i : i + 2] for i in range(len(word) - 1)]
    familiar = sum(p in _PAIRS for p in pairs) / len(pairs)
    # letters that do not go together as in English cost a tokenizer about one token for every two
    if familiar >= 0.8:
        return 1.2 if len(word) <= 7 else 1.8 if len(word) <= 11 else len(word) / 5
    return max(1.0, len(word) / (2.4 if familiar >= 0.5 else 1.6))


KIND_OF = {"Deadlines": "deadline", "Recent decisions": "decision", "Open questions": "question", "Goals": "goal",
           "Lessons": "lesson", "People": "person", "Recent events": "event", "Links": "link", "Notes": "note"}


def estimate_tokens(text: str) -> int:
    """An estimate that runs high on purpose, with no tokenizer download.

    Ordinary English costs about what it should. Hashes, digits, capitals, letter salad
    and rare characters cost a tokenizer far more per character, so they are charged for it.
    tests/test_context.py and test_review_1.py check it against a real tokenizer."""
    total = float(text.count("\n"))
    for blob in _MIXED.findall(text):
        total += len(blob) * 0.85
    for piece in _PIECE.findall(_MIXED.sub(" ", text)):
        first = piece[0]
        if not piece.isascii():
            total += _char_cost(piece)
        elif first.isdigit():
            total += math.ceil(len(piece) / 2)
        elif len(piece) > 1 and piece.isupper():
            total += len(piece) / 1.6
        elif first.isalpha():
            total += _word_cost(piece.lower())
        else:
            total += 1
    return math.ceil(total)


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
    tag = (entry.get("author") or entry["source"]) + (f" {entry['entry_id']}" if entry["kind"] in ("deadline", "question", "goal") else "")
    return f"{out} [{tag}]"


def build(nb: Notebook, project: str, *, budget: int = TOKEN_BUDGET) -> dict:
    """Use the longest entry length at which nothing has to be left out. If even short
    entries do not fit, use short ones and say what is missing."""
    out: dict = {}
    for limit, short in ((900, False), (450, False), (220, False), (450, True), (220, True)):
        if short and len(out["active_workflows"]) < 2:
            break  # with one workflow on, its steps are always whole
        out = _build(nb, project, budget, limit, short)
        if any(t.startswith("Active workflows") for t in out["omitted"]):  # then at least name them all
            out = _build(nb, project, budget, limit, short, names=True)
        if not any(reason == "budget" for reason in out["why_omitted"].values()):
            break
    return out


def _build(nb: Notebook, project: str, budget: int, limit: int, short: bool = False, names: bool = False) -> dict:
    """`short` leaves the 'done when' checks to get_workflow, so a second workflow does not push out the history."""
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
            when = f" ({local_date(by_kind[kind][0]['created_at'])})" if kind == "status" else ""
            head.append(f"{title}{when}: {_fit(by_kind[kind][0]['text'], cap, 340)}")
    foot = ["", "Record what you decide or finish with record_decision and add_entry, "
                "so the next AI does not have to ask."]

    if names and len(workflows) > 1:
        listed = "; ".join(f"{_clip(w['name'], 60)} ({w['workflow_id']})" for w in workflows[:8])
        head.append(f"Workflows on: {_fit(listed, 500, 160)}")

    # Ordered by what hurts most when it is missing.
    sections: list[tuple[str, list[str], str, int]] = []
    if workflows:
        lines = []
        for wf in workflows:
            lines.append(f"- {wf['name']} (id: {wf['workflow_id']}, v{wf['version']}): {_clip(wf['purpose'], 140)}")
            for n, step in enumerate(wf["steps"], 1):
                done = f" Done when: {_clip(step['done_when'], 100)}" if step["done_when"] and not short else ""
                lines.append(f"  {n}. {_clip(step['do'], 110 if short else 170)}{done}")
        title = "Active workflows (follow these steps" + (", get_workflow has when each is done)" if short else ")")
        sections.append((title, lines, "get_workflow", 99))
    sections += [
        ("Deadlines", [line(e) for e in upcoming] + [line(e).replace("- ", "- OVERDUE ", 1) for e in reversed(past)], "search", 8),
        ("Recent decisions", [line(e) for e in newest("decision")], "search", 10),
        ("Open questions", [line(e) for e in newest("question")], "search", 8),
        ("Goals", [line(e) for e in newest("goal")], "search", 6),
        ("Lessons", [line(e) for e in newest("lesson")], "search", 5),
        ("People", [line(e) for e in newest("person")], "search", 8),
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
            how = "get_workflow" if tool == "get_workflow" else f"search with kind '{KIND_OF[title]}'"
            block.append(f"- ({left} more lines not shown. Call {how}.)")
            cost += 20
        out += block
        used += cost
    skipped = [t for t in omitted if f"\n## {t}" not in out]
    if skipped:
        out.append("\nNot shown, call search: " + ", ".join(f"{t} ({omitted[t]})" for t in skipped) + ".")
    text = "\n".join(out + foot)
    return {
        "project": info["id"],
        "text": text,
        "estimated_tokens": estimate_tokens(text),
        "omitted": omitted,
        "why_omitted": why_omitted,
        "active_workflows": [w["workflow_id"] for w in workflows],
    }
