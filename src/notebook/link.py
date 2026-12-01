"""Put a one-line pointer to the notebook in a code folder.

An AI only uses the notebook if it looks. In our own eval, Codex had the notebook
connected and never called it in one of five runs (eval/results.md). AGENTS.md (Codex
and others) and CLAUDE.md (Claude Code) are read at the start of every session, so
one line there closes that gap. The facts stay in the notebook; only the pointer is copied.
"""

from __future__ import annotations

import os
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


def _with_pointer(old: bytes, block: str) -> bytes:
    """Put the block in, touching nothing else: not the encoding, not the line endings, not a byte mark."""
    newline = b"\r\n" if b"\r\n" in old else b"\n"
    body = block.encode("utf-8").replace(b"\n", newline)
    start = old.find(START.encode())
    end = old.find(END.encode(), start) if start >= 0 else -1
    if start >= 0 and end >= 0:
        end += len(END)
        for tail in (b"\r\n", b"\n"):
            if old.startswith(tail, end):
                end += len(tail)
                break
        return old[:start] + body + old[end:]
    mark = b"\xef\xbb\xbf" if old.startswith(b"\xef\xbb\xbf") else b""
    rest = old[len(mark):]
    return mark + body + (newline + rest if rest else b"")


def link(nb: Notebook, project: str, folder: Path | str) -> list[Path]:
    info = nb.project(project)
    folder = Path(folder).expanduser()
    if not folder.is_dir():
        raise NotebookError(f"{folder} is not a folder.")
    block, plan = pointer(info["id"], info["name"]), {}
    for name in FILES:  # look at everything before changing anything
        path = folder / name
        real = path.resolve()
        if path.is_symlink():
            if real.parent != folder.resolve() or real.name not in FILES:
                raise NotebookError(f"{path} is a symbolic link to {real}. Add the pointer there by hand.")
            if not real.exists():
                raise NotebookError(f"{path} is a broken symbolic link.")
        if path.exists():
            old = path.read_bytes()
            if old[:2] in (b"\xff\xfe", b"\xfe\xff"):
                raise NotebookError(f"{path} is UTF-16. Save it as UTF-8 first.")
            if not os.access(path, os.W_OK):
                raise NotebookError(f"{path} is read-only.")
        else:
            old = b""
        plan[real] = (old, _with_pointer(old, block))  # CLAUDE.md -> AGENTS.md is one file, so one entry
    for path, (old, new) in plan.items():
        if new != old:
            path.write_bytes(new)
    return list(plan)
