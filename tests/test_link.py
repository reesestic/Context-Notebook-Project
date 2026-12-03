import pytest

from notebook.link import FILES, link
from notebook.store import NotebookError


def test_link_writes_both_files_and_is_repeatable(nb, project, tmp_path):
    for _ in range(2):
        link(nb, project, tmp_path)
    for name in FILES:
        text = (tmp_path / name).read_text()
        assert text.count("get_session_context") == 1 and "`demo-project`" in text


def test_link_keeps_what_was_there(nb, project, tmp_path):
    (tmp_path / "AGENTS.md").write_text("# House rules\n\nUse tabs.\n")
    link(nb, project, tmp_path)
    nb.create_project("Other One")
    link(nb, "other-one", tmp_path)
    text = (tmp_path / "AGENTS.md").read_text()
    assert "Use tabs." in text and "other-one" in text and "demo-project" not in text


def test_link_refuses_bad_folder(nb, project, tmp_path):
    with pytest.raises(NotebookError, match="not a folder"):
        link(nb, project, tmp_path / "nope")


def test_link_refuses_symlink(nb, project, tmp_path, make_symlink):
    (tmp_path / "real.md").write_text("x")
    make_symlink(tmp_path / "AGENTS.md", tmp_path / "real.md")
    with pytest.raises(NotebookError, match="symbolic link"):
        link(nb, project, tmp_path)
    assert (tmp_path / "real.md").read_text() == "x" and not (tmp_path / "CLAUDE.md").exists()
