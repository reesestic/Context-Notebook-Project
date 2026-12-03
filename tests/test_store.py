import sqlite3

import pytest

from notebook.store import Notebook, NotebookError


def test_entry_records_source_and_via(nb, project):
    e = nb.add_entry(project, "note", "Uses SQLite", source="codex", via="codex-mcp-client")
    assert (e["source"], e["via"], e["version"]) == ("codex", "codex-mcp-client", 1)
    assert e["created_at"].endswith("Z")


def test_claimed_source_and_handshake_can_disagree(nb, project):
    e = nb.add_entry(project, "note", "x", source="user", via="claude-code")
    assert e["source"] == "user" and e["via"] == "claude-code"


@pytest.mark.parametrize("sql", ["UPDATE entries SET text='x'", "DELETE FROM entries",
                                 "UPDATE projects SET name='x'", "DELETE FROM projects"])
def test_triggers_block_update_and_delete(nb, project, sql):
    nb.add_entry(project, "note", "keep me")
    conn = sqlite3.connect(nb.path)
    with pytest.raises(sqlite3.IntegrityError, match="append-only"):
        conn.execute(sql)


def test_edit_creates_version(nb, project):
    e = nb.add_entry(project, "deadline", "Talk", date="2026-12-02")
    nb.edit_entry(e["entry_id"], date="2026-12-03", source="claude", via="claude-code")
    hist = nb.entry_history(e["entry_id"])
    assert [h["date"] for h in hist] == ["2026-12-02", "2026-12-03"]
    assert [h["source"] for h in hist] == ["user", "claude"]
    assert len(nb.entries(project, kind="deadline")) == 1


def test_edit_without_change_adds_nothing(nb, project):
    e = nb.add_entry(project, "note", "same")
    nb.edit_entry(e["entry_id"], text="same")
    assert len(nb.entry_history(e["entry_id"])) == 1


def test_singletons_version_instead_of_piling_up(nb, project):
    nb.add_entry(project, "status", "Planning")
    nb.add_entry(project, "status", "Building")
    live = nb.entries(project, kind="status")
    assert [e["text"] for e in live] == ["Building"]
    assert len(nb.entry_history(live[0]["entry_id"])) == 2


def test_done_question_leaves_live_list_but_not_history(nb, project):
    q = nb.add_entry(project, "question", "Which DB?")
    nb.edit_entry(q["entry_id"], state="done")
    assert nb.entries(project, kind="question") == []
    assert len(nb.entries(project, kind="question", include_done=True)) == 1


def test_decision_needs_why_and_gets_a_date(nb, project):
    with pytest.raises(NotebookError, match="why"):
        nb.record_decision(project, "Use SQLite", " ")
    d = nb.record_decision(project, "Use SQLite", "One file")
    assert d["date"] and d["why"] == "One file"


@pytest.mark.parametrize("kwargs, message", [
    (dict(kind="banana", text="x"), "kind"),
    (dict(kind="note", text="   "), "empty"),
    (dict(kind="note", text="x" * 5000), "limit"),
    (dict(kind="note", text="x", source="bing"), "source"),
    (dict(kind="deadline", text="x", date="next week"), "must look like"),
    (dict(kind="deadline", text="x", date="2026-02-31"), "not a real date"),
])
def test_bad_input_is_explained(nb, project, kwargs, message):
    with pytest.raises(NotebookError, match=message):
        nb.add_entry(project, **kwargs)


def test_unknown_project_lists_known_ones(nb, project):
    with pytest.raises(NotebookError, match="demo-project"):
        nb.add_entry("nope", "note", "x")


def test_project_by_name_and_duplicate(nb, project):
    assert nb.project("Demo Project")["id"] == project
    with pytest.raises(NotebookError, match="already exists"):
        nb.create_project("demo project")


def test_control_characters_are_stripped(nb, project):
    assert nb.add_entry(project, "note", "a\x00b\x1b[31m")["text"] == "ab[31m"


def test_search(nb, project):
    nb.add_entry(project, "note", "Codex reads the notebook over MCP")
    nb.add_entry(project, "note", "Unrelated lunch note")
    nb.record_decision(project, "Pick SQLite", "works offline")
    hits = nb.search("notebook MCP")
    assert hits[0]["text"].startswith("Codex reads")
    assert nb.search("offline")[0]["kind"] == "decision"
    assert nb.search("zebra") == []


def test_backup_is_a_usable_notebook(nb, project, tmp_path):
    nb.add_entry(project, "note", "in the backup")
    target = nb.backup(tmp_path / "copy" / "notebook.db")
    assert Notebook(target.parent, mirror=False).search("backup")


def test_decision_date_is_local_not_utc(nb, project, monkeypatch):
    import datetime as dt
    import time
    import notebook.store as store

    if not hasattr(time, "tzset"):
        pytest.skip("this platform cannot change the process timezone with time.tzset")

    class Late(dt.datetime):
        @classmethod
        def now(cls, tz=None):  # 9:46 PM in Boston is already tomorrow in UTC
            t = dt.datetime(2026, 12, 1, 2, 46, tzinfo=dt.timezone.utc)
            return t.astimezone(tz).replace(tzinfo=tz) if tz else t.astimezone().replace(tzinfo=None)

    monkeypatch.setenv("TZ", "America/New_York")
    time.tzset()
    try:
        monkeypatch.setattr(store, "datetime", Late)
        assert nb.record_decision(project, "x", "y")["date"] == "2026-11-30"
        assert store.local_date("2026-12-01T02:46:00.000Z") == "2026-11-30"
    finally:
        monkeypatch.undo()
        time.tzset()
