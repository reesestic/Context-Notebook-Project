import json

import pytest

from notebook import demo, propose
from notebook.imports import Imports
from notebook.store import Notebook
from notebook.workflows import Workflows


@pytest.fixture
def fresh(tmp_path):
    demo.reset(tmp_path / "data")
    return Notebook(tmp_path / "data")


def test_reset_gives_the_same_start_every_time(tmp_path):
    def shape(nb):
        return [(e["kind"], e["text"], e["source"]) for p in ("cs-598-final-project", "campus-coffee-map") for e in nb.entries(p)]

    demo.reset(tmp_path / "data")
    nb = Notebook(tmp_path / "data")
    start = shape(nb)
    nb.add_entry("campus-coffee-map", "note", "left over from a rehearsal")
    demo.reset(tmp_path / "data")
    assert shape(Notebook(tmp_path / "data")) == start


def test_reset_works_under_an_open_notebook(tmp_path):
    """A server that was already running keeps working after a reset."""
    demo.reset(tmp_path / "data")
    running = Notebook(tmp_path / "data")
    running.add_entry("campus-coffee-map", "note", "before")
    demo.reset(tmp_path / "data")
    running.add_entry("campus-coffee-map", "note", "after")
    assert [e["text"] for e in running.entries("campus-coffee-map", kind="note")] == ["after"]


def test_reset_refuses_a_folder_that_is_not_a_notebook(tmp_path):
    (tmp_path / "x").mkdir()
    (tmp_path / "x" / "homework.txt").write_text("keep")
    with pytest.raises(OSError, match="Not deleting"):
        demo.reset(tmp_path / "x")
    assert (tmp_path / "x" / "homework.txt").exists()


def test_demo_story_holds(fresh):
    """The exact counts the demo script says out loud."""
    imp = Imports(fresh)
    r = imp.run((demo.ROOT / "demo" / "imports" / "chatgpt_export.json").read_text())
    assert (r["facts"], r["conflict"], r["duplicate"], r["clean"]) == (6, 1, 1, 3)
    study = next(f for f in imp.facts(r["import_id"]) if "user study" in f["text"])
    assert "evidence is inferred" in study["flags"]
    assert [c["workflow_id"] for c in Workflows(fresh).active_for("cs-598-final-project")] == ["one-feature-per-session"]
    assert propose.propose(fresh, "cs-598-final-project")["used"] >= 10


def test_demo_imports_are_labeled_synthetic():
    for path in (demo.ROOT / "demo" / "imports").glob("*.json"):
        assert json.loads(path.read_text())["note"].startswith("SYNTHETIC")
