import pytest

from notebook import propose
from notebook.store import NotebookError
from notebook.workflows import Workflows


@pytest.fixture
def worked(nb, project):
    for text in ("Read the handout and wrote the goal", "Compared three MCP libraries", "Wrote the plan"):
        nb.add_entry(project, "event", text)
    nb.record_decision(project, "Use SQLite", "One file")
    for text in ("Built the store", "Tested it with Codex", "Fixed the date bug", "Built the web app", "Tested it in Chrome"):
        nb.add_entry(project, "event", text)
    nb.add_entry(project, "lesson", "Check local time zones")
    return project


def test_steps_follow_first_occurrence_and_mark_loops(nb, worked):
    d = propose.propose(nb, worked)
    steps = [s["do"] for s in d["card"]["steps"]]
    assert steps[0].startswith("Read the requirements") and steps[1].startswith("Compare what exists")
    joined = " | ".join(steps)
    assert joined.index("Make a plan") < joined.index("Decide") < joined.index("Make one piece") < joined.index("Test it")
    assert "Make one piece at a time (repeat as needed)" in joined


def test_every_step_cites_real_entries(nb, worked):
    for step in propose.propose(nb, worked)["card"]["steps"]:
        assert step["evidence"]
        for ref in step["evidence"]:
            nb.entry(ref.split("@")[0])


def test_too_little_history_says_so(nb, project):
    nb.add_entry(project, "event", "Built one thing")
    with pytest.raises(NotebookError, match="not enough history"):
        propose.propose(nb, project)


def test_keep_tweak_discard(nb, worked):
    wf = Workflows(nb)
    p = propose.save_proposal(nb, worked, source="user", via="app")
    assert p["state"] == "pending" and wf.list() == []
    kept = wf.approve(p["workflow_id"], p["version"])
    assert kept["source_type"] == "learned" and kept["projects"] == [worked]
    nb.add_entry(worked, "event", "Presented the demo")
    q = propose.save_proposal(nb, worked, source="user", via="app")
    tweaked = wf.tweak(q["workflow_id"], {"name": "Mine", "purpose": "p", "when_to_use": "w", "steps": ["Only this"]},
                       from_version=q["version"])
    assert tweaked["steps"][0]["do"] == "Only this" and wf.pending() == []
    nb.add_entry(worked, "event", "Reviewed feedback")
    nb.add_entry(worked, "event", "Reviewed by Sam")
    r = propose.save_proposal(nb, worked, source="user", via="app")
    wf.discard(r["workflow_id"], r["version"])
    assert wf.get(r["workflow_id"])["state"] == "discarded"


def test_asking_twice_does_not_duplicate(nb, worked):
    a = propose.save_proposal(nb, worked, source="claude", via="claude-code")
    b = propose.save_proposal(nb, worked, source="claude", via="claude-code")
    assert a["workflow_id"] == b["workflow_id"] and len(Workflows(nb).pending()) == 1


def test_retracted_events_do_not_count(nb, worked):
    e = nb.add_entry(worked, "event", "Shipped it to the moon")
    assert any("Deliver" in s["do"] for s in propose.propose(nb, worked)["card"]["steps"])
    nb.edit_entry(e["entry_id"], state="retracted")
    assert not any("Deliver" in s["do"] for s in propose.propose(nb, worked)["card"]["steps"])


KITCHEN = ["Measured the room twice", "Got three quotes from contractors", "Picked paint at the store and bought a plane ticket home",
           "Cabinets delivered", "Installed the light fixtures", "Filed the permit paperwork", "Did not test anything yet",
           "Planted herbs by the window", "Talked to a broker", "Made the final payment"]


def test_other_kinds_of_projects_keep_their_own_words(nb):
    nb.create_project("Kitchen")
    for text in KITCHEN:
        nb.add_entry("kitchen", "event", text)
    d = propose.propose(nb, "kitchen")
    assert [s["do"] for s in d["card"]["steps"]] == KITCHEN  # nothing guessed, nothing skipped, in order
    assert (d["named"], d["own_words"]) == (0, 10)


@pytest.mark.parametrize("text, kind", [
    ("Tested it with Codex", "test"), ("We tested it with Codex", "test"), ("Claude built the store", "build"), ("Built by hand", "build"),
    ("Wrote the plan", "plan"), ("Wrote chapter two", "build"), ("Made a budget", "plan"), ("Read the handout", "scope"),
    ("Compared three libraries", "research"), ("Submitted the grant", "ship"), ("Presented at the meeting", "ship"),
    ("Present at the meeting: Ana, Bo", None), ("Interviewed at two firms", None), ("Read two novels", None), ("Already done", None),
    ("Preview went out", None), ("Did not test it", None), ("Measured the room", None), ("Invitations sent by post", None),
])
def test_only_the_first_verb_names_the_work(text, kind):
    assert propose.kind_of({"kind": "event", "text": text}) == kind


def test_long_histories_join_steps_and_drop_nothing(nb, project):
    for i in range(40):
        nb.add_entry(project, "event", f"Visited place number {i}")
    d = propose.propose(nb, project)
    assert len(d["card"]["steps"]) <= 15 and d["left_out"] == 0
    assert len({ref for s in d["card"]["steps"] for ref in s["evidence"]}) == 40


def test_editing_an_undated_event_does_not_move_it(nb, project):
    first = nb.add_entry(project, "event", "Read the handout")
    for t in ("Built it", "Tested it", "Submitted it"):
        nb.add_entry(project, "event", t)
    nb.edit_entry(first["entry_id"], text="Read the handout twice")
    assert propose.propose(nb, project)["card"]["steps"][0]["do"].startswith("Read the requirements")


def test_an_import_listed_newest_first_is_read_backwards(nb, project):
    from notebook.imports import Imports
    from test_imports import export, fact

    imp = Imports(nb)
    iid = imp.run(export(*[fact("event", t) for t in ("Submitted the final report", "Tested the whole thing", "Built the first half",
                                                      "Read the brief with care")]))["import_id"]
    for f in imp.facts(iid):
        imp.resolve(f["id"], "accept")
    steps = [s["do"] for s in propose.propose(nb, project)["card"]["steps"]]
    assert steps[0].startswith("Read the requirements") and steps[-1].startswith("Deliver it")


def test_no_second_copy_after_a_decision(nb, worked):
    wf = Workflows(nb)
    p = propose.save_proposal(nb, worked, source="user", via="app")
    wf.approve(p["workflow_id"], p["version"])
    with pytest.raises(NotebookError, match="nothing new"):
        propose.save_proposal(nb, worked, source="user", via="app")
    assert len([c for c in wf.all() if c["source_type"] == "learned"]) == 1
