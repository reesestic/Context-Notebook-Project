import pytest

from notebook import context
from notebook.workflows import Workflows

tiktoken = pytest.importorskip("tiktoken")


def real_tokens(text):
    try:
        return len(tiktoken.get_encoding("o200k_base").encode(text))
    except Exception:
        pytest.skip("tiktoken encoding not available offline")


def test_small_project_has_everything(nb, project):
    nb.add_entry(project, "deadline", "Talk", date="2099-12-03T14:00")
    nb.record_decision(project, "Use SQLite", "One file", source="claude")
    nb.add_entry(project, "question", "Who presents?")
    out = context.build(nb, project)
    for bit in ("A small project", "2099-12-03T14:00: Talk", "Use SQLite (why: One file) [claude]", "Who presents?"):
        assert bit in out["text"]
    assert out["omitted"] == {}


def test_active_workflow_steps(nb, project):
    wf = Workflows(nb)
    wf.save_approved(dict(name="Small steps", purpose="p", when_to_use="w",
                          steps=[{"do": "Pick one item", "done_when": "chosen"}]))
    assert "Pick one item" not in context.build(nb, project)["text"]
    wf.activate(project, "small-steps", True, source="user", via="app")
    out = context.build(nb, project)
    assert "1. Pick one item Done when: chosen" in out["text"]
    assert out["active_workflows"] == ["small-steps"]


@pytest.mark.parametrize("filler", [
    "The quick brown fox jumps over the lazy dog near the river bank today. ",
    "x=f(a[0],b{1})!=?;//-- ", "日本語のメモと絵文字🙂を含む行。", "supercalifragilisticexpialidocious",
])
def test_budget_on_big_project(nb, project, filler):
    nb.mirror_enabled = False
    for i in range(120):
        kind = ("decision", "question", "note", "event", "goal", "lesson", "person", "link")[i % 8]
        nb.add_entry(project, kind, f"{i} " + filler * 6, why=filler * 3, date="2026-11-01")
    for i in range(6):
        Workflows(nb).save_approved(dict(name=f"Flow {i}", purpose="p", when_to_use="w",
                                         steps=[{"do": filler * 5, "done_when": filler * 3}] * 8))
        Workflows(nb).activate(project, f"flow-{i}", True, source="user", via="app")
    out = context.build(nb, project)
    assert out["estimated_tokens"] <= context.TOKEN_BUDGET
    assert real_tokens(out["text"]) < 1500
    assert out["omitted"], "a trimmed brief must say so"
    assert "more lines not shown" in out["text"] or "Not shown" in out["text"]


def test_empty_project(nb):
    nb.create_project("Empty")
    assert "# Empty" in context.build(nb, "empty")["text"]


def test_done_and_retracted_are_left_out(nb, project):
    q = nb.add_entry(project, "question", "Old question")
    nb.edit_entry(q["entry_id"], state="done")
    assert "Old question" not in context.build(nb, project)["text"]


def test_many_workflows_do_not_crowd_out_deadlines(nb, project):
    wf = Workflows(nb)
    for i in range(8):
        wf.save_approved(dict(name=f"Flow {i}", purpose="p" * 100, when_to_use="w",
                              steps=[{"do": "word " * 30, "done_when": "word " * 20}] * 8))
        wf.activate(project, f"flow-{i}", True, source="user", via="app")
    nb.add_entry(project, "deadline", "Talk", date="2099-12-03")
    nb.record_decision(project, "Use SQLite", "One file")
    text = context.build(nb, project)["text"]
    assert "2099-12-03: Talk" in text and "Use SQLite" in text and "Call get_workflow" in text


def test_long_entries_are_kept_whole_when_there_is_room(nb, project):
    long = "Next step: " + "detail " * 60 + "ending with alerts=1"
    nb.add_entry(project, "goal", long)
    assert "ending with alerts=1" in context.build(nb, project)["text"]


def test_long_entries_are_shortened_before_anything_is_dropped(nb, project):
    for i in range(9):
        nb.add_entry(project, "decision", f"Decision {i} " + "words " * 60, why="because")
    out = context.build(nb, project)
    assert all(f"Decision {i} " in out["text"] for i in range(9)) and out["estimated_tokens"] <= context.TOKEN_BUDGET
