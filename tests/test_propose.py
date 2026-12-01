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
    assert steps[0].startswith("Read the requirements") and steps[1].startswith("Research")
    joined = " | ".join(steps)
    assert joined.index("Write a plan") < joined.index("Decide") < joined.index("Build one") < joined.index("Test it")
    assert "Build one item at a time (you came back to this 2 times)" in joined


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
    assert any("Ship" in s["do"] for s in propose.propose(nb, worked)["card"]["steps"])
    nb.edit_entry(e["entry_id"], state="retracted")
    assert not any("Ship" in s["do"] for s in propose.propose(nb, worked)["card"]["steps"])
