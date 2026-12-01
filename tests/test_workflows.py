import pytest

from notebook.store import NotebookError
from notebook.workflows import Workflows


def card(**over):
    base = dict(name="Small steps", purpose="Keep changes small.", when_to_use="Any build.",
                steps=[{"do": "Pick one item", "done_when": "One item chosen"}, "Test it"],
                source_type="user", tags=["Build", "habits"])
    return {**base, **over}


@pytest.fixture
def wf(nb):
    return Workflows(nb)


def test_saved_by_ai_is_pending_and_cannot_be_activated(nb, project, wf):
    v = wf.save_pending(card(), source="codex", via="codex-mcp-client")
    assert v["state"] == "pending"
    assert wf.list() == []
    with pytest.raises(NotebookError, match="approve"):
        wf.activate(project, v["workflow_id"], True, source="codex", via="codex-mcp-client")


def test_approve_then_activate(nb, project, wf):
    v = wf.save_pending(card(), source="codex", via="x")
    wf.approve(v["workflow_id"], 1)
    wf.activate(project, v["workflow_id"], True, source="claude", via="claude-code")
    assert [c["workflow_id"] for c in wf.active_for(project)] == ["small-steps"]
    wf.activate(project, v["workflow_id"], False, source="user", via="app")
    assert wf.active_for(project) == []


def test_discard_hides_but_keeps_history(wf):
    v = wf.save_pending(card(), source="claude", via="x")
    wf.discard(v["workflow_id"], 1)
    assert wf.pending() == [] and wf.list() == []
    assert wf.get("small-steps")["state"] == "discarded"


def test_tweak_sets_parent_diff_and_switch_back(wf):
    wf.save_approved(card())
    c = wf.tweak("small-steps", card(steps=["Pick one item", "Test it", "Commit it"]))
    assert (c["version"], c["parent"]) == (2, "small-steps@1")
    rows = wf.diff("small-steps", 1, 2)
    assert [(r["op"], r["new"]) for r in rows] == [("change", "Pick one item"), ("same", "Test it"), ("add", "Commit it")]
    assert wf.set_current("small-steps", 1)["version"] == 1
    assert wf.get("small-steps")["latest"] == 2


def test_fork_is_a_new_card_with_parent(wf):
    wf.save_approved(card())
    c = wf.tweak("small-steps", card(name="Tiny steps"), fork=True)
    assert (c["workflow_id"], c["parent"]) == ("tiny-steps", "small-steps@1")


def test_ai_update_of_active_card_waits_and_old_version_stays_live(wf, project):
    wf.save_approved(card())
    wf.activate(project, "small-steps", True, source="user", via="app")
    wf.save_pending(card(steps=["Delete everything"]), source="codex", via="x", workflow_id="small-steps")
    live = wf.active_for(project)[0]
    assert live["version"] == 1 and "Delete" not in str(live["steps"])
    assert [p["version"] for p in wf.pending()] == [2]
    with pytest.raises(NotebookError, match="pending"):
        wf.set_current("small-steps", 2)


def test_same_name_gets_its_own_id(wf):
    wf.save_approved(card())
    assert wf.save_approved(card())["workflow_id"] == "small-steps-2"


def test_learned_card_links_to_its_project_on_approval(wf, project):
    v = wf.save_pending(card(source_type="learned"), source="user", via="app", origin_project=project)
    wf.approve(v["workflow_id"], 1)
    assert [c["workflow_id"] for c in wf.active_for(project)] == ["small-steps"]


@pytest.mark.parametrize("over, message", [
    (dict(name=""), "name"), (dict(steps=[]), "steps"), (dict(steps="do it"), "steps"),
    (dict(steps=["x"] * 40), "too many"), (dict(source_type="magic"), "source_type"),
    (dict(source_type="research"), "citation"),
    (dict(source_type="research", citation_title="t", citation_url="javascript:alert(1)"), "http"),
])
def test_bad_cards_are_rejected(wf, over, message):
    with pytest.raises(NotebookError, match=message):
        wf.save_pending(card(**over), source="claude", via="x")


def test_filter(wf):
    wf.save_approved(card())
    wf.save_approved(card(name="Review", tags=["review"]))
    assert [c["name"] for c in wf.list("review")] == ["Review"]


def test_diff_matches_steps_by_wording_not_by_number(wf):
    wf.save_approved(card(steps=["Write the list", "Read the progress file and git log", "Test it like a user would"]))
    wf.tweak("small-steps", card(steps=["Read the notebook and git log", "Test it like a user would", "Commit"]))
    assert [r["op"] for r in wf.diff("small-steps", 1, 2)] == ["del", "change", "same", "add"]


def test_diff_pairs_steps_with_the_same_check(wf):
    wf.save_approved(card(steps=[{"do": "Pick the highest-priority feature that is not done", "done_when": "One item is named"}]))
    wf.tweak("small-steps", card(steps=[{"do": "Choose one thing", "done_when": "One item is named"}, "Commit"]))
    rows = wf.diff("small-steps", 1, 2)
    assert [(r["op"], r["old_n"], r["new_n"]) for r in rows] == [("change", 1, 1), ("add", None, 2)]
