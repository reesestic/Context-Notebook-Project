"""Propose the workflow the user actually followed, from a project's own history.

This takes the idea of Agent Workflow Memory (Wang et al., 2024, arXiv 2409.07429),
which induces reusable routines from an agent's past tasks, and applies it to a
person's project. Two differences matter: the input is the notebook's timeline
rather than browser actions, and nothing is kept until the user says so.

The draft is deterministic and cautious. An entry is named as a kind of work only
when its own first verb says so ("Tested the...", "Compared three..."). Everything
else stays a step in the user's words, in the order it happened. Guessing from any
word in the sentence made wrong steps for projects that are not software, so it
does not guess. Each step lists the entries it came from. A connected AI may reword
the draft through save_workflow, which is also held for review.
"""

from __future__ import annotations

import re

from .store import Notebook, NotebookError, local_date
from .workflows import MAX_STEPS, Workflows

# kind of work: first verbs that name it, how the step reads, what done looks like
WORK = {
    "scope": ("", "Read the requirements and write down the goal", "The goal and limits are in the notebook"),
    "research": ("researched compared surveyed investigated", "Compare what exists before choosing",
                 "Findings are recorded with their source"),
    "plan": ("planned outlined sketched", "Make a plan with small items", "Each item has a check that can fail"),
    "build": ("built implemented coded wrote drafted created assembled", "Make one piece at a time", "The piece works on its own"),
    "test": ("tested verified rehearsed piloted evaluated", "Test it for real and write down the result",
             "The result is written down, good or bad"),
    "fix": ("fixed corrected debugged reworked rewrote revised", "Fix what the test or review showed", "The problem is gone"),
    "review": ("reviewed", "Get it reviewed by someone who did not make it", "Review notes are handled or logged"),
    "ship": ("submitted published launched released shipped presented", "Deliver it", "It is delivered and the date is recorded"),
}
VERBS = {verb: kind for kind, (verbs, _, _) in WORK.items() for verb in verbs.split()}
SUBJECT = re.compile(r"^(?:(?:we|i|they|the team|team|our team|claude|codex|chatgpt|gemini)\s+)?(?:then\s+|also\s+|finally\s+)?", re.I)
SCOPE = re.compile(r"^(?:read|reread)\s+(?:through\s+)?(?:the|our)\s+(?:handout|brief|requirements|assignment|rubric|spec|call|guidelines)\b", re.I)
PLAN = re.compile(r"^(?:wrote|made|drafted|created)\s+(?:the|a|our)\s+(?:\w+\s+)?(?:plan|outline|schedule|budget|checklist|list)\b", re.I)
DECIDE = ("Decide, and record why", "The decision has a reason in the notebook")
LEARN = ("Write down the lesson", "The lesson is an entry the next session will see")
MIN_EVENTS = 4
MAX_EVIDENCE = 40


def kind_of(entry: dict) -> str | None:
    """The kind of work, or None when the entry's own first verb does not say."""
    if entry["kind"] == "decision":
        return "decide"
    if entry["kind"] == "lesson":
        return "learn"
    text = SUBJECT.sub("", entry["text"].strip())
    if SCOPE.match(text):
        return "scope"
    if PLAN.match(text):
        return "plan"
    first = re.match(r"[A-Za-z]+", text)
    return VERBS.get(first.group().lower()) if first else None


def history(nb: Notebook, project: str) -> list[dict]:
    """What happened, in order: events, decisions and lessons, each with its latest wording, placed
    by its own date or else by when it was first written. Exports list the newest first, so undated
    entries from one import are read backwards."""
    first: dict[str, dict] = {}
    latest: dict[str, dict] = {}
    for e in reversed(nb.timeline(project)):
        # a lesson or decision another AI reported is a claim about the work, not the work
        if e["kind"] == "event" or (e["kind"] in ("decision", "lesson") and not e["import_id"]):
            first.setdefault(e["entry_id"], e)
            latest[e["entry_id"]] = e

    def place(e: dict) -> tuple:
        f = first[e["entry_id"]]
        undated_import = bool(f["import_id"]) and not e["date"]
        return (e["date"][:10] if e["date"] else local_date(f["created_at"]), -f["row_id"] if undated_import else f["row_id"])

    return sorted((e for e in latest.values() if e["state"] != "retracted"), key=place)


