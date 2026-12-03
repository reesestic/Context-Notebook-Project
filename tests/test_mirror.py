import json
import os
import sys
import builtins
import importlib

import pytest

from notebook import mirror
from notebook.store import NotebookError
from notebook.workflows import Workflows


def test_project_files_are_readable_without_the_app(nb, project):
    nb.record_decision(project, "Use SQLite", "One file to copy")
    text = (nb.dir / "projects" / project / "project.md").read_text()
    assert "Use SQLite" in text and "Why: One file to copy" in text


def _dump(nb):
    tables = ("projects", "entries", "workflow_versions", "workflow_events", "activation_events")
    with nb.read() as c:
        return {t: [dict(r) for r in c.execute(f"SELECT * FROM {t} ORDER BY 1")] for t in tables}


def test_rebuild_roundtrip(nb, project, tmp_path):
    e = nb.add_entry(project, "note", "first")
    nb.edit_entry(e["entry_id"], text="second", source="codex", via="codex")
    nb.create_project("Other", "x")
    nb.add_entry("other", "note", "interleaved")
    wf = Workflows(nb)
    wf.save_approved(dict(name="W", purpose="p", when_to_use="w", steps=["a"]))
    wf.activate(project, "w", True, source="user", via="app")
    again = mirror.rebuild(nb.dir, tmp_path / "rebuilt")
    assert _dump(again) == _dump(nb)
    assert again.entry_history(e["entry_id"])[0]["text"] == "first"


def test_rebuild_refuses_to_overwrite(nb, project):
    with pytest.raises(NotebookError, match="already holds"):
        mirror.rebuild(nb.dir, nb.dir)


def test_history_file_is_valid_jsonl(nb, project):
    nb.add_entry(project, "note", "line one\nline two")
    lines = (nb.dir / "projects" / project / "history.jsonl").read_text().splitlines()
    assert [json.loads(x) for x in lines][-1]["text"] == "line one\nline two"


def test_no_temp_files_left(nb, project):
    assert not list(nb.dir.rglob(".tmp-*"))


@pytest.mark.skipif(os.name != "nt", reason="Windows-only mirror lock import path")
def test_windows_mirror_writes_do_not_import_fcntl(nb, project, monkeypatch):
    original_import = builtins.__import__

    def reject_fcntl(name, *args, **kwargs):
        if name == "fcntl":
            raise AssertionError("Windows mirror path imported POSIX fcntl")
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", reject_fcntl)
    sys.modules.pop("fcntl", None)
    importlib.reload(mirror)
    nb.add_entry(project, "note", "Windows mirror lock works")
    assert "Windows mirror lock works" in (nb.dir / "projects" / project / "project.md").read_text(encoding="utf-8")
