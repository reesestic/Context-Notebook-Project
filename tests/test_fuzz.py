"""Random replies, random clicks. Whatever happens: what looks fine agrees with everything else that waits, the button
adds exactly what it lists, every claim can be decided, the counts agree, and the plain files rebuild the notebook."""

import random

import pytest

from notebook import mirror
from notebook.imports import AlreadyImported, Imports, relation
from notebook.store import Notebook, NotebookError

KINDS = ["deadline", "event", "note", "decision", "status", "summary", "goal", "person", "question"]
SUBJECTS = ["talk", "final presentation", "launch of the map", "map release", "budget", "poster", "venue", "History exam",
            "Math exam", "storage", "logo", "Dana Reyes", "Homework 3", "Homework 4"]
VALUES = ["is 500 dollars", "is 900 dollars", "uses SQLite", "uses Postgres", "is green", "is not green", "moved to December 4",
          "on December 3, 2099", "is done", "happens at 2 PM"]


def fact(r):
    f = {"kind": r.choice(KINDS), "text": f"{r.choice(['The ', 'Our ', ''])}{r.choice(SUBJECTS)} {r.choice(VALUES)}",
         "confidence": r.choice(["high", "high", "medium", "low"])}
    if r.random() < .8:
        f["evidence"] = {"type": r.choice(["user_said", "conversation", "inferred"]), "detail": "d"}
    if r.random() < .4:
        f["key"] = r.choice(["talk date", "budget", "storage", "launch date"])
    if r.random() < .5:
        f["date"] = r.choice(["2099-12-03", "2099-12-04", "2099-12-04T14:00", "2099-12-20", "2099-02-28", "2020-01-01"])
    if r.random() < .3:
        f["why"] = r.choice(["because", "cheap"])
    return f


@pytest.mark.parametrize("seed", range(40))
def test_random_sessions(tmp_path, seed):
    r = random.Random(seed)
    nb = Notebook(tmp_path / "d", mirror=seed % 10 == 0)
    imp = Imports(nb)
    pids = [nb.create_project(n)["id"] for n in ("Alpha", "Beta")[: r.choice([1, 1, 2])]]
    for p in pids:
        for _ in range(r.randint(0, 4)):
            f = fact(r)
            nb.add_entry(p, f["kind"], f["text"], date=f.get("date"), key=f.get("key"), why=f.get("why"))
    for _ in range(r.randint(1, 4)):
        try:
            imp.run({"schema_version": "1.0", "ai": r.choice(["chatgpt", "claude", "gemini"]), "project": r.choice(pids),
                     "facts": [fact(r) for _ in range(r.randint(1, 6))]})
        except AlreadyImported:
            pass
    for _ in range(60):
        queue = imp.queue()
        if not queue:
            break
        fine = [f for f in queue if f["fine"]]
        for a in fine:
            for b in queue:
                if a["id"] != b["id"] and a["project_id"] == b["project_id"]:
                    assert relation(a, b, (nb.project(a["project_id"])["name"],))[0] in ("", "twice"), (a["text"], b["text"])
        assert len(queue) == sum(len(imp.queue(p)) for p in pids)
        if fine and r.random() < .25:
            assert imp.accept_many([f["id"] for f in fine]) == len(fine)
            continue
        f = r.choice(queue)  # and press one of the buttons its card has
        if f["rival"]:
            imp.pick(f["id"], r.choice(["this", "other", "neither"]), shown=f["shown"])
        elif f["matched"] and (f["same_slot"] or f["classification"] == "conflict"):
            mine, theirs = f["matched"]["date"] or "", f["their_date"] or ""
            is_date = f["matched"]["kind"] == "deadline" or (f["matched"]["kind"] == "event" and f["kind"] in ("deadline", "event"))
            dated = is_date and mine and theirs and mine[:10] != theirs[:10]
            imp.resolve(f["id"], r.choice(["keep_notebook", "use_date" if dated else "use_import"]), shown=f["shown"])
        else:
            imp.resolve(f["id"], r.choice(["keep_both" if f["matched"] else "accept", "reject"]), shown=f["shown"])
    else:
        raise AssertionError("the queue never ends")
    for p in pids:
        assert all(len(nb.entries(p, kind=k)) <= 1 for k in ("status", "summary"))
    if nb.mirror_enabled:
        copy = mirror.rebuild(nb.dir, tmp_path / "copy")
        for p in pids:
            assert nb.timeline(p) == copy.timeline(p)
    with pytest.raises(NotebookError):
        imp.resolve("i_none-0", "accept")