def propose(nb: Notebook, project: str) -> dict:
    info = nb.project(project)
    rows = history(nb, info["id"])
    if len(rows) < MIN_EVENTS:
        raise NotebookError(
            f"not enough history yet: {info['name']} has {len(rows)} events, decisions or lessons, and this needs "
            f"{MIN_EVENTS}. Record what you finish as 'event' entries and try again.")
    steps: list[dict] = []
    at: dict[str, dict] = {}  # one step per kind of work, placed where it first happened
    previous, named = None, 0
    for e in rows:
        kind, ref = kind_of(e), f"{e['entry_id']}@{e['version']}"
        if kind:
            named += 1
            if kind not in at:
                do, done = {"decide": DECIDE, "learn": LEARN}.get(kind) or WORK[kind][1:]
                at[kind] = {"do": do, "done_when": done, "done_when_from": "team", "evidence": [], "runs": 0}
                steps.append(at[kind])
            at[kind]["evidence"].append(ref)
            at[kind]["runs"] += previous != kind
        else:  # in the user's own words
            steps.append({"do": e["text"], "done_when": "", "done_when_from": "team", "evidence": [ref], "runs": 1, "own": True})
        previous = kind
    while len(steps) > MAX_STEPS - 1:  # join the closest pair of own-word steps rather than drop anything
        pairs = [i for i in range(len(steps) - 1) if steps[i].get("own") and steps[i + 1].get("own")]
        if not pairs:
            break
        i = min(pairs, key=lambda n: len(steps[n]["do"]) + len(steps[n + 1]["do"]))
        steps[i] = {**steps[i], "do": f"{steps[i]['do'].rstrip('.')}; {steps[i + 1]['do']}",
                    "evidence": steps[i]["evidence"] + steps[i + 1]["evidence"]}
        del steps[i + 1]
    left_out = max(0, len(steps) - MAX_STEPS)
    card_steps = []
    for s in steps[:MAX_STEPS]:
        do = s["do"] + (" (repeat as needed)" if s["runs"] > 1 else "")
        card_steps.append({"do": do if len(do) <= 390 else do[:387] + "...", "done_when": s["done_when"],
                           "done_when_from": "team", "evidence": s["evidence"][:MAX_EVIDENCE]})
    return {
        "card": {
            "name": f"How we worked on {info['name']}"[:120],
            "purpose": f"The steps {info['name']} followed, taken from its own timeline."[:300],
            "when_to_use": "A project shaped like this one. Edit this line to say what kind.",
            "steps": card_steps,
            "source_type": "learned",
            "tags": ["learned", info["id"]],
        },
        "used": len(rows),
        "named": named,
        "own_words": len(rows) - named,
        "left_out": left_out,
        "project": info["id"],
    }


def save_proposal(nb: Notebook, project: str, *, source: str, via: str) -> dict:
    draft = propose(nb, project)
    wf = Workflows(nb)
    extra = {k: draft[k] for k in ("used", "named", "own_words", "left_out")}
    shape = [(s["do"], s["evidence"]) for s in draft["card"]["steps"]]
    for card in wf.all():  # asking again should not stack up the same proposal, waiting or already decided
        for v in card["versions"]:
            if v["origin_project"] == draft["project"] and v["source_type"] == "learned" and \
                    [(s["do"], s.get("evidence", [])) for s in v["steps"]] == shape:
                if v["state"] == "pending":
                    return {**v, **extra}
                raise NotebookError("nothing new to propose: you already decided on this workflow. "
                                    "It will change when the project has more history.")
    evidence = sorted({e for s in draft["card"]["steps"] for e in s["evidence"]})
    saved = wf.save_pending(draft["card"], source=source, via=via, origin_project=draft["project"],
                            evidence=evidence)
    return {**saved, **extra}
