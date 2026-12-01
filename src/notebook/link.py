"""Put a one-line pointer to the notebook in a code folder.

An AI only uses the notebook if it looks. In our own eval, Codex had the notebook
connected and never called it in one of five runs (eval/results.md). AGENTS.md (Codex
and others) and CLAUDE.md (Claude Code) are read at the start of every session, so
one line there closes that gap. The facts stay in the notebook; only the pointer is copied.
"""

from __future__ import annotations

from pathlib import Path

from .store import Notebook, NotebookError

START, END = "<!-- project-notebook -->", "<!-- /project-notebook -->"
FILES = ("AGENTS.md", "CLAUDE.md")


def pointer(project_id: str, name: str) -> str:
    return (
        f"{START}\n"
        f"This project is in the user's project notebook as `{project_id}` ({name}). Before you start or ask the user "
        f"to explain anything, call the project-notebook MCP tool `get_session_context` with project `{project_id}`. "
        "Before you finish, save what you decided and did with `record_decision` and `add_entry`.\n"
        f"{END}\n"
    )


def link(nb: Notebook, project: str, folder: Path | str) -> list[Path]:
    info = nb.project(project)
    folder = Path(folder).expanduser()
    if not folder.is_dir():
        raise NotebookError(f"{folder} is not a folder.")
    text, done = pointer(info["id"], info["name"]), []
    for name in FILES:
        path = folder / name
        if path.is_symlink():
            raise NotebookError(f"{path} is a symbolic link. Add the pointer by hand.")
        old = path.read_text(encoding="utf-8") if path.exists() else ""
        if START in old and END in old:  # replace our own block, leave the rest of the file alone
            head, _, rest = old.partition(START)
            new = head + text + rest.partition(END)[2].lstrip("\n")
        else:
            new = text + ("\n" + old if old else "")
        if new != old:
            path.write_text(new, encoding="utf-8")
        done.append(path)
    return done
