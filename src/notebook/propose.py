"""Propose the workflow the user actually followed, from a project's own history.

This takes the idea of Agent Workflow Memory (Wang et al., 2024, arXiv 2409.07429),
which induces reusable routines from an agent's past tasks, and applies it to a
person's project. Two differences matter: the input is the notebook's timeline
rather than browser actions, and nothing is kept until the user says so.

The draft is deterministic. Each step lists the entries it came from, so the user
can check it. A connected AI may reword the draft through save_workflow, which is
also held for review.
"""

from __future__ import annotations

import re

from .store import Notebook, NotebookError, local_date
from .workflows import Workflows

# Phase, the words that signal it, and how the step reads. First match wins.
PHASES = [
    ("scope", r"\b((read|reread|opened) (the |our )?(handout|brief|requirements|assignment|spec)|scop\w*|requirement\w*|handout|brief|goal\w*|register\w*|idea|pick(ed)? (a|the) (topic|project))\b",
     "Read the requirements and write down the goal", "The goal and constraints are in the notebook"),
    ("research", r"\b(research\w*|read|survey\w*|interview\w*|compar\w*|literature|source\w*|paper\w*|looked (at|into))\b",
     "Research what exists before choosing", "Findings are recorded with their source"),
    ("plan", r"\b(plan\w*|outlin\w*|design\w*|sketch\w*|feature list|architect\w*|schedul\w*|milestone\w*|assign\w*)\b",
     "Write a plan with small items", "Each item has a check that can fail"),
    ("test", r"\b(test\w*|verif\w*|check\w*|validat\w*|measur\w*|eval\w*|benchmark\w*|pilot\w*|rehears\w*|dry run)\b",
     "Test it for real and record the result", "The result is written down, good or bad"),
    ("fix", r"\b(fix\w*|bug\w*|broke\w*|fail\w*|debug\w*|correct\w*|revis\w*|rewr\w+|rework\w*|feedback)\b",
     "Fix what the test showed", "The failing check passes"),
    ("review", r"\b(review\w*|critique\w*|approv\w*|sign(ed)? off|second opinion)\b",
     "Get a review from someone who did not build it", "Review notes are handled or logged"),
    ("build", r"\b(build\w*|built|implement\w*|cod(e|ed|ing)|set up|connect\w*)\b",
     "Build one item at a time", "The item works on its own"),
    ("ship", r"\b(ship\w*|submit\w*|present\w*|publish\w*|releas\w*|deliver\w*|post(ed)?|launch\w*|deploy\w*)\b",
     "Ship it", "It is delivered and the date is recorded"),
]
# "Wrote the plan" is planning, so these count as building only when nothing above matches.
WEAK_BUILD = re.compile(r"\b(add(ed)?|creat\w*|wrote|writ\w+|draft\w*|made|record(ed)?|edit(ed)?)\b")
PHASE_TEXT = {name: (do, done) for name, _, do, done in PHASES}
DECIDE = ("Decide, and record why", "The decision has a reason in the notebook")
LEARN = ("Write down the lesson", "The lesson is an entry the next session will see")
MIN_EVENTS = 4


def phase_of(entry: dict) -> str | None:
    if entry["kind"] == "decision":
        return "decide"
    if entry["kind"] == "lesson":
        return "learn"
    text = entry["text"].lower()
    hits = []
    for rank, (name, pattern, _, _) in enumerate(PHASES):
        m = re.search(pattern, text)
        if m:
            hits.append((m.start(), rank, name))
    if hits:
        return min(hits)[2]  # the first signal in the sentence names the work
    return "build" if WEAK_BUILD.search(text) else None


def history(nb: Notebook, project: str) -> list[dict]:
    """What happened, in order: events, decisions, lessons, and every status the project went through."""
    rows = [e for e in reversed(nb.timeline(project)) if e["kind"] in ("event", "decision", "lesson", "status")]
    seen, out = {}, []
    latest = {e["entry_id"]: e["state"] for e in rows}
    for e in rows:
        if latest[e["entry_id"]] == "retracted":
            continue
        if e["kind"] != "status" and e["entry_id"] in seen:
            out[seen[e["entry_id"]]] = e  # an edited event counts once, with its latest text
            continue
        seen[e["entry_id"]] = len(out)
        out.append(e)
    return sorted(out, key=lambda e: (e["date"][:10] if e["date"] else local_date(e["created_at"]), e["row_id"]))


def propose(nb: Notebook, project: str) -> dict:
    info = nb.project(project)
    rows = history(nb, info["id"])
    tagged = [(phase_of(e), e) for e in rows]
    tagged = [(p, e) for p, e in tagged if p]
    if len(tagged) < MIN_EVENTS:
        raise NotebookError(
            f"not enough history yet: {len(tagged)} usable events, decisions or lessons, and this needs "
            f"{MIN_EVENTS}. Record what you finish as 'event' entries and try again.")
    # Steps appear in the order each phase first happened. A phase that came back is
    # still one step, marked as repeated, because the workflow should read as a loop.
    order: list[str] = []
    evidence: dict[str, list[dict]] = {}
    runs: dict[str, int] = {}
    previous = None
    for phase, entry in tagged:
        if phase not in evidence:
            order.append(phase)
            evidence[phase] = []
        evidence[phase].append(entry)
        if phase != previous:
            runs[phase] = runs.get(phase, 0) + 1
        previous = phase
    steps = []
    for phase in order:
        do, done = {"decide": DECIDE, "learn": LEARN}.get(phase) or PHASE_TEXT[phase]
        if runs[phase] > 1:
            do += f" (you came back to this {runs[phase]} times)"
        steps.append({"do": do, "done_when": done, "done_when_from": "team",
                      "evidence": [f"{e['entry_id']}@{e['version']}" for e in evidence[phase]]})
    return {
        "card": {
            "name": f"How we worked on {info['name']}"[:120],
            "purpose": f"The steps {info['name']} followed, taken from its own timeline."[:300],
            "when_to_use": "A project shaped like this one. Edit this line to say what kind.",
            "steps": steps,
            "source_type": "learned",
            "tags": ["learned", info["id"]],
        },
        "used": len(tagged),
        "skipped": len(rows) - len(tagged),
        "project": info["id"],
    }


def save_proposal(nb: Notebook, project: str, *, source: str, via: str) -> dict:
    draft = propose(nb, project)
    wf = Workflows(nb)
    same = [p for p in wf.pending()
            if p["origin_project"] == draft["project"] and p["source_type"] == "learned"
            and [s["do"] for s in p["steps"]] == [s["do"] for s in draft["card"]["steps"]]]
    if same:  # asking twice should not stack up identical proposals
        return {**same[0], "used": draft["used"], "skipped": draft["skipped"]}
    evidence = sorted({e for s in draft["card"]["steps"] for e in s["evidence"]})
    saved = wf.save_pending(draft["card"], source=source, via=via, origin_project=draft["project"],
                            evidence=evidence)
    return {**saved, "used": draft["used"], "skipped": draft["skipped"]}
